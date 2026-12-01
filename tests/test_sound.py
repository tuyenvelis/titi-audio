"""Âm thanh theo góp ý chủ kênh 11/2026: không âm nền, SFX chỉ danh sách cho phép, tốc độ ×1,1, từ điển phát âm,
không đổi cao độ, master không nén động."""
import copy
import shutil
import tempfile
import unittest
from pathlib import Path

import numpy as np

from titi import audio as A
from titi import config as C
from titi import sfxlib
from titi.script import parse
from titi.textnorm import apply_lexicon, normalize_for_tts, spell_abbreviations
from titi.tts import DummyEngine, Voice, VoiceMap


class Lexicon(unittest.TestCase):
    def setUp(self):
        self.lex = {str(k): str(v) for k, v in C.load().lexicon.items()}

    def test_loan_words(self):
        t = normalize_for_tts("Gửi email qua Zalo, mở laptop, bật wifi, cắm micro, file trên camera, online, OK.", self.lex)
        for w in ("i meo", "da lô", "láp tốp", "oai phai", "mi crô", "phai", "ca mê ra", "on lai", "ô kê"):
            self.assertIn(w, t)
        for w in ("email", "Zalo", "laptop", "wifi", "micro", "camera", "online", "OK"):
            self.assertNotIn(w, t)
        self.assertIn("mô đem", normalize_for_tts("Cái modem nhà tôi hỏng.", self.lex))

    def test_case_insensitive_whole_word_single_pass(self):
        self.assertEqual(apply_lexicon("EMAIL và Email", {"email": "i meo"}), "i meo và i meo")
        self.assertEqual(apply_lexicon("emails", {"email": "i meo"}), "emails")          # không khớp nửa từ
        self.assertEqual(apply_lexicon("mail email", {"email": "i meo", "mail": "meo"}), "meo i meo")
        self.assertIn("thành phố Hồ Chí Minh", normalize_for_tts("Về TP.HCM rồi.", self.lex))

    def test_abbreviations(self):
        self.assertEqual(spell_abbreviations("Xe BMW đỗ ở HCM."), "Xe bê em vê kép đỗ ở hát xê em.")
        self.assertIn("ti vi", normalize_for_tts("Bật TV lên.", self.lex))                 # khai trong lexicon thắng
        self.assertIn("xi i âu", normalize_for_tts("CEO đến.", self.lex))
        self.assertEqual(spell_abbreviations("AI đứng ngoài cửa?"), "AI đứng ngoài cửa?")   # có nguyên âm → không đụng
        self.assertEqual(spell_abbreviations("ĐỨNG LẠI NGAY CHO TÔI"), "ĐỨNG LẠI NGAY CHO TÔI")  # câu hét


class Whitelist(unittest.TestCase):
    def test_lists(self):
        cfg = C.load()
        wl, ban = sfxlib.whitelist(cfg), sfxlib.banned(cfg)
        for c in ("door_open", "door_close", "door_knock", "table_knock", "rain_window", "thunder", "car_arrive",
                  "phone_vibrate", "phone_ring"):
            self.assertIn(c, wl)
        for c in ("reveal_boom", "sting", "whoosh_soft", "heartbeat", "crowd_murmur"):
            self.assertNotIn(c, wl)
            self.assertIn(c, ban)
        self.assertFalse(set(wl) & set(ban))
        for c in wl:                                     # mọi mã cho phép có trong manifest, là FX
            self.assertEqual(cfg.sfx["codes"][c]["kind"], "fx", c)


LEGACY_VOICES = {   # mode: multi (giọng theo nhân vật, bỏ 12/2026) — vẫn phải chạy cho kịch bản/config cũ
    "mode": "multi",
    "narrator_male": {"voice": "preset:Mạnh Dũng"},
    "slots": {"NAM_trẻ": {"voice": ["preset:Hải Đăng", "preset:Adam bựa"]},
              "NAM_trung_niên": {"voice": ["preset:Quốc Tuấn", "preset:Minh Đức"]}},
    "spare_voices": {"female": ["preset:Quỳnh Anh"], "male": ["preset:Minh Quân", "preset:Xuân Vĩnh"]},
    "pitch_variants": [1.0, 0.95, 1.05],
}


def legacy_cfg():
    base = C.load()
    v = {**copy.deepcopy(base.voices), **copy.deepcopy(LEGACY_VOICES)}
    v["narrator"] = {"voice": "preset:Ngọc Huyền"}
    return C.Config(channel=base.channel, pipeline=base.pipeline, voices=v, scenes=base.scenes, characters=base.characters,
                    sfx=base.sfx, lexicon=base.lexicon, banned=base.banned)


