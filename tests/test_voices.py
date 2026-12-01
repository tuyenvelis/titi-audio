"""Giọng preset mặc định + ánh xạ cảm xúc → tín hiệu/tốc độ/độ lớn (không cần GPU)."""
import copy
import shutil
import tempfile
import unittest
from pathlib import Path

import numpy as np

from titi import audio as A
from titi import config as C
from titi.script import parse
from titi.tts import (DummyEngine, Voice, VoiceMap, _post, cer_text, check_voice_config, optional_clips, slot_spec,
                      strip_cues)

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
BIBLE = {"characters": [{"key": "Lan", "voice": "NỮ_trẻ"}, {"key": "Vy", "voice": "NỮ_trẻ"},
                        {"key": "Mai", "voice": "NỮ_trẻ"}, {"key": "Khang", "voice": "NAM_trẻ"}]}
CATALOG = {"Trúc Ly": {"gender": "female"}, "Đoan Trang": {"gender": "female"}, "Hải Đăng": {"gender": "male"}}


def cfg_with(voices: dict, tmp: Path | None = None):
    base = C.load()
    pipe = copy.deepcopy(base.pipeline)
    if tmp is not None:
        pipe["paths"]["voices"] = str(tmp)
    return C.Config(channel=base.channel, pipeline=pipe, voices=voices, scenes=base.scenes, characters=base.characters,
                    sfx=base.sfx, lexicon=base.lexicon, banned=base.banned)


def events():
    sc = parse(SCRIPT)
    assert not sc.errors, sc.errors
    return {(e.key or "DẪN", e.emotion): e for e in sc.events if e.is_speech}


class DefaultConfig(unittest.TestCase):
    def test_single_voice_default(self):
        """12/2026: một giọng narrator (clone hoặc preset) cho mọi tag; không còn slot theo nhân vật."""
        cfg = C.load()
        self.assertEqual(cfg.voices["mode"], "single")
        self.assertFalse(cfg.voices.get("slots"))
        self.assertEqual(len(slot_spec(cfg.voices["narrator"])["voices"]), 1)
        self.assertTrue(slot_spec(cfg.voices["narrator_fallback"])["voices"][0].startswith("preset:"))   # đường lui

    def test_every_emotion_has_style(self):
        cfg = C.load()
        st = cfg.voices["emotion_style"]
        for e in cfg.emotions:
            self.assertIn(e, st)
        self.assertAlmostEqual(st["khóc"]["speed"], 0.93, places=2)    # chậm hơn ~7%
        self.assertAlmostEqual(st["sợ"]["speed"], 0.93, places=2)
        self.assertAlmostEqual(st["giận"]["speed"], 1.05, places=2)    # nhanh hơn ~5%
        self.assertLess(st["thì_thầm"]["gain_db"], -3)                 # thì thầm nhỏ hơn
        self.assertIn("[thở dài]", st["khóc"].get("cue_start", "") + st["khóc"].get("cue_end", ""))
        self.assertIn("[cười]", st["vui"].get("cue_start", "") + st["vui"].get("cue_end", ""))

    def test_doctor_passes_with_catalog(self):
        cfg = C.load()
        from titi.tts import preset_catalog
        cat = preset_catalog()
        if not cat:
            self.skipTest("chưa cài vieneu")
        bad = [x for x in check_voice_config(cfg, cat) if not x[1]]
        self.assertEqual(bad, [])


