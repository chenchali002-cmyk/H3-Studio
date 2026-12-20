"""Local UI for the allow-listed model packs."""
from fastapi import APIRouter, HTTPException, Request
from pathlib import Path
import threading
from engine import CORE, HOME
import model_store as store

router=APIRouter(prefix='/api/models')
guard=threading.Lock()
stop=threading.Event()
state={'status':'idle'}


def publish(progress):
    with guard:
        state.update(progress)


def worker(pack,drive,source):
    try:
        store.run(CORE,HOME,pack,drive,source,publish,stop)
    except store.Paused:
        publish(dict(status='paused',message='已暂停。选择相同模型组和磁盘可续传。'))
    except Exception as exc:
        publish(dict(status='error',message=str(exc)[:350]))
    else:
        publish(dict(status='done',message='文件校验通过。可返回首镜向导重新检查。'))


@router.get('')
def catalog():
    return store.disk_info(CORE,HOME)


@router.get('/plan')
def plan(pack:str,drive:str):
    return store.plan(CORE,HOME,pack,drive)


@router.get('/status')
def status():
    with guard:
        return state.copy()


def validate(req):
    if (req.headers.get('origin') != 'http://'+req.headers.get('host','')
        or req.headers.get('sec-fetch-site') not in (None,'same-origin')
        or req.headers.get('content-type','').split(';')[0]!='application/json'):
        raise HTTPException(403,'请从本机 Studio 页面操作。')


@router.post('/start')
def start(req:Request,d:dict):
    validate(req)
    pack,drive,source=(d.get(k) for k in ('pack','drive','source'))
    if (d.get('agree') is not True or source not in ('auto','hf','mirror')
        or pack not in store.PACKS or drive not in store.destinations(CORE)):
        raise HTTPException(400,'确认模型许可与磁盘后再开始。')
    with guard:
        if state['status']=='running':
            raise HTTPException(409,'已有下载任务。')
        stop.clear()
        state.clear()
        state.update(status='running',pack=pack,drive=drive,source=source,phase='检查磁盘')
        threading.Thread(target=worker,args=(pack,drive,source),daemon=True).start()
        return state.copy()


@router.post('/pause')
def pause(req:Request):
    validate(req)
    stop.set()
    return status()
