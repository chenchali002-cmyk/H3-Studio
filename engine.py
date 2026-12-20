import os,shutil
import json, math, pathlib, subprocess, sys, time, urllib.request, urllib.error, uuid, socket
from contextlib import contextmanager
from director import read
import model_store
from setup_config import local_setting

HOME = pathlib.Path(__file__).resolve().parent/'data'
CORE = pathlib.Path(local_setting('COMFY_ROOT', 'comfy_root') or HOME/'ComfyUI')
MEDIA = HOME / 'media'
LOG = HOME / 'logs'
FF = local_setting('H3_FFMPEG', 'ffmpeg') or shutil.which('ffmpeg') or 'ffmpeg.exe'
PORT = 18819
for path in [MEDIA, LOG, HOME/'cache', HOME/'user']:
    path.mkdir(exist_ok=True,parents=True)

def api(route, payload=None, timeout=10):
    req=urllib.request.Request(f'http://127.0.0.1:{PORT}'+route,
        None if payload is None else json.dumps(payload).encode(),headers={'Content-Type':'application/json'})
    try:
        with urllib.request.urlopen(req,timeout=timeout) as response:
            return json.loads(response.read() or b'null')
    except urllib.error.HTTPError as err:
        raise RuntimeError(err.read().decode(errors='replace')[:1800]) from err

def node(kind, **inputs):
    return dict(class_type=kind,inputs=inputs)

def media(name):
    if not name or pathlib.Path(name).name!=name or ':' in name or not (MEDIA/name).is_file():
        raise ValueError('请先添加有效素材')
    return MEDIA/name

def image_graph(d, name):
    w,h=d['size']
    edit=d.get('model')=='Qwen'
    if edit:
        media(d.get('first'))
        if not model_store.installed(CORE,HOME,'qwen-image-edit-2511-Q3_K_M.gguf'):
            raise ValueError('缺少 Qwen 编辑权重 qwen-image-edit-2511-Q3_K_M.gguf')
    g={'1':node('UNETLoader',unet_name='z_image_turbo_int8_convrot.safetensors',weight_dtype='default'),
       '2':node('CLIPLoader',clip_name='qwen_3_4b_fp8_mixed.safetensors',type='lumina2',device='default'),
       '3':node('VAELoader',vae_name='ae.sft'),
       '4':node('CLIPTextEncode',clip=['2',0],text=d['prompt']),
       '5':node('ConditioningZeroOut',conditioning=['4',0]),
       '6':node('EmptySD3LatentImage',width=w,height=h,batch_size=1),
       '7':node('ModelSamplingAuraFlow',model=['1',0],shift=3.0),
       '8':node('KSampler',model=['7',0],positive=['4',0],negative=['5',0],latent_image=['6',0],
                seed=d['seed'],steps=8,cfg=1,sampler_name='res_multistep',scheduler='simple',denoise=1),
       '9':node('VAEDecode',samples=['8',0],vae=['3',0]),
       '10':node('SaveImage',images=['9',0],filename_prefix=name)}
    if edit:
        g['1']=node('UnetLoaderGGUF',unet_name='qwen-image-edit-2511-Q3_K_M.gguf')
        g['2']=node('CLIPLoader',clip_name='qwen_2.5_vl_7b_fp8_scaled.safetensors',type='qwen_image',device='default')
        g['3']=node('VAELoader',vae_name='qwen_image_vae.safetensors')
        g['11']=node('LoadImage',image=d['first'])
        g['4']=node('TextEncodeQwenImageEdit',clip=['2',0],vae=['3',0],image=['11',0],prompt=d['prompt'])
        g['7']=node('LoraLoaderModelOnly',model=['1',0],lora_name='Qwen-Image-Edit-2511-Lightning-4steps-V1.0-bf16.safetensors',strength_model=1)
        g['8']['inputs'].update(steps=4,sampler_name='euler')
    return g

