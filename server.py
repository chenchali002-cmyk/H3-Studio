import sys

import sqlite3, threading, time, json, uuid, webbrowser, subprocess, ctypes, shutil, re, os
from pathlib import Path
from fastapi import FastAPI, Request, UploadFile, HTTPException
from fastapi.responses import JSONResponse,FileResponse
from fastapi.staticfiles import StaticFiles
from engine import HOME, CORE, MEDIA, LOG, render, graphs, media, assemble, ff, FF, api
from director import generate, ROOT, CODEX, SKILLS
import uvicorn
import recast_service
import model_api
from first_shot import preflight, shot_spec
from setup_config import studio_port

app=FastAPI(lifespan=recast_service.lifespan,docs_url=None,redoc_url=None,openapi_url=None)
app.include_router(model_api.router)
studio_http_port=studio_port()
url=f'http://127.0.0.1:{studio_http_port}'
BRIDGE = Path(os.getenv('H3_BRIDGE') or Path.home()/'H3StudioBridge')
def db():
    return sqlite3.connect(HOME/'studio.db',timeout=15)
with db() as c:
    c.executescript("""
    create table if not exists projects (id text primary key, title text, modified real, body text);
    create table if not exists versions (id text, modified real, body text);
    create table if not exists jobs (id text primary key, project text, shot text, spec text, state text, info text, file text, created real);
    update jobs set state='中断',info='请点击重试，已采样的镜头将从解码继续' where state='运行中';
    """)

@app.middleware('http')
async def guard(req:Request,call_next):
    if req.headers.get('host') not in [f'127.0.0.1:{studio_http_port}',f'localhost:{studio_http_port}'] or (req.method!='GET' and req.headers.get('origin') not in [None,url,f'http://localhost:{studio_http_port}']):
        return JSONResponse({'error':'仅允许本地请求'},403)
    try: return await call_next(req)
    except Exception as e: return JSONResponse({'error':str(e)[:800]},400)

@app.get('/api/projects')
def projects():
    with db() as c:
        return [dict(id=i,title=t,modified=m) for i,t,m in c.execute('select id,title,modified from projects order by modified desc')]

@app.get('/api/project/{key}')
def project(key:str,version:float=0):
    with db() as c:
        row=c.execute('select body from versions where id=? and modified=?',(key,version)).fetchone() if version else c.execute('select body from projects where id=?',(key,)).fetchone()
        if row is None: raise ValueError('找不到项目')
        return json.loads(row[0])

@app.get('/api/versions/{key}')
def versions(key:str):
    with db() as c: return [r[0] for r in c.execute('select modified from versions where id=? order by modified desc limit 40',(key,))]

@app.post('/api/save')
def save(d:dict):
    text=json.dumps(d,ensure_ascii=False)
    if len(text)>8_000_000: raise ValueError('项目数据过大')
    with db() as c:
        c.execute('begin immediate')
        old=c.execute('select modified,body from projects where id=?',(d['id'],)).fetchone()
        if old and old[1]!=text:
            c.execute('insert into versions values(?,?,?)',(d['id'],*old))
            c.execute('delete from versions where id=? and rowid not in (select rowid from versions where id=? order by modified desc limit 40)',(d['id'],d['id']))
        c.execute('insert or replace into projects values(?,?,?,?)',(d['id'],d['title'],time.time(),text))
    return True

from pose import encode
@app.post('/api/pose')
def pose(d:dict): return encode(d)

@app.post('/api/generate')
def compose(d:dict): return generate(d)

@app.post('/api/upload')
def upload(file:UploadFile):
    ext=Path(file.filename).suffix.lower()
    if ext not in ['.png','.jpg','.jpeg','.webp','.glb','.gltf','.mp4','.webm','.mov']: raise ValueError('不支持该文件格式')
    path=MEDIA/(uuid.uuid4().hex+ext)
    if file.size and file.size>512*1024**2: raise ValueError('单个素材上限 512MB')
    with path.open('xb') as f: shutil.copyfileobj(file.file,f)
    return path.name

@app.get('/api/assets')
def assets():
    return [f.name for f in sorted(MEDIA.iterdir(),key=lambda p:p.stat().st_mtime,reverse=True) if (not f.name.startswith('RC_') or re.fullmatch(r'RC_[a-f0-9]{15}_(out|full)\.mp4',f.name)) and f.suffix.lower() in ['.jpg','.jpeg','.png','.webp','.mp4','.webm','.glb','.gltf','.mov']]

def state(key,status,msg='',file=''):
    with db() as c: c.execute('update jobs set state=?, info=?, file=? where id=?',(status,msg,file,key))

def worker():
    while True:
        with db() as c:
            row=c.execute("select id,spec from jobs where state='排队中' order by created limit 1").fetchone()
        if not row:
            time.sleep(1)
            continue
        if not recast_service.gpu_lock.acquire(blocking=False):
            time.sleep(.8)
            continue
        key,spec=row
        try:
            d=json.loads(spec)
            state(key,'运行中','正在检查输入')
            result=render(d,key,lambda msg:state(key,'运行中',msg))
            state(key,'完成','',result)
        except Exception as e: state(key,'失败',str(e)[:900])
        finally: recast_service.gpu_lock.release()

@app.post('/api/queue')
def queue(d:dict):
    rows=[]
    for shot in d['shots']:
        key='H3_'+uuid.uuid4().hex[:12]
        graphs(shot,key)
        rows.append((key,d['project'],shot['id'],json.dumps(shot,ensure_ascii=False),'排队中','','',time.time()))
    with db() as c: c.executemany('insert into jobs values(?,?,?,?,?,?,?,?)',rows)
    return [r[0] for r in rows]

