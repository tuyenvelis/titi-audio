"""Vòng sửa remake hội tụ: tự sửa tất định (titi/autofix.py), luật tỉ lệ cận cảnh, thứ bậc anh chị em cùng tuổi, không nhận bản
viết lại làm tăng lỗi chặn, giữ tag cấu trúc, gọi lại nhịp còn lỗi kèm lỗi mới nhất. Không gọi LLM thật."""
import copy
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from titi import config as C
from titi import llm, remake
from titi.autofix import autofix, blocking
from titi.kinship import Family
from titi.lint import lint
from titi.project import Story
from titi.script import parse

CFG = C.load()


def P(key, ten, gioi, tuoi, thu=""):
    return {"key": key, "ho_ten": ten, "gioi": gioi, "tuoi": tuoi, **({"thu": thu} if thu else {})}


FAM = {"vung": "nam", "goi_bo_me": "ba/má", "goc_nhin": "ngôi thứ nhất:Khang",
       "persons": [P("ông_Phúc", "Hoàng Phúc", "nam", 62), P("bà_Hồng", "Trần Thị Hồng", "nữ", 59),
                   P("Khang", "Hoàng Minh Khang", "nam", 24, "Hai"), P("Tín", "Hoàng Quốc Tín", "nam", 24, "Ba"),
                   P("Dũng", "Đoàn Văn Dũng", "nam", 52), P("Lộc", "Trần Văn Lộc", "nam", 55)],
       "siblings": [["bà_Hồng", "Lộc"]],
       "parents": [{"con": "Khang", "bo": "ông_Phúc", "me": "bà_Hồng"}, {"con": "Tín", "bo": "ông_Phúc", "me": "bà_Hồng"}],
       "marriages": [{"chong": "ông_Phúc", "vo": "bà_Hồng"}]}


def bible(fam=None):
    fam = copy.deepcopy(fam or FAM)
    chars = [{"key": p["key"], "name": p["ho_ten"], "age": p["tuoi"], "voice": "NAM_trẻ" if p["gioi"] == "nam" else "NỮ_trẻ",
              "appearance": "Vietnamese person, modern clothes, neat short hair"} for p in fam["persons"]]
    return {"family": fam, "characters": chars,
            "beats": [{"n": i, "scene": "villa_living", "event": f"e{i}"} for i in (1, 2, 3)],
            "parts": [{"part": 1, "beats": [1, 2, 3], "target_min": 1}],
            "loops": [{"id": "L0", "open_min": 0, "close_min": 1}, {"id": "L1", "open_min": 0.1, "close_min": 0.5}]}


HEAD = "[PART:1]\n[BEAT:1]\n[SCENE:villa_living]\n[NL:VỪA]\n"


def errs(text, b=None, rule=None):
    out = lint(parse(text), CFG, b or bible(), index=1).errors
    return [i for i in out if rule is None or i.rule == rule]


class BirthOrder(unittest.TestCase):
    def test_same_age_siblings_need_thu(self):
        fam = copy.deepcopy(FAM)
        for p in fam["persons"]:
            p.pop("thu", None)
        e = Family.from_bible({"family": fam}).check()
        self.assertTrue(any("'Khang' và 'Tín'" in x and "thu" in x for x in e))
        f = Family.from_bible({"family": FAM})
        self.assertEqual(f.check(), [])
        self.assertEqual(f.relation("Tín", "Khang").address, "anh")     # Khang thứ Hai: Tín gọi anh
        self.assertEqual(f.relation("Khang", "Tín").address, "em")

    def test_calls(self):
        f = Family.from_bible({"family": FAM})
        self.assertTrue(f.calls("Khang", "bà_Hồng", "Má"))
        self.assertFalse(f.calls("Khang", "Tín", "anh"))