def graphs(d,name):
    w,h=d['size']
    if any(n%32 or n<192 or n>1024 for n in (w,h)) or not 0<int(d['seed'])<2**53:
        raise ValueError('尺寸或种子不合法')
    if d['model'] in ('Z-Image','Qwen'): return [image_graph(d,name)]
    if d['model'] in ('SCAIL-2','Wan Animate 2'):
        from motion import motion_graph
        return [motion_graph(d,name)]
    frames=22 if d.get('test') else max(22,17*math.ceil((d['seconds']*24-5)/17)+5)
    if frames>158 or w*h*frames>50_000_000: raise ValueError('单镜超出预算，请缩短镜头或降低分辨率')
    src=read('render.json')
    a={k:v for k,v in src.items() if k not in ['5','13','14','15','16']}
    a['11']['inputs']['noise_seed']=d['seed']
    spec=a['7']['inputs']
    a['8']['inputs']['steps']=min(40,max(1,int(d.get('steps',8))))
    spec.update(prompt=d['prompt'],width=w,height=h,length=frames)
    refs=[r for r in (d.get('character'),d.get('scene')) if r]
    if refs and not (d.get('first') or d.get('last')):
        a['1']['inputs']['unet_name']=a['1']['inputs']['unet_name'].replace('fl2va','ref2va')
        a['7']['class_type']='MiniMaxH3ReferenceToVideo'
        spec['ref_image_size']='match'
        for i,ref in enumerate(refs):
            key=str(20+i)
            a[key]=node('LoadImage',image=media(ref).name)
            spec['ref_images.ref_image_'+str(i)]=[key,0]
        spec['prompt']='Use '+', '.join(f'<Picture {i+1}>' for i in range(len(refs)))+' as visual references. '+spec['prompt']
    else:
        for i,role in enumerate(['first','last']):
            if d.get(role):
                key=str(20+i)
                a[key]=node('LoadImage',image=media(d[role]).name)
                spec[role+'_frame']=[key,0]
    a['13']=node('H3SaveLatentAV',av_latent=['12',0],filename=name)
    b={k:src[k] for k in ['4','5','13','14','15','16']}
    b['1']=node('H3LoadLatentAV',latent_file=name+'.safetensors')
    for k in ['13','16']: b[k]['inputs']['samples']=['1',0]
    b['15']['inputs']['filename_prefix']=name
    if d.get('audio')=='静音':
        del b['14']['inputs']['audio'],b['16'],b['5']
    return [a,b]

