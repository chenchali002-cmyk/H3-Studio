"""Local, two-stage subject replacement for H3 Studio. No network calls outside localhost."""
import sys, math, os, json, uuid, re, subprocess, time
from pathlib import Path
from engine import HOME, MEDIA, FF, execute, node, media, ff
from PIL import Image, ImageOps, ImageDraw, ImageFont, ImageFilter, ImageChops
from motion import motion_graph

FPS = 16
FFP = str(Path(FF).with_name('ffprobe.exe'))
CREATE_NO_WINDOW = getattr(subprocess,'CREATE_NO_WINDOW',0)
VIDEO_EXT = ('.mp4','.webm','.mov')
IMAGE_EXT = ('.jpg','.jpeg','.png','.webp')
def checkasset(name, exts):
    if not isinstance(name,str) or not re.fullmatch(r'[\w .-]{1,180}',name) or Path(name).suffix.lower() not in exts:
        raise ValueError('请从素材库选择支持的文件')
    p=media(name)
    if p.is_symlink() or p.resolve().parent!=MEDIA.resolve():raise ValueError('无效素材')
    if p.stat().st_size>512*1024**2:raise ValueError('单个素材上限 512 MB')
    if exts==VIDEO_EXT:
        with p.open('rb') as stream:sig=stream.read(16)
        if sig[4:8] not in (b'ftyp',b'moov',b'wide',b'mdat',b'free') and not sig.startswith(b'\x1aE\xdf\xa3'):
            raise ValueError('请导入单个 MP4、MOV 或 WebM 视频')
    return p

def probe(path):
    args=[FFP,'-v','error','-protocol_whitelist','file,pipe','-show_entries','format=duration:stream=codec_type,codec_name,width,height,duration,nb_frames:stream_tags=rotate:stream_side_data=rotation','-of','json',str(path)]
    d=json.loads(subprocess.check_output(args,stderr=subprocess.DEVNULL,timeout=25,creationflags=CREATE_NO_WINDOW))
    v=next((x for x in d['streams'] if x['codec_type']=='video'),None)
    if not v:raise ValueError('视频中没有可读画面')
    w,h=v['width'],v['height']
    if int(next((x['rotation'] for x in v.get('side_data_list',[]) if 'rotation'in x),v.get('tags',{}).get('rotate',0)))%180:w,h=h,w
    duration=float(v.get('duration') or d['format'].get('duration',0))
    if not math.isfinite(duration) or duration<=0 or min(w,h)<32 or max(w,h)>8192:raise ValueError('视频尺寸或时长异常')
    return dict(width=w,height=h,duration=duration,audio=any(x['codec_type']=='audio' for x in d['streams']),codec=v['codec_name'])

def resolution(meta,quality):
    w,h=meta['width'],meta['height']
    if max(w,h)>min(w,h)*3.2:raise ValueError('请先把画幅裁到 1:3 至 3:1 之间')
    edge={'test':352,'normal':512,'detail':640}[quality]
    scale=min(edge/max(w,h),math.sqrt((262144 if quality=='detail' else edge**2)/(w*h)))
    return [max(192,round(n*scale/32)*32) for n in (w,h)]

def countframes(duration):
    return 4*min(20,math.ceil((max(1,duration*FPS)-1)/4))+1

def detect(model,src,points,width,height):
    def coords(positive):
        return json.dumps([dict(x=round(p['x']*(width-1)),y=round(p['y']*(height-1))) for p in points if p.get('include',True)==positive])
    if not points or len(points)>24 or not any(p.get('include',True) for p in points):
        raise ValueError('请先点选人物躯干，至少保留一个选中点')
    if any(not 0<=p[c]<=1 for p in points for c in ['x','y']):raise ValueError('点选范围超出画面')
    return node('SAM3_Detect',model=model,image=src,positive_coords=coords(True),negative_coords=coords(False),threshold=.5,refine_iterations=2,individual_masks=False)

