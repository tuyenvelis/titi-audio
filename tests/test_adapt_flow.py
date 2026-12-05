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

    def test_ancient_money_said_in_taels(self):
        """Cổ trang (vnd = 0, tiền theo lạng): khoản đã nói bằng chữ trong bảng thì không báo thiếu (p004 báo nhầm 3 khoản)."""
        loc = {**LOC, "era": "cổ_trang", "money_units": ["vàng", "đồng"],
               "money": [{"cny": 120, "vnd": 0, "taels": 120, "chi": 120, "words": "mười hai cây vàng", "lines": [2], "zh": ["120"]}]}
        said = ("[BEAT:1]\n[SCENE:office_open]\n[DẪN] Tôi bước vào nhà. ⟦1⟧\n[DẪN] Tôi bỏ ra mười hai cây vàng mua nhà. ⟦2⟧\n"
                "[DẪN] Cả nhà mừng lắm. ⟦3⟧\n")
        miss = said.replace("mười hai cây vàng", "ít vàng")
        run = lambda raw: [f for f in TR.code_checks(self.ctx, loc, bible(), P, TR.parse_marked(raw))[0] if f["check"] == "tiền"]  # noqa: E731
        self.assertEqual(run(said), [])
        self.assertEqual(len(run(miss)), 1)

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

    def test_line_whose_fix_adds_new_error_is_reverted(self):
        """Sai câu nào sửa câu đó: câu sửa xong sinh lỗi chặn mới → giữ bản cũ của riêng câu đó; câu sửa tốt vẫn nhận."""
        digits = lambda ls: [{"check": "chữ_số", "line": i} for i, l in enumerate(ls, 1)  # noqa: E731
                             if any(c.isdigit() for c in TR.MARK.sub("", l))]
        self.ERR = self.ERR + [{"check": "kiểm:sai_ý", "severity": "S2", "msg": "x", "line": 5, "src_lines": [3]}]
        r = self.fix({"lines": {"4": "[DẪN] Anh Quân nhìn tôi lúc 9 giờ. ⟦2⟧", "5": "[NAM:Quân|lạnh_lùng] Em đến muộn rồi. ⟦3⟧"}},
                     recheck=digits)
        self.assertEqual(r["lines"][3], self.LINES[3])                                  # câu 4 sinh chữ số → bản cũ
        self.assertEqual(r["lines"][4], "[NAM:Quân|lạnh_lùng] Em đến muộn rồi. ⟦3⟧")   # câu 5 sửa tốt → giữ
        self.assertEqual(r["ids"], [5])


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

    def test_finalize_sharpens_in_place_by_default(self):
        """Mặc định KHÔNG chèn đoạn mở đầu: chỉ làm sắc vài câu đầu tại chỗ; câu treo thay đúng câu trước AD_BREAK."""
        body = _long_script()
        pts = RV.ad_break_points(CFG, body)
        cid = RV.cliff_ids(body, pts)
        first = next(i for i, l in enumerate(body, 1) if l.startswith("[DẪN]"))
        reply = {"has_hook": True, "sharpen": {str(first): "[DẪN] Cả phòng họp im bặt khi tôi đặt tập hồ sơ xuống."},
                 "open": {"lines": [{"line": "[DẪN] Không được chèn.", "ids": [5]}]},
                 "cliffs": {str(cid[0]): "[DẪN] Và tôi chưa biết, cuộc gọi tiếp theo sẽ đổi tất cả."},
                 "shorts": [{"from": 10, "to": 20}]}
        out, rep = RV.finalize(FakeCtx({"open": reply}, self.tmp), LOC, list(body))
        self.assertNotIn("[BEAT:0]", out)
        self.assertNotIn("[DẪN] Không được chèn.", out)
        self.assertIn("[DẪN] Cả phòng họp im bặt khi tôi đặt tập hồ sơ xuống.", out)
        self.assertEqual(rep["sharpened"], [first])
        k = out.index("[AD_BREAK]")
        self.assertEqual(out[k - 1], "[DẪN] Và tôi chưa biết, cuộc gọi tiếp theo sẽ đổi tất cả.")
        self.assertFalse(any(l.startswith("[SHORT_") for l in out))           # Shorts chọn sau giọng, không ghi mốc vào kịch bản
        self.assertEqual(out[-2], f"[DẪN] Đây là {CFG.channel['label']}, bài tập luyện chuyển thể.")
        self.assertEqual(out[-1], f"[DẪN] {CFG.channel['closing']}")             # câu kết cố định do code chèn sau câu nhãn
        self.assertEqual(sum(1 for l in out if CFG.channel["closing"] in l), 1)
        rest = [l for l in out if not l.startswith(("[AD_BREAK]", "[SHORT_")) and "Bạn đang nghe" not in l]
        self.assertEqual(len([l for l in rest if l in body]), len(body) - 2)      # chỉ câu làm sắc + câu treo bị thay

    def test_cliff_that_adds_code_block_is_reverted(self):
        """Câu treo / câu làm sắc làm phát sinh lỗi chặn đo bằng code → giữ câu cũ, ghi cảnh báo; câu khác vẫn nhận (sau p002)."""
        body = _long_script()
        cid = RV.cliff_ids(body, RV.ad_break_points(CFG, body))
        first = next(i for i, l in enumerate(body, 1) if l.startswith("[DẪN]"))
        reply = {"has_hook": True, "sharpen": {str(first): "[DẪN] Cả phòng họp im bặt khi tôi đặt tập hồ sơ xuống."},
                 "open": {"lines": []}, "cliffs": {str(cid[0]): "[DẪN] Em chưa biết, thứ chờ em phía trước còn lạnh hơn."},
                 "shorts": []}

        def recheck(ls):
            return [{"line": i, "severity": "chặn"} for i, l in enumerate(ls, 1) if l.startswith("[DẪN] Em ")]
        out, rep = RV.finalize(FakeCtx({"open": reply}, self.tmp), LOC, list(body), recheck=recheck)
        self.assertNotIn("[DẪN] Em chưa biết, thứ chờ em phía trước còn lạnh hơn.", out)
        self.assertEqual(out[out.index("[AD_BREAK]") - 1], body[cid[0] - 1])
        self.assertIn("[DẪN] Cả phòng họp im bặt khi tôi đặt tập hồ sơ xuống.", out)
        self.assertEqual(rep["cliffs"], [])
        self.assertTrue(any("giữ câu cũ" in w for w in rep["warnings"]))

    def test_excerpt_only_when_no_hook_and_after_act1(self):
        body = _long_script()
        late = int(len(body) * 0.8)
        late = next(i for i in range(late, len(body)) if body[i - 1].startswith("[DẪN]"))
        ok = {"has_hook": False, "open": {"lines": [{"line": "[DẪN] Đoạn trích căng.", "ids": [late]},
                                                    {"line": "[DẪN] Mọi chuyện bắt đầu từ một buổi sáng.", "ids": []}]},
              "cliffs": {}, "shorts": []}
        out, rep = RV.finalize(FakeCtx({"open": ok}, self.tmp), LOC, list(body))
        self.assertEqual(out[:3], ["[BEAT:0]", "[SCENE:office_open]", "[NL:TĂNG]"])
        early = {**ok, "open": {"lines": [{"line": "[DẪN] Trích sớm.", "ids": [5]}]}}
        out2, rep2 = RV.finalize(FakeCtx({"open": early}, self.tmp), LOC, list(body))
        self.assertNotIn("[BEAT:0]", out2)                                     # ids trong hồi 1 → bỏ
        out3, _ = RV.finalize(FakeCtx({"open": ok}, self.tmp), LOC, list(body), partial=True)
        self.assertNotIn("[BEAT:0]", out3)                                     # chưa có toàn truyện → không trích

    def test_opening_dup_blocks(self):
        t = ("[BEAT:0]\n[SCENE:office_open]\n[DẪN] Chị Hạnh, tôi rất thích chiếc vòng trên tay chị.\n"
             "[BEAT:1]\n[SCENE:office_open]\n[DẪN] Kiếp này, chị Hạnh mỉm cười chờ tôi.\n"
             "[DẪN] Chị Hạnh, tôi rất thích chiếc vòng trên tay chị ấy.\n")
        f = RV.opening_dup(CFG, t)
        self.assertTrue(f and f[0]["severity"] == "chặn" and f[0]["check"] == "mở_đầu_lặp")
        self.assertEqual(RV.opening_dup(CFG, t.replace("tôi rất thích chiếc vòng trên tay chị ấy", "anh ta im lặng rời khỏi phòng")), [])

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


