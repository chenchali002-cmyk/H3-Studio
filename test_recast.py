"""Local, repeatable recast checks. All test media and tasks are isolated."""
import sys, tempfile, unittest, json, subprocess
from unittest.mock import patch
from pathlib import Path
import engine
import recast as rc
import recast_service as api
from PIL import Image

class Isolated(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix='qa-cast-',dir=engine.HOME/'cache')
        self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)
        for mod,k,value in [(engine,'MEDIA',self.path),(rc,'MEDIA',self.path),(api,'MEDIA',self.path),(api,'DB',self.path/'test.db')]:
            p=patch.object(mod,k,value);p.start();self.addCleanup(p.stop)
        api.init()
    def done(self,kind,spec,result):
        t=api.submit(kind,spec)
        api.update(t['id'],'完成','OK',result)
        return t['id']

class RecastTests(Isolated):
    def test_paths(self):
        for s in ('../passwd.mp4',r'C:\hello.mp4','trick.m3u8','x.mp4:stream','a.avi',''):
            with self.assertRaises(ValueError):rc.checkasset(s,rc.VIDEO_EXT)
    def test_mismatched_content(self):
        (self.path/'wrong.mp4').write_bytes(b'#EXTM3U\n')
        with self.assertRaises(ValueError):rc.checkasset('wrong.mp4',rc.VIDEO_EXT)
    def test_consent(self):
        for v in (None,False,1,'true'):
            with self.assertRaisesRegex(ValueError,'授权'):api.track({'rights':v})
    def test_dimensions(self):
        for w,h in [(1920,1080),(1080,1920),(768,576),(720,720)]:
            for q in ['normal','detail','test']:
                x,y=rc.resolution({'width':w,'height':h},q)
                self.assertTrue(x%32==y%32==0)
                self.assertTrue(192<=min(x,y)<=max(x,y)<=640)
        with self.assertRaises(ValueError):rc.resolution({'width':3000,'height':100},'normal')
        for d in (.45,.917,1,1.24,3,5):
            n=rc.countframes(d)
            self.assertEqual(n%4,1)
            self.assertGreaterEqual(n,16*d)
            self.assertLessEqual(n,81)
    def test_reference_point_coordinates(self):
        p=[dict(x=0.,y=.5,include=True),dict(x=1.,y=1.,include=False)]
        n=rc.detect(['1',0],['2',0],p,320,240)['inputs']
        self.assertEqual(json.loads(n['negative_coords']),[{'x':319,'y':239}])
        with self.assertRaises(ValueError):rc.detect('',[],[p[-1]],10,10)
    def test_reuse_cannot_cross_tracks(self):
        tid=self.done('track',{}, {})
        d=dict(track=tid,seed=7,fast=True,protect=True,audio=True,prompt='one')
        rider=self.done('render',d,{'raw':'source.mp4'})
        for change in ({'prompt':'two'},{'fast':False},{'seed':8},{'track':self.done('track',{}, {})}):
            with self.assertRaises(ValueError):api.render(dict({**d,'rawFrom':rider,'approved':True},**change))
        with self.assertRaises(ValueError):api.render(dict(d,approved=False))
        self.assertEqual(api.render(dict(d,approved=True,audio=False,rawFrom=rider))['state'],'排队中')
    def test_queue_recovery(self):
        t1=api.submit('render',{'tag':'A'})['id'];t2=api.submit('track',{})['id']
        api.update(t1,'运行中','开始')
        api.init()
        self.assertEqual(api.get(t1)['state'],'中断')
        self.assertEqual(api.get(t2)['state'],'排队中')
        api.cancel(dict(id=t2))
        self.assertEqual(api.get(t2)['state'],'已取消')
        with self.assertRaises(ValueError):api.cancel(dict(id=t1))
    def test_trace_recovery(self):
        tag='RC_test'
        path=self.path/tag;path.mkdir()
        still=Image.new('RGB',(64,64),'white')
        still.paste('blue',(25,9,43,58))
        bg=Image.new('RGB',(64,64),'white')
        still.save(path/'refmask_00001_.png')
        for i in range(1,10):
            (bg if i==5 else still).save(path/f'm_{i:05}_.png')
        spec={'n':9}
        with patch.object(rc,'ff'):
            cov=rc.process_track(spec,tag)
            self.assertEqual(spec['repaired'],[5]);self.assertGreater(min(cov),0)
            bg.save(path/'m_00003_.png');bg.save(path/'m_00004_.png')
            with self.assertRaises(ValueError):rc.process_track(spec,tag)
    def test_graph(self):
        tag='RC_mock'
        for x in ('_ref.png','_identity.png','_clip.mp4','_color.mp4'):(self.path/(tag+x)).touch()
        s={'size':[512,384],'n':49}
        graph=rc.replace_graph(s,tag,'RC_output','test',7)
        self.assertTrue(graph['11']['inputs']['replacement_mode'])
        self.assertEqual(graph['11']['inputs']['reference_image_mask'],['19',0])
        self.assertEqual(graph['11']['inputs']['pose_video_mask'],['18',0])
        self.assertEqual(graph['11']['inputs']['length'],49)
        self.assertEqual(graph['13']['inputs']['steps'],6)
        self.assertEqual(rc.replace_graph(s,tag,'RC_x','x',5,False)['13']['inputs']['steps'],22)


    def test_window_on_a_crowded_scene(self):
        folder=self.path/'RC_crop';folder.mkdir()
        im=Image.new('RGB',(512,384),'white')
        im.paste('blue',(22,20,230,344));im.save(folder/'m_00001_.png')
        spec=dict(size=[512,384],points=[dict(x=.25,y=.53,include=True)],crop=[0,0,512,384])
        self.assertIsNone(rc.isolation_window(spec,folder))
        spec['points'].append(dict(x=.72,y=.24,include=False))
        window=rc.isolation_window(spec,folder)
        self.assertEqual(window,[0,0,288,384])
        self.assertEqual(rc.output_area(dict(spec,window=window),768,576)[2:],(0,0))
        spec['points'][-1]['x']=.12
        im=Image.new('RGB',(512,384),'white');im.paste('blue',(310,20,500,320))
        im.save(folder/'m_00001_.png')
        window=rc.isolation_window(spec,folder)
        self.assertGreater(rc.output_area(dict(spec,window=window),768,576)[2],300)
    def test_constrained_recomposition(self):
        track=self.done('track',{},dict(plan={'window':[0,0,288,384]}))
        spec=dict(track=track,seed=97,prompt='actor',fast=True,audio=False,protect=True,isolated=True)
        old=self.done('render',spec,dict(raw='v.mp4'))
        with self.assertRaises(ValueError):api.render(dict(spec,approved=True,rawFrom=old,isolated=False))
        self.assertEqual(api.render(dict(spec,approved=True,rawFrom=old,protect=False))['state'],'排队中')
    def test_dual_silhouette(self):
        a=self.path/'RC_a';b=self.path/'RC_b';a.mkdir();b.mkdir()
        src=Image.new('RGB',(512,384),'white');src.paste('blue',(320,25,410,330))
        new=Image.new('RGB',(256,384),'white');new.paste('blue',(60,20,190,329))
        src.save(a/'m_00001_.png');new.save(b/'subject_00001_.png')
        self.assertEqual(rc.merge_subject(dict(n=1,window=[256,0,256,384],size=[512,384]),'RC_a','RC_b'),[])
        with Image.open(b/'m_00001_.png') as mask:
            self.assertEqual(mask.getpixel((435,124)),(0,0,255))
            self.assertEqual(mask.getpixel((456,124)),(255,255,255))
    def test_drop_bad_secondary_mask(self):
        a=self.path/'RC_a';b=self.path/'RC_b';a.mkdir();b.mkdir()
        src=Image.new('RGB',(200,200),'white');src.paste('blue',(60,60,120,120))
        new=Image.new('RGB',(200,200),'white');new.paste('blue',(140,140,190,190))
        src.save(a/'m_00001_.png');new.save(b/'subject_00001_.png')
        with self.assertRaisesRegex(ValueError,'不稳'):
            rc.merge_subject(dict(n=1,size=[200,200]),'RC_a','RC_b')

