"""Local regression tests. No generation or network calls."""
import tempfile,engine,pathlib,unittest,sys

from engine import graphs,media,MEDIA
class Check(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.addCleanup(setattr,engine,'MEDIA',engine.MEDIA)
        engine.MEDIA=pathlib.Path(tmp.name)
        for n in ['PilotCover_00001_.png','actor.png','pose.mp4','mask.mp4']:(engine.MEDIA/n).touch()
        self.d=dict(id='test',prompt='test',seconds=5,model='H3',size=[384,256],seed=49)
    def graph(self,**d):return graphs({**self.d,**d},'Test')
    def test_frames(self):
        a,b=self.graph()
        self.assertEqual(a['7']['inputs']['length'],124)
        self.assertEqual(b['1']['inputs']['latent_file'],'Test.safetensors')
        self.assertEqual(a['11']['inputs']['noise_seed'],49)
    def test_preview(self):
        g=self.graph(test=True,size=[512,512])[0]
        self.assertEqual((g['7']['inputs']['length'],g['8']['inputs']['steps']),(22,8))
    def test_mute(self):
        b=self.graph(audio='静音')[1]
        self.assertNotIn('audio',b['14']['inputs'])
    def test_invalid(self):
        for d in [dict(seconds=99),dict(size=[0,256]),dict(seed=0)]:
            with self.assertRaises(ValueError):self.graph(**d)
    def test_path(self):
        for s in [r'..\studio.db',r'C:\Windows\win.ini','a:stream']:
            with self.assertRaises(ValueError):media(s)
    def test_zimage(self):
        self.assertEqual(self.graph(model='Z-Image')[0]['10']['class_type'],'SaveImage')
    def test_first(self):
        f='PilotCover_00001_.png'
        self.assertTrue((engine.MEDIA/f).is_file())
        a=self.graph(first=f)[0]
        self.assertEqual(a['7']['inputs']['first_frame'],['20',0])
        self.assertEqual(a['20']['inputs']['image'],f)
    def test_motions(self):
        for route in ('SCAIL-2','Wan Animate 2'):
            a=self.graph(model=route,character='actor.png',pose='pose.mp4',mask='mask.mp4')[0]
            self.assertEqual(a['16']['class_type'],'SaveVideo')
            self.assertIn('video_frame_offset',a['11']['inputs'])
if __name__=='__main__':unittest.main()
