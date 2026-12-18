"""Một giọng narrator (clip giọng mẫu, OmniVoice) + ánh xạ cảm xúc → tín hiệu/tốc độ/độ lớn (không cần GPU)."""
import contextlib
import copy
import io
import shutil
import tempfile
import unittest
from pathlib import Path

import numpy as np

from titi import audio as A
from titi import config as C
from titi.script import parse
from titi.tts import DummyEngine, Voice, VoiceMap, _post, cer_text, check_voice_config, strip_cues, voice_ref
from titi.util import TitiError

SCRIPT = """[PART:1]
[BEAT:1]
[SCENE:villa_living]
[NL:CAO]
[DẪN] Đêm đó mưa rất to.
[NỮ:Lan|khóc] Mẹ ơi, con xin mẹ.
[NỮ:Vy|giận] Chị cút ra khỏi nhà này!
[NỮ:Mai|thì_thầm] Nói khẽ thôi.
[NAM:Khang|giận] Em im đi!
[NAM:Khang|vui] Thật sao?
"""


def cfg_with(voices: dict, tmp: Path | None = None):
    base = C.load()
    pipe = copy.deepcopy(base.pipeline)
    pipe["tts"]["raw"] = False      # các test này kiểm luồng đọc CÓ hậu kỳ (tts.raw tắt); đọc thô có test riêng (RawRead)
    if tmp is not None:
        pipe["paths"]["voices"] = str(tmp)
    return C.Config(channel=base.channel, pipeline=pipe, voices=voices, scenes=base.scenes,
                    lexicon=base.lexicon, banned=base.banned)


def legacy():
    """Config thật nhưng tắt đọc thô — kiểm hậu kỳ cũ (tốc độ / độ lớn / cắt lặng)."""
    base = C.load()
    pipe = copy.deepcopy(base.pipeline)
    pipe["tts"]["raw"] = False
    return C.Config(channel=base.channel, pipeline=pipe, voices=base.voices, scenes=base.scenes,
                    lexicon=base.lexicon, banned=base.banned)


def events():
    sc = parse(SCRIPT)
    assert not sc.errors, sc.errors
    return {(e.key or "DẪN", e.emotion): e for e in sc.events if e.is_speech}


class DefaultConfig(unittest.TestCase):
    def test_single_voice_default(self):
        """12/2026: một giọng narrator (clip giọng mẫu + ref_text) cho mọi tag; 17/12/2026 bỏ VieNeu → không preset, không dự phòng."""
        cfg = C.load()
        for k in ("mode", "slots", "spare_voices", "pitch_variants", "narrator_male", "style_on_clips", "whospeaks"):
            self.assertNotIn(k, cfg.voices)
        self.assertTrue(voice_ref(cfg.voices["narrator"]))
        self.assertFalse(voice_ref(cfg.voices["narrator"]).startswith("preset:"))
        self.assertTrue(cfg.voices["narrator"].get("ref_text"))
        self.assertNotIn("narrator_fallback", cfg.voices)

    def test_every_emotion_has_style(self):
        cfg = C.load()
        st = cfg.voices["emotion_style"]
        for e in cfg.emotions:
            self.assertIn(e, st)
        self.assertAlmostEqual(st["khóc"]["speed"], 0.93, places=2)    # chậm hơn ~7%
        self.assertAlmostEqual(st["sợ"]["speed"], 0.93, places=2)
        self.assertAlmostEqual(st["giận"]["speed"], 1.05, places=2)    # nhanh hơn ~5%
        # chủ kênh 03/12/2026 sau p004: âm lượng KHÔNG theo cảm xúc — gain_db = 0 mọi cảm xúc và câu thoại
        for e, x in st.items():
            self.assertEqual(float(x.get("gain_db", 0)), 0.0, e)
        self.assertEqual(float(cfg.voices["single"]["dialogue"].get("gain_db", 0)), 0.0)
        # chủ kênh 02/12/2026: bỏ thẻ [cười]/[thở dài] khi đọc — cảm xúc qua tốc độ / nghỉ
        self.assertFalse(cfg.voices["single"]["cues"])
        for e, x in st.items():
            self.assertFalse(x.get("cue_start") or x.get("cue_end"), e)
        self.assertGreater(st["khóc"].get("pause_s", 0), 0)