class Voices(unittest.TestCase):
    def test_speed_x11_and_spares(self):
        cfg = legacy_cfg()
        self.assertAlmostEqual(float(cfg.voices["speed"]), 1.10)
        bible = {"characters": [{"key": k, "voice": "NAM_trẻ"} for k in ("A", "B", "C")]}
        sc = parse("[PART:1]\n[BEAT:1]\n[NAM:A|giận] Một.\n[NAM:B|bình_thường] Hai.\n[NAM:C|bình_thường] Ba.\n[DẪN] Bốn.\n")
        vm = VoiceMap(cfg, bible, sc.events)
        vs = [vm.for_event(e) for e in sc.events if e.is_speech]
        styles = cfg.voices["emotion_style"]
        self.assertAlmostEqual(vs[0].speed, round(1.1 * styles["giận"]["speed"], 4))
        self.assertAlmostEqual(vs[1].speed, 1.1)
        self.assertAlmostEqual(vs[3].speed, 1.1)                          # dẫn truyện cũng ×1,1
        self.assertEqual(len({v.ref for v in vs[:3]}), 3)                 # nhân vật thứ 3 có giọng riêng …
        self.assertTrue(all(v.pitch == 1.0 for v in vs))                  # … không phải giọng cũ đổi cao độ
        self.assertIn(vs[2].ref, cfg.voices["spare_voices"]["male"])

    def test_narrator_gender(self):
        from titi.tts import narrator_gender
        cfg = legacy_cfg()
        sc = parse("[PART:1]\n[BEAT:1]\n[DẪN] Một.\n")
        ev = [e for e in sc.events if e.is_speech][0]
        female = cfg.voices["narrator"]["voice"]
        male = cfg.voices["narrator_male"]["voice"]
        self.assertEqual(VoiceMap(cfg, {}, sc.events).for_event(ev).ref, female)            # mặc định
        self.assertEqual(VoiceMap(cfg, {}, sc.events, narrator_gender="nữ").for_event(ev).ref, female)
        v = VoiceMap(cfg, {}, sc.events, narrator_gender="nam").for_event(ev)
        self.assertEqual(v.ref, male)
        self.assertAlmostEqual(v.speed, 1.1)
        # giọng dẫn nam không trùng giọng nhân vật nam nào (slot + dự phòng được chọn)
        bible = {"characters": [{"key": k, "voice": "NAM_trẻ"} for k in "ABC"]}
        sc2 = parse("[PART:1]\n[BEAT:1]\n[DẪN] X.\n[NAM:A|giận] Một.\n[NAM:B|giận] Hai.\n[NAM:C|giận] Ba.\n")
        vm = VoiceMap(cfg, bible, sc2.events, narrator_gender="nam")
        self.assertNotIn(male, [vm.for_event(e).ref for e in sc2.events if e.is_speech and e.speaker != "DẪN"])
        for raw in cfg.voices["slots"].values():
            self.assertNotIn(male, raw["voice"])
        # đọc từ adapt/localization.json; thiếu file → ""
        tmp = Path(tempfile.mkdtemp())
        try:
            st = type("S", (), {"p": lambda self, *a: tmp.joinpath(*a)})()
            self.assertEqual(narrator_gender(st), "")
            (tmp / "adapt").mkdir()
            (tmp / "adapt" / "localization.json").write_text('{"narrator": {"gender": "nam"}}', encoding="utf-8")
            self.assertEqual(narrator_gender(st), "nam")
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_no_pitch_in_config(self):
        cfg = legacy_cfg()
        for slot, raw in cfg.voices["slots"].items():
            self.assertEqual(float(raw.get("pitch", 1.0)), 1.0, slot)

    def test_stretch_chain(self):
        self.assertEqual(A.stretch_chain(1.0, 1.0), "")
        self.assertEqual(A.stretch_chain(1.1, 1.0, "atempo"), "atempo=1.10000")
        if A.has_filter("rubberband"):   # đổi cao độ chỉ qua rubberband giữ formant (không còn asetrate)
            self.assertIn("formant=preserved", A.stretch_chain(1.0, 0.95, "atempo"))
        else:
            with self.assertRaises(Exception):
                A.stretch_chain(1.0, 0.95, "atempo")


