
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import first_shot as first
from engine import graphs


class FirstShotTests(unittest.TestCase):
    def test_exact_h3_graph(self):
        spec = first.shot_spec("shot")
        sampling, decoding = graphs(spec, "fixture")
        node = sampling["7"]["inputs"]
        self.assertEqual((node["width"], node["height"], node["length"]), (768,480,22))
        self.assertEqual(decoding["14"]["inputs"]["fps"],24)
        self.assertIn("audio", decoding["14"]["inputs"])
        self.assertTrue(any(n["class_type"]=="H3SaveLatentAV" for n in sampling.values()))

    def test_missing_comfy_does_not_generate(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            with patch.multiple(first, CORE=root, HOME=root, FF=str(root/"ffmpeg.exe")):
                status = first.preflight()
            self.assertFalse(status["ready"])
            self.assertTrue(any(x["label"]=="ComfyUI 主程序" and not x["ok"] for x in status["checks"]))

    def test_requirements_are_derived_from_both_stages(self):
        req = first.model_requirements()
        self.assertEqual(len(req),5)
        self.assertTrue(any("audio_vae" in name for name in req))
        self.assertTrue(any("fl2va" in name for name in req))