class Closeups(unittest.TestCase):
    def script(self, angles):
        body = ""
        for i, a in enumerate(angles):
            desc = "Khang bật khóc, nước mắt rơi" if i == 0 else f"Khang đứng nhìn ra cửa sổ lần {i}"
            body += f"[SHOT: {a} | Khang | {desc} | ]\n[DẪN] Câu số {i} kể chuyện trong phòng khách rộng lớn buổi tối.\n"
        return HEAD + body + "[LOOP_OPEN:L0]\n[DẪN] Kết.\n[LOOP_CLOSE:L0]\n"

    def test_ratio_rule_and_autofix(self):
        text = self.script(["cận"] * 6 + ["trung"] * 4)
        e = errs(text, rule="cận_cảnh")
        self.assertEqual(len(e), 1)
        self.assertIn("6/10", e[0].message)
        self.assertFalse(errs(self.script(["cận"] * 3 + ["trung"] * 7), rule="cận_cảnh"))
        self.assertFalse(errs(self.script(["cận"] * 4), rule="cận_cảnh"))            # ít SHOT quá: không xét
        new, log = autofix(CFG, bible(), text, 1)
        self.assertFalse(errs(new, rule="cận_cảnh"))
        shots = [e.value for e in parse(new).of("SHOT")]
        self.assertTrue(shots[0].startswith("cận"))                                   # cận có tín hiệu khóc: giữ
        self.assertEqual(sum(s.startswith("cận") for s in shots), 3)
        self.assertTrue(any("cận cảnh" in x for x in log))


class AutoFix(unittest.TestCase):
    def test_shot_column_and_loops_and_narration(self):
        text = (HEAD + "[SHOT: trung | Tín | Tín liếc sang Khang | ]\n[DẪN] Tôi gặp chú Dũng ở cổng.\n[LOOP_OPEN:L0]\n"
                "[DẪN] Chú cười với tôi.\n[BEAT:2]\n[SHOT: toàn | - | cổng sắt | ]\n[DẪN] Sáng hôm sau trời mưa.\n"
                "[LOOP_CLOSE:L1]\n[SFX:khong_co_ma]\n[DẪN] Hết.\n[LOOP_CLOSE:L0]\n")
        before = errs(text)
        rules = {i.rule for i in before}
        self.assertTrue({"shot_nhân_vật", "vòng_lặp", "danh_xưng", "mã_sfx"} <= rules, rules)
        new, log = autofix(CFG, bible(), text, 1)
        self.assertEqual(errs(new), [])
        self.assertIn("[SHOT: trung | Tín, Khang | Tín liếc sang Khang | ]", new)
        self.assertIn("[DẪN] Chú Dũng cười với tôi.", new)
        self.assertNotIn("khong_co_ma", new)
        self.assertLess(len(blocking(CFG, bible(), new, 1)), len(before))

    def test_listener_added_when_unique(self):
        text = HEAD + "[SHOT: trung | Khang, Lộc | Khang đứng trước Lộc | ]\n[NAM:Khang|buồn] Cậu ơi, con về rồi.\n"
        self.assertTrue(errs(text, rule="danh_xưng"))
        new, _ = autofix(CFG, bible(), text, 1)
        self.assertIn("[NAM:Khang|bình_thường @Lộc] Cậu ơi, con về rồi.", new)
        self.assertEqual(errs(new), [])

    def test_child_variant_swapped(self):
        b = bible()
        b["characters"].append({"key": "Khang_8tuoi", "variant_of": "Khang", "age": 8, "appearance": "Vietnamese boy, 8, short hair, school uniform"})
        text = HEAD + "[SHOT: trung | Khang | cậu bé Khang ngồi khóc ở bậc thềm | ]\n[DẪN] a.\n"
        self.assertTrue(errs(text, b, rule="shot_tuổi"))
        new, _ = autofix(CFG, b, text, 1)
        self.assertIn("[SHOT: trung | Khang_8tuoi | cậu bé Khang", new)
        self.assertFalse(errs(new, b, rule="shot_tuổi"))

    def test_never_increases(self):
        text = HEAD + "[SHOT: trung | Khang | Khang và Minh | ]\n[DẪN] a.\n"
        new, _ = autofix(CFG, bible(), text, 1)
        self.assertLessEqual(len(errs(new)), len(errs(text)))


class RestoreTags(unittest.TestCase):
    def test_lost_and_extra_tags(self):
        old = ("[BEAT:2]\n[SCENE:villa_living]\n[SHOT: trung | Khang | Khang | ]\n[DẪN] a.\n[LOOP_OPEN:L1]\n[REHOOK]\n[DẪN] b.\n"
               "[DẪN] c.\n")
        new = "[BEAT:2]\n[SHOT: trung | Khang | Khang | ]\n[DẪN] a2.\n[DẪN] b2.\n[LOOP_CLOSE:L0]\n[DẪN] c2.\n"
        out = remake.restore_tags(old, new)
        kinds = [(e.kind, e.value) for e in parse(out).events]
        self.assertIn(("LOOP_OPEN", "L1"), kinds)
        self.assertIn(("REHOOK", ""), kinds)
        self.assertIn(("SCENE", "villa_living"), kinds)
        self.assertNotIn(("LOOP_CLOSE", "L0"), kinds)
        i = [k for k, _ in kinds]
        self.assertLess(i.index("LOOP_OPEN"), i.index("REHOOK"))