class MixRules(unittest.TestCase):
    """timeline + mix thật (ffmpeg) trên giọng giả: ENV bị bỏ, SFX ngoài danh sách bị bỏ không chừa nghỉ, SFX nhỏ hơn
    giọng ≥ 9 dB, master −14 LUFS / ≤ −1,5 dBTP."""

    def setUp(self):
        if not shutil.which("ffmpeg"):
            self.skipTest("thiếu ffmpeg")
        self.tmp = Path(tempfile.mkdtemp())
        base = C.load()
        pipe = copy.deepcopy(base.pipeline)
        pipe["paths"].update({"stories": str(self.tmp / "stories"), "registry": str(self.tmp / "r.json"),
                              "sfx": str(self.tmp / "sfx")})
        pipe["mix"]["env_enabled"] = False   # test này chỉ kiểm SFX + master; lớp nền có test riêng (test_mix_env)
        self.cfg = C.Config(**{**base.__dict__, "pipeline": pipe})

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _sfx(self, code: str, x: np.ndarray) -> None:
        d = sfxlib.code_dir(self.cfg, code)
        d.mkdir(parents=True, exist_ok=True)
        A.save_wav(d / f"{code}_01.wav", x.astype(np.float32))

    def test_mix(self):
        from titi.mix import render
        from titi.project import Story
        from titi.util import write_json, write_text
        sr = A.SR
        t = np.arange(int(0.6 * sr)) / sr
        self._sfx("door_open", 0.5 * np.sin(2 * np.pi * 900 * t) * np.exp(-4 * t) + 0.4 * np.sin(2 * np.pi * 40 * t))
        self._sfx("reveal_boom", 0.9 * np.sin(2 * np.pi * 45 * t))
        env = sfxlib.code_dir(self.cfg, "cafe")
        env.mkdir(parents=True, exist_ok=True)
        A.save_wav(env / "cafe_01.wav", (0.3 * np.random.default_rng(0).standard_normal((sr * 5, 2))).astype(np.float32))

        st = Story.create(self.cfg, "thử âm")
        script = ("[PART:1]\n[BEAT:1]\n[SCENE:cafe]\n[ENV:cafe]\n[DẪN] Một hai ba bốn năm sáu.\n[SFX:door_open]\n"
                  "[DẪN] Bảy tám chín mười.\n[SFX:reveal_boom]\n[DẪN] Mười một mười hai.\n")
        write_text(st.p("script.txt"), script)
        sc = parse(script)
        eng, lines = DummyEngine(), []
        (st.p("voice", "lines")).mkdir(parents=True, exist_ok=True)
        for i, e in enumerate(sc.events):
            if not e.is_speech:
                continue
            a = eng.infer_batch([e.text], Voice("x", "preset:x"))[0]
            x = np.interp(np.arange(int(len(a) * sr / eng.sample_rate)) * eng.sample_rate / sr, np.arange(len(a)), a)
            x = (x * A.gain(-20) / A.rms_active(x)).astype(np.float32)
            f = f"lines/l{i}.wav"
            A.save_wav(st.p("voice", f), x)
            lines.append({"i": i, "file": f, "duration": round(len(x) / sr, 3)})
        write_json(st.p("voice", "lines.json"), {"lines": lines})
        for s in ("ingest", "remake", "gate1", "voice"):
            st.mark(s)

        info = render(self.cfg, Story(self.cfg, str(st.dir)))
        self.assertEqual(info["beds"], [])
        self.assertEqual([s["code"] for s in info["sfx"]], ["door_open"])
        self.assertIn("reveal_boom", [d["code"] for d in info["sfx_dropped"]])
        tl = __import__("json").loads(st.p("timeline.json").read_text("utf-8"))
        L = tl["lines"]
        G = self.cfg.pipeline["timeline"]["gaps"]
        self.assertAlmostEqual(L[2]["start"] - L[1]["end"], G["line"], places=2)   # boom bị bỏ → không chừa 0,7 s
        self.assertAlmostEqual(L[1]["start"] - L[0]["end"], G["line"] + G["sfx"], places=2)
        self.assertLessEqual(abs(info["master"]["lufs"] - self.cfg.pipeline["mix"]["master_lufs"]), 1.0)
        self.assertLessEqual(info["master"]["true_peak"], self.cfg.pipeline["mix"]["master_tp"] + 0.3)
        m = A.load(st.p("audio", "mix.wav"), sr, 1)
        s0 = int(info["sfx"][0]["at"] * sr)
        from titi.mix import loudest_rms
        sfx_seg = m[s0 : s0 + int(0.6 * sr)]
        self.assertLess(s0 + int(0.6 * sr), int(L[1]["start"] * sr))        # SFX nằm trọn trong khoảng nghỉ
        v0, v1 = int(L[0]["start"] * sr), int(L[0]["end"] * sr)
        # SFX đúng mức đích (giọng −20 + sfx_rel_db −12 + độ lợi master; +3 dB do ffmpeg gộp stereo → mono khi đọc)
        want = -20 + self.cfg.pipeline.get("mix", {}).get("sfx_rel_db", -12) + info["master"]["gain_db"] + 3
        self.assertAlmostEqual(A.db(loudest_rms(sfx_seg)), want, delta=1.0)
        self.assertLessEqual(A.db(loudest_rms(sfx_seg)), A.db(loudest_rms(m[v0:v1])) - 9)
        # không còn nền: khoảng nghỉ giữa câu im hẳn (cũ: nền cafe −22 dB)
        gap = m[int((L[1]["end"] + 0.05) * sr) : int((L[2]["start"] - 0.05) * sr)]
        self.assertLess(A.db(float(np.sqrt(np.mean(gap ** 2)) + 1e-12)), -70)


if __name__ == "__main__":
    unittest.main()
