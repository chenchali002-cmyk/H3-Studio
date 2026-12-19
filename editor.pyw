from engine import *
import webbrowser,os
url='http://127.0.0.1:18821/'
def ready():
    try:return urllib.request.urlopen(url+'system_stats',timeout=1).status==200
    except OSError:return False
if not ready():
    U=HOME/'editor_user'
    U.mkdir(exist_ok=True)
    args=[str(CORE/'.venv/Scripts/python.exe'),'-B',str(CORE/'main.py'),'--listen','127.0.0.1','--port','18821','--offline','--disable-auto-launch','--lowvram','--disable-pinned-memory','--use-pytorch-cross-attention','--input-directory',str(MEDIA),'--output-directory',str(MEDIA),'--temp-directory',str(HOME/'cache/editor'),'--user-directory',str(U),'--disable-all-custom-nodes','--whitelist-custom-nodes','ComfyUI-H3Split','ComfyUI-GGUF','H3StudioBridge']
    with (LOG/'editor.log').open('wb') as log:
        proc=subprocess.Popen(args,cwd=CORE,stdout=log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
    for i in range(120):
        time.sleep(1)
        if ready() or proc.poll()!=None:break
if ready() and '--headless' not in sys.argv:webbrowser.open(url)
