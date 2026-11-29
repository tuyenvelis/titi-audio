"""Hai model theo loại SHOT (Z-Image có người / RealVisXL không người), sinh theo lô, tuổi bằng chữ + negative trẻ,
ước lượng tuổi, so mặt "cùng một người?", thumbnail cảm xúc mạnh nhất, REVIEW.md liệt kê ảnh gắn cờ.
Không gọi LLM/ComfyUI thật."""
import copy
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from titi import config as C
from titi import qa, shot_review, shots
from titi.project import Story

CFG = C.load()
BIBLE = {"target_minutes": 1,
         "characters": [
             {"key": "Lan", "name": "Nguyễn Ngọc Lan", "age": 27, "voice": "NỮ_trẻ",
              "appearance": "slender Vietnamese woman, 27, black hair tied low, cream cotton blouse"},
             {"key": "bà_Hồng", "name": "Trần Thị Hồng", "age": 59, "voice": "NỮ_trung_niên",
              "appearance": "Vietnamese woman, 59, black hair in a low bun, deep wrinkles, wrinkles, dark purple blouse"},
             {"key": "ông_Sáu", "name": "Lê Văn Sáu", "age": 66, "voice": "NAM_già",
              "appearance": "thin Vietnamese man, 66, white hair, deep wrinkles, brown checked shirt"}],
         "scenes": [{"code": "villa_living", "look": "modern villa living room in Saigon"}],
         "hook": {"peak_moment_beat": 1}}


def script(body: str) -> str:
    return "[PART:1]\n[BEAT:1]\n[SCENE:villa_living]\n[NL:VỪA]\n" + body + "\n[DẪN] Một câu.\n"


class Kinds(unittest.TestCase):
    def test_people_detection(self):
        self.assertEqual(shots.shot_kind({"chars": ["Lan"], "desc": "phòng trống"}), shots.PEOPLE)
        self.assertEqual(shots.shot_kind({"chars": [], "desc": "một người đàn ông đứng dưới mưa"}), shots.PEOPLE)
        self.assertEqual(shots.shot_kind({"chars": [], "desc": "phòng khách vắng người, đèn vàng"}), shots.NO_PEOPLE)
        self.assertEqual(shots.shot_kind({"chars": [], "desc": "cổng biệt thự trong mưa"}), shots.NO_PEOPLE)
        S = shots.settings(CFG)
        self.assertEqual(shots.shot_model(S, {"chars": ["Lan"], "desc": ""}), "zimage")
        self.assertEqual(shots.shot_model(S, {"chars": [], "desc": "chiếc vali đen"}), "realvis")

    def test_plan_ipa_only_realvis(self):
        S = shots.settings(CFG)
        z = shots.plan(S, "zimage", with_ref=True)
        self.assertEqual(z[0][0], "zimage")                                   # Z-Image không bao giờ đi với IP-Adapter
        self.assertFalse(any(n.startswith("zimage+") for n, _ in z))
        r = shots.plan(S, "realvis", with_ref=True)
        self.assertEqual(r[0][0], "realvis+ipa")
        self.assertEqual(shots.plan(S, "realvis", with_ref=False)[0][0], "realvis")
        self.assertEqual(S["ip_weight"], 0.5)

    def test_generate_values(self):
        S = shots.settings(CFG)
        seen = []
        with mock.patch.object(shots, "_gen", lambda cfg, wf, v, out: seen.append((wf.name, v)) or out):
            shots.generate(CFG, "p", Path("x.png"), 1920, 1088, 7, lambda: "titi/ref.png", S, {}, model="realvis", neg="N")
            shots.generate(CFG, "p", Path("x.png"), 1920, 1088, 7, None, S, {}, model="zimage")
        (wf1, v1), (wf2, v2) = seen
        self.assertEqual((wf1, v1["REF"], v1["IPW"], v1["NEG"]), ("comfy_workflow_realvis_ipa.json", "titi/ref.png", 0.5, "N"))
        self.assertEqual((wf2, v2["GW"], v2["GH"], v2["CFG"]), ("comfy_workflow_zimage.json", 1536, 864, 1.0))
        self.assertNotIn("REF", v2)


