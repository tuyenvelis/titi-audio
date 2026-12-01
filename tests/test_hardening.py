"""Gia cố cho máy 6 GB: tách câu dài, giảm batch khi hết VRAM, thử lại 429 theo retry-after, run.log, kiểm tra trước khi chạy."""
import copy
import io
import shutil
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

import numpy as np

from titi import config as C
from titi import llm
from titi import tts as T
from titi.textnorm import syllables
from titi.util import TitiError

LONG = ("Đêm hôm ấy trời mưa rất to, Lan ôm đứa con nhỏ đứng trước cổng biệt thự nhà họ Trần suốt ba tiếng đồng hồ, "
        "nhưng không một ai trong căn nhà ấy chịu bước ra mở cửa cho cô, kể cả người chồng mà cô đã hết lòng tin tưởng "
        "và yêu thương suốt năm năm qua, vì bà Hồng đã ra lệnh khóa chặt mọi cánh cửa từ chiều "
        "và dặn người làm không được mở cho bất kỳ ai")


class SplitLong(unittest.TestCase):
    def test_80_syllables(self):
        self.assertGreaterEqual(syllables(LONG), 80)
        parts = T.split_for_tts(LONG, 40)
        self.assertGreater(len(parts), 1)
        self.assertTrue(all(syllables(p) <= 40 for p in parts), [syllables(p) for p in parts])
        self.assertEqual(" ".join(parts).split(), LONG.split())            # không mất/thêm chữ
        self.assertTrue(any(p.startswith(("nhưng", "và", "vì")) for p in parts[1:]))   # tách ở liên từ

    def test_short_untouched_and_no_comma(self):
        self.assertEqual(T.split_for_tts("Mẹ ơi, con xin mẹ.", 40), ["Mẹ ơi, con xin mẹ."])
        run_on = " ".join(["một"] * 90)
        parts = T.split_for_tts(run_on, 40)
        self.assertTrue(all(syllables(p) <= 40 for p in parts))
        self.assertEqual(sum(syllables(p) for p in parts), 90)


class OOMEngine:
    """Hết VRAM khi lô > max_ok."""
    sample_rate = 24000

    def __init__(self, max_ok):
        self.max_ok, self.calls = max_ok, []

    def infer_batch(self, texts, v):
        self.calls.append(len(texts))
        if len(texts) > self.max_ok:
            raise RuntimeError("CUDA out of memory. Tried to allocate 512.00 MiB")
        return [np.zeros(10, np.float32) for _ in texts]


class AdaptiveBatch(unittest.TestCase):
    def test_ladder(self):
        eng = OOMEngine(4)
        v = T.Voice("x", "preset:Trúc Ly")
        with mock.patch.object(T, "free_cuda"):
            out, bs = T.infer_adaptive(eng, [f"c{i}" for i in range(10)], v, 16, [16, 8, 4, 1])
        self.assertEqual(len(out), 10)
        self.assertEqual(bs, 4)
        self.assertEqual(eng.calls[:2], [10, 8])                          # 16 (cả 10) → 8 → 4

    def test_gives_up_at_one(self):
        eng = OOMEngine(0)
        with mock.patch.object(T, "free_cuda"), self.assertRaises(TitiError):
            T.infer_adaptive(eng, ["a", "b"], T.Voice("x", "preset:Trúc Ly"), 2, [16, 8, 4, 1])

    def test_other_errors_propagate(self):
        class Bad(OOMEngine):
            def infer_batch(self, texts, v):
                raise RuntimeError("shape mismatch")
        with self.assertRaises(RuntimeError):
            T.infer_adaptive(Bad(9), ["a"], T.Voice("x", "preset:Trúc Ly"), 4, [4, 1])


class Retry429(unittest.TestCase):
    def test_retry_wait(self):
        self.assertEqual(llm.retry_wait(0, "7"), 7.0)
        self.assertEqual(llm.retry_wait(0, "999"), 120.0)
        self.assertEqual([llm.retry_wait(i, None) for i in range(6)], [5, 10, 20, 40, 80, 120])

    def _err(self, code, ra=None):
        h = mock.Mock()
        h.get = lambda k, d=None: ra if k.lower() == "retry-after" else d
        return urllib.error.HTTPError("u", code, "busy", h, io.BytesIO(b'{"error":{"type":"overloaded_error"}}'))

    def test_429_then_ok(self):
        seq = [self._err(429, "3"), self._err(529), mock.MagicMock()]
        seq[2].__enter__.return_value.read.return_value = b'{"ok": 1}'

        def fake_open(req, timeout=0):
            x = seq.pop(0)
            if isinstance(x, Exception):
                raise x
            return x

        with mock.patch.object(llm.urllib.request, "urlopen", fake_open), mock.patch.object(llm.time, "sleep") as sl:
            self.assertEqual(llm._post("http://x", {}, {}), {"ok": 1})
        self.assertEqual([c.args[0] for c in sl.call_args_list], [3.0, 10.0])   # tôn trọng retry-after, rồi tăng dần

    def test_gives_up_after_6(self):
        with mock.patch.object(llm.urllib.request, "urlopen", side_effect=lambda *a, **k: (_ for _ in ()).throw(self._err(429))), \
                mock.patch.object(llm.time, "sleep") as sl:
            with self.assertRaises(llm.LLMQuotaError):
                llm._post("http://x", {}, {})
        self.assertEqual(sl.call_count, 6)


class RunLogPreflight(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        base = C.load()
        pipe = copy.deepcopy(base.pipeline)
        pipe["paths"].update({"stories": str(self.tmp / "stories"), "registry": str(self.tmp / "r.json"), "sfx": str(self.tmp / "sfx"),
                              "visual": str(self.tmp / "vis")})
        self.cfg = C.Config(**{**base.__dict__, "pipeline": pipe})
        from titi.project import Story
        self.st = Story.create(self.cfg, "thử")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_run_log(self):
        from titi.project import run_log
        with run_log(self.st, "voice"):
            pass
        with self.assertRaises(TitiError), run_log(self.st, "audio"):
            raise TitiError("Thư viện chưa có âm cho mã 'lobby'")
        log = self.st.p("run.log").read_text(encoding="utf-8").splitlines()
        self.assertTrue(log[0].endswith("▶ voice"))
        self.assertIn("✔ voice", log[1])
        self.assertIn("✘ audio", log[3])
        self.assertIn("lobby", log[3])

    def test_preflight(self):
        from titi import preflight
        self.st.p("script.txt").write_text("[PART:1]\n[BEAT:1]\n[SCENE:lobby]\n[NL:VỪA]\n[DẪN] Xin chào.\n[SFX:door_knock]\n", encoding="utf-8")
        with mock.patch("titi.comfy.comfy_free", return_value=False), mock.patch("titi.comfy.comfy_alive", return_value=False), \
                mock.patch.object(preflight.shutil, "disk_usage", return_value=mock.Mock(free=4e9)):
            errs, warns = preflight.check(self.cfg, self.st)
        self.assertIn("4.0 GB", "\n".join(errs))       # ổ đĩa = lỗi chặn
        self.assertIn("door_knock", "\n".join(warns))  # SFX thiếu âm = cảnh báo (mix bỏ qua)
        self.assertNotIn("lobby", "\n".join(errs))   # thiếu âm nền theo cảnh chỉ là cảnh báo, không chặn
        self.assertTrue(any("thumbnail" in w for w in warns))   # ComfyUI tắt → thumbnail nền trơn


if __name__ == "__main__":
    unittest.main()
