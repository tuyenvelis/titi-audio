"""Việt hóa ảnh THUMBNAIL (config/vn_guard.yaml, scenes.yaml → vn_anchors, negative chung — titi/vnguard.py, titi/thumb.py),
lint appearance của bible, và các luật remake (thời lượng, vòng sửa, chặn DUYỆT 1). Không gọi LLM/ComfyUI thật."""
import copy
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from titi import config as C
from titi import llm, remake, thumb, vnguard
from titi.lint import lint
from titi.project import Story
from titi.script import parse
from titi.util import ROOT, TitiError

CFG = C.load()
BIBLE = {"target_minutes": 1,
         "characters": [
             {"key": "Lan", "name": "Nguyễn Ngọc Lan", "age": 27, "voice": "NỮ_trẻ", "archetype": "con_dau_que",
              "appearance": "slender Vietnamese woman, 27, cream cotton blouse"},
             {"key": "Lan_8tuoi", "variant_of": "Lan", "age": 8, "appearance": "thin Vietnamese girl, 8, blue school uniform"},
             {"key": "bà_Hồng", "name": "Trần Thị Hồng", "age": 58, "voice": "NỮ_trung_niên", "archetype": "me_chong_quyen_quy",
              "appearance": "elegant Vietnamese woman, 58, dark green silk blouse"}],
         "beats": [{"n": 1, "scene": "villa_living"}, {"n": 2, "scene": "family_feast"}],
         "hook": {"peak_moment_beat": 2}}


def script(body: str) -> str:
    return "[PART:1]\n[BEAT:1]\n[SCENE:villa_living]\n[NL:VỪA]\n" + body + "\n[DẪN] Một câu.\n"


def issues(text: str, bible=None, rules=("việt_hóa", "nhân_vật")):
    rep = lint(parse(text), CFG, bible or BIBLE, index=1)
    return [i for i in rep.issues if i.rule in rules]


class Guard(unittest.TestCase):
    def test_negative_shared(self):
        neg = vnguard.negative_prompt(CFG, "extra thing")
        for w in ("chinese characters", "hanzi", "kanji", "calligraphy", "couplets", "red lanterns", "pagoda", "temple", "hanfu",
                  "qipao", "kimono", "japanese", "oriental", "dim sum", "pale skin", "ghostly", "horror", "scars", "deformed",
                  "painting", "cartoon", "extra thing"):
            self.assertIn(w, neg)
        self.assertNotIn("photorealistic", neg)

    def test_single_style(self):
        self.assertEqual(vnguard.style_text(CFG), CFG.characters["style_prompt"])
        for k in ("emotions_for_portraits", "face_traits", "style_presets"):
            self.assertNotIn(k, CFG.characters)

    def test_every_scene_has_anchors(self):
        for code, sc in CFG.scenes["scenes"].items():
            va = sc.get("vn_anchors") or {}
            self.assertGreaterEqual(len(va.get("interior") or []) + len(va.get("exterior") or []), 4, code)
            self.assertTrue(va.get("exterior" if sc.get("outdoor") else "interior"), code)

    def test_anchors_interior_exterior(self):
        for seed in range(6):
            out = vnguard.vn_anchors(CFG, "villa_night", seed, "Khang đứng trước cổng biệt thự trong mưa")
            self.assertTrue(all(a in CFG.scenes["scenes"]["villa_night"]["vn_anchors"]["exterior"] for a in out), out)
            inn = vnguard.vn_anchors(CFG, "street_night_rain", seed, "Bảo ngồi trong phòng nhìn mưa")
            self.assertTrue(all(a in CFG.scenes["scenes"]["street_night_rain"]["vn_anchors"]["interior"] for a in inn), inn)
        self.assertTrue(vnguard.is_exterior(CFG, "countryside", ""))
        self.assertFalse(vnguard.is_exterior(CFG, "villa_living", ""))

    def test_anchors_topic(self):
        a = vnguard.vn_anchors(CFG, "cafe", 1, "cả nhà gói bánh chưng đón Tết")
        self.assertTrue(any(x in CFG.scenes["vn_topics"]["tet"]["anchors"] for x in a))
        self.assertLessEqual(len(a), 3)

    def test_age_words(self):
        self.assertEqual(vnguard.num_en(56), "fifty-six")
        self.assertIn("fifty-eight year old woman", vnguard.age_hint(BIBLE["characters"][2]))
        self.assertIn("eight year old Vietnamese girl", vnguard.age_hint({**BIBLE["characters"][1], "voice": "NỮ_trẻ"}))


