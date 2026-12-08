# -*- coding: utf-8 -*-
"""Paste-a-link video import for Twins.

Downloads a video from a URL with the bundled yt-dlp + ffmpeg and hands back a
local file the rest of the app can open like any other media.

The UI layer is intentionally not imported here so this module can be used from
the GUI, the CLI, or a worker process without pulling Qt in.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
BIN = ROOT / "tools" / "bin"
YTDLP = BIN / "yt-dlp.exe"
FFMPEG = BIN / "ffmpeg.exe"

VIDEO_EXT = {".mp4", ".mov", ".mkv", ".webm", ".m4v", ".avi"}
_CREATE_NO_WINDOW = 0x08000000

# host fragment -> (显示名, 额外参数)
PLATFORMS = (
    ("bilibili.com", "哔哩哔哩", ["--extractor-args", "bilibili:prefer_multi_flv=false"]),
    ("b23.tv", "哔哩哔哩", ["--extractor-args", "bilibili:prefer_multi_flv=false"]),
    ("douyin.com", "抖音", []),
    ("iesdouyin.com", "抖音", []),
    ("youtube.com", "YouTube", []),
    ("youtu.be", "YouTube", []),
    ("tiktok.com", "TikTok", []),
    ("xiaohongshu.com", "小红书", []),
    ("xhslink.com", "小红书", []),
)


class ImportError_(RuntimeError):
    """Raised when a link cannot be turned into a local video."""


def _hidden_kwargs():
    kw = {}
    if sys.platform == "win32":
        kw["creationflags"] = _CREATE_NO_WINDOW
    return kw


def available() -> bool:
    return YTDLP.exists()


def looks_like_url(text: str) -> bool:
    text = (text or "").strip()
    if not text or " " in text or "\n" in text:
        return False
    parsed = urlparse(text)
    return parsed.scheme in ("http", "https") and bool(parsed.netloc)


def platform_of(url: str) -> str:
    """Return the friendly platform name for a link, or '' when unknown."""
    host = (urlparse((url or "").strip()).netloc or "").lower()
    for fragment, name, _ in PLATFORMS:
        if host == fragment or host.endswith("." + fragment):
            return name
    return ""


def _site_args(url: str) -> list[str]:
    host = (urlparse((url or "").strip()).netloc or "").lower()
    for fragment, _, extra in PLATFORMS:
        if host == fragment or host.endswith("." + fragment):
            return list(extra)
    return []


def _base_cmd() -> list[str]:
    if not YTDLP.exists():
        raise ImportError_("缺少下载组件 tools/bin/yt-dlp.exe，请重新运行安装脚本。")
    cmd = [str(YTDLP), "--no-playlist", "--no-warnings", "--no-color",
           "--newline", "--ignore-config"]
    if FFMPEG.exists():
        cmd += ["--ffmpeg-location", str(BIN)]
    return cmd


def probe(url: str) -> dict:
    """Return metadata for a link without downloading the video."""
    if not looks_like_url(url):
        raise ImportError_("这不是一个可识别的视频链接。")
    cmd = _base_cmd() + _site_args(url) + ["-J", url]
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                          errors="replace", **_hidden_kwargs())
    if proc.returncode != 0:
        raise ImportError_(_short_error(proc.stderr))
    try:
        data = json.loads(proc.stdout)
    except json.JSONDecodeError as error:
        raise ImportError_("无法解析该链接返回的信息。") from error
    if data.get("_type") == "playlist" and data.get("entries"):
        data = data["entries"][0] or {}
    heights = sorted({int(f["height"]) for f in data.get("formats") or []
                      if f.get("height") and f.get("vcodec") not in (None, "none")})
    return {
        "title": data.get("title") or "未命名视频",
        "duration": float(data.get("duration") or 0.0),
        "uploader": data.get("uploader") or "",
        "thumbnail": data.get("thumbnail") or "",
        "heights": heights,
        "extractor": data.get("extractor_key") or data.get("extractor") or "",
        "platform": platform_of(url),
    }


def download(url: str, out_dir: Path, height: int | None = 2160,
             progress=None, should_cancel=None) -> Path:
    """Download one video into out_dir and return the local file path.

    progress(stage, value) is called with stage 'download' and value 0..1 when
    yt-dlp reports percentages.
    """
    if not looks_like_url(url):
        raise ImportError_("这不是一个可识别的视频链接。")
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    limit = f"[height<={height}]" if height else ""
    fmt = (f"bv*{limit}+ba/b{limit}/bv*+ba/b"
           if FFMPEG.exists() else f"b{limit}/b")
    cmd = _base_cmd() + _site_args(url) + [
        "-f", fmt,
        "--merge-output-format", "mp4",
        "--remux-video", "mp4",
        "--embed-metadata", "--no-part",
        "--restrict-filenames",
        "-o", str(out_dir / "%(title).120B [%(id)s].%(ext)s"),
        "--print", "after_move:filepath",
        url,
    ]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            text=True, encoding="utf-8", errors="replace",
                            **_hidden_kwargs())
    result_path = ""
    assert proc.stdout is not None
    for line in proc.stdout:
        line = line.strip()
        if not line:
            continue
        if should_cancel is not None and should_cancel():
            proc.terminate()
            raise ImportError_("已取消下载。")
        if line.startswith("[download]") and "%" in line and progress:
            match = re.search(r"(\d+(?:\.\d+)?)%", line)
            if match:
                progress("download", min(float(match.group(1)) / 100.0, 1.0))
        elif line.lower().endswith(tuple(VIDEO_EXT)):
            result_path = line
    stderr = proc.stderr.read() if proc.stderr else ""
    proc.wait()
    if proc.returncode != 0:
        raise ImportError_(_short_error(stderr))
    if result_path and Path(result_path).exists():
        return Path(result_path)
    found = sorted(out_dir.glob("*"), key=lambda p: p.stat().st_mtime, reverse=True)
    for item in found:
        if item.suffix.lower() in VIDEO_EXT:
            return item
    raise ImportError_("下载完成但没有找到视频文件。")


def _short_error(text: str) -> str:
    lines = [l.strip() for l in (text or "").splitlines() if l.strip()]
    for line in reversed(lines):
        if line.lower().startswith("error"):
            return line.replace("ERROR: ", "", 1)
    return lines[-1] if lines else "下载失败，请检查网络或链接。"


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("用法: python tools/url_import.py <视频链接> [输出目录]")
        raise SystemExit(2)
    target = sys.argv[1]
    folder = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "downloads"
    info = probe(target)
    print(f"{info['title']}  {info['duration']:.1f}s  可选清晰度: {info['heights']}")
    path = download(target, folder, progress=lambda s, v: print(f"\r{s} {v*100:5.1f}%",
                                                              end="", flush=True))
    print(f"\n已保存: {path}")