class BeatLint(unittest.TestCase):
    def test_empty_and_duplicate_beat(self):
        from titi.lint import lint
        from titi.script import parse
        t = ("[BEAT:1]\n[SCENE:office_open]\n[DẪN] Một câu.\n[BEAT:2]\n[SCENE:office_open]\n"
             "[BEAT:3]\n[DẪN] Câu hai.\n[BEAT:3]\n[DẪN] Câu ba.\n")
        msgs = [i.message for i in lint(parse(t), CFG).errors if i.rule == "beat"]
        self.assertTrue(any("[BEAT:2] rỗng" in m for m in msgs), msgs)
        self.assertTrue(any("[BEAT:3] trùng" in m for m in msgs), msgs)


class ReviewSplitAndScope(unittest.TestCase):
    def test_decisions_vs_technical(self):
        from titi.adapt import split_review
        loc = {"persons": [{"src": "宋智尧", "variants": [], "narrator": False}, {"src": "顾承安", "variants": [], "narrator": True},
                           {"src": "唐宇宁", "variants": [], "narrator": False}, {"src": "a", "variants": []}, {"src": "b", "variants": []},
                           {"src": "林芝", "variants": [], "narrator": False}],
               "needs_review": [{"kind": "tách_tập", "msg": "đề xuất 2 tập"}, {"kind": "luật_chưa_kiểm", "msg": "cơ chế x"},
                                {"kind": "cần_xác_nhận", "msg": "唐宇宁: cần xác nhận giới tính"},
                                {"kind": "cần_xác_nhận", "msg": "林芝: cần xác nhận giới tính"},
                                {"kind": "cần_xác_nhận", "msg": "câu 45: không rõ người nói"}]}
        dec, tech = split_review(loc)
        self.assertEqual([r["msg"][:6] for r in dec], ["đề xuấ", "唐宇宁: c"[:6]])
        self.assertEqual(len(tech), 3)

    def test_scope_ep1(self):
        from titi.adapt import _scope_end, _scope_range
        from titi.util import TitiError
        sc = [{"id": i, "from": 10 * i - 9, "to": 10 * i} for i in range(1, 15)]
        eps = [{"n": 1, "from_scene": 1, "to_scene": 7}, {"n": 2, "from_scene": 8, "to_scene": 14}]
        self.assertEqual(_scope_end(sc, "ep1", eps), 70)
        self.assertEqual(_scope_range(sc, "ep2", eps), (71, 140))          # tập 2 dịch từ giữa truyện
        self.assertEqual(_scope_range(sc, None, eps), (1, 140))
        with self.assertRaises(TitiError):
            _scope_end(sc, "ep3", eps)
        with self.assertRaises(TitiError):
            _scope_end(sc, "ep1", [])

    def test_plan_passes_from_middle(self):
        sents = [{"n": i, "zh": "字" * 100} for i in range(1, 41)]
        smap = {"scenes": [{"id": 1, "from": 1, "to": 15}, {"id": 2, "from": 16, "to": 30}, {"id": 3, "from": 31, "to": 40}]}
        ps = TR.plan_passes(smap, sents, end_line=40, start_line=16)
        self.assertEqual(ps[0]["lines"][0], 16)
        self.assertEqual(sorted(s for p in ps for s in p["starts"]), [2, 3])
        self.assertEqual([n for p in ps for n in range(p["lines"][0], p["lines"][1] + 1)], list(range(16, 41)))


