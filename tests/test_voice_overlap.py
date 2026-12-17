"""Giọng đọc chồng (chủ kênh 05/12/2026): engine nạp MỘT lần, đọc theo lô; Whisper CPU kiểm lô vừa đọc ở luồng riêng; câu nghi
sai gom lại đọc lại theo lô, tối đa `max_retakes` vòng. Không GPU / Whisper thật."""
from __future__ import annotations

import copy
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from titi import config as C
from titi import tts

CFG = C.load()


class Eng(tts.DummyEngine):
    loads = 0

    def __init__(self):
        super().__init__()
        Eng.loads += 1
        self.calls = []

    def infer_batch(self, texts, voice):
        self.calls.append(len(texts))
        return super().infer_batch(texts, voice)


class Chk:
    """Whisper giả: câu chứa 'khó' sai ở lần đọc đầu, đúng từ lần hai; câu chứa 'mãi' sai mãi."""
    on = True

    def __init__(self, cfg, lex=None):
        self.seen = {}

    def cer(self, wav, text):
        n = self.seen[text] = self.seen.get(text, 0) + 1
        if "mãi" in text:
            return 0.5
        return 0.5 if ("khó" in text and n == 1) else 0.0

    def close(self):
        pass


def jobs(texts):
    v = tts.Voice("narrator#0:bình_thường", "mau.wav")
    return [{"hash": f"h{k}", "text": t, "norm": t, "say": t, "parts": [t], "voice": v, "lineno": k} for k, t in enumerate(texts)]


class Overlap(unittest.TestCase):
    def setUp(self):
        self.cfg = copy.deepcopy(CFG)
        T = self.cfg.pipeline["tts"]
        T.update(engine="omnivoice", asr_check=True, asr_device="cpu", max_retakes=2, batch_size=4, max_cer=0.12, overlap=True)
        self.d = Path(tempfile.mkdtemp())
        Eng.loads = 0

    def run_(self, texts, over=False):
        js = jobs(texts)
        made = []

        def mk(cfg):
            made.append(Eng())
            return made[-1]

        class Peak:     # nvidia-smi giả
            def __init__(self, cap, on=True):
                self.peak, self.over = (6100 if over else 3400), __import__("threading").Event()
                if over:
                    self.over.set()

            def __enter__(self):
                return self

            def __exit__(self, *a):
                pass
        with mock.patch.object(tts, "make_engine", side_effect=mk), mock.patch.object(tts, "Checker", Chk), \
             mock.patch.object(tts, "_VramPeak", Peak), \
             mock.patch.object(tts, "_post", side_effect=lambda cfg, a, sr, v, out: tts.A.save_wav(out, a, sr)):
            res = tts._all_rounds(self.cfg, js, [], self.d)
        return js, res, made

    def test_one_load_batches_and_retake_by_batch(self):
        texts = [f"câu số {k}" for k in range(9)] + ["câu khó đọc", "câu khó nữa"]
        js, res, made = self.run_(texts)
        self.assertEqual(len(made), 1)                         # nạp engine một lần cho cả bước (cả vòng đọc lại)
        self.assertEqual(made[0].calls, [4, 4, 3, 2])          # lô 4 · vòng 2 đọc lại 2 câu khó trong MỘT lô
        self.assertEqual(res["h9"]["cer"], 0.0)
        m = res["_meta"]                                       # số đo ghi vào lines.json để so giữa các truyện
        self.assertEqual((m["overlap"], m["retake_lines"], m["peak_vram_mib"]), (True, 2, 3400))

    def test_vram_over_cap_turns_overlap_off(self):
        """VRAM đỉnh > tts.overlap_max_vram_mib (5,9 GB) → tắt đọc chồng cho truyện, đọc lại tuần tự, ghi lý do (06/12/2026)."""
        self.cfg.pipeline["tts"]["overlap_max_vram_mib"] = 5900
        js, res, made = self.run_(["câu một", "câu hai"], over=True)
        m = res["_meta"]
        self.assertFalse(m["overlap"])
        self.assertIn("5900", m["overlap_off"])
        self.assertEqual({res["h0"]["cer"], res["h1"]["cer"]}, {0.0})   # vẫn đọc xong đủ câu (tuần tự)

    def test_gpu_crash_reruns_without_overlap(self):
        import pickle
        cfg = copy.deepcopy(self.cfg)
        cfg.pipeline["tts"]["subprocess"] = True
        seen = []

        def run(argv, cwd=None):
            job = pickle.loads(Path(argv[-2]).read_bytes())
            seen.append(job["no_overlap"])
            if len(seen) == 1:
                return mock.Mock(returncode=0xC0000409)
            Path(argv[-1]).write_bytes(pickle.dumps({"h0": {"cer": 0.0}, "_meta": {"overlap": False, "overlap_off": job["no_overlap"]}}))
            return mock.Mock(returncode=0)
        with mock.patch("subprocess.run", side_effect=run):
            res = tts._gpu_rounds(cfg, jobs(["câu một"]), self.d)
        self.assertEqual(seen[0], "")
        self.assertIn("lỗi GPU", seen[1])
        self.assertIn("lỗi GPU", res["_meta"]["overlap_off"])

    def test_max_two_rounds(self):
        js, res, made = self.run_(["câu đọc sai mãi", "câu ổn"])
        self.assertEqual(made[0].calls, [2, 1])                # vòng 1 + đúng 1 vòng đọc lại (max_retakes 2)
        self.assertEqual(res["h0"]["cer"], 0.5)


class ReuseUnchanged(unittest.TestCase):
    def test_only_changed_line_read(self):
        import numpy as np
        d = Path(tempfile.mkdtemp())
        v = tts.Voice("narrator#0:bình_thường", "mau.wav")
        old = [{"file": f"lines/o{k}.wav", "say": t, "ref": v.ref, "pitch": v.pitch, "speed": v.speed, "gain_db": v.gain_db,
                "mode": "group", "joined": True, "cer": 0.0} for k, t in enumerate(["một", "hai", "ba"])]
        for k in range(3):
            tts.A.save_wav(d / f"o{k}.wav", np.zeros(4800, np.float32))
        ms = [{"hash": f"n{k}", "say": t, "voice": v} for k, t in enumerate(["một", "HAI ĐỔI", "ba"])]
        groups = [{"members": ms}]
        self.assertEqual(tts.reuse_unchanged(groups, old, d), 2)
        self.assertEqual(groups, [])                                  # không đọc lại cả đoạn
        self.assertTrue((d / "n0.wav").exists() and (d / "n2.wav").exists() and not (d / "n1.wav").exists())
        self.assertFalse(ms[0]["joined"])                             # câu sau đọc riêng → không nối liền
        self.assertEqual(ms[1]["mode"], "single")


if __name__ == "__main__":
    unittest.main()
