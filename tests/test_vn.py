"""Việt hóa phần hình (config/vn_guard.yaml, scenes.yaml → vn_anchors, negative chung, tự duyệt ảnh) và các luật remake:
nhân vật/biến thể tuổi trong SHOT, SHOT nhất quán, thời lượng, vòng sửa, chặn DUYỆT 1. Không gọi LLM/ComfyUI thật."""
import copy
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from titi import config as C
from titi import llm, remake, shot_review, shots
from titi.lint import lint
from titi.project import Story
from titi.script import parse
from titi.util import ROOT

CFG = C.load()
BIBLE = {"target_minutes": 1,
         "characters": [
             {"key": "Lan", "name": "Nguyễn Ngọc Lan", "age": 27, "voice": "NỮ_trẻ", "archetype": "con_dau_que",
              "appearance": "slender Vietnamese woman, 27, black hair tied low, cream cotton blouse"},
             {"key": "Lan_8tuoi", "variant_of": "Lan", "age": 8, "appearance": "thin Vietnamese girl, 8, two short pigtails, blue school uniform"},
             {"key": "bà_Hồng", "name": "Trần Thị Hồng", "age": 58, "voice": "NỮ_trung_niên", "archetype": "me_chong_quyen_quy",
              "appearance": "elegant Vietnamese woman, 58, grey bob haircut, dark green silk blouse, pearl necklace"}],
         "scenes": [{"code": "villa_living", "look": "modern villa living room in Saigon, glossy tiled floor, potted areca palms"}]}


def script(body: str) -> str:
    return "[PART:1]\n[BEAT:1]\n[SCENE:villa_living]\n[NL:VỪA]\n" + body + "\n[DẪN] Một câu.\n"


def issues(text: str, bible=None, rules=("việt_hóa", "shot_tuổi", "shot_nhân_vật", "shot", "nhân_vật")):
    rep = lint(parse(text), CFG, bible or BIBLE, index=1)
    return [i for i in rep.issues if i.rule in rules]


class Guard(unittest.TestCase):
    def test_negative_shared(self):
        neg = shots.negative_prompt(CFG, style="digital painting, painterly illustration")
        for w in ("chinese characters", "hanzi", "kanji", "calligraphy", "couplets", "scroll painting", "red lanterns", "chinese architecture",
                  "curved roof", "pagoda", "temple", "hanfu", "qipao", "cheongsam", "kimono", "chinese palace", "ancient china", "japanese",
                  "korean hanbok", "oriental", "imperial", "dim sum", "pale skin", "ghostly", "horror", "creepy", "zombie", "scars", "wounds",
                  "blemishes", "red marks", "dirty skin", "gloomy", "deformed", "extra fingers", "distorted face"):
            self.assertIn(w, neg)
        self.assertIn("photorealistic", neg)                       # chất liệu tranh: chặn ảnh chụp
        a = shots.negative_prompt(CFG, "extra thing")                # chất liệu duy nhất: chân thật → chặn nét vẽ
        for w in ("painting", "sketch", "brush strokes", "drawing", "cartoon", "flat colors", "extra thing"):
            self.assertIn(w, a)
        self.assertNotIn("photorealistic", a)

    def test_single_style(self):
        self.assertEqual(shots.style_text(CFG), "photorealistic, candid film still, natural skin texture, realistic lighting")
        self.assertEqual(shots.style_text(CFG), CFG.characters["style_prompt"])
        self.assertEqual(shots.style_text(CFG, "x style"), "x style")      # chất liệu truyền tường minh (tools/material_grid.py)
        self.assertFalse(hasattr(shots, "style_presets"))
        self.assertNotIn("style_presets", CFG.characters)

    def test_no_hardcoded_painterly(self):
        for f in ("titi/shots.py", "titi/assets.py", "titi/thumb.py"):
            code = (ROOT / f).read_text(encoding="utf-8").lower()
            for w in ("painterly", "digital painting", "brush strokes"):
                self.assertNotIn(w, code, f"{f} còn '{w}' cứng")

    def test_every_scene_has_anchors(self):
        for code, sc in CFG.scenes["scenes"].items():
            va = sc.get("vn_anchors") or {}
            self.assertGreaterEqual(len(va.get("interior") or []) + len(va.get("exterior") or []), 4, code)
            self.assertTrue(va.get("exterior" if sc.get("outdoor") else "interior"), code)