class Mapping(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        (self.tmp / "private").mkdir()
        A.save_wav(self.tmp / "private" / "narrator_ref.wav", np.zeros(4800, np.float32))
        self.clip = str(self.tmp / "private" / "narrator_ref.wav")
        self.voices = {
            "emotions": ["bình_thường", "giận", "khóc", "thì_thầm", "vui"],
            "narrator": {"voice": "private/narrator_ref.wav", "ref_text": "Lời mẫu."},
            "single": {"style_scale": 1.0, "cues": True},       # thử cơ chế; cấu hình thật tắt (voices.yaml)
            "emotion_style": {
                "bình_thường": {"speed": 1.0, "gain_db": 0},
                "giận": {"speed": 1.05, "gain_db": 1.5},
                "khóc": {"speed": 0.93, "gain_db": -1, "cue_start": "[thở dài]", "cue_every": 1},
                "thì_thầm": {"speed": 0.96, "gain_db": -7},
                "vui": {"speed": 1.03, "cue_end": "[cười]", "cue_every": 1},
            },
        }

    def vm(self, voices=None, tmp=None):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            vm = VoiceMap(cfg_with(voices or self.voices, tmp or self.tmp))
        return vm, out.getvalue()

    def test_every_tag_one_voice(self):
        (vm, log), ev = self.vm(), events()
        self.assertEqual({vm.for_event(e).ref for e in ev.values()}, {self.clip})   # không cần bible
        self.assertEqual(log, "")

    def test_emotion_style(self):
        (vm, _), ev = self.vm(), events()
        cry = vm.for_event(ev[("Lan", "khóc")])
        self.assertEqual((cry.speed, cry.gain_db), (0.93, -1.0))
        self.assertEqual(cry.text_for_engine("Mẹ ơi."), "[thở dài] Mẹ ơi.")
        angry = vm.for_event(ev[("Khang", "giận")])
        self.assertEqual((angry.speed, angry.gain_db), (1.05, 1.5))
        self.assertEqual(angry.text_for_engine("Em im đi!"), "Em im đi!")
        happy = vm.for_event(ev[("Khang", "vui")])
        self.assertEqual(happy.text_for_engine("Thật sao?"), "Thật sao? [cười]")
        whisper = vm.for_event(ev[("Mai", "thì_thầm")])
        self.assertLess(whisper.gain_db, angry.gain_db)
        nar = vm.for_event(ev[("DẪN", "bình_thường")])
        self.assertEqual((nar.ref, nar.speed, nar.gain_db, nar.cue_start), (self.clip, 1.0, 0.0, ""))

    def test_cue_every_is_stable_and_sparse(self):
        v = Voice("narrator#0:khóc", "mau.wav", cue_start="[thở dài]", cue_every=3)
        texts = [f"Câu số {i} của cô ấy." for i in range(60)]
        got = [v.text_for_engine(t) for t in texts]
        self.assertEqual(got, [v.text_for_engine(t) for t in texts])   # ổn định → cache giữ được
        n = sum(g.startswith("[thở dài]") for g in got)
        self.assertTrue(5 <= n <= 40, n)
        self.assertEqual(v.text_for_engine("Một câu.", force_cue=True), "[thở dài] Một câu.")
        self.assertEqual(strip_cues("[thở dài] Mẹ ơi [cười]."), "Mẹ ơi .")

    def test_clone_clip_used_when_readable(self):
        (vm, log), ev = self.vm(), events()
        self.assertEqual(log, "")
        self.assertEqual({Path(vm.for_event(e).ref) for e in ev.values()}, {Path(self.clip)})
        self.assertEqual([x for x in check_voice_config(cfg_with(self.voices, self.tmp)) if not x[1]], [])

    def test_missing_or_broken_clip_is_error(self):
        """Bỏ VieNeu → không còn giọng dự phòng preset: clip thiếu / hỏng là lỗi (không đọc bằng giọng khác)."""
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)

        def broken():
            (tmp / "private").mkdir()
            (tmp / "private" / "narrator_ref.wav").write_bytes(b"hong")

        for setup, why in ((lambda: None, "không thấy file"), (broken, "không phải file WAV")):
            setup()
            with self.assertRaises(TitiError) as cm:
                self.vm(self.voices, tmp)
            self.assertIn(why, str(cm.exception))
            bad = [x for x in check_voice_config(cfg_with(self.voices, tmp)) if not x[1]]
            self.assertEqual([x[0] for x in bad], ["giọng narrator: private/narrator_ref.wav"])

    def test_doctor_flags_missing_ref_text_and_style(self):
        v = copy.deepcopy(self.voices)
        v["narrator"].pop("ref_text")
        self.assertIn("ref_text của giọng narrator", {x[0] for x in check_voice_config(cfg_with(v, self.tmp)) if not x[1]})
        v["emotion_style"].pop("giận")
        self.assertIn("emotion_style: giận", {x[0] for x in check_voice_config(cfg_with(v, self.tmp)) if not x[1]})


