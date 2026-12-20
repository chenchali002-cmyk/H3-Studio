import hashlib
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import threading
import unittest
from unittest.mock import patch

import first_shot
import model_store as store


class Response(BytesIO):
    status = 206
    headers = {'Content-Range': 'bytes 2-4/5'}

    def geturl(self):
        return 'https://example.org/model'


class DownloadTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        base = Path(folder.name)
        self.core, self.home, self.dest = base/'core', base/'data', base/'lib'
        self.core.mkdir()
        self.home.mkdir()
        (self.core/'main.py').touch()
        self.stop = threading.Event()
        self.entry = dict(path='diffusion_models/t.bin', file='t.bin', repo='test/model',
                          revision='1'*40, size=5, sha256=hashlib.sha256(b'12345').hexdigest())
        self.target = self.dest / self.entry['path']
        self.target.parent.mkdir(parents=True)
        self.part = store.part_file(self.target, self.entry)
        for mock in (
            patch.object(store, 'FILES', {'item':self.entry}),
            patch.object(store, 'PACKS', {'h3':{'files':['item']}}),
            patch.object(store, 'destinations', return_value={'F':self.dest,'H':base/'other'}),
            patch.object(store.shutil, 'disk_usage', return_value=type('Disk',(),{'free':10*store.GIB})),
        ):
            mock.start()
            self.addCleanup(mock.stop)

    def install(self, drive='F'):
        store.run(self.core,self.home,'h3',drive,'hf',lambda v:None,self.stop)

    def test_resume_register_reuse_and_preserve_node(self):
        self.part.write_bytes(b'12')
        self.assertEqual(store.plan(self.core,self.home,'h3','F')['need'],3)
        with patch('urllib.request.urlopen', return_value=Response(b'345')) as http:
            self.install()
            self.assertEqual(http.call_args.args[0].get_header('Range'),'bytes=2-')
            node = self.core/'custom_nodes'/store.SPLIT/'__init__.py'
            self.assertIn('H3LoadLatentAV', node.read_text('utf8'))
            node.write_bytes(b'# custom')
            self.install('H')
            self.assertEqual(http.call_count,1)
            self.assertEqual(node.read_bytes(),b'# custom')
        self.assertEqual(self.target.read_bytes(),b'12345')
        self.assertEqual(store.registered(self.home),[self.dest.parent/'other',self.dest])
        self.assertTrue(store.installed(self.core,self.home,'t.bin'))
        self.assertEqual(store.extra_args(self.home)[1],str(store.path_config(self.home)))

    def test_invalid_range_never_appends(self):
        self.part.write_bytes(b'12')
        for status in (200,206):
            res = Response(b'12345')
            res.headers = {'Content-Range':'bytes 0-4/5'}
            res.status = status
            with patch('urllib.request.urlopen',return_value=res), self.assertRaises(ValueError):
                store.stream('https://example.org/',self.part,5,print,self.stop)
            self.assertEqual(self.part.read_bytes(),b'12')

    def test_pause(self):
        self.part.write_bytes(b'12')
        self.stop.set()
        with self.assertRaises(store.Paused):
            self.install()
        self.assertEqual(self.part.read_bytes(),b'12')
        self.assertFalse(store.path_config(self.home).exists())

    def test_bad_download_quarantined(self):
        self.part.write_bytes(b'xxxxx')
        with self.assertRaisesRegex(ValueError,'SHA-256'):
            self.install()
        self.assertFalse(self.target.exists())
        self.assertEqual(next(self.part.parent.glob('*.bad-*')).read_bytes(),b'xxxxx')

    def test_original_never_replaced(self):
        for data in (b'xxx',b'xxxxx'):
            self.target.write_bytes(data)
            with self.assertRaises(ValueError):
                self.install()
            self.assertEqual(self.target.read_bytes(),data)

    def test_legacy_comfy_path(self):
        path = self.core/'models/unet/t.bin'
        path.parent.mkdir(parents=True)
        path.write_bytes(b'12345')
        self.install()
        self.assertFalse(self.target.exists())

    def test_unknown_drive_and_low_disk(self):
        with self.assertRaises(ValueError):
            self.install('../')
        with patch.object(store.shutil,'disk_usage',return_value=type('Disk',(),{'free':5*store.GIB})):
            with self.assertRaisesRegex(ValueError,'空间不足'):
                self.install()
        self.assertFalse(self.target.exists())


class CatalogTests(unittest.TestCase):
    def test_pins_and_h3_assets(self):
        self.assertEqual({k for p in store.PACKS.values() for k in p['files']},set(store.FILES))
        for e in store.FILES.values():
            self.assertRegex(e['sha256'],r'^[a-f0-9]{64}$')
            self.assertRegex(e['revision'],r'^[a-f0-9]{40}$')
            self.assertGreater(e['size'],0)
            self.assertFalse(Path(e['path']).is_absolute())
            self.assertNotIn('..',Path(e['path']).parts)
        names={store.FILES[k]['path'].split('/',1)[1] for k in store.PACKS['h3']['files']}
        self.assertEqual(names,set(first_shot.model_requirements()))

    def test_exported_workflows(self):
        root=store.ROOT/'workflows/H3'
        generated=first_shot.graphs(first_shot.shot_spec('fox'),'h3_studio_fox')
        for filename,expected in zip(['A1-sample.json','A2-decode.json'],generated):
            api=json.loads((root/'api'/filename).read_text('utf8'))
            self.assertEqual(api,expected)
            doc=json.loads((root/filename).read_text('utf8'))
            nodes={n['id']:n for n in doc['nodes']}
            self.assertCountEqual([n['type'] for n in nodes.values()],[n['class_type'] for n in api.values()])
            for link,src,out,dest,slot,kind in doc['links']:
                sock=nodes[src]['outputs'][out]
                self.assertIn(link,sock['links'])
                self.assertEqual(kind,sock['type'])
                self.assertEqual(nodes[dest]['inputs'][slot]['link'],link)
            for node in nodes.values():
                if node['type']=='MiniMaxH3ImageToVideo':
                    self.assertEqual(node['widgets_values'],[first_shot.PROMPT,768,480,22])
