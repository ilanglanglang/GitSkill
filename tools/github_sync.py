# -*- coding: utf-8 -*-
"""Push the Twins source tree to GitHub without a git binary.

Uses the Git Data API: every selected file becomes a blob, all blobs are written
into one tree, one commit is created and the branch ref is moved. Works from a
fresh folder with no .git history.

Usage:
    python tools/github_sync.py --repo owner/name --token <PAT> [--dry-run]

The token needs the `repo` scope. Only source-size files are sent; runtimes,
model weights, downloads and the bundled ffmpeg/yt-dlp binaries are skipped.
"""
from __future__ import annotations

import argparse
import base64
import fnmatch
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
API = "https://api.github.com"

SKIP_DIRS = {
    "runtime", "runtime_character", ".setup", ".tools", "downloads", "models",
    "ckpts", "__pycache__", ".git", "node_modules", "venv", ".venv",
    "TwinStudio界面重构", "RGBMoCap回归测试", "Twins主题预览",
}
SKIP_NAMES = {
    "ffmpeg.exe", "ffprobe.exe", "yt-dlp.exe",
}
SKIP_GLOBS = ("*.part", "*.partial", "*.tmp", "*.log", "*.mp4", "*.mov",
              "*.mkv", "*.webm", "*.npz", "*.pt", "*.pth", "*.onnx", "*.safetensors")
MAX_BYTES = 8 * 1024 * 1024


def _request(method: str, path: str, token: str, payload=None):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(API + path, data=data, method=method)
    req.add_header("Authorization", f"Bearer {token}")
    req.add_header("Accept", "application/vnd.github+json")
    req.add_header("User-Agent", "Twins-Sync")
    if data:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=60) as response:
            body = response.read().decode("utf-8")
            return response.status, (json.loads(body) if body else {})
    except urllib.error.HTTPError as error:
        body = error.read().decode("utf-8", "replace")
        try:
            parsed = json.loads(body)
        except json.JSONDecodeError:
            parsed = {"message": body[:400]}
        return error.code, parsed


def collect(root: Path):
    files = []
    skipped = {"large": 0, "binary": 0}
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        rel = path.relative_to(root)
        if any(part in SKIP_DIRS for part in rel.parts[:-1]):
            continue
        if path.name in SKIP_NAMES or path.name.startswith("PortableGit"):
            skipped["binary"] += 1
            continue
        if any(fnmatch.fnmatch(path.name.lower(), pattern) for pattern in SKIP_GLOBS):
            skipped["binary"] += 1
            continue
        size = path.stat().st_size
        if size > MAX_BYTES:
            skipped["large"] += 1
            continue
        files.append((rel.as_posix(), path))
    files.sort()
    return files, skipped


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", required=True, help="owner/name")
    parser.add_argument("--token", default="")
    parser.add_argument("--branch", default="main")
    parser.add_argument("--message", default="Twins: 界面重构 / 链接导入 / FlowHMR 参数")
    parser.add_argument("--root", default=str(ROOT))
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--private", action="store_true")
    args = parser.parse_args()

    root = Path(args.root)
    files, skipped = collect(root)
    total = sum(p.stat().st_size for _, p in files)
    print(f"待同步 {len(files)} 个文件，共 {total/1024/1024:.2f} MB")
    print(f"跳过：超限 {skipped['large']}，二进制/媒体 {skipped['binary']}")
    for name, path in files[:12]:
        print(f"  {name}  {path.stat().st_size/1024:.0f} KB")
    if len(files) > 12:
        print(f"  … 另外 {len(files)-12} 个")
    if args.dry_run:
        return 0

    token = args.token or ""
    if not token:
        print("缺少 --token（GitHub PAT，需 repo 权限）")
        return 2

    status, info = _request("GET", f"/repos/{args.repo}", token)
    if status == 404:
        print(f"仓库 {args.repo} 不存在，尝试创建…")
        status, info = _request("POST", "/user/repos", token, {
            "name": args.repo.split("/")[-1],
            "private": bool(args.private),
            "description": "Twins · AI motion capture workstation",
        })
        if status >= 300:
            print("创建仓库失败:", info.get("message"))
            return 1
    elif status == 401:
        print("Token 无效或已过期")
        return 1
    elif status >= 300:
        print("读取仓库失败:", info.get("message"))
        return 1

    status, ref = _request("GET", f"/repos/{args.repo}/git/ref/heads/{args.branch}", token)
    parent = ref.get("object", {}).get("sha") if status == 200 else None
    if status == 404:
        status, empty = _request("POST", f"/repos/{args.repo}/git/commits", token, {
            "message": "init", "tree": [], "parents": [],
        })
        parent = None
    print("父提交:", parent or "(空仓库)")

    entries = []
    for name, path in files:
        content = base64.b64encode(path.read_bytes()).decode()
        status, blob = _request("POST", f"/repos/{args.repo}/git/blobs", token,
                                {"content": content, "encoding": "base64"})
        if status >= 300:
            print("blob 失败:", name, blob.get("message"))
            return 1
        entries.append({"path": name, "mode": "100644", "type": "blob", "sha": blob["sha"]})
    print(f"已上传 {len(entries)} 个 blob")

    status, tree = _request("POST", f"/repos/{args.repo}/git/trees", token,
                            {"tree": entries})
    if status >= 300:
        print("tree 失败:", tree.get("message"))
        return 1

    payload = {"message": args.message, "tree": tree["sha"], "parents": [p for p in [parent] if p]}
    status, commit = _request("POST", f"/repos/{args.repo}/git/commits", token, payload)
    if status >= 300:
        print("commit 失败:", commit.get("message"))
        return 1

    if parent:
        status, _ = _request("PATCH", f"/repos/{args.repo}/git/refs/heads/{args.branch}", token,
                             {"sha": commit["sha"], "force": False})
    else:
        status, _ = _request("POST", f"/repos/{args.repo}/git/refs", token,
                             {"ref": f"refs/heads/{args.branch}", "sha": commit["sha"]})
    if status >= 300:
        print("更新分支失败:", status)
        return 1

    print(f"完成：https://github.com/{args.repo}/commit/{commit['sha']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
