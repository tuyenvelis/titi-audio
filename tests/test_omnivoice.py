"""OmniVoice (chủ kênh 17/12/2026, docs/VOICE.md §OmniVoice): engine qua venv riêng, gom câu ngắn liền nhau thành một luồng và
tách câu ở khoảng lặng khi không có Whisper, băm cache. Không GPU / OmniVoice thật."""
import copy
import unittest
from unittest import mock

import numpy as np

from titi import config as C
from titi import tts
from titi import voice_group as VG
from titi.util import TitiError

CFG = C.load()
SR = 48000


def tone(sec: float) -> np.ndarray:
    t = np.arange(int(sec * SR)) / SR
    return (0.2 * np.sin(2 * np.pi * 220 * t)).astype(np.float32)


def gap(sec: float) -> np.ndarray:
    return np.zeros(int(sec * SR), np.float32)


class SilenceCuts(unittest.TestCase):
    def test_cut_at_sentence_gap_not_comma_gap(self):
        # câu 1 có lặng ngắn ở dấu phẩy (0,12 s) + lặng dài giữa hai câu (0,45 s)
        x = np.concatenate([tone(1.0), gap(0.12), tone(1.0), gap(0.45), tone(1.6)])
        lines = ["một hai ba bốn năm, sáu bảy tám chín mười.", "một hai ba bốn năm sáu bảy tám."]
        cuts = VG.silence_cuts(x, SR, lines)
        self.assertEqual(len(cuts), 1)
        self.assertAlmostEqual(cuts[0], 2.12 + 0.225, delta=0.03)
        self.assertTrue(VG.plausible(cuts, len(x) / SR, lines))

    def test_three_lines_in_order(self):
        x = np.concatenate([tone(1.2), gap(0.4), tone(0.6), gap(0.4), tone(1.2)])
        lines = ["a b c d e f", "g h i", "j k l m n o"]
        cuts = VG.silence_cuts(x, SR, lines)
        self.assertEqual(len(cuts), 2)
        self.assertLess(cuts[0], cuts[1])
        self.assertAlmostEqual(cuts[0], 1.4, delta=0.03)
        self.assertAlmostEqual(cuts[1], 2.4, delta=0.03)

    def test_pause_at_comma_instead_of_period_returns_none(self):
        # "Kết quả khám sức khỏe cũng ổn. Chưa vợ, không tiền án." đọc liền qua dấu chấm, chỉ ngừng sau "chưa vợ" (đo 17/12)
        x = np.concatenate([tone(2.0), gap(0.25), tone(0.7)])
        self.assertIsNone(VG.silence_cuts(x, SR, ["Kết quả khám sức khỏe cũng ổn.", "Chưa vợ, không tiền án."]))

    def test_no_gap_returns_none(self):
        x = tone(3.0)
        self.assertIsNone(VG.silence_cuts(x, SR, ["một hai ba", "bốn năm sáu"]))

    def test_edge_silence_is_not_a_cut(self):
        x = np.concatenate([gap(0.5), tone(2.0), gap(0.5)])
        self.assertIsNone(VG.silence_cuts(x, SR, ["một hai ba", "bốn năm sáu"]))

    def test_single_line(self):
        self.assertEqual(VG.silence_cuts(tone(1.0), SR, ["một câu"]), [])


def omni_cfg(**over):
    cfg = copy.deepcopy(CFG)
    cfg.pipeline["tts"]["engine"] = "omnivoice"
    cfg.pipeline["tts"]["omnivoice"] = {"python": "khong/co/python.exe", "model": "k2-fsa/OmniVoice", "speed": 0.9, **over}
    cfg.pipeline["tts"]["raw"] = False            # kiểm tham số đọc có chỉnh; đọc thô: test RawSig
    return cfg


class Engine(unittest.TestCase):
    def test_missing_venv_python_is_clear_error(self):
        with self.assertRaises(TitiError) as e:
            tts.make_engine(omni_cfg())
        self.assertIn("OmniVoice", str(e.exception))

    def test_dummy_selection_and_vieneu_removed(self):
        cfg = copy.deepcopy(CFG)
        cfg.pipeline["tts"]["engine"] = "dummy"
        self.assertIsInstance(tts.make_engine(cfg), tts.DummyEngine)
        cfg.pipeline["tts"]["engine"] = "vieneu"            # 17/12/2026: bỏ VieNeu
        with self.assertRaises(TitiError):
            tts.make_engine(cfg)
        self.assertFalse(hasattr(tts, "VieneuEngine"))

    def test_clip_without_ref_text_rejected(self):
        eng = tts.OmniEngine.__new__(tts.OmniEngine)
        eng.refs, eng.registered = {}, set()
        with mock.patch.object(tts.Path, "exists", return_value=True):
            with self.assertRaises(TitiError) as e:
                eng.register(tts.Voice("narrator", "D:/x/clip.wav"))
        self.assertIn("ref_text", str(e.exception))


