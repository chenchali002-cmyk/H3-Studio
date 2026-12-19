# H3 Studio

A local Windows storyboard and 3D blocking studio for AI video creators.

用一句话编剧，或亲手排练一场戏。React + Three.js + FastAPI + SQLite，支持 Codex CLI、DeepSeek、Claude 和 Gemini。当前为开发版。

## Windows 首镜快速开始

**[下载 Windows 安装包](https://github.com/chenchali002-cmyk/H3-Studio/releases/latest/download/H3-Studio-Windows-First-Shot.zip)**　·　[64 秒中文讲解](https://github.com/chenchali002-cmyk/H3-Studio/releases/latest/download/H3-Studio-Guide-ZH.mp4)　·　[8 页演示 PPT](https://github.com/chenchali002-cmyk/H3-Studio/releases/latest/download/H3-Studio-Guide-ZH.pptx)

Windows x64 安装包内含前端和可离线安装的 Python 依赖。请准备 Windows、64 位 Python 3.11、FFmpeg 和 FFprobe。实际出片需要已配置好对应节点及模型的 ComfyUI。模型权重需另行获取。第一次可先检查环境，再决定是否启动显卡生成。

解压已构建的 Windows 包，双击 **Install-H3Studio.cmd**，再从首页点 **生成第一个镜头**。复用你已有的 ComfyUI 和 MiniMax H3；无需编剧 API。 [完整安装、自检与模型说明](docs/first-shot.md)

## 视频换角试单

有一段拍好的动作，想试试自己的原创角色演起来是什么样？这里提供按镜头计价的本地制作服务。适合 AI 漫剧、独立动画和原创角色短视频。

[![咖啡馆挥手，左边是 3D 原片，右边是 AI 换角实测。点开查看范围与价格。](docs/recast-cafe.webp)](docs/recast.md)

**[通过 GitHub Issues 咨询试单](https://github.com/chenchali002-cmyk/H3-Studio/issues/new?template=recast.yml)**　·　[查看样片、参考价与交付范围](docs/recast.md)

1 秒试样 ¥29 起，可抵同镜头正式制作费。开源项目继续免费使用。**Issue 完全公开，只填文字需求，请勿上传人脸、客户素材、联系方式或支付信息。**

## 双人镜头换角

首页选择「视频换角」，点选要替换的人，给配角加排除点，先跟踪检查再生成。支持对比预览、局部合成和保留原声。[操作与依赖说明](docs/dual-recast.md)

## 试用导演台

![双人绕桌递物练习](lesson.jpg)

[新手操作手册](public/guide.txt) · 从首页进入「打开双人递物练习」，即可离线排演，不需要模型或 API Key。

## Windows 快速启动

需要 Python 3.11、Node.js 22+ 和 pnpm 10+（本次验证使用 Node.js 24、pnpm 11）。在项目目录打开 PowerShell。

    python -m venv .venv
    .\.venv\Scripts\python.exe -m pip install -r requirements.txt
    pnpm install --frozen-lockfile --ignore-scripts
    pnpm run build
    .\.venv\Scripts\python.exe server.py

打开 http://127.0.0.1:18765/ 。本地项目、日志和生成结果位于 data 目录。不要将服务暴露到公网。测试命令为 .\.venv\Scripts\python.exe -m unittest test_studio test_providers test_recast test_first_shot。

## 可选集成

- 编剧可在页面选择服务。Codex 使用登录后的 codex.exe，必要时设置 H3_CODEX 为可执行文件绝对路径。H3_SKILLS 可指向自有剧本参考资料目录。其他服务通过官方 API 联网，按账号计费，详见手册。请勿提交密钥。
- 视频生成需要自行安装 ComfyUI，设置 COMFY_ROOT 指向含 main.py 和 .venv 的目录，安装 ComfyUI-H3Split、ComfyUI-GGUF 等所用节点。模型名称见 render.json、engine.py 和 motion.py。FFmpeg 和 FFprobe 应放在同一目录，设置 H3_FFMPEG 或加入 PATH。默认编码器 h264_amf 面向 AMD，其他硬件需要替换编码器。
- 画布同步可把 H3StudioBridge 复制到 ComfyUI 的 custom_nodes 下，重启 ComfyUI 后打开画布。两端共用当前用户目录下的 H3StudioBridge 文件夹。同步前保存原画布。H3 分阶段采样与解码，默认同步采样图。需要自定义同步位置时，给 Studio 和 ComfyUI 设置相同的 H3_BRIDGE 目录。
- 只加载可信的本地模型和素材。自动生成的走位与骨架是预演近似，复杂遮挡、手部接触、多人身份一致性需要人工检查。

## License

MIT for original code. Third-party software, AI services and model weights retain their own terms. No model weights, private skill libraries or credentials are included.
