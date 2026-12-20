# 在 ComfyUI 运行红狐与灯塔首镜

本目录两份 JSON 可直接拖进 ComfyUI。api 子目录包含 Studio 后端使用的同一组任务，供开发者提交给本机 /prompt。请先保存当前画布。第一次用 Studio 的用户可直接在首页选择「模型下载」→「MiniMax H3 · 首镜与首尾帧」→「生成第一个镜头」。

## 准备

1. 使用已支持 MiniMax H3 的 Windows ComfyUI。独立工作流包内的 nodes/ComfyUI-H3Split 整个文件夹放进 ComfyUI/custom_nodes 下，已有同名节点时先确认兼容性，避免覆盖。使用 Studio 下载首镜组会自动补装缺少的节点。
2. [模型清单与跨盘配置](../../docs/models.md) 列出首镜所需的 5 个文件。保留 MiniMax 子目录。独立打开 ComfyUI 时请确保它加载相同的模型路径和节点，重新启动后检查下拉列表。模型路径分隔符以 Windows 为准。
3. 两段使用相同的 ComfyUI 输入目录。示例中间文件名为 h3_studio_fox.safetensors。重跑 A1 会替换同名中间文件，保留上一版请先改名，并同步修改 A2 的输入。不要把下载的模型文件放到这个位置。

## 按顺序运行

| 顺序 | 画布 | 操作与结果 |
| --- | --- | --- |
| 1 | [A1-sample.json](A1-sample.json) | 在 MiniMaxH3ImageToVideo 中编辑提示词。首次保持默认，运行一次，等待 H3SaveLatentAV 将音视频潜变量保存到当前 input 目录。 |
| 2 | 释放显存 | 确认 A1 已成功，再卸载模型或退出并重新打开同一套 ComfyUI。Studio 会自动让采样进程退出，再启动解码进程。 |
| 3 | [A2-decode.json](A2-decode.json) | 确认 H3LoadLatentAV 的文件名与 A1 一致。运行一次，分别解码图像和声音，在 output 目录找到 MP4。通过 Studio 生成时到生成队列或 data/media 查看。 |

在 AMD RX 9070 GRE 12 GB、约 15 GB 系统内存的 Windows 机器上，使用 [API 采样图](api/A1-sample.json) 和 [API 解码图](api/A2-decode.json) 实测 768 × 480、22 帧、8 步、种子 716204、24 fps，得到约 0.92 秒的 H.264 + AAC 样片。测试使用低显存模式、关闭 pinned memory 并启用 PyTorch cross attention（启动参数为 `--lowvram --disable-pinned-memory --use-pytorch-cross-attention`）。短样片用于检验环境，长片和更高分辨率需要另测。

如果 A2 找不到文件，先检查 A1 日志和当前服务实际的 --input-directory。使用 Studio 与独立 ComfyUI 分别运行两段时，默认输入目录可能不同。缺少原生 MiniMax 节点时请对照 [ComfyUI H3 教程](https://docs.comfy.org/tutorials/video/minimax/minimax-h3) 检查版本。