class ThumbPrompt(unittest.TestCase):
    def test_prompt(self):
        p = thumb.thumb_prompt(CFG, BIBLE, "Mrs Hồng angrily throws a red envelope at Lan under warm lantern light", 5)
        self.assertTrue(p.startswith(vnguard.style_text(CFG)))
        self.assertIn("Southeast Asian facial features", p)
        self.assertNotIn("lantern", p.lower())
        self.assertIn("twenty-seven year old young woman", p)            # Lan được nhắc → tuổi + appearance
        self.assertIn("fifty-eight year old woman", p)                    # "Hồng" = tên gọi của bà_Hồng
        anchors = [a for a in CFG.scenes["scenes"]["family_feast"]["vn_anchors"].get("interior", []) if a in p]
        self.assertGreaterEqual(len(anchors), 1)                          # mỏ neo của cảnh cao trào (beat 2)
        self.assertIn("negative space", p)
        self.assertEqual(p, thumb.thumb_prompt(CFG, BIBLE, "Mrs Hồng angrily throws a red envelope at Lan under warm lantern light", 5))

    def test_zimage_then_realvis_then_free(self):
        calls, freed = [], []

        def run(cfg, wf, out, kinds):
            calls.append(json.dumps(wf))
            if len(calls) == 1:
                raise TitiError("UnetLoaderGGUF missing")
            out.write_bytes(b"png")
            return out

        with tempfile.TemporaryDirectory() as d, mock.patch("titi.comfy.comfy_run", run), \
                mock.patch("titi.comfy.comfy_free", lambda cfg: freed.append(1) or True), \
                mock.patch("titi.thumb.gpu_lock", mock.MagicMock()):
            name = thumb.generate(CFG, "a prompt", Path(d) / "x.png", 7)
        self.assertEqual(name, "realvis")
        self.assertIn("z_image_turbo", calls[0])
        self.assertIn("RealVisXL", calls[1])
        self.assertIn("painting", calls[1])                               # negative chung
        self.assertTrue(freed)
        for c in calls:
            self.assertNotIn("RealESRGAN", c)

    def test_workflows_no_removed_models(self):
        for f in ("comfy_workflow_zimage.json", "comfy_workflow_realvis.json"):
            t = (ROOT / "config" / f).read_text(encoding="utf-8")
            for w in ("RealESRGAN", "IPAdapter", "CLIPVision", "sd_xl_base", "sdxl_lightning"):
                self.assertNotIn(w, t, f)
        for f in ("comfy_workflow.json", "comfy_workflow_lightning.json", "comfy_workflow_realvis_ipa.json"):
            self.assertFalse((ROOT / "config" / f).exists(), f)


class LintVN(unittest.TestCase):
    def test_banned_in_appearance(self):
        b = copy.deepcopy(BIBLE)
        b["characters"][0]["appearance"] += ", silk qipao"
        msgs = [i.message for i in issues(script("[DẪN] a."), b) if i.level == "error"]
        self.assertTrue(any("appearance" in m and "qipao" in m for m in msgs))
        self.assertFalse([i for i in issues(script("[DẪN] a.")) if i.level == "error"])

    def test_no_shot_rules(self):
        rep = lint(parse(script("[DẪN] Lan đứng dưới mưa.")), CFG, BIBLE, index=1)
        self.assertFalse({"shot", "shot_tuổi", "shot_nhân_vật", "cận_cảnh"} & {i.rule for i in rep.issues})
        self.assertNotIn("shots", rep.stats)

    def test_duration_blocking(self):
        long = "\n".join(["[DẪN] " + "một hai ba bốn năm sáu bảy tám chín mười " * 3 + "."] * 8)   # ~8 × 30 âm tiết ≈ 1 phút
        rep = lint(parse(script(long + "\n" + long)), CFG, BIBLE, index=1)
        self.assertTrue(any(i.rule == "thời_lượng" and i.level == "error" for i in rep.issues))


class TmpStory(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        pipe = copy.deepcopy(CFG.pipeline)
        pipe["paths"].update({"stories": str(self.tmp / "stories"), "registry": str(self.tmp / "registry.json"),
                              "cache": str(self.tmp / "cache")})
        self.cfg = C.Config(**{**CFG.__dict__, "pipeline": pipe})
        self.st = Story.create(self.cfg, "thử việt hóa")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)