class Prompt(unittest.TestCase):
    class St:
        id = "t-vn"

        def bible(self):
            return BIBLE

    def test_shot_prompt(self):
        st = self.St()
        s = {"scene": "villa_living", "angle": "trung", "chars": ["Lan"], "desc": "Lan ngồi một mình", "props": ""}
        p = shots.shot_prompt(CFG, st, {**s, "seed": 5}, "the young woman sits alone under warm lantern light")
        self.assertTrue(p.startswith(shots.style_text(CFG)))
        self.assertIn("Southeast Asian facial features", p)
        self.assertNotIn("lantern", p.lower())
        anchors = [a for a in CFG.scenes["scenes"]["villa_living"]["vn_anchors"]["interior"] if a in p]
        self.assertGreaterEqual(len(anchors), 2)
        self.assertNotIn("altar", p)                                       # phòng khách thường: không tự chèn bàn thờ
        self.assertEqual(p, shots.shot_prompt(CFG, st, {**s, "seed": 5}, "the young woman sits alone under warm lantern light"))
        empty = shots.shot_prompt(CFG, st, {"scene": "family_feast", "angle": "toàn", "chars": [], "desc": "mâm cỗ trước bàn thờ", "props": ""},
                                  "a feast tray in front of the altar")
        self.assertIn("no people", empty)
        self.assertIn("framed family photos", empty)
        self.assertNotIn("Southeast Asian", empty)

    def test_variant_and_child_age(self):
        idx = shots.char_index(BIBLE)
        self.assertEqual(idx["Lan_8tuoi"]["voice"], "NỮ_trẻ")       # kế thừa từ nhân vật gốc
        self.assertIn("eight year old Vietnamese girl", shots.appearance(idx["Lan_8tuoi"]))
        self.assertIn("fifty-eight year old woman", shots.cast_prompt(CFG, idx["bà_Hồng"]))

    def test_anchors_interior_exterior(self):
        for seed in range(6):
            out = shots.vn_anchors(CFG, "villa_night", seed, "Khang đứng trước cổng biệt thự trong mưa")
            self.assertTrue(all(a in CFG.scenes["scenes"]["villa_night"]["vn_anchors"]["exterior"] for a in out), out)
            self.assertFalse(any("tiled floor" in a for a in out))
            inn = shots.vn_anchors(CFG, "street_night_rain", seed, "Bảo ngồi trong phòng nhìn mưa")
            self.assertTrue(all(a in CFG.scenes["scenes"]["street_night_rain"]["vn_anchors"]["interior"] for a in inn), inn)
        self.assertTrue(shots.is_exterior(CFG, "countryside", ""))
        self.assertFalse(shots.is_exterior(CFG, "villa_living", ""))

    def test_cast_and_age(self):
        c = {"key": "bà_Lan", "age": 56, "voice": "NỮ_trung_niên", "appearance": "gentle Vietnamese woman, short wavy hair"}
        p = shots.cast_prompt(CFG, c)
        self.assertIn("three-quarter view", p)
        self.assertNotIn("looking at viewer", p)
        self.assertNotIn("beige", p)
        self.assertIn("fifty-six year old woman, black hair with few grey strands, smooth skin", p)
        self.assertNotIn("deeply wrinkled", shots.age_hint({**c, "age": 72}))

    def test_anchors_topic(self):
        a = shots.vn_anchors(CFG, "cafe", 1, "cả nhà gói bánh chưng đón Tết")
        tet = CFG.scenes["vn_topics"]["tet"]["anchors"]
        self.assertTrue(any(x in tet for x in a))
        self.assertLessEqual(len(a), 3)