class Helpers(unittest.TestCase):
    def test_salvage_strips_prompt_echo(self):
        raw = "NHỊP 2:\n<beat>\n[BEAT:2]\n[DẪN] a.\n</beat>\nGiải thích thêm.\n"
        self.assertEqual(remake.salvage(raw), "[BEAT:2]\n[DẪN] a.\n")
        self.assertFalse(parse(remake.salvage(raw)).errors)

    def test_score_penalises_duration_overshoot(self):
        b = {"target_minutes": 0.1}
        short = "[DẪN] một hai ba.\n"
        long = "[DẪN] " + "một hai ba bốn năm " * 20 + ".\n"
        self.assertEqual(remake.fix_score(CFG, b, short, [])[0], 0)
        self.assertGreater(remake.fix_score(CFG, b, long, []), remake.fix_score(CFG, b, short, []))


class FixLoop(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        pipe = copy.deepcopy(CFG.pipeline)
        pipe["paths"].update({"stories": str(self.tmp / "stories"), "registry": str(self.tmp / "registry.json")})
        self.cfg = C.Config(**{**CFG.__dict__, "pipeline": pipe})
        self.st = Story.create(self.cfg, "thử hội tụ")
        self.b = bible()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    TEXT = (HEAD + "[SHOT: trung | Khang | Khang đứng ở cổng | ]\n[DẪN] Mở đầu.\n[LOOP_OPEN:L0]\n"
            "[BEAT:2]\n[SHOT: trung | Khang | Khang và người lạ Bốn | ]\n[NAM:Khang|vui] Chào Bốn.\n[NAM:Huy|vui] Chào.\n"
            "[BEAT:3]\n[SHOT: toàn | - | sân trống | ]\n[DẪN] Kết.\n[LOOP_CLOSE:L0]\n")

    def test_rejects_worse_and_retries_with_fresh_errors(self):
        asked = []
        outs = [  # lần 1: thêm lỗi (2 key lạ) → bỏ; lần 2: sửa đúng
            "[BEAT:2]\n[SHOT: trung | Khang | Khang | ]\n[NAM:Huy|vui] a.\n[NAM:Bốn|vui] b.\n[NAM:Tư|vui] c.\n",
            "[BEAT:2]\n[SHOT: trung | Khang, Tín | Khang chào Tín | ]\n[NAM:Khang|vui] Chào em.\n[NAM:Tín|vui] Chào anh.\n"]

        def comp(cfg, prompt, **kw):
            asked.append(prompt)
            return outs.pop(0)

        n0 = len(errs(self.TEXT, self.b))
        stats = {}
        with mock.patch.object(llm, "complete", comp):
            out = remake.run_fix(self.cfg, self.st, self.b, self.TEXT, {"issues": []}, stats=stats)
        self.assertEqual(len(asked), 2)
        self.assertIn("LỖI CHẶN nhân_vật", asked[0])
        self.assertIn("[NAM:Huy|vui] Chào.", asked[0])                  # dòng lỗi được trích nguyên văn
        self.assertIn("Bản hiện tại", asked[0])
        self.assertIn("VẪN CÒN LỖI", asked[1])
        self.assertEqual(stats.get("rejected"), 1)
        self.assertLess(len(errs(out, self.b)), n0)
        self.assertNotIn("Huy", out)
        self.assertIn("[LOOP_OPEN:L0]", out)

    def test_family_fix_called_for_tree_errors(self):
        b = bible()
        for p in b["family"]["persons"]:
            p.pop("thu", None)
        good = copy.deepcopy(FAM)
        calls = []

        def cj(cfg, prompt, validate=None, **kw):
            calls.append(prompt)
            validate(good)
            return good

        text = HEAD + "[SHOT: trung | Khang | Khang | ]\n[DẪN] a.\n"
        with mock.patch.object(llm, "complete_json", cj), mock.patch.object(llm, "complete", lambda *a, **k: "[BEAT:1]\n"):
            remake.run_fix(self.cfg, self.st, b, text, {"issues": []})
        self.assertEqual(len(calls), 1)
        self.assertIn("không rõ ai lớn hơn", calls[0])
        self.assertEqual(b["family"], good)
        self.assertTrue(self.st.p("bible.json").exists())


if __name__ == "__main__":
    unittest.main()