def track_graph(spec,tag):
    w,h=spec['size']
    return {
        '1':node('CheckpointLoaderSimple',ckpt_name='sam3.1_multiplex_fp16.safetensors'),
        '2':node('LoadVideo',file=tag+'_clip.mp4'),
        '3':node('GetVideoComponents',video=['2',0]),
        '4':node('ImageFromBatch',image=['3',0],batch_index=0,length=1),
        '5':detect(['1',0],['4',0],spec['points'],w,h),
        '6':node('SAM3_VideoTrack',model=['1',0],images=['3',0],initial_mask=['5',0],detection_threshold=.5,max_objects=1,detect_interval=1),
        '7':node('LoadImage',image=tag+'_ref.png'),
        '8':detect(['1',0],['7',0],spec['refpoints'],*spec['refsize']),
        '9':node('SCAIL2ColoredMask',driving_track_data=['6',0],ref_track_data=['8',0],object_indices='',sort_by='none',replacement_mode=True),
        '10':node('SaveImage',images=['9',0],filename_prefix=tag+'/m'),
        '11':node('SaveImage',images=['9',1],filename_prefix=tag+'/refmask')
    }

def prepare(data,tag):
    if not re.fullmatch(r'RC_[a-zA-Z0-9]{1,32}',tag):raise ValueError('无效任务')
    src=checkasset(data['video'],VIDEO_EXT)
    ref=checkasset(data['reference'],IMAGE_EXT)
    meta=probe(src)
    offset=float(data.get('offset',0))
    dur=min(float(data['duration']),meta['duration']-offset)
    if not math.isfinite(dur) or not 0<=offset<meta['duration'] or not .45<=dur<=5:raise ValueError('请选择 0.45 到 5 秒的连续镜头')
    quality=data.get('quality','normal')
    w,h=resolution(meta,quality)
    n=countframes(dur)
    with Image.open(ref) as im:
        if im.format not in ('JPEG','PNG','WEBP') or im.width*im.height>32000000:raise ValueError('请缩小参考图')
        im=ImageOps.exif_transpose(im)
        im.thumbnail((768,768),Image.Resampling.LANCZOS)
        rgb=Image.new('RGB',im.size,'white')
        rgb.paste(im.convert('RGB'),mask=im.convert('RGBA').getchannel('A'))
        rgb.save(MEDIA/(tag+'_ref.png'))
    # Scale with padding so click coordinates and the rendered mask stay aligned.
    scale=min(w/meta['width'],h/meta['height'])
    rw,rh=[max(2,round(meta[k]*scale/2)*2) for k in ('width','height')]
    x,y=(w-rw)//2,(h-rh)//2
    points=[dict(x=(p['x']*rw+x)/w,y=(p['y']*rh+y)/h,include=p.get('include',True)) for p in data['points']]
    ff('-protocol_whitelist','file,pipe','-ss',offset,'-i',src,'-an','-vf',f'trim=duration={dur},setpts=PTS-STARTPTS,fps=16:start_time=0,scale={rw}:{rh}:flags=lanczos,pad={w}:{h}:{x}:{y},setsar=1,tpad=stop_mode=clone:stop_duration=1',
       '-frames:v',n,'-c:v','h264_amf','-b:v','5M','-pix_fmt','yuv420p',MEDIA/(tag+'_clip.mp4'))
    spec=dict(**{k:data[k] for k in ('video','reference','refpoints')},points=points,offset=offset,duration=dur,size=[w,h],source=meta,refsize=list(rgb.size),n=n,crop=[x,y,rw,rh],quality=quality)
    (MEDIA/tag).mkdir(exist_ok=True)
    return spec