class RemakeRules(TmpStory):
    def test_split_and_variants(self):
        b = {"parts": [{"part": 1, "beats": [1, 2], "target_min": 2}, {"part": 2, "beats": [3], "target_min": 2}],
             "characters": copy.deepcopy(BIBLE["characters"])}
        remake.split_minutes(b, 5)
        self.assertAlmostEqual(sum(p["target_min"] for p in b["parts"]), 5, places=1)
        remake.fill_variants(b)
        v = next(c for c in b["characters"] if c["key"] == "Lan_8tuoi")
        self.assertEqual((v["voice"], v["archetype"]), ("NỮ_trẻ", "con_dau_que"))

    def test_bible_rejects_chinese_appearance(self):
        b = copy.deepcopy(BIBLE)
        b["characters"][0]["appearance"] = "young woman in a red qipao with jade hairpin"
        with self.assertRaises(AssertionError):
            remake._vn_bible(b)
        remake._vn_bible(BIBLE)

    def test_shorten_keeps_hook_twist_ending(self):
        b = {"target_minutes": 1, "hook": {"peak_moment_beat": 3},
             "beats": [{"n": i, "new_twist": i == 2} for i in range(1, 6)],
             "parts": [{"part": 1, "beats": [1, 2, 3, 4, 5], "target_min": 1}]}
        line = "[DẪN] " + "một hai ba bốn năm sáu bảy tám chín mười " * 3 + "."
        text = "[PART:1]\n" + "".join(f"[BEAT:{n}]\n[SCENE:villa_living]\n" + "\n".join([line] * 6) + "\n" for n in range(1, 6))
        asked = []

        def comp(cfg, prompt, **kw):
            asked.append(prompt)
            return "[BEAT:4]\n[SCENE:villa_living]\n[DẪN] Ngắn.\n"

        with mock.patch.object(llm, "complete", comp):
            out = remake.shorten(self.cfg, self.st, b, text)
        self.assertEqual(len(asked), 1)
        self.assertIn("CHỈ VIẾT LẠI các nhịp 4", asked[0])               # 1 hook, 2 twist, 3 cao trào, 5 kết: giữ nguyên
        self.assertIn("RÚT GỌN", asked[0])
        self.assertLess(len(out), len(text))

    def test_fix_targets_lint_beats(self):
        b = {"beats": [{"n": 1}, {"n": 2}], "parts": [{"part": 1, "beats": [1, 2], "target_min": 1}], "characters": BIBLE["characters"]}
        text = "[PART:1]\n[BEAT:1]\n[SCENE:villa_living]\n[DẪN] a.\n[BEAT:2]\n[NAM:Minh|vui] Chào.\n[DẪN] b.\n"
        asked = []

        def comp(cfg, prompt, **kw):
            asked.append(prompt)
            return "[BEAT:2]\n[NỮ:Lan|vui] Chào.\n[DẪN] b.\n"

        with mock.patch.object(llm, "complete", comp):
            out = remake.run_fix(self.cfg, self.st, b, text, {"issues": []})
        self.assertIn("CHỈ VIẾT LẠI các nhịp 2", asked[0])
        self.assertIn("Minh", asked[0])
        self.assertIn("[NỮ:Lan|vui] Chào.", out)

    def test_gate1_blocked_by_lint(self):
        from titi import cli
        self.st.p("bible.json").write_text(json.dumps(BIBLE, ensure_ascii=False), encoding="utf-8")
        self.st.p("script.txt").write_text(script("[NAM:Minh|vui] Chào."), encoding="utf-8")
        self.st.mark("remake")
        a = mock.Mock(id=str(self.st.dir), gate="1", note="", force=None)
        with mock.patch.object(cli, "_tty", return_value=True), mock.patch("builtins.input", return_value=str(self.st.index)):
            with self.assertRaises(TitiError) as cm:
                cli.cmd_approve(self.cfg, a)
        self.assertIn("lỗi chặn", str(cm.exception))
        self.assertFalse(Story(self.cfg, str(self.st.dir)).done("gate1"))

    def test_approve_refused_without_tty(self):
        from titi import cli
        self.st.mark("remake")
        a = mock.Mock(id=str(self.st.dir), gate="1", note="", force=None)
        with mock.patch.object(cli, "_tty", return_value=False):
            with self.assertRaises(TitiError) as cm:
                cli.cmd_approve(self.cfg, a)
        self.assertIn("terminal", str(cm.exception))
        self.assertFalse(Story(self.cfg, str(self.st.dir)).done("gate1"))


if __name__ == "__main__":
    unittest.main()
