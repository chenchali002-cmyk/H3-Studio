import sys

from PIL import Image,ImageDraw
from engine import HOME,MEDIA,ff
import uuid,json,colorsys

def encode(d):
    tag='Motion_'+uuid.uuid4().hex[:10]
    path=HOME/'cache'/tag
    path.mkdir()
    size=(512,288) if d['aspect']>1 else (288,512) if d['aspect']<1 else (512,512)
    if not 1<=len(d['frames'])<=160: raise ValueError('姿态帧数超限')
    files={}
    for mode in ['pose','mask']:
        for j,actors in enumerate(d['frames']):
            im=Image.new('RGB',size)
            draw=ImageDraw.Draw(im)
            for i,person in enumerate(actors):
                pts=[(round(max(-4,min(4,x))*size[0]),round(max(-4,min(4,y))*size[1])) for x,y,z in person]
                for n,(a,b) in enumerate(d['pairs']):
                    if max(person[a][2],person[b][2])>=1: continue
                    rgb=colorsys.hsv_to_rgb(i*.273%1 if mode=='mask' else n/len(d['pairs']),1,1)
                    color=tuple(round(x*255) for x in rgb)
                    width=max(3,round(abs(pts[0][1]-pts[1][1])*(.56 if n in (0,1) else .26))) if mode=='mask' else 3
                    draw.line([pts[a],pts[b]],color,width)
                    for k in (a,b):
                        x,y=pts[k];r=width//2+1
                        draw.ellipse((x-r,y-r,x+r,y+r),fill=color)
            im.save(path/f'{j:04}.png')
        files[mode]=tag+'_'+mode+'.mp4'
        ff('-framerate',16,'-i',path/'%04d.png','-c:v','h264_amf','-b:v','6M','-pix_fmt','yuv420p',MEDIA/files[mode])
    (path/'joints.json').write_text(json.dumps(d))
    return files