def process_track(spec,tag):
    folder=MEDIA/tag
    masks=sorted(folder.glob('m_*.png'))
    if len(masks)!=spec['n']:raise ValueError('跟踪帧不全，请重新选取片段')
    def binary(im,ref=False):
        r,g,b=im.convert('RGB').split()
        return b.point(lambda z: 255 if z>120 else 0) if ref else ImageOps.invert(r).point(lambda z: 255 if z>120 else 0)
    areas=[]
    for frame in masks:
        with Image.open(frame) as im:
            alpha=binary(im)
            areas.append(round(alpha.histogram()[255]/(alpha.width*alpha.height),4))
    with Image.open(next(folder.glob('refmask_*.png'))) as im:
        alpha=binary(im,True)
        if alpha.histogram()[255]/(alpha.width*alpha.height)<.005:raise ValueError('没有识别到新角色，请重新点选参考图')
        im.convert('RGB').save(MEDIA/(tag+'_identity.png'))
    # An intermittent SAM miss is recoverable only between nearly matching silhouettes.
    gaps=[i for i,a in enumerate(areas) if a<.001]
    repaired=[]
    for i in gaps:
        if i==0 or i==len(areas)-1 or i-1 in gaps or i+1 in gaps or len(gaps)>.15*len(areas):continue
        with Image.open(masks[i-1]) as a,Image.open(masks[i+1]) as b:
            left,right=binary(a),binary(b)
            union=ImageChops.lighter(left,right)
            count=union.histogram()[255]
            if count and ImageChops.darker(left,right).histogram()[255]/count>=.78:
                with Image.open(masks[i]) as old:old.save(folder/f'lost_{i:04d}.png')
                ImageOps.colorize(union,'#ffffff','#0000ff').save(masks[i])
                areas[i]=round(count/(union.width*union.height),4)
                repaired.append(i+1)
    spec['repaired']=repaired
    if 'size'in spec:spec['window']=isolation_window(spec,folder)
    if min(areas)<.001 or max(areas)>.96:raise ValueError('人物跟丢或选中了背景。请缩短片段并补充正负选点。')
    ff('-framerate',16,'-start_number',1,'-i',folder/'m_%05d_.png','-an','-c:v','h264_amf','-b:v','6M','-pix_fmt','yuv420p',MEDIA/(tag+'_color.mp4'))
    return areas

def isolation_window(spec,folder):
    """Keep the target's whole trajectory. Crop only with a clear excluded neighbour."""
    W,H=spec['size']
    negatives=[p for p in spec.get('points',[]) if not p.get('include',True)]
    if not negatives or W<320:return None
    boxes=[]
    for frame in sorted(folder.glob('m_*.png')):
        with Image.open(frame) as im:
            box=ImageOps.invert(im.convert('RGB').getchannel('R')).getbbox()
            if box:boxes.append(box)
    if not boxes:return None
    a,b=min(p[0] for p in boxes),max(p[2] for p in boxes)
    margin=max(12,round(W*.075))
    left=max(0,a-margin);right=min(W,b+margin)
    span=max(224,math.ceil(H/2.4/32)*32,math.ceil((right-left)/32)*32)
    if span>=.91*W:return None
    x=max(0,min(W-span,round(((left+right-span)/2)/2)*2))
    if not any(p['x']*W<x or p['x']*W>x+span for p in negatives):return None
    return [x,0,span,H]

def isolate(spec,tag,job,graph):
    x,y,w,h=spec['window']
    for key,slot in [('clip','7'),('color','17')]:
        name=job+'_'+key+'.mp4'
        ff('-i',MEDIA/(tag+'_'+key+'.mp4'),'-vf',f'crop={w}:{h}:{x}:{y},setsar=1',
           '-an','-c:v','h264_amf','-b:v','5M','-pix_fmt','yuv420p',MEDIA/name)
        graph[slot]['inputs']['file']=name
    graph['11']['inputs'].update(width=w,height=h)

def output_area(spec,w,h):
    # Intersect the optional inference window with the source image inside its letterbox.
    x,y,rw,rh=spec['crop']
    ax,ay,aw,ah=spec.get('window') or [0,0,*spec['size']]
    x1,y1=max(ax,x),max(ay,y)
    x2,y2=min(ax+aw,x+rw),min(ay+ah,y+rh)
    if x2<=x1 or y2<=y1:raise ValueError('选区在画面之外')
    left,top=2*round((x1-x)*w/rw/2),2*round((y1-y)*h/rh/2)
    right,bottom=2*round((x2-x)*w/rw/2),2*round((y2-y)*h/rh/2)
    size=f'{x2-x1}:{y2-y1}'
    scale=f'scale={right-left}:{bottom-top}:flags=lanczos,setsar=1'
    return (f'crop={size}:{x1-ax}:{y1-ay}:exact=1,{scale}',
            f'crop={size}:{x1}:{y1}:exact=1,{scale}',left,top)

