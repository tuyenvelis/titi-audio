"""Clone giọng (titi/voice_clone.py) + một giọng cho cả dẫn và thoại (titi/tts.py, mode: single). Không cần GPU."""
import copy
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import numpy as np
import yaml

from titi import audio as A
from titi import config as C
from titi import voice_clone as VC
from titi.script import parse
from titi.tts import VoiceMap, slot_spec
from titi.util import ROOT, TitiError

HAS_FFMPEG = bool(shutil.which("ffmpeg"))


def cfg_with(tmp: Path, voices: dict | None = None, engine: str | None = None):
    base = C.load()
    pipe = copy.deepcopy(base.pipeline)
    pipe["paths"]["voices"] = str(tmp / "voices")
    pipe["paths"]["cache"] = str(tmp / "cache")
    if engine:
        pipe["tts"]["engine"] = engine
    v = copy.deepcopy(voices if voices is not None else base.voices)
    return C.Config(channel=base.channel, pipeline=pipe, voices=v, scenes=base.scenes, characters=base.characters,
                    sfx=base.sfx, lexicon=base.lexicon, banned=base.banned)


def speechy(sr: int, seed: int = 0) -> np.ndarray:
    """Tiếng giả kiểu lời nói: các 'từ' (sin điều biên) xen chỗ nghỉ, nền ồn nhỏ; lặng 1 s ở hai đầu."""
    rng = np.random.default_rng(seed)
    parts = [np.zeros(sr, np.float32)]
    for k in range(18):
        n = int(sr * rng.uniform(0.25, 0.6))
        t = np.arange(n) / sr
        env = np.sin(np.pi * t / t[-1]) ** 0.5
        parts.append((0.3 * env * np.sin(2 * np.pi * (150 + 20 * k) * t)).astype(np.float32))
        parts.append((0.002 * rng.standard_normal(int(sr * rng.uniform(0.15, 0.3)))).astype(np.float32))
    parts.append(np.zeros(sr, np.float32))
    return np.concatenate(parts)


def probe(p: Path) -> dict:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=sample_rate,channels", "-of", "json", str(p)],
                       capture_output=True, text=True)
    return json.loads(r.stdout)["streams"][0]


