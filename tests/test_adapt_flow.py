"""Luồng remake rút gọn (12/2026): kiểm code mỗi lượt (4a), sửa theo câu (5), đặt AD_BREAK ở ranh giới cảnh (7), cổng S1.
Model được giả (không gọi LLM thật); ghi vào thư mục tạm."""
from __future__ import annotations

import copy
import shutil
import tempfile
import unittest
from pathlib import Path

from titi import config as C
from titi.adapt import gates
from titi.adapt import review as RV
from titi.adapt import translate as TR
from titi.adapt.clean import split_scenes
from titi.adapt.common import Ctx

CFG = C.load()


class _St:
    practice = True
    index = 0
    id = "000-thu"

    def __init__(self, d: Path):
        self.dir = d

    def p(self, *parts):
        return self.dir.joinpath(*parts)


class FakeCtx(Ctx):
    def __init__(self, replies: dict, tmp: Path):
        super().__init__(CFG, _St(tmp), practice=True)
        self.replies, self.prompts = replies, []

    def llm(self, prompt, *, role, step, system="", as_json=False, validate=None, tries=2):
        self.prompts.append((step, role, prompt))
        d = copy.deepcopy(self.replies[step.split(" ")[0]])
        if validate:
            validate(d)
        return d


LOC = {"persons": [{"entity": "E1", "key": "Vy", "name": "Trần Thảo Vy", "surname": "Trần", "given": "Vy", "gender": "nữ", "age": 30,
                    "role_vn": "trưởng phòng", "role_short": "trưởng phòng", "intro": "", "appearance": "", "voice": "", "src": "林薇",
                    "variants": ["林薇"], "narrator": True},
                   {"entity": "E2", "key": "Quân", "name": "Phạm Minh Quân", "surname": "Phạm", "given": "Quân", "gender": "nam", "age": 34,
                    "role_vn": "giám đốc", "role_short": "giám đốc", "intro": "", "appearance": "", "voice": "", "src": "周凯",
                    "variants": ["周凯"], "narrator": False}],
       "family": {}, "address": [], "companies": [], "places": [], "mechanisms": [], "money": [], "terms": [], "lexicon": {},
       "scene_codes": {"1": "office_open", "2": "office_open"}, "orgs": []}
SENTS = [{"n": 1, "zh": "我走进办公室。", "kind": "dẫn", "speaker": "E1", "listener": ""},
         {"n": 2, "zh": "周凯抬头看我。", "kind": "dẫn", "speaker": "E1", "listener": ""},
         {"n": 3, "zh": "你来晚了。", "kind": "thoại", "speaker": "E2", "listener": "E1"}]
P = {"id": 1, "scenes": [1], "starts": [1], "lines": [1, 3], "han": 17}


def bible():
    from titi.adapt.localize import bible_view
    b = bible_view(LOC)
    b.pop("family", None)
    return b