def replace_graph(spec,tag,job,prompt,seed,fast=True):
    plan=dict(model='SCAIL-2',size=spec['size'],seconds=(spec['n']-1)/16,seed=seed,character=tag+'_ref.png',
              prompt=prompt,pose=tag+'_clip.mp4',mask=tag+'_color.mp4')
    g=motion_graph(plan,job)
    g['19']=node('LoadImage',image=tag+'_identity.png')
    g['10']['inputs']['crop']='none'
    g['11']['inputs'].update(replacement_mode=True,reference_image_mask=['19',0])
    g['20']=node('LoraLoaderModelOnly',model=['1',0],lora_name='wan2.1_SCAIL_2_DPO_lora_bf16.safetensors',strength_model=1.)
    if fast:g['21']=node('LoraLoaderModelOnly',model=['20',0],lora_name='lightx2v_I2V_14B_480p_cfg_step_distill_rank64_bf16.safetensors',strength_model=.8)
    g['12']['inputs']['model']=['21' if fast else '20',0]
    g['13']['inputs'].update(steps=6 if fast else 22,cfg=1. if fast else 5.)
    if spec.get('window'):isolate(spec,tag,job,g)
    g['5']['inputs']['text']='deformed hands, broken anatomy, blurred motion, color shift, inconsistent outfit, copies, extra limbs, freeze frame, caption'
    return g

def mark_args(tag):
    # Include a visible indication on every frame, plus a descriptive tag for editors.
    # This is a transparency aid, not a substitute for distribution platform disclosures.
    return ['-movflags','+faststart+use_metadata_tags','-metadata','comment=AI-assisted character replacement | H3 Studio',
            '-metadata','AIGC='+json.dumps({'Label':'1','ContentProducer':'H3 Studio','ProduceID':tag,
                                           'ReservedCode1':'','ContentPropagator':'','PropagateID':'','ReservedCode2':''},separators=(',',':'))]

def badge(width):
    path=Path(os.environ.get('WINDIR',r'C:\Windows'))/'Fonts'/'msyh.ttc'
    face="fontfile='"+path.as_posix().replace(':',r'\:')+"':" if path.is_file() else ''
    label='AI 生成' if face else 'AI GENERATED'
    return f"drawtext={face}text='{label}':fontsize={max(12,min(27,round(width*.03)))}:x=w-tw-14:y=12:fontcolor=white:box=1:boxcolor=black@0.58:boxborderw=5"

def encode_args(width,height):
    rate=max(2000,min(16000,round(width*height/100)))
    return ['-c:v',os.environ.get('H3_VIDEO_ENCODER','h264_amf'),'-b:v',f'{rate}k','-pix_fmt','yuv420p']

def preview_track(spec,tag):
    data=MEDIA/tag
    w,h=spec['size']
    ff('-i',MEDIA/(tag+'_clip.mp4'),'-i',MEDIA/(tag+'_color.mp4'),'-filter_complex',
       '[1:v]format=rgba,colorkey=0xffffff:0.22:0.1,colorchannelmixer=rr=0:rg=0:rb=0.04:gb=0.82:bb=0.97:aa=0.62[layer];[0:v][layer]overlay=shortest=1,format=yuv420p',
       '-an',*encode_args(w,h),'-movflags','+faststart',data/'tracking.mp4')
    with Image.open(MEDIA/(tag+'_identity.png')) as m, Image.open(MEDIA/(tag+'_ref.png')) as pic:
        blue=m.convert('RGB').getchannel('B')
        rgb=pic.convert('RGB')
        Image.composite(Image.blend(rgb,Image.new('RGB',rgb.size,'#00cfec'),.58),rgb,blue).save(data/'identity.jpg',quality=94)
    return dict(tracking=tag+'/tracking.mp4',identity=tag+'/identity.jpg')

def render_dims(spec):
    # Keep the native aspect ratio for output. Don't claim upscaling as new detail.
    w,h=(spec['source'][p] for p in ('width','height'))
    k=min(1,1280/max(w,h))
    return (round(w*k/2)*2,round(h*k/2)*2)