class AsrCompare(unittest.TestCase):
    def test_brand_and_northern_initials(self):
        cfg = C.load()
        T = cfg.pipeline["tts"]
        al, fold = T["asr_aliases"], [tuple(x) for x in T["asr_fold_initials"]]
        exp = "Đây là Ti Ti Audio, truyện số một."
        got = " Đây là TT Audio, chuyện số 1."
        self.assertGreater(cer_text(exp, got), T["max_cer"])            # không quy đồng → gắn cờ oan
        self.assertEqual(cer_text(exp, got, al, fold), 0.0)
        self.assertEqual(cer_text("Rồi anh sẽ giận", "dồi anh xẽ dận", al, fold), 0.0)
        self.assertEqual(cer_text("[thở dài] Mẹ ơi.", "Mẹ ơi", al, fold), 0.0)   # tín hiệu không tính
        self.assertGreater(cer_text("Con xin mẹ đừng đuổi con đi", "Con xin mẹ", al, fold), 0.3)  # đọc thiếu vẫn bắt


class PostProcess(unittest.TestCase):
    def test_speed_and_gain(self):
        if not shutil.which("ffmpeg"):
            self.skipTest("thiếu ffmpeg")
        cfg = legacy()
        eng = DummyEngine()
        tmp = Path(tempfile.mkdtemp())
        try:
            base = Voice("x", "preset:Trúc Ly")
            a = eng.infer_batch(["[thở dài] một hai ba bốn năm sáu bảy tám"], base)[0]
            self.assertAlmostEqual(len(a) / eng.sample_rate, 8 * 0.26, places=2)   # tín hiệu không tính âm tiết
            out = {}
            for k, v in {"n": base, "slow": Voice("x", "preset:Trúc Ly", speed=0.93), "fast": Voice("x", "preset:Trúc Ly", speed=1.05),
                         "soft": Voice("x", "preset:Trúc Ly", gain_db=-7), "pitch": Voice("x", "preset:Trúc Ly", pitch=0.94, speed=0.93)}.items():
                f = tmp / f"{k}.wav"
                _post(cfg, a, eng.sample_rate, v, f)
                out[k] = A.load(f)
            dn = len(out["n"]) / A.SR
            self.assertAlmostEqual(len(out["slow"]) / A.SR / dn, 1 / 0.93, delta=0.03)
            self.assertAlmostEqual(len(out["fast"]) / A.SR / dn, 1 / 1.05, delta=0.03)
            self.assertAlmostEqual(len(out["pitch"]) / A.SR / dn, 1 / 0.93, delta=0.03)
            diff = A.db(A.rms_active(out["soft"])) - A.db(A.rms_active(out["n"]))
            self.assertAlmostEqual(diff, -7, delta=1.0)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()


class RawRead(unittest.TestCase):
    """ĐỌC THÔ (chủ kênh 18/12/2026): OmniVoice mặc định + giọng mẫu, không can thiệp — câu nào cũng giọng trung tính, hậu kỳ
    chỉ đổi sang 48 kHz mono (không cắt lặng, không chuẩn mức, không fade)."""

    def test_config_raw_on_and_neutral_voice(self):
        cfg = C.load()
        self.assertTrue(cfg.pipeline["tts"].get("raw"))
        vm = VoiceMap(cfg)
        for e in events().values():
            v = vm.for_event(e)
            self.assertEqual((v.pitch, v.speed, v.gain_db, v.pause_s, v.cue_start, v.cue_end), (1.0, 1.0, 0.0, 0.0, "", ""))

    def test_post_keeps_audio(self):
        cfg = C.load()
        sr = A.SR
        a = np.concatenate([np.zeros(sr // 2), 0.05 * np.sin(np.arange(sr) * 2 * np.pi * 220 / sr), np.zeros(sr // 2)]).astype(np.float32)
        with tempfile.TemporaryDirectory() as td:
            f = Path(td) / "x.wav"
            _post(cfg, a, sr, Voice("n", "r", 1.0, 1.0, 0.0, "", "", 1, 0.0), f)
            y = A.load(f, sr, 1)
        self.assertEqual(len(y), len(a))                         # không cắt lặng đầu/cuối
        self.assertAlmostEqual(float(np.abs(y).max()), 0.05, places=2)   # không chuẩn mức
