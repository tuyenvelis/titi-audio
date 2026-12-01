"""Lớp nền ENV + SFX (docs/AUDIO.md): crossfade không nhảy năng lượng, ducking theo câu, kẹp đỉnh SFX/ENV, chọn biến thể
không lặp quá N, lint/preflight cho [ENV] khi rules.env_allowed bật, chuyển cảnh không có "đùng"."""
import copy
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

from titi import audio as A
from titi import config as C
from titi import mix as MX
from titi import sfxlib
from titi.script import parse

SR = A.SR
BASE = C.load()


def noise(sec: float, seed: int, amp: float = 0.1) -> np.ndarray:
    return (amp * np.random.default_rng(seed).standard_normal((int(sec * SR), 2))).astype(np.float32)


def M(**kw) -> dict:
    return {**MX.settings(BASE), **kw}


class _TmpCfg(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        pipe = copy.deepcopy(BASE.pipeline)
        pipe["paths"].update({"stories": str(self.tmp / "stories"), "registry": str(self.tmp / "r.json"),
                              "sfx": str(self.tmp / "sfx"), "cache": str(self.tmp / "cache")})
        pipe.setdefault("rules", {})["env_allowed"] = True
        pipe.setdefault("mix", {})["env_enabled"] = True
        self.cfg = C.Config(**{**BASE.__dict__, "pipeline": pipe})

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def put(self, code: str, x: np.ndarray, n: int = 1) -> None:
        d = sfxlib.code_dir(self.cfg, code)
        d.mkdir(parents=True, exist_ok=True)
        for k in range(n):
            A.save_wav(d / f"{code}_{k + 1:02d}.wav", x)


class Crossfade(unittest.TestCase):
    def _beds(self, a: np.ndarray, b: np.ndarray, cut: float, total: float):
        return [MX.Bed("a", 0.0, cut, a, 0, "a", True, False), MX.Bed("b", cut, total, b, 0, "b", False, True)]

    def test_no_energy_step(self):
        m = M(env_peak_db=0.0)
        a = MX.even_out(noise(20, 1), -40, 3)
        b = MX.even_out(noise(20, 2, 0.3), -40, 3)          # file gốc to hơn 10 dB → cùng mức sau chuẩn
        beds, total = self._beds(a, b, 10.0, 20.0), 20.0
        ctrl = np.ones(int(total * MX.CTRL_HZ) + 2, dtype=np.float32)
        x = MX.render_env(beds, ctrl, m, 0, int(total * SR))
        seg = x[int(6 * SR) : int(14 * SR)].mean(axis=1)
        self.assertLessEqual(MX.energy_jumps(seg), 1.5)
        w = MX.window_rms_db(x[int(6 * SR) : int(14 * SR)], 0.4, 0.1)
        self.assertLess(w.max() - w.min(), 3.0)                # không hụt/phồng ở giữa crossfade

    def test_hard_cut_would_be_caught(self):
        """Sanity: bộ kiểm phát hiện được tiếng 'đùng' (xung to giữa khoảng nghỉ)."""
        x = noise(2, 3, 0.002).mean(axis=1)
        x[SR : SR + 2400] += 0.5 * np.sin(2 * np.pi * 60 * np.arange(2400) / SR)
        self.assertGreater(MX.energy_jumps(x), float(M()["transition_max_jump_db"]))

    def test_loop_seamless(self):
        x = noise(10, 4)
        y = sfxlib.make_loop(x, 1.0)
        jump = float(np.abs(y[0] - y[-1]).max())
        self.assertLess(jump, 6 * float(np.abs(np.diff(x, axis=0)).std()))
        self.assertEqual(len(y), len(x) - SR)


class Ducking(unittest.TestCase):
    def test_curve(self):
        m = M()
        tl = {"lines": [{"start": 5.0, "end": 8.0}, {"start": 8.3, "end": 10.0}], "silences": []}
        g = MX.control_curve(tl, m, 20.0)
        db = lambda t: A.db(float(g[int(t * MX.CTRL_HZ)]))   # noqa: E731
        duck = float(m["env_duck_db"])
        self.assertAlmostEqual(db(6.0), duck, delta=0.1)       # có lời → hạ
        self.assertAlmostEqual(db(8.15), duck, delta=0.1)      # khe 0,3 s giữa hai câu: không nhấp nhô
        self.assertAlmostEqual(db(15.0), 0.0, delta=0.1)       # hết lời → về mức nền
        self.assertLess(db(5.0), duck + 0.5)                   # đã hạ xong lúc câu bắt đầu (attack trước câu)
        self.assertLess(db(0.0), -40)                          # fade đầu truyện
        steps = np.abs(np.diff(20 * np.log10(np.maximum(g[400:1900], 1e-6))))
        self.assertLess(steps.max(), abs(duck) / (m["env_duck_attack_s"] * MX.CTRL_HZ) + 1e-3)   # không nhảy bậc

    def test_silence_mutes(self):
        g = MX.control_curve({"lines": [], "silences": [{"start": 10.0, "end": 12.0}]}, M(), 30.0)
        self.assertLess(g[int(11 * MX.CTRL_HZ)], 1e-3)
        self.assertGreater(g[int(20 * MX.CTRL_HZ)], 0.99)


class PeakClamp(unittest.TestCase):
    def test_env_swell_and_peak(self):
        x = noise(20, 5, 0.05)
        x[int(8 * SR) : int(8.3 * SR)] *= 40                 # tiếng còi/đập lớn lẫn trong file nền
        y = MX.even_out(x, -45, 3.0)
        w = MX.window_rms_db(y, 0.4, 0.1)
        self.assertLessEqual(w.max(), -45 + 3.0 + 1.0)
        z = MX.limit_peak(y * 30, -30)
        self.assertLessEqual(float(np.abs(z).max()), A.gain(-30) + 1e-6)

    def test_env_qc_rejects_surge(self):
        from titi import sfxgen
        x = noise(40, 6, 0.05)
        self.assertEqual(sfxgen.qc(x, "env", sfxgen.settings(BASE), M()), "")
        y = x.copy()
        y[int(10 * SR) : int(12 * SR)] *= 0.05                    # hụt hẳn rồi vọt lại
        self.assertIn("vọt", sfxgen.qc(y, "env", {**sfxgen.settings(BASE), "qc_env_max_swing_db": 99}, M()))

    def test_sfx_peak(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "hit.wav"
            t = np.arange(int(0.5 * SR)) / SR
            A.save_wav(f, (0.9 * np.sin(2 * np.pi * 800 * t) * np.exp(-30 * t)).astype(np.float32))
            m = M()
            c = MX.sfx_clip(str(f), -20 + float(m["sfx_rel_db"]) + 20, float(m["sfx_peak_db"]), 100, 2.0, 0.005, 0.15)
            self.assertLessEqual(A.db(float(np.abs(c).max())), float(m["sfx_peak_db"]) + 0.05)


class Variants(_TmpCfg):
    def test_rotation_cap_deterministic(self):
        self.cfg.pipeline["rules"]["sfx_max_repeat_per_story"] = 2
        t = np.arange(int(0.3 * SR)) / SR
        self.put("door_knock", (0.3 * np.sin(2 * np.pi * 500 * t)).astype(np.float32), 3)
        p = sfxlib.Picker(self.cfg, "007-x")
        got = [p.pick("door_knock") for _ in range(7)]
        names = [g.name for g in got[:6]]
        self.assertIsNone(got[6])                                      # 3 biến thể × N=2 → lần 7 bị bỏ
        self.assertTrue(all(names.count(n) == 2 for n in set(names)))
        self.assertEqual(len(set(names[:3])), 3)                       # dùng hết mới lặp
        self.assertTrue(all(a != b for a, b in zip(names, names[1:])))  # không lặp liền
        q = sfxlib.Picker(self.cfg, "007-x")
        self.assertEqual([q.pick("door_knock").name for _ in range(6)], names)   # tất định theo truyện

    def test_env_not_capped(self):
        self.cfg.pipeline["rules"]["sfx_max_repeat_per_story"] = 1
        self.put("cafe", noise(3, 1))
        p = sfxlib.Picker(self.cfg, "008-x")
        self.assertTrue(all(p.pick("cafe") for _ in range(4)))


class LintPreflight(_TmpCfg):
    def test_lint_env_allowed(self):
        from titi.lint import lint
        t = "[PART:1]\n[BEAT:1]\n[SCENE:cafe]\n[ENV:cafe]\n[DẪN] Tôi ngồi xuống.\n[ENV:office_chatter]\n[DẪN] Không ai nói gì.\n"
        errs = [i for i in lint(parse(t), self.cfg, {}, index=1).errors if i.rule == "mã_env"]
        self.assertEqual(len(errs), 1)                                  # chỉ mã lạ bị chặn
        self.assertIn("office_chatter", errs[0].message)
        self.cfg.pipeline["rules"]["env_allowed"] = False
        self.assertEqual(len([i for i in lint(parse(t), self.cfg, {}, index=1).errors if i.rule == "mã_env"]), 2)

    def test_preflight(self):
        from titi import preflight
        from titi.project import Story
        st = Story.create(self.cfg, "thử nền")
        st.p("script.txt").write_text("[PART:1]\n[BEAT:1]\n[SCENE:lobby]\n[ENV:lobby]\n[DẪN] Xin chào.\n", encoding="utf-8")
        with mock.patch("titi.comfy.comfy_free", return_value=False), mock.patch("titi.comfy.comfy_alive", return_value=False):
            errs, warns = preflight.check(self.cfg, Story(self.cfg, str(st.dir)))
        self.assertFalse([e for e in errs if "ENV" in e])
        self.assertTrue(any("ENV" in w and "lobby" in w for w in warns))   # thiếu âm → cảnh báo, không chặn


class RenderEnv(_TmpCfg):
    """timeline + mix thật (ffmpeg) trên giọng giả: ENV suy từ SCENE, đổi cảnh không nhảy năng lượng, nền dưới giọng."""

    def setUp(self):
        super().setUp()
        if not shutil.which("ffmpeg"):
            self.skipTest("thiếu ffmpeg")

    def test_render(self):
        from titi.project import Story
        from titi.tts import DummyEngine, Voice
        from titi.util import write_json, write_text
        self.put("cafe", noise(12, 1))
        self.put("office_open", noise(12, 2, 0.4))
        script = ("[PART:1]\n[BEAT:1]\n[SCENE:cafe]\n[DẪN] Một hai ba bốn năm sáu bảy tám.\n[DẪN] Chín mười mười một mười hai.\n"
                  "[NGẮT:4]\n[DẪN] Mười ba mười bốn.\n[SCENE:office_open]\n[DẪN] Mười lăm mười sáu mười bảy.\n"
                  "[DẪN] Mười tám mười chín hai mươi.\n")
        st = Story.create(self.cfg, "thử nền")
        write_text(st.p("script.txt"), script)
        eng, lines = DummyEngine(), []
        st.p("voice", "lines").mkdir(parents=True, exist_ok=True)
        for i, e in enumerate(parse(script).events):
            if not e.is_speech:
                continue
            a = eng.infer_batch([e.text], Voice("x", "preset:x"))[0]
            x = np.interp(np.arange(int(len(a) * SR / eng.sample_rate)) * eng.sample_rate / SR, np.arange(len(a)), a)
            x = (x * A.gain(-20) / A.rms_active(x)).astype(np.float32)
            A.save_wav(st.p("voice", f"lines/l{i}.wav"), x)
            lines.append({"i": i, "file": f"lines/l{i}.wav", "duration": round(len(x) / SR, 3)})
        write_json(st.p("voice", "lines.json"), {"lines": lines})
        for s in ("ingest", "remake", "gate1", "voice"):
            st.mark(s)
        info = MX.render(self.cfg, Story(self.cfg, str(st.dir)))
        self.assertEqual([b["code"] for b in info["beds"]], ["cafe", "office_open"])
        self.assertTrue(info["transitions"] and all(t["ok"] for t in info["transitions"]), info["transitions"])
        self.assertLessEqual(info["env"]["peak_db"], float(MX.settings(self.cfg)["env_peak_db"]) + 0.05)
        tl = json.loads(st.p("timeline.json").read_text("utf-8"))
        m = A.load(st.p("audio", "mix.wav"), SR, 1)
        L = tl["lines"]
        voice = A.db(MX.loudest_rms(m[int(L[0]["start"] * SR) : int(L[0]["end"] * SR)]))
        pause = m[int((tl["pauses"][0]["start"] + 1.8) * SR) : int((tl["pauses"][0]["start"] + 3.6) * SR)]   # NGẮT: nền đã nâng
        bed = A.db(float(np.sqrt(np.mean(pause ** 2))))
        lvl = MX.env_level_db(MX.settings(self.cfg))
        self.assertLess(bed, voice + lvl + 6)                 # nền luôn dưới giọng (≈ mức chọn)
        self.assertGreater(bed, -80)                          # nhưng có nền thật


class MixLevelsTool(unittest.TestCase):
    def test_choose_writes_only_env_level(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("mix_levels", Path(__file__).parent.parent / "tools" / "mix_levels.py")
        ml = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(ml)
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "pipeline.yaml"
            src = (Path(__file__).parent.parent / "config" / "pipeline.yaml").read_text(encoding="utf-8")
            f.write_text(src, encoding="utf-8")
            ml.choose("ro", f)
            out = f.read_text(encoding="utf-8")
            import yaml
            self.assertEqual(yaml.safe_load(out)["mix"]["env_level"], "ro")
            self.assertEqual(len(out.splitlines()), len(src.splitlines()))   # chỉ đổi đúng một dòng
            with self.assertRaises(Exception):
                ml.choose("to_lam", f)
        full = (Path(__file__).parent / "fixtures" / "full10" / "script.txt").read_text(encoding="utf-8")
        a, b = ml.pick_excerpt(full, BASE, 75)
        self.assertTrue(full.splitlines()[a - 1].startswith("[SCENE:"))
        self.assertGreater(b, a)


if __name__ == "__main__":
    unittest.main()