class Inputs(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.cfg = cfg_with(self.tmp)
        self.sample = self.tmp / "mau.wav"
        self.sample.write_bytes(b"RIFF-not-really")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_missing_consent_errors_and_does_nothing(self):
        for consent in (None, self.tmp / "khong_co.pdf"):
            with self.assertRaises(TitiError) as cm:
                VC.clone(self.cfg, self.sample, consent, voices_yaml=self.tmp / "v.yaml", licenses=self.tmp / "L.md")
            self.assertIn("đồng ý", str(cm.exception))
        empty = self.tmp / "rong.pdf"
        empty.write_bytes(b"")
        with self.assertRaises(TitiError) as cm:
            VC.clone(self.cfg, self.sample, empty, voices_yaml=self.tmp / "v.yaml", licenses=self.tmp / "L.md")
        self.assertIn("rỗng", str(cm.exception))
        self.assertFalse((self.tmp / "voices").exists())           # không chép, không ghi gì
        self.assertFalse((self.tmp / "v.yaml").exists())

    def test_missing_sample_errors(self):
        consent = self.tmp / "dong_y.pdf"
        consent.write_bytes(b"%PDF")
        with self.assertRaises(TitiError):
            VC.clone(self.cfg, self.tmp / "khong_co.wav", consent)
        with self.assertRaises(TitiError):
            VC.clone(self.cfg, None, None, ai_generated=True)

    def test_private_dir_is_git_ignored(self):
        if not shutil.which("git"):
            self.skipTest("thiếu git")
        for f in ("assets/voices/private/narrator_consent.pdf", "assets/voices/private/manifest.json",
                  "assets/voices/private/narrator_sample.mp3"):
            r = subprocess.run(["git", "check-ignore", "-q", f], cwd=str(ROOT))
            self.assertEqual(r.returncode, 0, f)
        self.assertEqual(VC.private_dir(C.load()), ROOT / "assets" / "voices" / "private")


@unittest.skipUnless(HAS_FFMPEG, "thiếu ffmpeg")
class Processing(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.cfg = cfg_with(self.tmp)
        self.K = self.cfg.voices["clone"]

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_prepare_resamples_mono_trims(self):
        src = self.tmp / "in.wav"
        sr_in = 22050
        x = speechy(sr_in)
        A.save_wav(src, np.stack([x, 0.5 * x], axis=1), sr_in)     # stereo 22,05 kHz
        y, raw, sr = VC.prepare(src, self.cfg)
        self.assertEqual(sr, int(self.K["sample_rate"]))
        self.assertEqual(y.ndim, 1)
        lead = A.db(float(np.abs(y[: int(0.02 * sr)]).max()))
        tail = A.db(float(np.abs(y[-int(0.02 * sr):]).max()))
        self.assertGreater(lead, float(self.K["silence_db"]))       # không còn lặng đầu/cuối
        self.assertGreater(tail, float(self.K["silence_db"]))
        self.assertLess(len(y) / sr, len(x) / sr_in - 1.5)          # đã cắt ~2 s lặng
        self.assertAlmostEqual(A.db(A.rms_active(y)), float(self.K["target_rms_db"]), delta=1.5)
        self.assertLessEqual(float(np.abs(y).max()), A.gain(float(self.K["peak_db"])) + 1e-4)
        out = self.tmp / "o.wav"
        A.save_wav(out, y, sr)
        info = probe(out)
        self.assertEqual((int(info["sample_rate"]), int(info["channels"])), (int(self.K["sample_rate"]), 1))

    def test_choose_segment_in_range_and_avoids_clipping(self):
        sr = int(self.K["sample_rate"])
        x = speechy(sr, seed=3)[sr:-sr]
        x[: int(4 * sr)] = np.clip(x[: int(4 * sr)] * 8, -1, 1)    # 4 s đầu bị clipping
        y = VC.normalize(x, self.cfg)
        seg = VC.choose_segment(y, x, sr, self.cfg)
        lo, hi = self.K["ref_seconds"]
        self.assertGreaterEqual((seg["end"] - seg["start"]) / sr, lo - 0.05)
        self.assertLessEqual((seg["end"] - seg["start"]) / sr, hi + 0.05)
        self.assertEqual(seg["clip"], 0.0)
        self.assertGreaterEqual(seg["start_s"], 4.0 - 0.3)
        with self.assertRaises(TitiError):                          # quá ngắn
            VC.choose_segment(y[: int(sr * 0.5)], x[: int(sr * 0.5)], sr, self.cfg)

    def test_steady_tone_falls_back_to_window(self):
        sr = int(self.K["sample_rate"])
        t = np.arange(int(12 * sr)) / sr
        x = (0.2 * np.sin(2 * np.pi * 220 * t)).astype(np.float32)
        seg = VC.choose_segment(x, x, sr, self.cfg)
        self.assertAlmostEqual((seg["end"] - seg["start"]) / sr, self.K["ref_seconds"][1], delta=0.05)


@unittest.skipUnless(HAS_FFMPEG, "thiếu ffmpeg")
class CloneEndToEnd(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.cfg = cfg_with(self.tmp)
        self.vy = self.tmp / "voices.yaml"
        shutil.copy(ROOT / "config" / "voices.yaml", self.vy)
        self.lic = self.tmp / "LICENSES.md"
        self.lic.write_text("# Giấy phép\n\n| a | b |\n", encoding="utf-8")
        self.sample = self.tmp / "mau.wav"
        A.save_wav(self.sample, speechy(44100, seed=1), 44100)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_clone(self, **kw):
        return VC.clone(self.cfg, self.sample, kw.pop("consent", None), asr=False, voices_yaml=self.vy, licenses=self.lic, **kw)

    def test_with_consent(self):
        consent = self.tmp / "dong_y.pdf"
        consent.write_bytes(b"%PDF-1.4 dong y")
        e = self.run_clone(consent=consent, owner="Người A")
        pdir = self.tmp / "voices" / "private"
        for f in ("narrator_sample.wav", "narrator_consent.pdf", "narrator_ref.wav", "narrator_clean.wav", "manifest.json"):
            self.assertTrue((pdir / f).exists(), f)
        man = json.loads((pdir / "manifest.json").read_text(encoding="utf-8"))["voices"]["narrator"]
        self.assertEqual(man["source_kind"], "human_consented")
        self.assertEqual(man["owner"], "Người A")
        self.assertEqual(man["sample_sha1"], VC.file_sha1(self.sample))
        self.assertEqual(man["consent_sha1"], VC.file_sha1(consent))
        self.assertRegex(man["date"], r"^\d{4}-\d{2}-\d{2}$")
        info = probe(pdir / "narrator_ref.wav")
        self.assertEqual((int(info["sample_rate"]), int(info["channels"])), (int(self.cfg.voices["clone"]["sample_rate"]), 1))
        lo, hi = self.cfg.voices["clone"]["ref_seconds"]
        self.assertTrue(lo - 0.1 <= e["segment"]["ref_seconds"] <= hi + 0.05)
        # voices.yaml: narrator trỏ clip clone, là giọng duy nhất; phần khác giữ nguyên
        v = yaml.safe_load(self.vy.read_text(encoding="utf-8"))
        self.assertEqual(v["mode"], "single")
        self.assertEqual(v["narrator"]["voice"], "private/narrator_ref.wav")
        self.assertIn("ref_text", v["narrator"])
        self.assertFalse(v.get("slots"))
        orig = yaml.safe_load((ROOT / "config" / "voices.yaml").read_text(encoding="utf-8"))
        for k in ("emotion_style", "single", "clone", "test_passage", "whospeaks", "narrator_fallback", "speed"):
            self.assertEqual(v[k], orig[k], k)
        self.assertNotIn(b"\r\n", self.vy.read_bytes())
        lic = self.lic.read_text(encoding="utf-8")
        self.assertIn("## Giọng clone", lic)
        self.assertIn(man["sample_sha1"], lic)
        self.assertIn("VieNeu", lic)
        self.assertIn("| a | b |", lic)                                # phần cũ giữ nguyên
        # chạy lại: cập nhật đúng một mục, không nhân đôi
        self.run_clone(consent=consent)
        self.assertEqual(self.lic.read_text(encoding="utf-8").count("## Giọng clone"), 1)
        self.assertEqual(self.vy.read_text(encoding="utf-8").count("\nnarrator:"), 1)
        # VoiceMap đọc đúng clip clone cho mọi tag
        cfg = cfg_with(self.tmp, v)
        sc = parse("[PART:1]\n[BEAT:1]\n[DẪN] Một.\n[NAM:X|giận] Hai.\n[NỮ:Y|khóc] Ba.\n")
        vm = VoiceMap(cfg, {}, sc.events)
        refs = {vm.for_event(e).ref for e in sc.events if e.is_speech}
        self.assertEqual(refs, {str(pdir / "narrator_ref.wav")})

    def test_ai_generated_needs_no_consent(self):
        e = self.run_clone(ai_generated=True)
        man = json.loads((self.tmp / "voices" / "private" / "manifest.json").read_text(encoding="utf-8"))["voices"]["narrator"]
        self.assertEqual(man["source_kind"], "ai_generated")
        self.assertEqual(man["consent_file"], "")
        self.assertEqual(e["source_kind"], "ai_generated")
        lic = self.lic.read_text(encoding="utf-8")
        self.assertIn("giọng AI tổng hợp, do chủ kênh cung cấp", lic)
        self.assertIn("(a)", lic)                                      # điều khoản dịch vụ tạo giọng mẫu
        self.assertIn("(b)", lic)                                      # giấy phép thương mại VieNeu
        self.assertIn(man["sample_sha1"], lic)


@unittest.skipUnless(HAS_FFMPEG, "thiếu ffmpeg")
class VoiceTestPassage(unittest.TestCase):
    def test_passage_covers_required_cases(self):
        cfg = C.load()
        sc = parse(cfg.voices["test_passage"])
        self.assertFalse(sc.errors)
        sp = list(sc.speech())
        self.assertTrue(any(e.speaker == "DẪN" for e in sp))
        self.assertTrue(any(e.speaker == "NAM" for e in sp) and any(e.speaker == "NỮ" for e in sp))
        self.assertTrue(any("?" in e.text for e in sp))
        self.assertTrue(any(any(c.isdigit() for c in e.text) for e in sp))
        self.assertTrue(any(e.emotion in ("giận", "sợ") for e in sp))

    def test_render_with_dummy_engine(self):
        tmp = Path(tempfile.mkdtemp())
        try:
            base = C.load()
            v = copy.deepcopy(base.voices)
            v["narrator"] = {"voice": "preset:Ngọc Huyền"}
            cfg = cfg_with(tmp, v, engine="dummy")
            r = VC.voice_test(cfg, "narrator", tmp / "vt")
            self.assertTrue(Path(r["wav"]).exists() and Path(r["mp3"]).exists())
            self.assertEqual(len(r["lines"]), len(list(parse(v["test_passage"]).speech())))
            self.assertIsNone(r["mean_cer"])                            # dummy: không chấm Whisper
            with self.assertRaises(TitiError):
                VC.voice_test(cfg, "khong_co", tmp / "vt")
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


class SingleVoice(unittest.TestCase):
    def voices(self, **single):
        v = copy.deepcopy(C.load().voices)
        v["narrator"] = {"voice": "preset:Ngọc Huyền"}
        v["single"] = {"style_scale": 0.5, "cues": True, "dialogue": {"speed": 1.0, "gain_db": 0.0, "pause_s": 0.0}, **single}
        return v

    def vm(self, v, script):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        sc = parse(script)
        self.assertFalse(sc.errors)
        return VoiceMap(cfg_with(tmp, v), {}, sc.events), [e for e in sc.events if e.is_speech]

    def test_all_tags_one_voice_light_variation(self):
        v = self.voices()
        vm, ev = self.vm(v, "[PART:1]\n[BEAT:1]\n[DẪN] Mưa.\n[NỮ:Lan|khóc] Mẹ ơi.\n[NAM:Khang|giận] Im đi!\n"
                            "[NỮ:Mai|thì_thầm] Khẽ thôi.\n[NAM:NgườiLạ|bình_thường] Chào.\n")
        vs = [vm.for_event(e) for e in ev]
        self.assertEqual({x.ref for x in vs}, {"preset:Ngọc Huyền"})      # một giọng, không cần bible
        self.assertTrue(all(x.pitch == 1.0 for x in vs))
        st, base = v["emotion_style"], float(v["speed"])
        k = v["single"]["style_scale"]
        self.assertAlmostEqual(vs[2].speed, round(base * (1 + (st["giận"]["speed"] - 1) * k), 4))
        self.assertAlmostEqual(vs[2].gain_db, st["giận"]["gain_db"] * k)
        self.assertAlmostEqual(vs[3].gain_db, st["thì_thầm"]["gain_db"] * k)
        # biến thiên nhẹ: lệch nhỏ hơn bảng cảm xúc gốc
        self.assertLess(abs(vs[2].speed - base), abs(base * st["giận"]["speed"] - base))
        self.assertEqual(vs[1].cue_start, st["khóc"].get("cue_start", ""))
        self.assertEqual((vs[0].speed, vs[0].gain_db), (round(base, 4), 0.0))
        self.assertEqual(vs[4].group, vs[0].group)                         # thoại thường = dẫn

    def test_scale_zero_and_dialogue_offset(self):
        v = self.voices(style_scale=0.0, cues=False, dialogue={"speed": 1.0, "gain_db": -1.0, "pause_s": 0.2})
        vm, ev = self.vm(v, "[PART:1]\n[BEAT:1]\n[DẪN] Mưa.\n[NỮ:Lan|khóc] Mẹ ơi.\n")
        nar, cry = (vm.for_event(e) for e in ev)
        self.assertEqual(cry.speed, nar.speed)
        self.assertEqual((cry.gain_db, cry.pause_s, cry.cue_start), (-1.0, 0.2, ""))
        self.assertNotEqual(cry.group, nar.group)

    def test_legacy_mode_untouched(self):
        v = self.voices()
        v["mode"] = "multi"
        v["slots"] = {"NỮ_trẻ": {"voice": ["preset:Trúc Ly"]}}
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        sc = parse("[PART:1]\n[BEAT:1]\n[NỮ:Lan|giận] Đi đi!\n")
        vm = VoiceMap(cfg_with(tmp, v), {"characters": [{"key": "Lan", "voice": "NỮ_trẻ"}]}, sc.events)
        self.assertEqual(vm.for_event(list(sc.speech())[0]).ref, "preset:Trúc Ly")
        self.assertEqual(slot_spec(v["narrator"])["voices"], ["preset:Ngọc Huyền"])

    @unittest.skipUnless(HAS_FFMPEG, "thiếu ffmpeg")
    def test_pause_pads_line(self):
        from titi.tts import DummyEngine, Voice, _post
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        cfg = C.load()
        a = DummyEngine().infer_batch(["một hai ba bốn"], Voice("x", "preset:X"))[0]
        _post(cfg, a, DummyEngine.sample_rate, Voice("x", "preset:X"), tmp / "a.wav")
        _post(cfg, a, DummyEngine.sample_rate, Voice("x", "preset:X", pause_s=0.3), tmp / "b.wav")
        self.assertAlmostEqual((len(A.load(tmp / "b.wav")) - len(A.load(tmp / "a.wav"))) / A.SR, 0.3, delta=0.01)


if __name__ == "__main__":
    unittest.main()
