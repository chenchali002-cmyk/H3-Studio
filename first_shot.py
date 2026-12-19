"""Preflight and a no-API, fixed-size MiniMax H3 starter shot."""
import shutil
import socket
from pathlib import Path

from engine import CORE, FF, HOME, PORT, graphs

PROMPT = ("Fixed medium-wide shot at the fox's eye level, 35mm lens. A small stylized red fox "
          "in a blue scarf turns its head toward the lighthouse beam on a coastal hill at dusk. "
          "Wind lifts the tip of its scarf. Clean 2D animation, soft orange and blue light, "
          "no camera movement and no text. Gentle surf and sea breeze, no speech and no music.")


def shot_spec(shot_id):
    return dict(id=shot_id, model="H3", prompt=PROMPT, size=[768, 480], test=True,
                seconds=22 / 24, seed=716204, steps=8, audio="原生声音")


def model_requirements():
    categories = {
        "unet_name": ("diffusion_models", "unet"),
        "lora_name": ("loras",),
        "clip_name": ("text_encoders", "clip"),
        "vae_name": ("vae",),
    }
    requirements = {}
    for graph in graphs(shot_spec("first"), "preflight"):
        for node in graph.values():
            for key, dirs in categories.items():
                name = node["inputs"].get(key)
                if isinstance(name, str):
                    requirements[name.replace("\\", "/")] = dirs
    return requirements


def preflight():
    items = []

    def mark(label, ok, hint=""):
        items.append({"label": label, "ok": bool(ok), "hint": "" if ok else hint})

    mark("ComfyUI 主程序", (CORE / "main.py").is_file(),
         "运行安装器并选择含 main.py 的 ComfyUI 文件夹，不要选它的上级。")
    mark("ComfyUI 的 Python", (CORE / ".venv/Scripts/python.exe").is_file(),
         "当前首镜流程需要该 ComfyUI 目录内的 .venv/Scripts/python.exe。")
    nodes = CORE / "custom_nodes"
    mark("H3Split 两段式节点", (nodes / "ComfyUI-H3Split").is_dir(),
         "请在已验证支持 H3 的 ComfyUI 环境安装 ComfyUI-H3Split。")
    ffmpeg = Path(shutil.which(FF) or FF)
    mark("FFmpeg 和 FFprobe", ffmpeg.is_file() and ffmpeg.with_name("ffprobe.exe").is_file(),
         "选择 ffmpeg.exe；同目录还应有 ffprobe.exe。")
    for name, dirs in model_requirements().items():
        found = any((CORE / "models" / directory / name).is_file() for directory in dirs)
        mark(name, found, "在现有 ComfyUI 的模型目录中配置此权重。"
                          "如果环境用外部模型目录，当前向导需要把对应模型目录链接到 ComfyUI/models。")
    free = shutil.disk_usage(HOME).free
    mark("工作盘可用空间至少 5 GiB", free >= 5 * (1024**3),
         "生成需要空间保存采样中间文件、日志和成片。")
    with socket.socket() as probe:
        probe.settimeout(.25)
        busy = probe.connect_ex(("127.0.0.1", PORT)) == 0
    mark("本地生成队列可用", not busy, "生成引擎被其他任务使用。等任务完成后再检查。")
    return {"ready": all(item["ok"] for item in items), "checks": items,
            "width": 768, "height": 480, "frames": 22, "fps": 24}
