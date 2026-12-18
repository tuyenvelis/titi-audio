"""ĐỌC THEO KHÚC + SOÁT (chủ kênh 18/12/2026): khúc câu liền nhau ≤ chunk_s, ngắt ở ranh giới câu, mỗi khúc một lượt OmniVoice
mặc định; file khúc nguyên vẹn nối nhau; Whisper soát từng khúc, khúc sai đọc lại ≤ max_retakes lượt; mốc câu là ước."""
import copy
import shutil
import tempfile
import unittest
from contextlib import nullcontext
from pathlib import Path
from unittest import mock

import numpy as np

from titi import audio as A
from titi import config as C
from titi import timeline, tts
from titi import voice_scene as VS
from titi.project import Story
from titi.util import read_json

CFG = C.load()


class SceneRead(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        pipe = copy.deepcopy(CFG.pipeline)
        pipe["paths"].update({"stories": str(self.tmp / "s"), "registry": str(self.tmp / "r.json"), "cache": str(self.tmp / "c")})
        pipe["tts"].update(engine="dummy", raw=True, unit="scene")
        self.cfg = C.Config(**{**CFG.__dict__, "pipeline": pipe})
        self.st = Story.create(self.cfg, "x", practice=True)
        self.st.p("script.txt").write_text("\n".join([
            "[BEAT:1]", "[SCENE:office_open]", "[DẪN] Tôi bước vào văn phòng lúc sáng.", "[NGẮT:2]",
            "[NỮ:Vy|giận] Cô đến muộn rồi đấy nhé", "[AD_BREAK]", "[DẪN] Tôi không trả lời.",
            "[SCENE:villa_living]", "[DẪN] Tối đó mẹ gọi tôi về nhà.", "[NAM:Khang|giận] Em im đi!", ""]), encoding="utf-8")
        self.texts = []
        real = tts.DummyEngine.infer_batch

        def spy(eng, texts, v):
            self.texts += list(texts)
            return real(eng, texts, v)
        self.p = mock.patch.object(tts.DummyEngine, "infer_batch", spy)
        self.p.start()

    def tearDown(self):
        self.p.stop()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def synth(self):
        st = Story(self.cfg, str(self.st.dir))
        with mock.patch.object(st, "require"):
            tts.synth(self.cfg, st)
        return st

    def test_one_call_per_scene_no_cut(self):
        st = self.synth()
        self.assertEqual(self.texts, ["Tôi bước vào văn phòng lúc sáng. Cô đến muộn rồi đấy nhé. Tôi không trả lời.",
                                      "Tối đó mẹ gọi tôi về nhà. Em im đi!"])
        doc = read_json(st.p("voice", "lines.json"))
        self.assertEqual(doc["mode"], "scene")
        self.assertEqual(len(doc["units"]), 2)
        for s in doc["units"]:                                   # file cảnh nguyên vẹn = đúng độ dài tiếng engine đọc
            self.assertAlmostEqual(len(A.load(st.p("voice", s["file"]))) / A.SR, s["duration"], places=2)
        L = doc["lines"]
        self.assertEqual([l["offset"] for l in L if l["scene"] == L[0]["scene"]][0], 0.0)
        for a, b in zip(L, L[1:]):
            if a["file"] == b["file"]:
                self.assertAlmostEqual(a["offset"] + a["duration"], b["offset"], places=3)   # mốc câu liền nhau, phủ kín cảnh
        # đọc lại: cache theo cảnh, không gọi engine
        self.texts.clear()
        self.synth()
        self.assertEqual(self.texts, [])

    def test_timeline_and_mix_use_whole_scene_files(self):
        st = self.synth()
        tl = timeline.build(self.cfg, st)
        doc = read_json(st.p("voice", "lines.json"))
        self.assertEqual([c["file"] for c in tl["clips"]], [s["file"] for s in doc["units"]])
        self.assertGreater(tl["clips"][1]["start"], tl["clips"][0]["end"])      # cảnh sau sau hết cảnh trước
        self.assertEqual(tl["pauses"], [])                                        # [NGẮT] giữa cảnh không chèn lặng
        self.assertEqual(len(tl["ad_breaks"]), 1)
        c0 = tl["clips"][0]
        self.assertTrue(c0["start"] <= tl["ad_breaks"][0] <= c0["end"])          # mốc quảng cáo nằm trong cảnh, không lùi tiếng
        self.assertEqual(len(tl["lines"]), 5)
        self.assertEqual(sorted(l["start"] for l in tl["lines"]), [l["start"] for l in tl["lines"]])

    def test_chunks_break_only_between_lines(self):
        T = {"syllables_per_minute": 240, "omnivoice": {"speed": 1.0}, "chunk_s": 10}
        ms = [{"norm": " ".join(["a"] * 16)} for _ in range(5)]          # mỗi câu 4 s → khúc 2 câu (8 s), câu thứ 3 sang khúc mới
        self.assertEqual([len(c) for c in VS.chunk(ms, T)], [2, 2, 1])
        self.assertEqual([len(c) for c in VS.chunk([{"norm": " ".join(["a"] * 80)}], T)], [1])   # câu dài hơn trần: đứng riêng

    def test_retake_bad_chunk_keeps_best(self):
        """Khúc CER vượt → đọc lại đúng khúc đó; giữ bản CER thấp nhất; hết lượt vẫn vượt → cờ trên mọi câu của khúc."""
        seq = iter([0.5, 0.0, 0.3, 0.4])   # lượt 1: khúc 1 sai, khúc 2 đạt; lượt 2: khúc 1 0,3; lượt 3: 0,4 (tệ hơn → giữ 0,3)

        class FakeChk:
            on = True
            def __init__(self, *a, **k): pass
            def cer(self, wav, text): return next(seq)
            def close(self): pass
        with mock.patch.object(tts, "Checker", FakeChk):
            st = self.synth()
        doc = read_json(st.p("voice", "lines.json"))
        self.assertEqual([u["tries"] for u in doc["units"]], [3, 1])
        self.assertEqual([u["cer"] for u in doc["units"]], [0.3, 0.0])
        self.assertEqual([l["flag"] for l in doc["lines"]], [True, True, True, False, False])
        self.assertEqual(len(self.texts), 4)                               # 2 khúc + 2 lần đọc lại khúc 1
        self.assertEqual(list((st.p("voice", "scenes")).glob("*.try.wav")), [])

    def test_marks_snap_to_quiet(self):
        sr = A.SR
        tone = lambda s: (0.3 * np.sin(np.arange(int(s * sr)) * 2 * np.pi * 200 / sr)).astype(np.float32)
        x = np.concatenate([tone(1.0), np.zeros(int(0.3 * sr), np.float32), tone(1.0)])
        mk = VS.marks(x, ["một hai ba", "bốn năm sáu bảy"])    # ước theo âm tiết rơi vào ~0,99 s → dời về chỗ lặng 1,0–1,3 s
        self.assertTrue(1.0 <= mk[0][1] <= 1.3, mk)
        self.assertEqual(mk[0][0], 0.0)
        self.assertAlmostEqual(mk[-1][1], len(x) / sr, places=2)


if __name__ == "__main__":
    unittest.main()