class PlaceBeats(unittest.TestCase):
    def test_beat_before_scene_tags(self):
        """Tag đầu cảnh ([NGẮT]/[SCENE]/[NL]) đứng SAU [BEAT] — [AD_BREAK] (đặt trước [BEAT]) không chen vào đầu cảnh."""
        lines = ["[DẪN] Cũ ⟦40⟧", "[NGẮT:1]", "[SCENE:office_meeting]", "[NL:CAO]", "[DẪN] Cửa bị đẩy ra ⟦44⟧"]
        out = TR.place_beats(lines, [{"id": 1, "from": 1}, {"id": 2, "from": 44}], 40, 44)
        self.assertEqual(out[1], "[BEAT:2]")

    def test_code_owns_beats(self):
        lines = ["[BEAT:1]", "[SCENE:office_open]", "[DẪN] Tiếp cảnh cũ ⟦40⟧", "[BEAT:1]", "[SCENE:villa_night]",
                 "[NL:TRẦM]", "[DẪN] Cảnh mới ⟦44⟧", "[DẪN] Câu nữa ⟦45⟧", "[BEAT:1]", "[DẪN] Vẫn cảnh mới ⟦46⟧"]
        sc = [{"id": 1, "from": 1}, {"id": 2, "from": 44}]
        out = TR.place_beats(lines, sc, 40, 46)                       # lượt bắt đầu giữa cảnh 1 → không có [BEAT:1]
        self.assertEqual([l for l in out if l.startswith("[BEAT:")], ["[BEAT:2]"])
        k = out.index("[BEAT:2]")
        self.assertEqual(out[k + 1:k + 4], ["[SCENE:villa_night]", "[NL:TRẦM]", "[DẪN] Cảnh mới ⟦44⟧"])