class Ages(unittest.TestCase):
    def test_age_words_and_negative(self):
        idx = shots.char_index(BIBLE)
        h = shots.appearance(idx["bà_Hồng"], cfg=CFG)
        self.assertTrue(h.startswith("fifty-nine year old woman, black hair with few grey strands, smooth skin"))
        self.assertNotIn("deep wrinkles", h)                                  # cụm làm già bị bỏ với người < 65
        self.assertNotIn(", wrinkles,", h)
        self.assertIn("deep wrinkles", shots.appearance(idx["ông_Sáu"]))      # 66 tuổi giữ nguyên
        self.assertIn("sixty-six year old man, grey hair", shots.age_hint(idx["ông_Sáu"]))
        self.assertEqual(shots.num_en(56), "fifty-six")
        S = shots.settings(CFG)
        self.assertTrue(shots.shot_negative(S, [idx["Lan"], idx["bà_Hồng"]]).endswith("elderly, white hair, deep wrinkles"))
        self.assertEqual(shots.shot_negative(S, [idx["Lan"], idx["ông_Sáu"]]), S["negative"])
        self.assertEqual(shots.shot_negative(S, []), S["negative"])
        # tóc đã có màu trong bible → không chèn "black hair"
        self.assertNotIn("black hair", shots.age_hint({"age": 50, "voice": "NAM", "appearance": "man, grey hair, glasses"}))

    def test_face_traits_fixed(self):
        a = shots.face_traits(CFG, {"key": "Khang"})
        self.assertTrue(a)
        self.assertEqual(a, shots.face_traits(CFG, {"key": "Khang_8tuoi", "variant_of": "Khang"}))
        self.assertEqual(shots.face_traits(CFG, {"key": "x", "face": "custom face"}), "custom face")

    def test_outfit_per_scene(self):
        c = {"key": "Lan", "age": 27, "voice": "NỮ", "appearance": "woman, cream blouse", "outfits": {"office": "woman, grey suit"}}
        self.assertIn("grey suit", shots.appearance(c, "office"))
        self.assertIn("cream blouse", shots.appearance(c, "villa_living"))

    def test_verdict_age(self):
        v = shot_review.verdict({"matches": True, "main_age_est": 70}, main_age=56, tolerance=8)
        self.assertFalse(v["ok"])
        self.assertTrue(v["age_off"])
        self.assertTrue(any("70" in i for i in v["issues"]))
        self.assertTrue(shot_review.verdict({"matches": True, "main_age_est": 62}, main_age=56)["ok"])
        self.assertTrue(shot_review.verdict({"matches": True, "main_age_est": None}, main_age=56)["ok"])

    def test_seed_per_character(self):
        st = mock.Mock(id="s1")
        a = shots.shot_seed(st, {"chars": ["Lan"], "desc": "a"})
        self.assertEqual(a, shots.shot_seed(st, {"chars": ["Lan", "bà_Hồng"], "desc": "b"}))
        self.assertEqual(a, shots.char_seed(st, "Lan"))
        self.assertNotEqual(shots.retry_seed(a, 1), a)


class Climax(unittest.TestCase):
    def test_pick(self):
        S = shots.settings(CFG)
        rows = [{"n": 0, "beat": 1, "chars": [], "kind": "không_người", "desc": "cổng sắt, khóc", "angle": "toàn"},
                {"n": 1, "beat": 1, "chars": ["Lan"], "kind": "có_người", "desc": "Lan nhìn ra cửa", "angle": "cận"},
                {"n": 2, "beat": 1, "chars": ["Lan"], "kind": "có_người", "desc": "Lan khóc nức nở, nước mắt", "angle": "trung"},
                {"n": 3, "beat": 2, "chars": ["Lan"], "kind": "có_người", "desc": "Lan gào khóc, run rẩy, nước mắt đẫm", "angle": "cận"}]
        self.assertEqual(shots.pick_climax(S, rows, 1)["n"], 2)
        self.assertEqual(shots.pick_climax(S, rows, 7)["n"], 3)


