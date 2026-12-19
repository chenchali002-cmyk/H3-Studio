"""Run a single Studio-owned ComfyUI instance and exit on its private signal."""
import os, sys, threading, time, pathlib, runpy
signal = pathlib.Path(sys.argv.pop(1))
def watch():
    while not signal.exists():
        time.sleep(.35)
    os._exit(0)
threading.Thread(target=watch, daemon=True).start()
sys.path.insert(0, os.getcwd())
sys.argv[0]='main.py'
runpy.run_path('main.py', run_name='__main__')
