"""Install Studio into this folder, without admin rights or cloud credentials."""
from pathlib import Path
import argparse
import json
import os
import platform
import shutil
import socket
import subprocess
import sys
import urllib.error
import urllib.request
import webbrowser
import time

from setup_config import ROOT, SETTINGS, read_settings, studio_port


def run(*args):
    subprocess.run(args, cwd=ROOT, check=True)


def use_comfy(path):
    return bool(path and (path / "main.py").is_file()
                and (path / ".venv/Scripts/python.exe").is_file())


def ask_path(label, path):
    default = f" [{path}]" if path else ""
    value = input(f"{label}{default}（回车保留默认；- 表示暂不配置）：").strip().strip('"')
    if value == "-":
        return None
    if not value:
        return path
    return Path(value).expanduser().resolve()


def available(port):
    with socket.socket() as probe:
        try:
            probe.bind(("127.0.0.1", port))
            return True
        except OSError:
            return False


def start():
    if not (ROOT / "dist/index.html").is_file():
        raise RuntimeError("缺少已构建的前端。请下载 Windows 包，或先执行 pnpm run build。")
    port = studio_port()
    url = f"http://127.0.0.1:{port}/"
    if not available(port):
        try:
            saved_pid = int((ROOT / "data/studio.pid").read_text(encoding="ascii"))
            with urllib.request.urlopen(url + "api/first-shot", timeout=2) as res:
                existing = json.load(res)
            if existing.get("studio_pid") == saved_pid and "checks" in existing:
                webbrowser.open(url)
                return
        except (OSError, ValueError, AttributeError):
            pass
        raise RuntimeError(f"本机端口 {port} 已被占用。请先退出旧版本，或设置 H3_STUDIO_PORT=18766 后启动。")
    logs = ROOT / "data/logs"
    logs.mkdir(parents=True, exist_ok=True)
    log_path = logs / "startup.log"
    env = {**os.environ, "PYTHONUTF8": "1"}
    with log_path.open("ab") as log:
        child = subprocess.Popen([sys.executable, "-B", str(ROOT / "server.py")], cwd=ROOT, env=env,
                                 stdout=log, stderr=subprocess.STDOUT,
                                 creationflags=subprocess.CREATE_NO_WINDOW)
    for _ in range(60):
        if child.poll() is not None:
            raise RuntimeError(f"Studio 无法启动，请查看 {log_path}")
        try:
            with urllib.request.urlopen(url + "api/first-shot", timeout=1) as res:
                if res.status == 200 and "checks" in json.load(res):
                    print("打开 " + url, flush=True)
                    webbrowser.open(url)
                    return
        except (OSError, ValueError):
            time.sleep(.5)
    if child.poll() is None:
        child.terminate()
        child.wait(timeout=10)
    raise RuntimeError(f"Studio 启动超时，请查看 {log_path}")


def install(start_after=True):
    if sys.version_info[:2] != (3, 11):
        raise RuntimeError("请安装 Python 3.11，安装时勾选 Add Python to PATH。")
    if not (ROOT / "dist/index.html").is_file():
        pnpm = shutil.which("pnpm.cmd") or shutil.which("pnpm")
        if not pnpm:
            raise RuntimeError("源码版需先安装 Node.js 和 pnpm；或下载已构建的 Windows 包。")
        run(pnpm, "install", "--frozen-lockfile", "--ignore-scripts")
        run(pnpm, "run", "build")
    settings = read_settings()
    options = [os.getenv("COMFY_ROOT"), settings.get("comfy_root"),
               str(ROOT / "data/ComfyUI"), str(ROOT.parent / "ComfyUI")]
    suggested = next((Path(p) for p in options if p and use_comfy(Path(p))), None)
    comfy = ask_path("选择已有 ComfyUI 文件夹", suggested)
    if comfy and not use_comfy(comfy):
        raise RuntimeError("此目录需要同时存在 main.py 和 .venv/Scripts/python.exe。")
    ff = os.getenv("H3_FFMPEG") or settings.get("ffmpeg") or shutil.which("ffmpeg")
    ffmpeg = ask_path("选择 ffmpeg.exe", Path(ff) if ff else None)
    if ffmpeg and not (ffmpeg.is_file() and ffmpeg.name.lower() == "ffmpeg.exe"
                       and ffmpeg.with_name("ffprobe.exe").is_file()):
        raise RuntimeError("请选择 ffmpeg.exe，并确保同目录有 ffprobe.exe。")
    venv = ROOT / ".venv/Scripts/python.exe"
    if not venv.is_file():
        run(sys.executable, "-m", "venv", str(ROOT / ".venv"))
    wheels = ROOT / "wheels"
    pip = [str(venv), "-m", "pip", "install", "--disable-pip-version-check", "--only-binary=:all:"]
    if wheels.is_dir():
        if platform.machine().lower() not in ("amd64", "x86_64") or sys.maxsize <= 2**32:
            raise RuntimeError("此 Windows 包需使用 x64 版本的 Python 3.11。")
        run(*pip, "--no-index", "--find-links", str(wheels), "--require-hashes",
            "-r", str(ROOT / "requirements-windows.lock"))
    else:
        run(*pip, "-r", str(ROOT / "requirements.txt"))
    SETTINGS.parent.mkdir(parents=True, exist_ok=True)
    temp = SETTINGS.with_suffix(".tmp")
    config = {"comfy_root": str(comfy) if comfy else None, "ffmpeg": str(ffmpeg) if ffmpeg else None}
    temp.write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")
    temp.replace(SETTINGS)
    print("安装完成；以后双击 Start-H3Studio.cmd。", flush=True)
    if start_after:
        run(str(venv), str(__file__), "--start")


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--start", action="store_true")
    args.add_argument("--configure-only", action="store_true")
    options=args.parse_args()
    try:
        if os.name != "nt":
            raise RuntimeError("当前安装器仅支持 Windows。")
        start() if options.start else install(start_after=not options.configure_only)
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as e:
        print(f"错误：{e}", file=sys.stderr)
        raise SystemExit(1)
