"""SFX hành động (docs/SFX.md): kẹp đỉnh SFX, chọn biến thể xoay vòng tất định, không lặp quá N lần/truyện.
Không còn âm nền (ENV) ở mọi ngữ cảnh."""
import copy
import shutil
import tempfile
import unittest
from pathlib import Path

import numpy as np

from titi import audio as A
from titi import config as C
from titi import mix as MX
from titi import sfxlib

SR = A.SR
BASE = C.load()


class SfxPeak(unittest.TestCase):
    def test_sfx_peak(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "hit.wav"
            t = np.arange(int(0.5 * SR)) / SR
            A.save_wav(f, (0.9 * np.sin(2 * np.pi * 800 * t) * np.exp(-30 * t)).astype(np.float32))
            m = MX.settings(BASE)
            c = MX.sfx_clip(str(f), -20 + float(m["sfx_rel_db"]) + 20, float(m["sfx_peak_db"]), 100, 2.0, 0.005, 0.15)
            self.assertLessEqual(A.db(float(np.abs(c).max())), float(m["sfx_peak_db"]) + 0.05)


class Variants(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        pipe = copy.deepcopy(BASE.pipeline)
        pipe["paths"].update({"stories": str(self.tmp / "stories"), "sfx": str(self.tmp / "sfx")})
        self.cfg = C.Config(**{**BASE.__dict__, "pipeline": pipe})

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_rotation_cap_deterministic(self):
        self.cfg.pipeline["rules"]["sfx_max_repeat_per_story"] = 2
        t = np.arange(int(0.3 * SR)) / SR
        d = sfxlib.code_dir(self.cfg, "door_knock")
        d.mkdir(parents=True, exist_ok=True)
        for k in range(3):
            A.save_wav(d / f"door_knock_{k + 1:02d}.wav", (0.3 * np.sin(2 * np.pi * 500 * t)).astype(np.float32))
        p = sfxlib.Picker(self.cfg, "007-x")
        got = [p.pick("door_knock") for _ in range(7)]
        names = [g.name for g in got[:6]]
        self.assertIsNone(got[6])                                      # 3 biến thể × N=2 → lần 7 bị bỏ
        self.assertTrue(all(names.count(n) == 2 for n in set(names)))
        self.assertEqual(len(set(names[:3])), 3)                       # dùng hết mới lặp
        self.assertTrue(all(a != b for a, b in zip(names, names[1:])))  # không lặp liền
        q = sfxlib.Picker(self.cfg, "007-x")
        self.assertEqual([q.pick("door_knock").name for _ in range(6)], names)   # tất định theo truyện


if __name__ == "__main__":
    unittest.main()