class Run(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        pipe = copy.deepcopy(CFG.pipeline)
        pipe["paths"].update({"stories": str(self.tmp / "stories"), "registry": str(self.tmp / "registry.json"),
                              "cache": str(self.tmp / "cache")})
        pipe["shots"] = {**pipe.get("shots", {}), "self_review": True, "review_retries": 2, "identity_check": True}
        self.cfg = C.Config(**{**CFG.__dict__, "pipeline": pipe})
        self.st = Story.create(self.cfg, "thử hai model")
        self.st.p("bible.json").write_text(json.dumps(BIBLE, ensure_ascii=False), encoding="utf-8")
        body = "\n".join(["[SHOT: cận | Lan | Lan ngồi một mình | ]", "[DẪN] a.",
                          "[SHOT: toàn | - | phòng khách vắng | ]", "[DẪN] b.",
                          "[SHOT: trung | Lan, bà_Hồng | Lan đứng cạnh bà Hồng | ]", "[DẪN] c.",
                          "[SHOT: toàn | - | chiếc vali đen | ]"])
        self.st.p("script.txt").write_text(script(body), encoding="utf-8")
        self.st.mark("remake")
        self.st.mark("gate1")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_batches_review_identity(self):
        events = []

        def gen(cfg, prompt, out, w, h, seed, ref, S, stats, model=None, neg=None):
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(b"png")
            events.append(("gen", model, out.name, seed, neg))
            stats.setdefault("times", {}).setdefault(model, []).append(1.0)
            stats["last_mode"] = model
            return out

        verdicts = {"phòng khách vắng": [False, True]}

        def rv(cfg, path, desc, chars=None, people=None, main=None, age_tolerance=8):
            events.append(("review", Path(path).name))
            ok = (verdicts.get(desc) or [True]).pop(0) if verdicts.get(desc) else True
            return {"ok": ok, "issues": [] if ok else ["có chữ"], "main_age_est": 30 if main else None}

        id_scores = [{"Lan": 3}, {"Lan": 8}]

        def same(cfg, path, pairs):
            events.append(("same", Path(path).name, tuple(p["ref"] for p in pairs)))
            return {"scores": id_scores.pop(0), "reasons": {}}

        import titi.assets as AS
        with mock.patch.object(shots, "generate", gen), mock.patch.object(AS, "comfy_alive", return_value=True), \
                mock.patch.object(AS, "comfy_free", side_effect=lambda cfg: events.append(("free",))), \
                mock.patch.object(shots, "translate", lambda cfg, st, ss: {shots.sha1(s["desc"], s["props"]): s["desc"] for s in ss}), \
                mock.patch.object(shot_review, "review_image", rv), mock.patch.object(shot_review, "same_person", same):
            res = shots.run(self.cfg, self.st)
        gens = [e for e in events if e[0] == "gen"]
        models = [e[1] for e in gens]
        # lô Z-Image (2 chân dung + SHOT có người + sinh lại vì mặt) trước, rồi lô RealVisXL (không người + sinh lại)
        self.assertEqual(models, ["zimage"] * 5 + ["realvis"] * 3)
        frees = [i for i, e in enumerate(events) if e[0] == "free"]
        self.assertEqual(len(frees), 2)
        first_rv = next(i for i, e in enumerate(events) if e[0] == "gen" and e[1] == "realvis")
        self.assertLess(frees[0], first_rv)                                    # /free giữa hai lô
        self.assertEqual(res["kinds"], {"có_người": 2, "không_người": 2})
        self.assertEqual(set(res["per_model"]), {"zimage", "realvis"})
        # SHOT 2 (Lan + bà Hồng, đều < 65) có negative trẻ
        two = [e for e in gens if e[2].startswith("shot_002")]
        self.assertTrue(all(e[4].endswith("deep wrinkles") for e in two))
        # so mặt: SHOT 2 so với SHOT 0 (Lan một mình); 3 điểm → sinh lại seed khác; 8 điểm → đạt
        sames = [e for e in events if e[0] == "same"]
        self.assertEqual(len(sames), 2)
        self.assertTrue(all(e[2][0].startswith("shot_000") for e in sames))
        self.assertEqual(len({e[3] for e in two}), 2)
        r = json.loads(self.st.p("visual", "shots", "review.json").read_text(encoding="utf-8"))
        self.assertEqual(r["summary"]["flagged"], 0)
        self.assertEqual(r["summary"]["regenerated_shots"], 2)
        self.assertEqual(r["summary"]["identity_calls"], 2)
        row2 = next(x for x in r["shots"] if x["n"] == 2)
        self.assertEqual(row2["attempts"][0]["identity"]["min"], 3)
        self.assertFalse(row2["attempts"][0]["ok"])
        rows = json.loads(self.st.p("visual", "shots", "shots.json").read_text(encoding="utf-8"))["shots"]
        self.assertEqual([x["model"] for x in rows], ["zimage", "realvis", "zimage", "realvis"])


class ReviewMd(unittest.TestCase):
    def test_flagged_listed(self):
        tmp = Path(tempfile.mkdtemp())
        try:
            st = mock.Mock()
            st.p = lambda *a: tmp.joinpath(*a)
            (tmp / "visual" / "shots").mkdir(parents=True)
            (tmp / "visual" / "shots" / "review.json").write_text(json.dumps({
                "summary": {"reviewed": 5}, "flagged": [{"n": 3, "lineno": 40, "file": "shot_003_h_x.png", "chars": ["Lan"],
                                                          "issues": ["có chữ trong ảnh"]}]}), encoding="utf-8")
            L = qa.shot_flags_md(st)
            self.assertIn("1/5", L[1])
            self.assertIn("shot_003_h_x.png", L[2])
            self.assertIn("có chữ trong ảnh", L[2])
            (tmp / "visual" / "shots" / "review.json").write_text("{}", encoding="utf-8")
            self.assertEqual(qa.shot_flags_md(st), [])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
