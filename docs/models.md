# 模型下载和跨盘存放

## 先跑出一个镜头

1. [安装 Studio](first-shot.md) 时指定已支持 H3 的 ComfyUI。打开「模型下载」，先选 MiniMax H3 首镜组。只做首镜无需其他五组。
2. 查看磁盘可用空间和实际待下载量。第一次推荐剩余空间最大的非系统固定盘，可改选 H 盘或 ComfyUI 自带目录。确认文件、来源及许可，点「一键下载并校验」。所有文件都已存在时，按钮显示「校验并配置已有模型」。
3. 完成后点「重新检查并试拍首镜」，自检通过再点「用本机显卡生成」。[ComfyUI 独立运行流程](../workflows/H3/README.md) 也提供画布版和 API 版。

下载器只取清单里的权重，H3 首镜和参考图组还会在缺少时安装随包的 [H3Split](../nodes/ComfyUI-H3Split/__init__.py)。已有同名节点不会被替换。ComfyUI、驱动、FFmpeg、原生节点支持和图片编辑所需的 [ComfyUI-GGUF](https://github.com/city96/ComfyUI-GGUF) 请自行准备。

## 如何分盘

- 选 H 后，缺少的文件放入 `H:\H3-Studio-Models`。其他盘使用同样的目录结构。先查 ComfyUI/models（含 unet、clip 旧目录），再查本安装里登记过的模型库和本次所选目录。切换磁盘不会搬移或复制原件。可以把不同组装到不同盘，单组新增文件需在所选盘放得下。
- 预览按路径和大小判断，点击确认后逐个校验 SHA-256。另留 5 GiB 下载余量，并为 Studio 工作盘保留至少 5 GiB。换盘增加存储空间，不会增加显存或内存。
- 完成后记住最近配置的外部盘。Studio 生成时自动读取 data/studio-model-paths.yaml，不修改 ComfyUI 全局配置。独立启动 ComfyUI 需要在原启动命令末尾追加 `--extra-model-paths-config "<Studio安装目录>\data\studio-model-paths.yaml"`，请用真实路径替换占位符。只用内置模型目录时无需追加。
- 暂停或中断后用同一模型组、同一盘继续。自动源优先 Hugging Face，失败后尝试 hf-mirror.com，也可单选。下载到 .part，验证后才改为模型文件名。校验失败的下载会隔离为 .bad-*。已有文件冲突时会停止并显示路径，请先备份核对。切盘无法绕过同名冲突。
- 解压至新目录升级时，保留旧版数据备份。用新版重新选择之前的模型所在盘与对应组，即可重新校验登记。不要把项目数据库、模型或用户目录提交到仓库。

## 命令行

在安装完成的 Windows 包根目录打开 PowerShell。第一条只查缺失和空间，第二条会提示确认。无参数双击默认选择首镜组。仅在已确认上游许可和路径时使用 --yes。

    .\Download-H3-Models.cmd --drive H --plan
    .\Download-H3-Models.cmd --pack h3 --drive H --source hf

## 按需下载

| 参数 | 用途 | 文件数 | 全新安装 GiB |
| --- | --- | ---: | ---: |
| h3 | MiniMax H3 · 首镜与首尾帧 | 5 | 41.38 |
| ref | MiniMax H3 · 参考图模式 | 5 | 41.38 |
| image | Z-Image Turbo · 图片生成 | 3 | 11.33 |
| recast | SCAIL-2 + SAM 3.1 · 换角与动作迁移 | 7 | 26.65 |
| wan | Wan Animate 2 · 动作迁移 | 4 | 23.20 |
| edit | Qwen Image Edit 2511 · 图片编辑 | 4 | 19.01 |

合计去重后 21 个文件，约 133.41 GiB。共享文件会复用。仓库只提供下载器、配置和工作流。使用前请核对各来源的模型卡、许可和 [MiniMax H3 许可](https://huggingface.co/MiniMaxAI/MiniMax-H3/blob/main/LICENSE)。具体版本、原文件名、字节数和 SHA-256 见 [models.json](../models.json)。

| 组内标识 | 保存路径 | 上游来源 |
| --- | --- | --- |
| fl2va | `diffusion_models/MiniMax/minimax_h3_fl2va_pruned_int8_convrot.safetensors` | [Comfy-Org/MiniMax-H3](https://huggingface.co/Comfy-Org/MiniMax-H3) |
| ref2va | `diffusion_models/MiniMax/minimax_h3_ref2va_pruned_int8_convrot.safetensors` | [Comfy-Org/MiniMax-H3](https://huggingface.co/Comfy-Org/MiniMax-H3) |
| turbo | `loras/minimax_h3_fl2v_turbo_8step_v1.0_comfyui_bf16.safetensors` | [Comfy-Org/MiniMax-H3](https://huggingface.co/Comfy-Org/MiniMax-H3) |
| text | `text_encoders/qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors` | [Comfy-Org/MiniMax-H3](https://huggingface.co/Comfy-Org/MiniMax-H3) |
| video | `vae/MiniMax/minimax_h3_video_vae_fp16.safetensors` | [Comfy-Org/MiniMax-H3](https://huggingface.co/Comfy-Org/MiniMax-H3) |
| audio | `vae/MiniMax/minimax_h3_audio_vae_fp32.safetensors` | [Comfy-Org/MiniMax-H3](https://huggingface.co/Comfy-Org/MiniMax-H3) |
| zimage | `diffusion_models/z_image_turbo_int8_convrot.safetensors` | [Comfy-Org/Z-Image-Turbo](https://huggingface.co/Comfy-Org/Z-Image-Turbo) |
| qwen3 | `text_encoders/qwen_3_4b_fp8_mixed.safetensors` | [Comfy-Org/Z-Image-Turbo](https://huggingface.co/Comfy-Org/Z-Image-Turbo) |
| ae | `vae/ae.sft` | [Comfy-Org/Z-Image-Turbo](https://huggingface.co/Comfy-Org/Z-Image-Turbo) |
| wan | `diffusion_models/wan_animate_2_distill_int8_convrot.safetensors` | [Comfy-Org/Wan-Animate-2](https://huggingface.co/Comfy-Org/Wan-Animate-2) |
| umt | `text_encoders/umt5_xxl_fp8_e4m3fn_scaled.safetensors` | [Comfy-Org/Wan-Animate-2](https://huggingface.co/Comfy-Org/Wan-Animate-2) |
| clip | `clip_vision/clip_vision_h.safetensors` | [Comfy-Org/Wan-Animate-2](https://huggingface.co/Comfy-Org/Wan-Animate-2) |
| wanvae | `vae/Wan2_1_VAE_bf16.safetensors` | [Comfy-Org/Wan-Animate-2](https://huggingface.co/Comfy-Org/Wan-Animate-2) |
| light | `loras/lightx2v_I2V_14B_480p_cfg_step_distill_rank64_bf16.safetensors` | [Comfy-Org/Wan-Animate-2](https://huggingface.co/Comfy-Org/Wan-Animate-2) |
| sam | `checkpoints/sam3.1_multiplex_fp16.safetensors` | [Comfy-Org/sam3.1](https://huggingface.co/Comfy-Org/sam3.1) |
| scail | `diffusion_models/wan2.1_14B_SCAIL_2_int8_convrot.safetensors` | [Comfy-Org/SCAIL-2](https://huggingface.co/Comfy-Org/SCAIL-2) |
| dpo | `loras/wan2.1_SCAIL_2_DPO_lora_bf16.safetensors` | [Comfy-Org/SCAIL-2](https://huggingface.co/Comfy-Org/SCAIL-2) |
| qwentext | `text_encoders/qwen_2.5_vl_7b_fp8_scaled.safetensors` | [Comfy-Org/Qwen-Image](https://huggingface.co/Comfy-Org/Qwen-Image) |
| qwenvae | `vae/qwen_image_vae.safetensors` | [Comfy-Org/Qwen-Image](https://huggingface.co/Comfy-Org/Qwen-Image) |
| lightning | `loras/Qwen-Image-Edit-2511-Lightning-4steps-V1.0-bf16.safetensors` | [lightx2v/Qwen-Image-Edit-2511-Lightning](https://huggingface.co/lightx2v/Qwen-Image-Edit-2511-Lightning) |
| gguf | `diffusion_models/qwen-image-edit-2511-Q3_K_M.gguf` | [unsloth/Qwen-Image-Edit-2511-GGUF](https://huggingface.co/unsloth/Qwen-Image-Edit-2511-GGUF) |