class LintVN(unittest.TestCase):
    def test_banned_in_shot_look_appearance(self):
        iss = issues(script("[SHOT: trung | Lan | Lan đứng dưới dãy đèn lồng đỏ trước câu đối | ]"))
        self.assertTrue(any(i.level == "error" and "đèn lồng" in i.message for i in iss))
        b = copy.deepcopy(BIBLE)
        b["scenes"][0]["look"] = "old house with a small pagoda gate and red lanterns"
        b["characters"][0]["appearance"] += ", silk qipao"
        msgs = [i.message for i in issues(script("[SHOT: trung | Lan | Lan đứng | ]"), b) if i.level == "error"]
        self.assertTrue(any("look" in m and "pagoda" in m for m in msgs))
        self.assertTrue(any("appearance" in m and "qipao" in m for m in msgs))

    def test_word_boundaries(self):
        iss = issues(script("[SHOT: cận | - | bát canh chua trên bàn, chiếc ghế cô đơn trong phòng khách không người | bát canh]"))
        self.assertEqual([i for i in iss if i.level == "error"], [])

    def test_altar_needs_photo(self):
        self.assertTrue(any(i.level == "warn" and "bàn thờ" in i.message
                            for i in issues(script("[SHOT: toàn | Lan | Lan thắp hương trước bàn thờ | ]"))))
        self.assertFalse(any("bàn thờ" in i.message for i in issues(script("[SHOT: toàn | Lan | Lan thắp hương trước bàn thờ có ảnh thờ | ]"))))

    def test_child_needs_variant(self):
        bad = issues(script("[SHOT: toàn | Lan | Cô bé tám tuổi chạy trên đường đất đỏ | ]"))
        self.assertTrue(any(i.rule == "shot_tuổi" and i.level == "error" for i in bad))
        ok = issues(script("[SHOT: toàn | Lan_8tuoi | Cô bé Lan tám tuổi chạy trên đường đất đỏ | ]"))
        self.assertFalse([i for i in ok if i.level == "error"])

    def test_people_vs_column(self):
        iss = issues(script("[SHOT: cận | - | Cậu Quang ngồi đầu bàn nhìn Lan | chén trà]"))
        msgs = " ".join(i.message for i in iss if i.level == "error")
        self.assertIn("Cậu Quang", msgs)                                    # nhân vật lạ
        self.assertIn("không có người", msgs)                               # cột "-" mà tả người
        self.assertIn("Lan", msgs)                                          # tả Lan mà không gắn
        iss = issues(script("[SHOT: trung | Lan | Lan rót trà, bà Hồng quay mặt đi | ấm trà]"))
        self.assertTrue(any("Hồng" in i.message and i.level == "error" for i in iss))
        self.assertFalse([i for i in issues(script("[SHOT: trung | Lan, bà_Hồng | Lan rót trà, bà Hồng quay mặt đi | ấm trà]"))
                          if i.level == "error"])

    def test_duration_blocking(self):
        long = "\n".join(["[DẪN] " + "một hai ba bốn năm sáu bảy tám chín mười " * 3 + "."] * 8)   # ~8 × 30 âm tiết ≈ 1 phút
        rep = lint(parse(script("[SHOT: cận | Lan | Lan khóc | ]\n" + long + "\n" + long)), CFG, BIBLE, index=1)
        self.assertTrue(any(i.rule == "thời_lượng" and i.level == "error" for i in rep.issues))

    @unittest.skipUnless((ROOT / ".cache/e2e/lint_fixture_vieneu_real/script.txt").exists(), "không có truyện thật")
    def test_real_story(self):
        d = ROOT / ".cache/e2e/lint_fixture_vieneu_real"
        b = json.loads((d / "bible.json").read_text(encoding="utf-8"))
        rep = lint(parse((d / "script.txt").read_text(encoding="utf-8")), CFG, b, index=1)
        errs = " | ".join(i.message for i in rep.errors)
        for w in ("pagoda", "lantern", "đèn lồng", "Cậu Quang", "Ông Phúc", "trẻ em"):
            self.assertIn(w, errs)
        self.assertTrue(any(i.rule == "shot_tuổi" and i.lineno == 84 for i in rep.errors))