class Mapping(unittest.TestCase):
    def setUp(self):
        self.voices = {
            "emotions": ["bình_thường", "giận", "khóc", "thì_thầm", "vui"],
            "narrator": {"voice": "preset:Ngọc Huyền"},
            "slots": {"NỮ_trẻ": {"voice": ["preset:Trúc Ly", "preset:Đoan Trang"]}, "NAM_trẻ": {"voice": "preset:Hải Đăng"}},
            "pitch_variants": [1.0, 0.94],
            "emotion_style": {
                "bình_thường": {"speed": 1.0, "gain_db": 0},
                "giận": {"speed": 1.05, "gain_db": 1.5},
                "khóc": {"speed": 0.93, "gain_db": -1, "cue_start": "[thở dài]", "cue_every": 1},
                "thì_thầm": {"speed": 0.96, "gain_db": -7},
                "vui": {"speed": 1.03, "cue_end": "[cười]", "cue_every": 1},
            },
        }

    def vm(self, voices=None, tmp=None):
        cfg = cfg_with(voices or self.voices, tmp)
        sc = parse(SCRIPT)
        return VoiceMap(cfg, BIBLE, sc.events)

    def test_slot_voices_rotate_then_pitch(self):
        vm, ev = self.vm(), events()
        lan, vy, mai = (vm.for_event(ev[k]) for k in (("Lan", "khóc"), ("Vy", "giận"), ("Mai", "thì_thầm")))
        self.assertEqual(lan.ref, "preset:Trúc Ly")
        self.assertEqual(vy.ref, "preset:Đoan Trang")          # nhân vật thứ 2 cùng slot → giọng thứ 2
        self.assertEqual((lan.pitch, vy.pitch), (1.0, 1.0))
        self.assertEqual(mai.ref, "preset:Trúc Ly")             # hết danh sách → quay vòng + đổi cao độ
        self.assertAlmostEqual(mai.pitch, 0.94)

    def test_emotion_style(self):
        vm, ev = self.vm(), events()
        cry = vm.for_event(ev[("Lan", "khóc")])
        self.assertEqual((cry.speed, cry.gain_db), (0.93, -1.0))
        self.assertEqual(cry.text_for_engine("Mẹ ơi."), "[thở dài] Mẹ ơi.")
        angry = vm.for_event(ev[("Khang", "giận")])
        self.assertEqual((angry.ref, angry.speed, angry.gain_db), ("preset:Hải Đăng", 1.05, 1.5))
        self.assertEqual(angry.text_for_engine("Em im đi!"), "Em im đi!")
        happy = vm.for_event(ev[("Khang", "vui")])
        self.assertEqual(happy.text_for_engine("Thật sao?"), "Thật sao? [cười]")
        whisper = vm.for_event(ev[("Mai", "thì_thầm")])
        self.assertLess(whisper.gain_db, angry.gain_db)
        nar = vm.for_event(ev[("DẪN", "bình_thường")])
        self.assertEqual((nar.ref, nar.speed, nar.gain_db, nar.cue_start), ("preset:Ngọc Huyền", 1.0, 0.0, ""))

    def test_cue_every_is_stable_and_sparse(self):
        v = Voice("NỮ_trẻ#0:khóc", "preset:Trúc Ly", cue_start="[thở dài]", cue_every=3)
        texts = [f"Câu số {i} của cô ấy." for i in range(60)]
        got = [v.text_for_engine(t) for t in texts]
        self.assertEqual(got, [v.text_for_engine(t) for t in texts])   # ổn định → cache giữ được
        n = sum(g.startswith("[thở dài]") for g in got)
        self.assertTrue(5 <= n <= 40, n)
        self.assertEqual(v.text_for_engine("Một câu.", force_cue=True), "[thở dài] Một câu.")
        self.assertEqual(strip_cues("[thở dài] Mẹ ơi [cười]."), "Mẹ ơi .")

    def test_optional_clip_used_only_when_file_exists(self):
        tmp = Path(tempfile.mkdtemp())
        try:
            v = copy.deepcopy(self.voices)
            v["slots"]["NỮ_trẻ"]["clips"] = {"khóc": "nu_tre/khoc.wav", "giận": "nu_tre/gian.wav"}
            vm, ev = self.vm(v, tmp), events()
            self.assertEqual(vm.for_event(ev[("Lan", "khóc")]).ref, "preset:Trúc Ly")   # chưa có file → preset
            (tmp / "nu_tre").mkdir()
            (tmp / "nu_tre" / "khoc.wav").write_bytes(b"RIFF")
            cry = vm.for_event(ev[("Lan", "khóc")])
            self.assertEqual(Path(cry.ref), tmp / "nu_tre" / "khoc.wav")
            self.assertEqual((cry.speed, cry.cue_start, cry.gain_db), (1.0, "", -1.0))   # clip: chỉ áp gain
            self.assertEqual(vm.for_event(ev[("Vy", "giận")]).ref, "preset:Đoan Trang")  # clip chỉ cho nhân vật đầu
            cfg = cfg_with(v, tmp)
            self.assertEqual(sorted(optional_clips(cfg)), [("NỮ_trẻ", "giận", False), ("NỮ_trẻ", "khóc", True)])
            self.assertEqual([x for x in check_voice_config(cfg, CATALOG | {"Ngọc Huyền": {"gender": "female"}}) if not x[1]], [])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_legacy_format_still_works(self):
        v = copy.deepcopy(self.voices)
        v["narrator"] = {"bình_thường": "preset:Ngọc Huyền"}
        v["slots"]["NAM_trẻ"] = {"bình_thường": "preset:Hải Đăng", "giận": "nam_tre/gian.wav"}
        vm, ev = self.vm(v), events()
        self.assertEqual(vm.for_event(ev[("DẪN", "bình_thường")]).ref, "preset:Ngọc Huyền")
        self.assertEqual(vm.for_event(ev[("Khang", "giận")]).ref, "preset:Hải Đăng")    # clip cũ thiếu → preset

    def test_doctor_flags_wrong_gender_and_unknown(self):
        v = copy.deepcopy(self.voices)
        v["slots"]["NAM_trẻ"] = {"voice": ["preset:Trúc Ly", "preset:Không Có"]}
        bad = {x[0] for x in check_voice_config(cfg_with(v), CATALOG) if not x[1]}
        self.assertIn("giọng NAM_trẻ: preset:Trúc Ly", bad)
        self.assertIn("giọng NAM_trẻ: preset:Không Có", bad)
        v["emotion_style"].pop("giận")
        self.assertIn("emotion_style: giận", {x[0] for x in check_voice_config(cfg_with(v), CATALOG) if not x[1]})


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
        cfg = C.load()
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