def finish(spec,tag,raw,job,keep=True,audio=True):
    src=checkasset(spec['video'],VIDEO_EXT)
    raw=checkasset(raw,VIDEO_EXT)
    w,h=render_dims(spec)
    crop,mask_crop,left,top=output_area(spec,w,h)
    args=['-protocol_whitelist','file,pipe','-ss',spec['offset'],'-i',src,'-i',raw]
    out=MEDIA/(job+'_out.mp4')
    filt=f'[1:v]{crop},setpts=PTS-STARTPTS,fps=24,tpad=stop_mode=clone:stop_duration=1,format=yuv444p[gen];'
    if keep or spec.get('window'):
        filt+=f'[0:v]setpts=PTS-STARTPTS,fps=24,scale={w}:{h},setsar=1,format=yuv444p[bg];'
    if keep:
        args+=['-framerate',16,'-start_number',1,'-i',MEDIA/(spec.get('matte') or tag)/'m_%05d_.png']
        # Source SAM mask is white outside the selected person and blue inside.
        # Use a soft, expanded boundary to leave other actors and distant scenery untouched.
        radius=max(3,round(min(w,h)*(.014 if spec.get('matte') else .046)))
        filt+=f'[2:v]format=rgb24,extractplanes=r,negate,{mask_crop},fps=24,format=gray,gblur=sigma={radius},lut=y=clip(val*22\\,0\\,255),gblur=sigma={max(2,radius//3)},format=gray[alpha];'
        filt+=f'[gen][alpha]alphamerge[fg];[bg][fg]overlay=x={left}:y={top}:shortest=1:format=yuv444[shot];'
    elif spec.get('window'):
        filt+=f'[bg][gen]overlay=x={left}:y={top}:shortest=1:format=yuv444[shot];'
    else:
        filt+='[gen]null[shot];'
    filt+='[shot]format=yuv420p,'+badge(w)+'[v]'
    args+=['-filter_complex',filt,'-map','[v]']
    if audio and spec['source']['audio']:
        args+=['-map','0:a:0','-af','aresample=async=1:first_pts=0,apad','-c:a','aac','-b:a','160k']
    else:args+=['-an']
    ff(*args,'-t',spec['duration'],*encode_args(w,h),*mark_args(job),out)
    actual=probe(out)
    if abs(actual['duration']-spec['duration'])>.12 or actual['audio']!=bool(audio and spec['source']['audio']):
        raise ValueError('输出时长或音轨检查失败，原视频已保留')
    return out.name

def comparison(spec,out,job):
    src=checkasset(spec['video'],VIDEO_EXT)
    w,h=render_dims(spec)
    k=min(1,960/(2*w),720/h)
    a,b=round(w*k/2)*2,round(h*k/2)*2
    dest=MEDIA/(job+'_compare.mp4')
    filt=f'[0:v]scale={a}:{b},setsar=1,setpts=PTS-STARTPTS,fps=24,tpad=stop_mode=clone:stop_duration=1[x];[1:v]scale={a}:{b},setsar=1,setpts=PTS-STARTPTS,fps=24[y];[x][y]hstack=shortest=1[v]'
    ff('-ss',spec['offset'],'-i',src,'-i',MEDIA/out,'-filter_complex',filt,'-map','[v]','-map','1:a:0?','-c:a','copy',
       '-t',spec['duration'],*encode_args(a*2,b),*mark_args(job),dest)
    return dest.name

