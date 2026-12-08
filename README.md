# Twins

**Windows 桌面 AI 动捕工作站** —— 把一段普通视频变成可编辑的 3D 动画，全部在你自己的显卡上本地跑完，不订阅、不联网推理。

界面按 Final Cut Pro 的层级与克制感重做：深灰分层、单一强调色、播放控制带贴在监视器正下方、时间轴只留自己的控制。

![Twins 主界面](docs/images/rgbmocap-workspace.png)

## 能做什么

- **输入**：本地视频（MP4 / MOV / AVI），或直接粘贴 B 站 / 抖音 / YouTube 链接下载（清晰度上限 4K）
- **重建**：FlowHMR（默认，物理可信）、ExMR、GVHMR、MAMMA（多机位）、PromptHMR（多人交互）、GEM-X、ViDiHand2（第一人称手部）
- **修正**：脚部锁定、地面约束、接触点编辑（可撤销重做）、相机对齐
- **输出**：FBX / BVH / VMD、可移植 Blender 工程、Unreal MetaHuman LiveLink 实时串流
- **界面**：`Ctrl+K` 命令面板、视口右键热盒、四套主题（Final Cut Dark / DeepSeek / MiniMax / Light）、简体中文

## 本项目参考与基于的开源项目

Twins 是 [toyxyz/RGBMoCap](https://github.com/toyxyz/toyxyz_RGBMocap)（MIT）的下游改造版：保留它的应用骨架与管线调度，重做界面、品牌、中文与打包，并补上链接导入。

| 项目 | 在本项目中的作用 | 链接 |
| --- | --- | --- |
| **RGB MoCap** | 上游桌面应用骨架、管线调度、导出与桥接 | https://github.com/toyxyz/toyxyz_RGBMocap |
| **FlowHMR** | 默认单目重建管线（SMPL-H，手部可精修） | https://github.com/flowhmr/flowhmr |
| **ExMR** | 四肢极值精修，固定机位快速方案 | https://github.com/twehrbein/ExMR |
| **FootMR** | 脚部运动重建 | https://github.com/twehrbein/FootMR |
| **GVHMR** | 世界坐标下的重力对齐重建 | https://github.com/zju3dv/GVHMR |
| **MAMMA** | 多人、多机位采集 | https://github.com/cuevhv/mamma |
| **PromptHMR** | 画面内多人交互重建 | https://github.com/yufu-wang/PromptHMR |
| **GEM-X / SOMA-X** | NVIDIA 生成式动作模型与原生骨架 | https://huggingface.co/nvidia/GEM-X · https://github.com/NVlabs/SOMA-X |
| **ViDiHand2** | 第一人称手部重建 | https://vidihand2.github.io/ |
| **HTD-Refine / HandFlow** | 可选时序精修与手部生成式精修 | https://github.com/ant-research/HTD-Refine · https://github.com/mxxu00/HandFlow |
| **SAM 3D Body / SAM 3** | 人体网格与提示式分割 | https://github.com/facebookresearch/sam-3d-body · https://github.com/facebookresearch/sam3 |
| **YOLO26m / YOLOX** | 人体检测 | https://github.com/ultralytics/ultralytics |
| **Pi4 / VGGT-Omega / SimpleVO** | 相机位姿与内参估计 | https://github.com/facebookresearch/vggt |
| **GeoCalib / DroidCalib** | 单图标定、MAMMA 背景重力 | https://github.com/cvg/GeoCalib · https://github.com/boschresearch/DroidCalib |
| **HaMeR / MediaPipe / DINOv3 / Sapiens** | 手部、关键点、特征与人体先验 | https://github.com/geopavlakos/hamer · https://github.com/google-ai-edge/mediapipe |
| **PySide6 / Qt** | 桌面界面 | https://www.qt.io/qt-for-python |
| **yt-dlp / FFmpeg** | 链接下载、解码、转码与合成 | https://github.com/yt-dlp/yt-dlp · https://ffmpeg.org |
| **Blender** | 可移植工程导出与重定向 | https://www.blender.org |

完整的论文引用（含 BibTeX）见 [docs/CITATIONS.md](docs/CITATIONS.md)，逐项第三方许可见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。

## 与上游 RGB MoCap 的差异

1. **品牌**：RGB MoCap → Twins，新图标、新启动器（`Twins.exe`，无控制台窗口）
2. **界面重构**：单行 38px 标题栏（左 4 右 4、中间留白）、播放控制带移到监视器下方、时间轴头部只留吸附/缩放/片段操作、`Ctrl+K` 命令面板、右键热盒、四套主题
3. **简体中文界面**：只替换 UI 可见文本，骨骼名、节点名、脚本标识与导出字段一律不动，避免破坏重定向与 FBX/Blender 导出
4. **从链接导入**：`yt-dlp` + `ffmpeg` 内置，粘贴 B 站 / 抖音 / YouTube 链接直接下载成素材，清晰度上限 2160P
5. **FlowHMR 参数面板补齐**：权重版本、相机采样、手部精修、检测器、相机估计器、批次数、输出上限
6. **Windows 安装包**：Inno Setup，中文向导，开始菜单 / 桌面快捷方式 / 卸载 / 可选视频关联

## 运行

**安装包**（推荐）：运行 `installer/output/Twins-1.0.0-setup.exe`，安装后双击 `Twins.exe`。

**源码运行**：

```bat
install.cmd     :: 首次安装：下载运行时、ExMR / FlowHMR / GVHMR 环境、FFmpeg
Twins.exe       :: 启动工作区
```

模型权重不进仓库，首次使用某条管线时由 Model Manager 下载。

## 许可

- 本仓库代码沿用上游 **MIT** 许可，见 [LICENSE](LICENSE)；修改部分同样以 MIT 发布。
- 各模型权重、数据集、第三方库保留其上游许可与引用要求，商用前请逐项确认。
- 安装包内附带的 `Microsoft YaHei` 字体版权归微软所有，仅随安装包分发，不在本仓库中提供。

## 引用

若你的工作用到了这些方法，请按 [docs/CITATIONS.md](docs/CITATIONS.md) 引用对应论文；使用 ExMR 时还需一并引用 FootMR 与 GVHMR。