class CodeChecks(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.ctx = FakeCtx({}, self.tmp)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_code(self, raw):
        return TR.code_checks(self.ctx, LOC, bible(), P, TR.parse_marked(raw))[0]

    def test_clean_pass(self):
        raw = ("[BEAT:1]\n[SCENE:office_open]\n[DẪN] Tôi bước vào văn phòng. ⟦1⟧\n[DẪN] Anh Quân ngẩng lên nhìn tôi. ⟦2⟧\n"
               "[NAM:Quân|lạnh_lùng] Cô đến muộn rồi. ⟦3⟧\n")
        self.assertFalse([f for f in self.run_code(raw) if f["severity"] == "chặn"])

    def test_missing_line_anchored_to_id(self):
        raw = "[BEAT:1]\n[SCENE:office_open]\n[DẪN] Tôi bước vào văn phòng. ⟦1⟧\n[NAM:Quân|lạnh_lùng] Cô đến muộn rồi. ⟦3⟧\n"
        miss = [f for f in self.run_code(raw) if f["check"] == "phủ_dòng" and f["severity"] == "chặn"]
        self.assertEqual(len(miss), 1)
        self.assertEqual(miss[0]["src_lines"], [2])
        self.assertEqual(miss[0]["line"], 3)          # id câu dịch câu nguồn 1 (câu kề trước chỗ thiếu)

    def test_han_digits_duplicate(self):
        raw = ("[BEAT:1]\n[SCENE:office_open]\n[DẪN] Tôi bước vào văn phòng lúc 9 giờ. ⟦1⟧\n[DẪN] Anh Quân 周凯 ngẩng lên. ⟦2⟧\n"
               "[DẪN] Anh Quân ngẩng lên nhìn tôi rất lâu. ⟦2⟧\n[DẪN] Anh Quân ngẩng đầu lên nhìn tôi rất lâu. ⟦2⟧\n"
               "[NAM:Quân|lạnh_lùng] Cô đến muộn rồi. ⟦3⟧\n")
        checks = {(f["check"], f["line"]) for f in self.run_code(raw) if f["severity"] == "chặn"}
        self.assertIn(("chữ_số", 3), checks)
        self.assertIn(("dấu_vết_TQ", 4), checks)
        self.assertIn(("câu_trùng", 6), checks)

    def test_scene_split_from_clean(self):
        sents = [{"n": i, "zh": "字" * 100, "kind": "dẫn"} for i in range(1, 21)]
        sents[10]["zh"] = "第二天" + "字" * 97
        sc = split_scenes(sents, {"markers": ["第二天"], "min_han": 500, "max_han": 5000, "marker_head": 8})
        self.assertEqual([(s["from"], s["to"]) for s in sc], [(1, 10), (11, 20)])


class FixByLine(unittest.TestCase):
    LINES = ["[BEAT:1]", "[SCENE:office_open]", "[DẪN] Tôi bước vào văn phòng. ⟦1⟧", "[DẪN] Anh ấy nhìn. ⟦2⟧",
             "[NAM:Quân|lạnh_lùng] Cô đến muộn rồi. ⟦3⟧"]
    ERR = [{"check": "kiểm:không_rõ_ai_nói", "severity": "S2", "msg": "không rõ", "line": 4, "src_lines": [2]}]

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def fix(self, reply, recheck=None):
        ctx = FakeCtx({"fix": reply}, self.tmp)
        return TR.fix_lines(ctx, LOC, SENTS, list(self.LINES), self.ERR, {}, "fix p1", recheck=recheck)

    def test_only_listed_line_changes(self):
        r = self.fix({"lines": {"4": "[DẪN] Anh Quân ngẩng lên nhìn tôi. ⟦2⟧"}})
        self.assertTrue(r["applied"])
        self.assertEqual(r["lines"][3], "[DẪN] Anh Quân ngẩng lên nhìn tôi. ⟦2⟧")
        self.assertEqual([l for i, l in enumerate(r["lines"]) if i != 3], [l for i, l in enumerate(self.LINES) if i != 3])
        self.assertEqual(TR.resolve(self.ERR, r)[0]["status"], "đã_sửa")

    def test_change_outside_list_cancels_whole_fix(self):
        r = self.fix({"lines": {"4": "[DẪN] Anh Quân nhìn tôi. ⟦2⟧", "5": "[NAM:Quân|giận] Muộn! ⟦3⟧"}})
        self.assertFalse(r["applied"])
        self.assertEqual(r["lines"], self.LINES)
        self.assertNotIn("status", TR.resolve(self.ERR, r)[0])

    def test_unchanged_echo_outside_list_is_ignored(self):
        r = self.fix({"lines": {"4": "[DẪN] Anh Quân nhìn tôi. ⟦2⟧", "5": self.LINES[4]}})
        self.assertTrue(r["applied"])

    def test_fix_that_adds_code_errors_is_cancelled(self):
        r = self.fix({"lines": {"4": "[DẪN] Anh Quân nhìn tôi lúc 9 giờ. ⟦2⟧"}},
                     recheck=lambda ls: sum(1 for l in ls if any(c.isdigit() for c in TR.MARK.sub("", l))))
        self.assertFalse(r["applied"])


def _long_script() -> list[str]:
    out = []
    for sc in range(1, 9):
        out += [f"[BEAT:{sc}]", "[SCENE:office_open]"]
        out += [f"[DẪN] Cảnh thứ {sc}, câu thứ {k}: tôi kể tiếp chuyện ở văn phòng hôm ấy cho mọi người cùng nghe rõ."
                for k in range(1, 61)]
    return out


class AdBreakAndOpen(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_ad_break_only_at_scene_boundary(self):
        body = _long_script()
        pts = RV.ad_break_points(CFG, body)
        self.assertTrue(pts)
        for p in pts:
            self.assertTrue(body[p - 1].startswith("[BEAT:"), body[p - 1])

    def test_finalize_inserts_by_id(self):
        body = _long_script()
        pts = RV.ad_break_points(CFG, body)
        cid = RV.cliff_ids(body, pts)
        reply = {"open": {"lines": [{"line": "[DẪN] Hôm đó, cả phòng họp im bặt.", "ids": [5]},
                                    {"line": "[DẪN] Mọi chuyện bắt đầu từ một buổi sáng.", "ids": []}], "scene_id": 5},
                 "cliffs": {str(cid[0]): "[DẪN] Và tôi chưa biết, cuộc gọi tiếp theo sẽ đổi tất cả."},
                 "shorts": [{"from": 10, "to": 20}]}
        ctx = FakeCtx({"open": reply}, self.tmp)
        out, rep = RV.finalize(ctx, LOC, list(body))
        self.assertEqual(out[:3], ["[BEAT:0]", "[SCENE:office_open]", "[NL:TĂNG]"])
        for i, l in enumerate(out):
            if l == "[AD_BREAK]":
                nxt = next(x for x in out[i + 1:] if not x.startswith("[DẪN] Bạn đang nghe"))
                self.assertTrue(nxt.startswith("[BEAT:"), nxt)
        k = out.index("[AD_BREAK]")
        self.assertEqual(out[k - 1], "[DẪN] Và tôi chưa biết, cuộc gọi tiếp theo sẽ đổi tất cả.")
        self.assertIn("[SHORT_START:1]", out)
        self.assertIn("[SHORT_END:1]", out)
        self.assertEqual(out[-1], f"[DẪN] Đây là {CFG.channel['label']}, bài tập luyện chuyển thể.")
        rest = [l for l in out[3:] if not l.startswith(("[AD_BREAK]", "[SHORT_", "[BEAT:0]", "[NL:TĂNG]")) and "Bạn đang nghe" not in l]
        self.assertEqual(len([l for l in rest if l in body]), len(body) - 1)      # chỉ câu treo bị thay; còn lại giữ nguyên

    def test_cliff_outside_list_ignored(self):
        body = _long_script()
        reply = {"open": {"lines": []}, "cliffs": {"3": "[DẪN] Đổi câu ngoài danh sách."}, "shorts": []}
        out, rep = RV.finalize(FakeCtx({"open": reply}, self.tmp), LOC, list(body))
        self.assertNotIn("[DẪN] Đổi câu ngoài danh sách.", out)


class GateS1(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        (self.tmp / "adapt").mkdir()
        (self.tmp / "script.txt").write_text("[DẪN] a.\n", encoding="utf-8")
        self.st = _St(self.tmp)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_s1_blocks_s2_s3_warn(self):
        gates.write_verdict(self.st, "G2", [{"check": "kiểm:sai_ý", "severity": "S2", "msg": "x", "line": 3},
                                            {"check": "đọc:tiền", "severity": "S3", "msg": "y", "line": 9}], [], practice=True)
        self.assertTrue(gates.ok(self.st, "G2")[0])
        gates.write_verdict(self.st, "G2", [{"check": "đọc:thời_gian", "severity": "S1", "msg": "mâu thuẫn", "line": 12,
                                             "where": "đọc toàn truyện"}], [], practice=True)
        ok, why = gates.ok(self.st, "G2")
        self.assertFalse(ok)
        self.assertIn("mâu thuẫn", why)
        self.assertEqual(gates.verdict(self.st)["failures"][0]["line"], 12)      # S1 kèm vị trí

    def test_code_error_blocks(self):
        gates.write_verdict(self.st, "G2", [{"check": "chữ_số", "severity": "chặn", "msg": "số", "line": 1}], [], practice=True)
        self.assertFalse(gates.ok(self.st, "G2")[0])

    def test_fixed_findings_do_not_block(self):
        F = TR.resolve([{"check": "kiểm:sai_ý", "severity": "S1", "msg": "x", "line": 2}], {"ids": [2], "where": None})
        gates.write_verdict(self.st, "G2", TR.open_findings(F), [], practice=True)
        self.assertTrue(gates.ok(self.st, "G2")[0])


if __name__ == "__main__":
    unittest.main()