def export_timeline(source,clips,job,keep_audio):
    """Place selected finished clips back on their source timeline, keeping other frames."""
    src=checkasset(source,VIDEO_EXT)
    meta=probe(src)
    if not clips or len(clips)>20 or meta['duration']>600:raise ValueError('整片导出最多 10 分钟、20 个已换角片段')
    if max(meta['width'],meta['height'])>2160:raise ValueError('整片导出支持长边不超过 2160 的素材')
    w,h=[meta[k]//2*2 for k in ('width','height')]
    args=['-protocol_whitelist','file,pipe','-i',src]
    filters=[f'[0:v]setpts=PTS-STARTPTS,scale={w}:{h},setsar=1[base0]']
    end=0.
    for i,(spec,file) in enumerate(sorted(clips,key=lambda c:c[0]['offset']),1):
        t=spec['offset']
        if spec['video']!=source or t<end-.001:raise ValueError('片段必须来自同一视频且时间不能重叠')
        end=t+spec['duration']
        args+=['-i',checkasset(file,VIDEO_EXT)]
        filters+=[f'[{i}:v]scale={w}:{h},setsar=1,setpts=PTS-STARTPTS+{t:.6f}/TB[cut{i}]',
                  f"[base{i-1}][cut{i}]overlay=enable='gte(t,{t:.6f})*lt(t,{end:.6f})':eof_action=repeat[base{i}]"]
    untouched='*'.join(f"(lt(t,{s['offset']:.6f})+gte(t,{s['offset']+s['duration']:.6f}))" for s,_ in clips)
    filters.append(f"[base{len(clips)}]"+badge(w)+f":enable='lt(t,2)*{untouched}'[out]")
    args+=['-filter_complex',';'.join(filters),'-map','[out]']
    if meta['audio'] and keep_audio:args+=['-map','0:a:0','-c:a','aac','-b:a','160k']
    else:args+=['-an']
    result=MEDIA/(job+'_full.mp4')
    ff(*args,'-t',meta['duration'],*encode_args(w,h),*mark_args(job),result)
    out=probe(result)
    if out['audio']!=bool(keep_audio and meta['audio']) or abs(out['duration']-meta['duration'])>.15:raise ValueError('整片时长检查未通过')
    return result.name


def subject_graph(spec,tag,raw,job):
    """Track the new silhouette too, so wider hair and sleeves are not cut off."""
    x,y,w,h=spec.get('window') or [0,0,*spec['size']]
    with Image.open(MEDIA/tag/'m_00001_.png') as image:
        alpha=ImageOps.invert(image.getchannel('R')).crop((x,y,x+w,y+h))
    bounds=alpha.getbbox()
    if not bounds:raise ValueError('首帧没有目标人物')
    points=[]
    for level in [.19,.42,.64]:
        row=int(bounds[1]+(bounds[3]-bounds[1])*level)
        cols=[c for c,a in enumerate(alpha.crop((0,row,w,row+1)).getdata()) if a>127]
        if cols:points.append(dict(x=cols[len(cols)//2]/w,y=row/h,include=True))
    for p in spec['points']:
        if p['include']:continue
        u,v=(p['x']*spec['size'][0]-x)/w,(p['y']*spec['size'][1]-y)/h
        if 0<=u<=1 and 0<=v<=1:points.append(dict(x=u,y=v,include=False))
    g=track_graph(spec,tag)
    g['2']['inputs']['file']=raw
    g['5']=detect(['1',0],['4',0],points[:24],w,h)
    g['9']['inputs']['ref_track_data']=['5',0]
    g['10']['inputs']['filename_prefix']=job+'/subject'
    for key in ('7','8','11'):del g[key]
    return g

def merge_subject(spec,tag,job):
    """Make reusable masks in the original tracking coordinates. Reject drift to neighbours."""
    x,y,w,h=spec.get('window') or [0,0,*spec['size']]
    folder=MEDIA/job
    frames=sorted(folder.glob('subject_*.png'))
    if len(frames)!=spec['n']:raise ValueError('新角色跟踪帧数不足')
    rejected=[]
    for i,f in enumerate(frames,1):
        with Image.open(f) as img:target=ImageOps.invert(img.getchannel('R'))
        with Image.open(MEDIA/tag/f'm_{i:05}_.png') as img:source=ImageOps.invert(img.getchannel('R'))
        inside=source.crop((x,y,x+w,y+h))
        sa=inside.histogram()[255];ta=target.histogram()[255]
        common=ImageChops.darker(target,inside).histogram()[255]
        if ta<.2*sa or ta>3.4*sa or common<.33*min(sa,ta) or ta>.95*w*h:
            rejected.append(i)
            continue
        fused=ImageChops.lighter(target,inside)
        source.paste(fused,(x,y))
        ImageOps.colorize(source,'#ffffff','#0000ff').save(folder/f'm_{i:05}_.png')
    if len(rejected)>len(frames)*.15 or any(i+1 in rejected for i in rejected):
        raise ValueError('新轮廓跟踪不稳，已采用原始遮罩')
    for i in rejected:
        with Image.open(MEDIA/tag/f'm_{i:05}_.png') as img:
            mask=ImageOps.invert(img.getchannel('R'))
        for n in (i-1,i+1):
            path=folder/f'm_{n:05}_.png'
            if path.is_file():
                with Image.open(path) as img:mask=ImageChops.lighter(mask,ImageOps.invert(img.getchannel('R')))
        ImageOps.colorize(mask,'#ffffff','#0000ff').save(folder/f'm_{i:05}_.png')
    return rejected