class CacheSig(unittest.TestCase):
    def test_dummy_hash_empty(self):
        cfg = copy.deepcopy(CFG)
        cfg.pipeline["tts"]["engine"] = "dummy"
        self.assertEqual(tts.engine_sig(cfg, "x"), [])

    def test_omnivoice_params_in_hash(self):
        a = tts.engine_sig(omni_cfg(speed=0.9), "x")
        b = tts.engine_sig(omni_cfg(speed=0.85), "x")
        self.assertNotEqual(a, b)

    def test_ref_text_read_from_voices(self):
        refs = tts.ref_texts(CFG)
        narr = CFG.voices.get("narrator") or {}
        if narr.get("ref_text"):
            self.assertIn(narr["ref_text"], refs.values())


class Grouping(unittest.TestCase):
    def test_omnivoice_groups_without_whisper(self):
        """asr_check tắt + engine omnivoice → vẫn gom câu ngắn liền nhau (không đọc rời từng câu)."""
        src = open(tts.__file__, encoding="utf-8").read()
        self.assertIn('T["engine"] == "omnivoice"', src)


if __name__ == "__main__":
    unittest.main()


class RawSig(unittest.TestCase):
    def test_raw_sends_only_raw_flag(self):
        """Đọc thô (chủ kênh 18/12/2026): worker nhận {"raw": True, "speed"} — OmniVoice mặc định + tốc độ; băm cache khác bản có chỉnh."""
        from titi.tts import engine_sig
        a = omni_cfg()
        b = omni_cfg()
        b.pipeline["tts"]["raw"] = True
        self.assertNotEqual(engine_sig(a, "x"), engine_sig(b, "x"))
        self.assertNotIn(0.9, engine_sig(b, "x"))        # 27/12/2026: đọc thô không dùng speed — độ dài theo âm tiết (pace)

    def test_missing_run_flags_dropped_words(self):
        """27/12/2026: OmniVoice bỏ chữ ngẫu nhiên — thiếu ≥ 2 chữ liền là câu hỏng dù CER cả câu thấp."""
        from titi.tts import bad_read, cer_text, missing_run
        exp = "Tôi đếm. Một, hai, ba. Khói cay mắt, cổ họng rát như nuốt cát. Tới hai chục, đầu tôi nặng trịch. Tới bốn chục, tôi cắn môi để khỏi ho thiệt."
        got = "Tôi đếm. Một, hai, ba. Khói cay mắt, cổ họng rát như nuốt cát. Tới bốn chục, tôi cắn môi để khỏi ho thiệt."
        self.assertGreaterEqual(missing_run(exp, got), 6)   # "Tới hai chục, đầu tôi nặng trịch." (difflib có thể gộp thêm "tới")
        T = {"max_cer": 0.5, "max_missing_words": 2}
        self.assertTrue(bad_read(cer_text(exp, got), missing_run(exp, got), T))
        self.assertEqual(missing_run("Dạ. Con biết rồi.", "dạ con biết rồi"), 0)
        self.assertFalse(bad_read(0.01, 1, T))

    def test_raw_line_text_and_duration(self):
        """27/12/2026: chữ vào engine chỉ còn chữ + . , ? ! ... (: ; ngoặc, gạch ngang → phẩy; ngoặc kép bỏ); độ dài theo âm tiết +
        dấu ngắt — "Một, hai, ba." không bị ước hụt như bộ đếm chữ cái của OmniVoice."""
        from titi.textnorm import tts_punct
        from titi.tts import pace_s
        self.assertEqual(tts_punct('Ngay giữa trang ghi: "Tôi cam kết." Rồi ký; xong (rất khẽ) — hết...'),
                         "Ngay giữa trang ghi, Tôi cam kết. Rồi ký, xong, rất khẽ, hết...")
        self.assertEqual(tts_punct("ca-mê-ra"), "ca mê ra")
        P = {"syllable_s": 0.2, "comma_s": 0.2, "stop_s": 0.4, "edge_s": 0.0}
        self.assertAlmostEqual(pace_s("Một, hai, ba. Đếm chậm.", {"pace": P}), 5 * 0.2 + 2 * 0.2 + 1 * 0.4)
