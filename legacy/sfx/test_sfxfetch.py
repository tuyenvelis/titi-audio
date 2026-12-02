"""Lọc ứng viên âm (CC0, độ dài, trùng) và nhập từ hàng chờ — không gọi mạng."""
import copy
import shutil
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from titi import audio as A
from titi import config as C
from titi import sfxfetch as F
from titi.util import TitiError, read_json, write_json


def ref(provider, pid, url, **md):
    return SimpleNamespace(provider=provider, provider_id=pid, name=md.pop("name", pid), url=url,
                           download_url=url + "/dl", file_format="mp3", metadata=md)


S = {"env_min_s": 30, "fx_min_s": 0.2, "fx_max_s": 6, "max_file_mb": 200}


class Normalize(unittest.TestCase):
    def test_openverse_freesound_archive(self):
        ov = F.candidate(ref("openverse", "a", "u1", license="cc0", license_url="https://creativecommons.org/publicdomain/zero/1.0/",
                             duration_ms=45000, creator="bob", filesize=3_000_000, title="Lobby"), "hotel lobby")
        self.assertEqual((ov["license"], ov["duration"], ov["creator"], ov["size_mb"], ov["keyword"]), ("cc0", 45.0, "bob", 3.0, "hotel lobby"))
        fs = F.candidate(ref("freesound", "1", "u2", license="http://creativecommons.org/publicdomain/zero/1.0/", duration=3.2, username="amy"))
        self.assertTrue(F.is_cc0(fs))
        self.assertEqual((fs["duration"], fs["creator"]), (3.2, "amy"))
        ar = F.candidate(ref("archive", "x", "u3", licenseurl="http://creativecommons.org/publicdomain/zero/1.0/", item_size=9e9, title="Amb"))
        self.assertTrue(F.is_cc0(ar))
        self.assertIsNone(ar["duration"])                 # Archive không cho độ dài → đo sau khi tải
        self.assertIsNone(ar["size_mb"])                  # item_size là cả bộ sưu tập, không dùng
        by = F.candidate(ref("freesound", "2", "u4", license="http://creativecommons.org/licenses/by/4.0/", duration=2))
        self.assertFalse(F.is_cc0(by))
        nc = F.candidate(ref("openverse", "b", "u5", license="by-nc", license_url="https://creativecommons.org/licenses/by-nc/4.0/"))
        self.assertFalse(F.is_cc0(nc))

    def test_filter(self):
        mk = lambda url, lic="cc0", dur=None, size=None: {"url": url, "download_url": url, "license": lic, "license_url": "",  # noqa: E731
                                                         "duration": dur, "size_mb": size, "provider": "openverse"}
        cands = [mk("a", dur=2), mk("b", dur=12), mk("c", lic="cc-by", dur=3), mk("d", dur=None), mk("a", dur=2.5),
                 mk("e", dur=3, size=500), mk("seen", dur=3)]
        keep, why = F.filter_candidates(cands, "fx", S, {"seen"})   # không còn ENV: chỉ lọc theo độ dài FX
        self.assertEqual([c["url"] for c in keep], ["a", "d"])
        self.assertEqual(why, {"not_cc0": 1, "duration": 1, "too_big": 1, "dup": 2})
        fx = [mk("f1", dur=1.5), mk("f2", dur=8), mk("f3", dur=0.1)]
        self.assertEqual([c["url"] for c in F.filter_candidates(fx, "fx", S, set())[0]], ["f1"])

    def test_selection(self):
        self.assertEqual(F.parse_selection("1,3,5", {1, 2, 3, 4, 5}), [1, 3, 5])
        self.assertEqual(F.parse_selection("2-4 1", {1, 2, 3, 4}), [2, 3, 4, 1])
        with self.assertRaises(TitiError):
            F.parse_selection("9", {1, 2})
        with self.assertRaises(TitiError):
            F.parse_selection("x", {1})


class Accept(unittest.TestCase):
    def setUp(self):
        if not shutil.which("ffmpeg"):
            self.skipTest("thiếu ffmpeg")
        self.tmp = Path(tempfile.mkdtemp())
        base = C.load()
        pipe = copy.deepcopy(base.pipeline)
        pipe["paths"]["sfx"] = str(self.tmp / "sfx")
        self.cfg = C.Config(**{**base.__dict__, "pipeline": pipe})

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_accept_records_license(self):
        code = "envelope_open"
        d = F.inbox(self.cfg, code)
        d.mkdir(parents=True)
        t = np.arange(int(1.2 * A.SR)) / A.SR
        items = []
        for n in (1, 2, 3):
            A.save_wav(d / f"cand_{n:02d}.wav", (0.3 * np.sin(2 * np.pi * (200 + 50 * n) * t) * np.exp(-3 * t)).astype(np.float32))
            items.append({"n": n, "file": f"cand_{n:02d}.wav", "status": "new", "provider": "freesound", "provider_id": str(n),
                          "title": f"env {n}", "url": f"https://freesound.org/s/{n}", "license": "cc0",
                          "license_url": "http://creativecommons.org/publicdomain/zero/1.0/", "creator": "amy", "duration": 1.2})
        write_json(d / "manifest.json", items)
        self.assertEqual(F.accept(self.cfg, code, "1,3"), 2)
        lib = self.cfg.sfx_root / "fx" / code
        src = read_json(lib / "sources.json")
        self.assertEqual(sorted(src), ["envelope_open_01.wav", "envelope_open_02.wav"])
        rec = src["envelope_open_01.wav"]
        self.assertEqual((rec["license"], rec["url"], rec["creator"]), ("cc0", "https://freesound.org/s/1", "amy"))
        self.assertIn("https://freesound.org/s/3", src["envelope_open_02.wav"]["source"])
        st = {x["n"]: x["status"] for x in read_json(d / "manifest.json")}
        self.assertEqual(st, {1: "accepted", 2: "new", 3: "accepted"})
        self.assertFalse((d / "cand_01.wav").exists())
        self.assertIn("https://freesound.org/s/1", F.seen_urls(self.cfg, code))   # không tải lại
        self.assertEqual(F.reject_rest(self.cfg, code), 1)
        with self.assertRaises(TitiError):
            F.accept(self.cfg, code, "2")                                       # đã bỏ


if __name__ == "__main__":
    unittest.main()
