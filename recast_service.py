"""Recast API. All jobs and source material remain on the local Windows workstation."""
import os,sys,time,uuid,json,threading,sqlite3,traceback,shutil,subprocess,socket
from pathlib import Path
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse,Response
from contextlib import asynccontextmanager, closing
from recast import (MEDIA,HOME,FF,VIDEO_EXT,IMAGE_EXT,checkasset,probe,prepare,track_graph,
    process_track,preview_track,replace_graph,execute,finish,comparison,export_timeline,CREATE_NO_WINDOW,
    subject_graph,merge_subject)
from engine import CORE, PORT
from setup_config import studio_port

DB=HOME/'casting.db'
# The main Studio generator and recast worker share one local GPU and ComfyUI port.
gpu_lock=threading.Lock()
def db():
    c=sqlite3.connect(DB,timeout=15)
    c.row_factory=sqlite3.Row
    return c
def init():
    with closing(db()) as c,c:
        c.execute('CREATE TABLE IF NOT EXISTS tasks(id TEXT PRIMARY KEY, kind TEXT, state TEXT, info TEXT, spec TEXT, result TEXT, created REAL, modified REAL)')
        c.execute("UPDATE tasks SET state='中断', info='服务已重启，可以重新提交' WHERE state='运行中'")
def unpack(row):
    v=dict(row)
    for k in ('spec','result'):v[k]=json.loads(v[k])
    return v
def get(key,completed=False):
    with closing(db()) as c:
        row=c.execute('SELECT * FROM tasks WHERE id=?',(key,)).fetchone()
    if not row or (completed and row['state']!='完成'):raise ValueError('任务尚未完成或不存在')
    return unpack(row)
def submit(kind,spec):
    t=time.time()
    key='RC_'+uuid.uuid4().hex[:15]
    with closing(db()) as c,c:
        c.execute('BEGIN IMMEDIATE')
        if c.execute("SELECT count(*) FROM tasks WHERE state IN ('排队中','运行中')").fetchone()[0]>=10:
            raise ValueError('最多同时排队 10 项')
        c.execute('INSERT INTO tasks VALUES(?,?,?,?,?,?,?,?)',(key,kind,'排队中','等待工作站空闲',json.dumps(spec,ensure_ascii=False),'{}',t,t))
    return get(key)
def update(key,state,info,result=None):
    with closing(db()) as c,c:
        c.execute('UPDATE tasks SET state=?,info=?,result=?,modified=? WHERE id=?',
             (state,info,json.dumps(result or {},ensure_ascii=False),time.time(),key))
def busy():
    try:
        with socket.create_connection(('127.0.0.1',PORT),timeout=.35):return True
    except OSError:pass
    if (HOME/'studio.db').exists():
        try:
            with closing(sqlite3.connect(HOME/'studio.db',timeout=2)) as c:
                return bool(c.execute("SELECT 1 FROM jobs WHERE state IN ('运行中','排队中') LIMIT 1").fetchone())
        except sqlite3.Error:return True
    return False