@app.get('/api/first-shot')
def first_shot_status():
    return dict(preflight(), studio_pid=os.getpid())

@app.post('/api/first-shot')
def queue_first_shot(d:dict):
    project, shot = d.get('project'), d.get('shot')
    if not all(isinstance(v,str) and re.fullmatch(r'[0-9a-f-]{36}',v) for v in (project, shot)):
        raise HTTPException(400,'首镜项目编号无效')
    with db() as c:
        if not c.execute('select 1 from projects where id=?',(project,)).fetchone():
            raise HTTPException(400,'首镜项目未保存，请重试')
        existing = c.execute("select id from jobs where project=? and shot=? and state in ('排队中','运行中','完成')",(project,shot)).fetchone()
    if existing:
        return [existing[0]]
    checks = preflight()
    if not checks['ready']:
        raise HTTPException(400, '首镜自检未通过：' + '；'.join(x['label'] for x in checks['checks'] if not x['ok']))
    return queue(dict(project=project,shots=[shot_spec(shot)]))

@app.get('/api/jobs')
def jobs():
    with db() as c:
        c.row_factory=sqlite3.Row
        rows=[dict(r) for r in c.execute('select * from jobs order by created desc limit 200')]
    for r in rows:
        r['spec']=json.loads(r['spec'])
        if r['state']=='运行中':
            logs=sorted(LOG.glob(r['id']+'*.log'))
            if logs: r['log']=logs[-1].read_text(encoding='utf8',errors='replace')[-1300:]
    return rows

@app.post('/api/retry')
def retry(d:dict):
    with db() as c:
        c.execute("update jobs set state='排队中',info='',created=? where id=? and state in ('失败','中断')",(time.time(),d['id']))
    return True

@app.post('/api/assemble')
def export(d:dict):
    return assemble(d['clips'],'Film_'+uuid.uuid4().hex[:10])

@app.post('/api/post')
def post(d:dict):
    p=media(d['file'])
    result=MEDIA/('Post_'+uuid.uuid4().hex[:12]+'.mp4')
    filters={'放大 2×':'scale=2*iw:2*ih:flags=lanczos','补帧 48fps':'minterpolate=fps=48','响度均衡':'null'}
    ff('-i',p,'-vf',filters[d['action']],'-af','loudnorm=I=-16:TP=-1.5:LRA=11' if d['action']=='响度均衡' else 'anull','-c:v','h264_amf','-b:v','6M','-pix_fmt','yuv420p',result)
    return result.name

@app.post('/api/inspect')
def inspect_video(d:dict):
    path=media(d['file'])
    probe=subprocess.check_output([str(Path(FF).with_name('ffprobe.exe')),'-v','error','-show_entries','stream=codec_type,width,height,duration,codec_name','-of','json',str(path)],creationflags=subprocess.CREATE_NO_WINDOW)
    frame=MEDIA/(path.stem+'_frames.jpg')
    ff('-i',path,'-vf','fps=2,scale=256:-2,tile=4x3','-frames:v',1,frame)
    return dict(streams=json.loads(probe)['streams'],frame=frame.name)

@app.post('/api/graph')
def graph(d:dict): return graphs(d,'H3_'+uuid.uuid4().hex[:12])

@app.post('/api/free')
def free():
    try:
        q=api('/queue',timeout=2)
    except OSError: return '专用引擎已退出，模型已释放'
    if q['queue_running'] or q['queue_pending']: raise ValueError('请等待当前任务完成')
    api('/free',{'free_memory':True,'unload_models':True})
    return '已请求释放模型'

@app.get('/api/system')
def system():
    stat=(ctypes.c_uint64*8)()
    stat[0]=64
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat))
    data=dict(ram=round(stat[2]/2**30,1),codex=CODEX.exists(),skills=SKILLS.exists(),engine=False)
    try:
        device=api('/system_stats',timeout=1)['devices'][0]
        data.update(engine=True,vram=round(device['vram_free']/2**30,1))
    except Exception: pass
    return data

@app.get('/api/sample')
def example():
    source=HOME/'pilot.json'
    return json.loads((source if source.exists() else ROOT/'public/sample.json').read_text(encoding='utf8'))

@app.post('/api/sync')
def sync(d:dict):
    graph=graphs(d,'H3_'+uuid.uuid4().hex[:10])[0]
    folder=BRIDGE
    folder.mkdir(parents=True,exist_ok=True)
    for key in ['first','last','character','scene','pose','mask']:
        if d.get(key):
            dest=folder/media(d[key]).name
            if not dest.exists(): shutil.copyfile(media(d[key]),dest)
    message={'id':uuid.uuid4().hex,'graph':graph,'files':[d[k] for k in ['first','last','character','scene','pose','mask'] if d.get(k)],'time':time.time()}
    tmp=folder/(message['id']+'.tmp')
    tmp.write_text(json.dumps(message,ensure_ascii=False),encoding='utf8')
    os.replace(tmp,folder/'sync.json')
    return message['id']

@app.get('/api/sync/{key}')
def sync_state(key:str):
    p=BRIDGE/'ack.json'
    info=json.loads(p.read_text(encoding='utf8')) if p.exists() else {}
    return info.get('state') if info.get('id')==key else None

app.mount('/api/recast',recast_service.app,name='recast')
app.mount('/media',StaticFiles(directory=MEDIA),name='media')
app.mount('/',StaticFiles(directory=ROOT/'dist',html=True),name='front')
if __name__=='__main__':
    (HOME/'studio.pid').write_text(str(os.getpid()),encoding='ascii')
    threading.Thread(target=worker,daemon=True).start()
    uvicorn.run(app,host='127.0.0.1',port=studio_http_port,access_log=False,log_level='warning')