class MediaTests(Isolated):
    def setUp(self):
        super().setUp()
        self.src='source.mp4'
        self.pic='reference.png'
        Image.new('RGB',(256,256),'white').save(self.path/self.pic)
        self.video(self.src,'blue',4,True)
    def video(self,name,color,duration,sound=False,w=384,h=216):
        args=['-f','lavfi','-i',f'color={color}:s={w}x{h}:d={duration}:r=24']
        if sound:args+=['-f','lavfi','-i',f'sine=frequency=440:duration={duration}','-c:a','aac']
        rc.ff(*args,*rc.encode_args(w,h),self.path/name)
    def test_multi_insert(self):
        self.video('a.mp4','red',1)
        self.video('b.mp4','lime',1)
        a=dict(video=self.src,offset=.5,duration=1.)
        b=dict(video=self.src,offset=2.25,duration=1.)
        out=rc.export_timeline(self.src,[(b,'b.mp4'),(a,'a.mp4')],'RC_assemble',True)
        path=self.path/out
        meta=rc.probe(path)
        self.assertTrue(meta['audio'])
        self.assertAlmostEqual(meta['duration'],4,delta=.06)
        for when,channel in [(.25,2),(.55,0),(1.42,0),(1.7,2),(2.31,1),(3.16,1),(3.45,2)]:
            pixel=subprocess.check_output([rc.FF,'-v','error','-ss',str(when),'-i',str(path),'-frames:v','1','-vf','crop=4:4:100:100','-pix_fmt','rgb24','-f','rawvideo','pipe:1'],creationflags=rc.CREATE_NO_WINDOW)
            self.assertGreater(pixel[channel],200,(when,pixel[:3]))
        tags=json.loads(subprocess.check_output([rc.FFP,'-v','error','-of','json','-show_entries','format_tags','-i',str(path)],creationflags=rc.CREATE_NO_WINDOW))['format']['tags']
        self.assertEqual(json.loads(tags['AIGC'])['Label'],'1')
        muted=rc.export_timeline(self.src,[(a,'a.mp4')],'RC_silent',False)
        self.assertFalse(rc.probe(self.path/muted)['audio'])
        with self.assertRaises(ValueError):rc.export_timeline(self.src,[(a,'a.mp4'),(a,'b.mp4')],'RC_repeat',True)
        with self.assertRaises(ValueError):rc.export_timeline(self.src,[(dict(a,video='else.mp4'),'a.mp4')],'RC_wrong',False)
    def test_segment_checks(self):
        x=self.done('track',dict(video=self.src,offset=.8,duration=1),{})
        y=self.done('render',dict(track=x),{'raw':'foo.mp4'})
        with self.assertRaisesRegex(ValueError,'重叠'):api.export(dict(video=self.src,clips=[y,y],audio=False))
        self.assertEqual(api.export(dict(video=self.src,clips=[y],audio=False))['kind'],'export')
    def test_point_map_and_start(self):
        p=[dict(x=.62,y=.23,include=True)]
        spec=dict(video=self.src,reference=self.pic,points=p,refpoints=p,offset=1.625,duration=1,quality='normal',rights=True)
        original=api.track(spec)
        tag=original['id'];prepared=rc.prepare(original['spec'],tag)
        self.assertEqual(prepared['size'],[512,288])
        self.assertEqual(prepared['n'],17)
        self.assertAlmostEqual(prepared['points'][0]['x'],.62,places=3)
        clip=rc.probe(self.path/(tag+'_clip.mp4'));self.assertAlmostEqual(clip['duration'],17/16,delta=.05)
        for invalid in [dict(duration=.1),dict(offset=4.3),dict(points=[]),dict(points=[dict(x=-.1,y=0,include=True)])]:
            with self.assertRaises(ValueError):api.track(dict(spec,**invalid))
    def test_vertical_original(self):
        self.video('v.mp4','purple',2,False,w=216,h=384)
        p=[dict(x=.6,y=.3,include=True)]
        d=dict(video='v.mp4',reference=self.pic,points=p,refpoints=p,offset=.35,duration=.92,quality='test',rights=True)
        tag='RC_vertical';s=rc.prepare(d,tag)
        self.assertGreater(s['size'][1],s['size'][0])
        self.assertEqual(rc.render_dims(s),(216,384))
        out=rc.finish(s,tag,tag+'_clip.mp4','RC_v',False,True)
        meta=rc.probe(self.path/out)
        self.assertEqual((meta['width'],meta['height'],meta['audio']),(216,384,False))

if __name__=='__main__':unittest.main()