def work(task):
    key=task['id']
    data=task['spec']
    start=time.perf_counter()
    def say(msg):update(key,'运行中',msg)
    if shutil.disk_usage(HOME).free<2*1024**3:raise ValueError('工作盘空间不足，请先腾出 2 GB')
    if task['kind']=='track':
        say('抽取原片与参考图')
        spec=prepare(data,key)
        execute(track_graph(spec,key),key+'_track',lambda m:say('SAM 3.1 跟踪 · '+m.replace('采样进度','逐帧')))
        say('检查遮罩覆盖范围')
        coverage=process_track(spec,key)
        preview=preview_track(spec,key)
        result=dict(clip=key+'_clip.mp4',plan=spec,coverage=coverage,**preview)
    elif task['kind']=='render':
        tag=data['track']
        spec=dict(get(tag,True)['result']['plan'])
        if not data.get('isolated'):spec.pop('window',None)
        note=''
        if 'rawFrom' in data:
            cached=get(data['rawFrom'],True)['result']
            raw=cached['raw']
            spec['matte']=cached.get('matte')
            note=cached.get('note','')
        else:
            g=replace_graph(spec,tag,key,data['prompt'],data['seed'],data['fast'])
            execute(g,key+'_cast',lambda m:say('SCAIL-2 主角替换 · '+m))
            raw=next(MEDIA.glob(key+'_[0-9]*_.mp4')).name
            if data['isolated'] or (data['protect'] and spec['quality']=='detail'):
                try:
                    say('再次跟踪新角色，保留袖口和头发')
                    second=subject_graph(spec,tag,raw,key)
                    execute(second,key+'_edges',lambda m:say('精修新轮廓 · '+m.replace('采样进度','逐帧')))
                    repaired=merge_subject(spec,tag,key)
                    spec['matte']=key
                    if repaired:note='新轮廓使用相邻帧补全，请检查第 '+ '、'.join(map(str,repaired))+' 帧。'
                except Exception as e:
                    traceback.print_exc()
                    note='新轮廓精修未完成，沿用原遮罩。请检查头发和衣袖。'+str(e)[:120]
        say('合成画面与声音，检查输出')
        out=finish(spec,tag,raw,key,data['protect'],data['audio'])
        ab=comparison(spec,out,key)
        result=dict(file=out,raw=raw,compare=ab,meta=probe(MEDIA/out),matte=spec.get('matte'),note=note)
    elif task['kind']=='export':
        say('将片段放回原时间线')
        spans=[]
        for k in data['clips']:
            render=get(k,True)
            if render['kind']!='render':raise ValueError('只能使用已完成的换角视频')
            spans.append((get(render['spec']['track'],True)['result']['plan'],render['result']['file']))
        out=export_timeline(data['video'],spans,key,data['audio'])
        result=dict(file=out,meta=probe(MEDIA/out))
    else:raise ValueError('无效任务')
    result['elapsed']=round(time.perf_counter()-start,1)
    update(key,'完成','处理完成',result)

def worker(stop):
    while not stop.wait(.9):
        if not gpu_lock.acquire(blocking=False):continue
        try:
            with closing(db()) as c:
                item=c.execute("SELECT * FROM tasks WHERE state='排队中' ORDER BY created LIMIT 1").fetchone()
                if not item or busy():continue
                if not c.execute("UPDATE tasks SET state='运行中',info='准备中' WHERE id=? AND state='排队中'",(item['id'],)).rowcount:continue
                c.commit()
            try:work(unpack(item))
            except Exception as e:
                traceback.print_exc()
                update(item['id'],'失败',str(e)[:480] or '未找到生成结果，请检查模型和引擎日志')
        except Exception:
            traceback.print_exc()
            stop.wait(2)
        finally:
            gpu_lock.release()

@asynccontextmanager
async def lifespan(app):
    init()
    stop=threading.Event()
    threading.Thread(target=worker,args=(stop,),daemon=True).start()
    try:yield
    finally:stop.set()
app=FastAPI(openapi_url=None,docs_url=None,redoc_url=None)
hosts=tuple(f'{name}:{studio_port()}' for name in ('127.0.0.1','localhost'))
origins=['http://'+host for host in hosts]
@app.middleware('http')
async def access(req:Request,call_next):
    if req.headers.get('sec-fetch-site')=='cross-site' or req.headers.get('host') not in hosts or req.headers.get('origin') not in [None,*origins]:
        return JSONResponse(dict(error='只允许本机创作台请求'),403)
    if req.method=='POST' and (not req.headers.get('content-length','').isdigit() or req.headers.get('content-type','').split(';')[0]!='application/json' or int(req.headers.get('content-length','0'))>80000):
        return JSONResponse(dict(error='无效请求'),400)
    try:return await call_next(req)
    except Exception as e:return JSONResponse(dict(error=str(e)[:400]),400)

@app.get('/health')
def health():
    return dict(service='H3-Recast',version=1,engine=(CORE/'.venv/Scripts/python.exe').is_file(),space=round(shutil.disk_usage(HOME).free/2**30,1))

@app.get('/tasks')
def tasks():
    with closing(db()) as c:
        # References may be older than their most recent output.
        rows=c.execute('SELECT * FROM tasks ORDER BY created DESC LIMIT 160').fetchall()
        data={r['id']:unpack(r) for r in rows}
        for _ in range(2):
            need=set()
            for task in data.values():
                spec=task['spec']
                need.update(spec.get('clips',[]))
                if spec.get('track'):need.add(spec['track'])
            for key in need-data.keys():
                r=c.execute('SELECT * FROM tasks WHERE id=?',(key,)).fetchone()
                if r:data[key]=unpack(r)
        return sorted(data.values(),key=lambda t:t['created'],reverse=True)