class Review(unittest.TestCase):
    def test_verdict(self):
        v = shot_review.verdict({"chinese_japanese": True, "text": False, "horror_or_marks": False, "deformed": False, "matches": True,
                                 "issues": [], "notes": "x"})
        self.assertFalse(v["ok"])
        self.assertIn("yếu tố Trung/Nhật/cổ trang", v["issues"])
        self.assertTrue(shot_review.verdict({"matches": True})["ok"])
        self.assertFalse(shot_review.verdict({"matches": False})["ok"])
        # "Lan khóc" mà mặt bình thản: cảm xúc chính sai = blocker dù model ghi "lệch nhỏ"
        v = shot_review.verdict({"emotion_ok": False, "matches": True, "issues": [{"issue": "không thấy nước mắt", "severity": "minor"}]})
        self.assertFalse(v["ok"])
        self.assertFalse(v["matches"])
        self.assertTrue(any(i["severity"] == "blocker" for i in v["issues_detail"]))
        self.assertFalse(shot_review.verdict({"action_ok": False})["ok"])                 # khoanh tay → tay đặt trên bàn
        self.assertFalse(shot_review.verdict({"looks_older": True})["ok"])                # 56 tuổi trông 70
        v = shot_review.verdict({"issues": [{"issue": "thiếu bình hoa nền", "severity": "minor"}]})
        self.assertTrue(v["ok"])                                                          # chỉ lệch phụ → vẫn đạt
        self.assertEqual(v["issues"], ["thiếu bình hoa nền"])
        self.assertFalse(shot_review.verdict({"issues": [{"issue": "biển hiệu có chữ", "severity": "blocker"}]})["ok"])

    def test_review_image_read_tool_only_here(self):
        seen = []

        def fake_run(cmd, input=None, cwd=None, **kw):
            seen.append((cmd, cwd))
            out = {"type": "result", "result": '{"chinese_japanese": false, "text": true, "horror_or_marks": false, "deformed": false, '
                   '"matches": true, "issues": ["chữ giả"], "notes": "n"}', "is_error": False, "terminal_reason": "completed"}
            return mock.Mock(stdout=json.dumps(out).encode(), stderr=b"", returncode=0)

        cfg = C.Config(**{**CFG.__dict__, "pipeline": {**CFG.pipeline, "llm": {**CFG.pipeline["llm"], "provider": "claude_code"}}})
        with mock.patch.object(llm.shutil, "which", return_value="claude"), mock.patch.object(llm.subprocess, "run", fake_run):
            r = shot_review.review_image(cfg, Path(tempfile.gettempdir()) / "a.png", "Lan khóc", ["Lan"])
            llm.complete(cfg, "x")
        self.assertFalse(r["ok"])
        self.assertTrue(r["text"])
        (cmd1, cwd1), (cmd2, _) = seen
        self.assertEqual(cmd1[cmd1.index("--tools") + 1], "Read")
        self.assertEqual(Path(cwd1), Path(tempfile.gettempdir()))
        self.assertEqual(cmd2[cmd2.index("--tools") + 1], "")          # mọi lần gọi khác vẫn tắt công cụ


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


