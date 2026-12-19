import os,sys,subprocess,webbrowser,time,urllib.request,ctypes
from pathlib import Path
from setup_config import studio_port
root=Path(__file__).resolve().parent
(root/'data/logs').mkdir(parents=True,exist_ok=True)
url=f'http://127.0.0.1:{studio_port()}/'
def ready():
    try:
        with urllib.request.urlopen(url+'api/projects',timeout=1) as r:return r.status==200
    except OSError:return False
if not ready():
    with (root/'data/logs/launch.log').open('ab') as log:
        child=subprocess.Popen([sys.executable,'-B',str(root/'server.py')],cwd=root,stdout=log,stderr=log,creationflags=subprocess.CREATE_NO_WINDOW)
    for i in range(80):
        time.sleep(.3)
        if ready():break
        if child.poll()!=None:break
if ready():
    if '--no-browser' not in sys.argv:
        webbrowser.open(url+('#recast' if '--recast' in sys.argv else ''))
elif '--no-browser' in sys.argv:raise SystemExit(1)
else:ctypes.windll.user32.MessageBoxW(0,'请查看 data/logs/launch.log','H3 Studio',16)