@app.post('/cancel')
def cancel(d:dict):
    with closing(db()) as c,c:
        n=c.execute("UPDATE tasks SET state='已取消',info='已从队列移除' WHERE id=? AND state='排队中'",(d['id'],))
        if not n.rowcount:raise ValueError('任务已启动或已结束')
    return True

@app.get('/metadata')
def meta(file:str):
    return probe(checkasset(file,VIDEO_EXT))

@app.get('/still')
def still(file:str,offset:float=0):
    path=checkasset(file,VIDEO_EXT)
    if not 0<=offset<86400:raise ValueError('时间超出范围')
    p=subprocess.run([FF,'-v','error','-nostdin','-protocol_whitelist','file,pipe','-ss',str(offset),'-i',str(path),
        '-frames:v','1','-vf',"scale='min(1100,iw)':-2",'-f','image2pipe','-vcodec','mjpeg','-q:v','2','pipe:1'],
        timeout=35,capture_output=True,creationflags=CREATE_NO_WINDOW)
    if p.returncode or not p.stdout:raise ValueError('无法读取画面')
    return Response(p.stdout,media_type='image/jpeg',headers={'Cache-Control':'private, max-age=120'})

@app.post('/track')
def track(d:dict):
    if d.get('rights') is not True:raise ValueError('请先确认拥有素材授权及所需同意')
    src=checkasset(d['video'],VIDEO_EXT)
    checkasset(d['reference'],IMAGE_EXT)
    meta=probe(src)
    for k in ['points','refpoints']:
        pts=d[k]
        if not isinstance(pts,list) or len(pts)>24 or not any(p.get('include') is True for p in pts): raise ValueError('两张图都需要点选人物')
        for p in pts:
            if not (isinstance(p.get('include'),bool) and 0<=p['x']<=1 and 0<=p['y']<=1):raise ValueError('选点不合法')
    if not (0<=d['offset']<meta['duration'] and .45<=d['duration']<=5 and d['duration']+d['offset']<=meta['duration']+.04):
        raise ValueError('请选取 0.45 至 5 秒的有效区间')
    if d['quality'] not in ('test','normal','detail'):raise ValueError('未知质量档')
    return submit('track',{k:d[k] for k in ['video','reference','points','refpoints','quality','duration','offset','rights']})

@app.post('/render')
def render(d:dict):
    track=get(d['track'],True)
    if track['kind']!='track' or d.get('approved') is not True:raise ValueError('请先查看并确认遮罩')
    spec=dict(track=track['id'],prompt=str(d['prompt']).strip(),seed=int(d['seed']),fast=bool(d['fast']),audio=bool(d['audio']),protect=bool(d['protect']))
    spec['isolated']=bool(d.get('isolated',True) and track.get('result',{}).get('plan',{}).get('window'))
    if not 1<=spec['seed']<=9007199254740991 or not 1<=len(spec['prompt'])<=2400:raise ValueError('检查种子与描述')
    if d.get('rawFrom'):
        prev=get(d['rawFrom'],True)
        if prev['kind']!='render' or prev['spec'].get('isolated',False)!=spec['isolated'] or not all(prev['spec'][k]==spec[k] for k in ['track','prompt','seed','fast']):raise ValueError('重新合成只允许修改原声和背景保护')
        spec['rawFrom']=prev['id']
    return submit('render',spec)
@app.post('/export')
def export(d:dict):
    checkasset(d['video'],VIDEO_EXT)
    ids=d['clips']
    if not isinstance(ids,list) or not 1<=len(ids)<=20 or any(not isinstance(x,str) for x in ids):raise ValueError('请选择成片片段')
    spans=[]
    for cid in ids:
        item=get(cid,True)
        if item['kind']!='render':raise ValueError('请选择完成的换角片段')
        track=get(item['spec']['track'],True)['spec']
        if track['video']!=d['video']:raise ValueError('所选片段来自不同原片')
        spans.append((track['offset'],track['duration']))
    end=0
    for off,dur in sorted(spans):
        if off<end-.001:raise ValueError('所选片段存在重叠，请只保留一个版本')
        end=off+dur
    return submit('export',dict(video=d['video'],clips=ids,audio=bool(d['audio'])))