class ShotsSelfReview(TmpStory):
    def test_retry_then_flag(self):
        st = self.st
        b = copy.deepcopy(BIBLE)
        st.p("bible.json").write_text(json.dumps(b, ensure_ascii=False), encoding="utf-8")
        st.p("script.txt").write_text(script("[SHOT: cận | Lan | Lan khóc | ]\n[DẪN] a.\n[SHOT: toàn | - | phòng khách vắng | ]"), encoding="utf-8")
        st.mark("remake")
        st.mark("gate1")
        self.cfg.pipeline["shots"] = {**self.cfg.pipeline.get("shots", {}), "self_review": True, "review_retries": 2, "ipadapter": False}
        made = []

        def gen(cfg, prompt, out, w, h, seed, ref, S, stats, **kw):
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(b"png")
            made.append((out.name, seed))
            return out

        verdicts = {"Lan khóc": [False, True], "phòng khách vắng": [False, False, False]}

        def rv(cfg, path, desc, chars=None, people=None, **kw):
            self.assertTrue(people is None or all("tuổi" in x for x in people))
            ok = verdicts[desc.split(" (")[0]].pop(0)
            return {"ok": ok, "issues": [] if ok else ["có chữ trong ảnh"], "chinese_japanese": False, "text": not ok,
                    "horror_or_marks": False, "deformed": False, "matches": True, "notes": ""}

        import titi.assets as AS
        with mock.patch.object(shots, "generate", gen), mock.patch.object(AS, "comfy_alive", return_value=True), \
                mock.patch.object(AS, "comfy_free"), mock.patch.object(shots, "translate", lambda cfg, st, ss: {
                    shots.sha1(s["desc"], s["props"]): s["desc"] for s in ss}), \
                mock.patch.object(shot_review, "review_image", rv):
            shots.run(self.cfg, st)
        r = json.loads(st.p("visual", "shots", "review.json").read_text(encoding="utf-8"))
        self.assertEqual(r["summary"]["reviewed"], 2)
        self.assertEqual(r["summary"]["flagged"], 1)
        self.assertEqual(r["summary"]["calls"], 2 + 3)
        self.assertEqual(r["flagged"][0]["desc"], "phòng khách vắng")
        rows = json.loads(st.p("visual", "shots", "shots.json").read_text(encoding="utf-8"))["shots"]
        self.assertNotEqual(rows[0]["seed_used"], rows[0]["seed"])        # đạt ở seed thứ 2
        self.assertTrue(rows[1]["flag"])
        shot_seeds = [s for n, s in made if n.startswith("shot_")]
        self.assertEqual(len(shot_seeds), 2 + 3)                           # SHOT 1: 2 lần, SHOT 2: 1 + 2 lần sinh lại
        self.assertEqual(len(set(shot_seeds)), 5)                          # mỗi lần sinh lại là seed khác


class RemakeRules(TmpStory):
    def test_split_and_variants(self):
        b = {"parts": [{"part": 1, "beats": [1, 2], "target_min": 2}, {"part": 2, "beats": [3], "target_min": 2}],
             "characters": copy.deepcopy(BIBLE["characters"])}
        remake.split_minutes(b, 5)
        self.assertAlmostEqual(sum(p["target_min"] for p in b["parts"]), 5, places=1)
        remake.fill_variants(b)
        v = next(c for c in b["characters"] if c["key"] == "Lan_8tuoi")
        self.assertEqual((v["voice"], v["archetype"]), ("NỮ_trẻ", "con_dau_que"))

    def test_bible_rejects_chinese_look(self):
        b = copy.deepcopy(BIBLE)
        b["scenes"][0]["look"] = "courtyard with red lanterns and a pagoda gate"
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
        text = ("[PART:1]\n[BEAT:1]\n[SCENE:villa_living]\n[SHOT: toàn | - | phòng khách | ]\n[DẪN] a.\n[BEAT:2]\n"
                "[SHOT: cận | Minh | Minh cười | ]\n[DẪN] b.\n")
        lint_rep = {"issues": [{"level": "error", "rule": "shot", "message": "SHOT có nhân vật 'Minh' không có trong bible", "lineno": 7}]}
        asked = []

        def comp(cfg, prompt, **kw):
            asked.append(prompt)
            return "[BEAT:2]\n[SHOT: cận | Lan | Lan cười | ]\n[DẪN] b.\n"

        with mock.patch.object(llm, "complete", comp):
            out = remake.run_fix(self.cfg, self.st, b, text, {"issues": []}, lint_rep)
        self.assertIn("CHỈ VIẾT LẠI các nhịp 2", asked[0])
        self.assertIn("Minh", asked[0])
        self.assertIn("[SHOT: cận | Lan | Lan cười | ]", out)

    def test_gate1_blocked_by_lint(self):
        from titi import cli
        from titi.util import TitiError
        self.st.p("bible.json").write_text(json.dumps(BIBLE, ensure_ascii=False), encoding="utf-8")
        self.st.p("script.txt").write_text(script("[SHOT: cận | Minh | Minh cười | ]"), encoding="utf-8")
        self.st.mark("remake")
        a = mock.Mock(id=str(self.st.dir), gate="1", note="", force=False)
        with self.assertRaises(TitiError) as cm:
            cli.cmd_approve(self.cfg, a)
        self.assertIn("lỗi chặn", str(cm.exception))
        self.assertFalse(Story(self.cfg, str(self.st.dir)).done("gate1"))


if __name__ == "__main__":
    unittest.main()
