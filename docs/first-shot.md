# Windows：从下载到第一个镜头

1. 下载 Windows ZIP 并完整解压到一个普通用户可写的文件夹。先安装 **Python 3.11（64 位）**。Windows 包已包含编译好的前端，不需要另装 Node.js。
2. 双击 **Install-H3Studio.cmd**。它只给当前文件夹创建 Python 环境，不修改系统设置；Windows x64 预构建包内附 17 个带校验值的 Python 依赖包，安装时无需联网下载它们。仅使用仓库源码安装时仍需联网。输入已有 ComfyUI 目录（包含 main.py 和 .venv/Scripts/python.exe）及 ffmpeg.exe 的路径。暂时没有也能打开 Studio：输入 - 跳过，准备好后再运行一次安装器。FFmpeg 和 FFprobe 应放在同一文件夹。
3. 打开首页的 **模型下载**，选择 MiniMax H3 首镜组和磁盘，确认来源及许可，点击下载。已有同名文件会先校验。也可双击 **Download-H3-Models.cmd**。详见[选盘与模型清单](models.md)。
4. 下载完成后点「重新检查并试拍首镜」，或点首页 **生成第一个镜头**。自检通过再点 **用本机显卡生成**。Studio 固定生成 768×480、22 帧的红狐望灯塔样片；不调用编剧 API。生成队列可播放成片，本地文件在 data/media。日常再打开时双击 **Start-H3Studio.cmd**。

## MiniMax H3 的环境

- 先按 [MiniMax 官方部署说明](https://github.com/MiniMax-AI/awesome-minimax-h3-integration/blob/main/docs/run-h3-locally.md) 和 [ComfyUI 教程](https://docs.comfy.org/tutorials/video/minimax/minimax-h3) 配置自己的 ComfyUI。Studio 当前用 H3Split 两段式工作流；自检逐项列出自己的工作流所需权重，详见 [工作流和硬件实测](../workflows/H3/README.md)。
- 本项目不分发模型、第三方扩展、密钥、客户素材或订单。运行及分发 H3 权重应符合 [MiniMax 的模型许可](https://huggingface.co/MiniMaxAI/MiniMax-H3/blob/main/LICENSE) 和你使用的其他模型许可。
- 首页检查节点目录、所需权重和存储空间。显存是否足够仍需实际生成验证。自检确认的是配置，不代表所有 AMD/NVIDIA 显卡都已测试。没有 GPU 也可以先做分镜和 3D 排演。
- 如果旧 Studio 正在占用 18765，请退出旧版后再启动，或在同一个终端设置 H3_STUDIO_PORT 为另一个本地端口。不要把此服务暴露公网。

## 从源代码构建

GitHub 源码没有 dist，请先准备 Node.js 22+、pnpm 10+、Python 3.11，再运行 Install-H3Studio.cmd。也可在 PowerShell 执行 pnpm install --frozen-lockfile --ignore-scripts，再执行 pnpm run build。

## 第三方依赖

Windows x64 安装包内的 wheels 目录包含从 PyPI 分发的原始 Python 包，版本和 SHA-256 见 requirements-windows.lock。各包的许可与版权声明保留在相应的 .whl 文件中，解压后可在 .dist-info 下查看。它们各自的许可独立于 Studio 源码许可。