@contextmanager
def engine(tag,report):
    with socket.socket() as probe:
        if not probe.connect_ex(('127.0.0.1',PORT)): raise RuntimeError('专用 ComfyUI 端口忙，请等待上次任务结束')
    signal=HOME/'cache'/(uuid.uuid4().hex+'.stop')
    args=[str(CORE/'.venv/Scripts/python.exe'),'-I','-B',str(pathlib.Path(__file__).with_name('backend_runner.py')),str(signal),'--listen','127.0.0.1','--port',str(PORT),
        '--offline','--disable-auto-launch','--lowvram','--disable-pinned-memory','--use-pytorch-cross-attention',
        '--input-directory',str(MEDIA),'--output-directory',str(MEDIA),'--temp-directory',str(HOME/'cache'/tag),
        '--user-directory',str(HOME/'user'),'--disable-all-custom-nodes','--whitelist-custom-nodes','ComfyUI-H3Split','ComfyUI-GGUF']
    args.extend(model_store.extra_args(HOME))
    report('启动本地引擎')
    with (LOG/(tag+'.log')).open('wb') as log:
        proc=subprocess.Popen(args,cwd=CORE,stdout=log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
        try:
            for _ in range(120):
                if proc.poll() is not None: raise RuntimeError('ComfyUI 启动失败，查看 '+tag+'.log')
                try:
                    api('/system_stats',timeout=2)
                    break
                except OSError: time.sleep(1)
            else: raise TimeoutError('ComfyUI 启动超时')
            yield proc
        finally:
            if proc.poll() is None:
                signal.touch()
                proc.wait(30)

def execute(g,tag,report):
    (LOG/(tag+'.json')).write_text(json.dumps(g,ensure_ascii=False,indent=2),encoding='utf8')
    with engine(tag,report) as proc:
        import websocket
        sock=None
        try: sock=websocket.create_connection(f'ws://127.0.0.1:{PORT}/ws?clientId=H3Studio',timeout=2,http_no_proxy=['127.0.0.1'])
        except Exception: pass
        job=api('/prompt',{'prompt':g,'client_id':'H3Studio'})['prompt_id']
        report('计算中 '+job[:8])
        for _ in range(3600):
            if sock:
                try:
                    event=sock.recv()
                    msg=json.loads(event) if isinstance(event,str) else {}
                    if msg.get('type')=='progress':
                        d=msg['data']
                        report('采样进度 '+str(d['value'])+'/'+str(d['max']))
                except websocket.WebSocketTimeoutException: pass
                except Exception: sock.close();sock=None
            else: time.sleep(2)
            if proc.poll() is not None: raise RuntimeError('引擎退出，请查看 '+tag+'.log')
            info=api('/history/'+job).get(job)
            if info:
                if sock: sock.close()
                if info['status']['status_str']!='success':
                    for event,data in info['status']['messages']:
                        if event=='execution_error': raise RuntimeError(str(data.get('exception_message'))[:600])
                    raise RuntimeError('任务已中断')
                return info['outputs']
        raise TimeoutError('单阶段运行超过两小时')

def render(d,name,report=print):
    plans=graphs(d,name)
    for i,plan in enumerate(plans):
        if len(plans)==2 and i==0 and (MEDIA/(name+'.safetensors')).exists(): continue
        execute(plan,name+'_'+str(i),lambda m:report(f'{i+1}/{len(plans)} '+m))
    items=sorted(MEDIA.glob(name+'_*.png' if d['model'] in ('Z-Image','Qwen') else name+'_*.mp4'))
    if not items: raise RuntimeError('未找到生成结果')
    return items[-1].name

def ff(*args):
    p=subprocess.run([FF,'-hide_banner','-loglevel','error','-nostdin','-y',*map(str,args)],capture_output=True,creationflags=subprocess.CREATE_NO_WINDOW)
    if p.returncode: raise RuntimeError(p.stderr.decode(errors='replace')[-600:])

def assemble(clips,name):
    files=[]
    def streams(c):
        return json.loads(subprocess.check_output([str(pathlib.Path(FF).with_name('ffprobe.exe')),'-v','error','-show_entries','stream=codec_type,width,height','-of','json',str(media(c['file']))],creationflags=subprocess.CREATE_NO_WINDOW))['streams']
    v=streams(clips[0])[0]
    wh='768:432' if v['width']>v['height'] else '432:768' if v['height']>v['width'] else '512:512'
    for i,c in enumerate(clips):
        part=HOME/'cache'/f'{name}_{i}.mp4'
        sound=['-f','lavfi','-i','anullsrc=r=48000:cl=stereo']
        ff('-i',media(c['file']),*sound,'-map','0:v','-map','1:a' if c.get('mute') or not any(r['codec_type']=='audio' for r in streams(c)) else '0:a:0','-af','apad',
           '-vf',f'fps=24,scale={wh}:force_original_aspect_ratio=increase,crop={wh},setsar=1,tpad=stop_mode=clone:stop_duration=10',
           '-t',float(c['seconds']),'-c:v','h264_amf','-b:v','6M','-pix_fmt','yuv420p','-c:a','aac','-ar',48000,'-ac',2,part)
        files.append("file '"+part.as_posix()+"'")
    manifest=HOME/'cache'/(name+'.txt')
    manifest.write_text('\n'.join(files),encoding='utf8')
    ff('-f','concat','-safe',0,'-i',manifest,'-vf','fps=24,tpad=stop_mode=clone:stop_duration=1,setpts=N/24/TB','-c:v','h264_amf','-b:v','6M','-c:a','aac','-t',sum(float(c['seconds']) for c in clips),'-movflags','+faststart',MEDIA/(name+'.mp4'))
    return name+'.mp4'