class EraGate(unittest.TestCase):
    """Kênh chỉ làm truyện hiện đại đương thời (chủ kênh 05/12/2026): G0 chặn nguồn cổ / giả tưởng trước lượt Việt hóa."""

    def _run(self, source_era, era, allowed=("hiện_đại",)):
        from types import SimpleNamespace
        from unittest import mock
        import titi.adapt as AD
        ctx = SimpleNamespace(cfg=SimpleNamespace(pipeline={"rules": {"source_eras": list(allowed)}}), st=None, practice=True,
                              read=lambda name: {})
        got = {}
        with mock.patch("titi.adapt.era.run_era", return_value={"source_era": source_era, "era": era}), \
             mock.patch("titi.adapt.clean.load_clean", return_value=[]), \
             mock.patch.object(AD, "_counts", return_value={}), \
             mock.patch.object(AD.gates, "write_verdict", side_effect=lambda st, g, F, *a, **k: got.setdefault("F", F) and {"pass": False}):
            v = AD.era_gate(ctx)
        return v, got.get("F")

    def test_blocks_ancient_and_fantasy(self):
        for src, era in (("cổ_đại", "cổ_trang"), ("giả_tưởng", "cổ_trang"), ("cổ_đại", "hiện_đại"), ("hiện_đại", "cổ_trang")):
            v, F = self._run(src, era)
            self.assertIsNotNone(v, (src, era))
            self.assertEqual(F[0]["severity"], "chặn")
            self.assertIn("đương thời", F[0]["msg"])

    def test_modern_passes_and_rule_can_be_off(self):
        self.assertEqual(self._run("hiện_đại", "hiện_đại"), (None, None))
        self.assertEqual(self._run("cổ_đại", "cổ_trang", allowed=()), (None, None))
