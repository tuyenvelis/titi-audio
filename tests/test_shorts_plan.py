"""Shorts chọn SAU giọng (chủ kênh 02/12/2026): code kiểm / chỉnh đoạn model chọn (lời giải sau điểm cắt, độ dài a→b→c→d,
tiêu đề), lách từ trên màn hình, phụ đề theo tốc độ, chọn lại một lần khi đọc nguội trượt. Model được giả."""
from __future__ import annotations

import copy
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from titi import shorts as SH
from titi import shorts_plan as SP
from titi.config import load

CFG = load()


def BY(n=40, dur=3.0):
    return {i: {"id": i, "text": f"câu {i}", "line": f"[DẪN] câu {i}", "dur": dur, "file": f"lines/{i}.wav"} for i in range(1, n + 1)}


class CodeFix(unittest.TestCase):
    def fix(self, s, by=None, taken=()):
        by = by or BY()
        return SP.code_fix(s, by, sorted(by), CFG, list(taken))

    def test_answer_inside_short_moves_cut_back(self):
        sh, err, notes = self.fix({"kind": "mo_man", "ids": list(range(5, 16)), "lead": 14, "answer": 12, "title": "Cô ấy bị tát giữa nhà"})
        self.assertEqual(err, [])
        self.assertEqual(sh["ids"], list(range(5, 12)))       # lùi điểm cắt về trước câu lời giải
        self.assertIsNone(sh["lead"])                         # câu kéo lên đầu nằm sau điểm cắt → bỏ
        self.assertTrue(any("lùi điểm cắt" in n for n in notes))

    def test_answer_required(self):
        _, err, _ = self.fix({"kind": "cao_trao", "ids": [5, 6, 7], "title": "Ai đứng sau?"})
        self.assertTrue(any("lời giải" in e for e in err))

    def test_length_steps_drop_gap_speed(self):
        ids = list(range(1, 25))                               # 24 câu × 3 s ≈ 79 s
        sh, err, notes = self.fix({"kind": "cao_trao", "ids": ids, "drop": [3, 4], "answer": 30, "title": "Cú tát trước mặt cả nhà"})
        self.assertEqual(err, [])
        self.assertNotIn(3, sh["ids"])
        self.assertNotIn(4, sh["ids"])
        self.assertEqual(sh["gap"], SP.S(CFG)["gap_min"])
        self.assertGreater(sh["speed"], 1.0)
        self.assertLessEqual(sh["speed"], 1.3)
        self.assertLessEqual(sh["est_s"], 60.5)

    def test_over_hard_cap_rejected(self):
        _, err, _ = self.fix({"kind": "cao_trao", "ids": list(range(1, 39)), "answer": 40, "title": "Quá dài"})
        self.assertTrue(any("trần" in e for e in err))

    def test_title_rules(self):
        _, err, _ = self.fix({"kind": "mo_man", "ids": [5, 6], "answer": 9, "title": "Anh ta định giết cả nhà tôi ngay đêm đó"})
        self.assertTrue(any("ký tự" in e for e in err))
        self.assertTrue(any("bạo lực" in e for e in err))

    def test_overlap_rejected(self):
        _, err, _ = self.fix({"kind": "khac", "ids": [10, 11, 12], "answer": 14, "title": "Bí mật lộ ra"}, taken=[(8, 11)])
        self.assertTrue(any("chồng" in e for e in err))


class Screen(unittest.TestCase):
    def test_mask_screen_text_only(self):
        M = SP.S(CFG)["screen_mask"]
        self.assertEqual(SH.mask("Giết nó đi, nó chết rồi thì sao? Đâm một nhát.", M), "G.iết nó đi, nó ch.ết rồi thì sao? Đ.âm một nhát.")
        self.assertEqual(SH.mask("Chém gió thôi mà", M), "Ch.ém gió thôi mà")
        self.assertEqual(SH.mask("chẳng chết đâu", M), "chẳng ch.ết đâu")

    def test_subs_follow_speed(self):
        sh = {"order": [1, 2], "gap": 0.2, "speed": 1.25}
        seq, total = SH.layout(sh, {1: 2.0, 2: 3.0})
        self.assertEqual(seq[1]["start"], round(SH.PRE_S + 2.0 + 0.2, 3))
        sub = SH.subs(sh, seq, {1: "Mày dám giết tao à", 2: "Tôi không biết"}, SP.S(CFG)["screen_mask"])
        self.assertEqual(sub[0]["text"], "Mày dám g.iết tao à")
        self.assertAlmostEqual(sub[1]["at"], seq[1]["start"] / 1.25, places=3)
        self.assertAlmostEqual(sub[-1]["end"], seq[1]["end"] / 1.25, places=3)

    def test_long_line_chunked(self):
        cs = SH.chunks("Tôi đứng đó nhìn bà ấy, rồi nói thật chậm từng chữ một cho cả nhà cùng nghe thấy rõ ràng.")
        self.assertGreater(len(cs), 1)
        self.assertTrue(all(len(c.split()) <= 9 for c in cs))

    def test_overlay_subs_and_hook_boxes(self):
        from titi.art.conf import settings
        from titi.art.text import overlay_boxes, build_overlay
        ov = build_overlay("doc", 10.0, settings(), seed="t", subs=[{"at": 0.5, "end": 3.0, "text": "Câu một"}], hook="Câu móc")
        k0 = {b["kind"] for b in overlay_boxes(ov, 1.0)}
        self.assertIn("hook", k0)
        self.assertIn("sub", k0)
        self.assertNotIn("hook", {b["kind"] for b in overlay_boxes(ov, 5.0)})
        wm = [b["box"] for b in overlay_boxes(ov, 1.0) if b["kind"] == "wm"][0]
        for b in overlay_boxes(ov, 1.0):
            if b["kind"] in ("sub", "hook"):
                x0, x1, y0, y1 = b["box"]
                self.assertFalse(wm[0] < x1 and wm[1] > x0 and wm[2] < y1 and wm[3] > y0, "chữ trôi chồng phụ đề / câu móc")


class _St:
    practice = True
    id = "000-thu"

    def __init__(self, d):
        self.d = d

    def p(self, *a):
        q = self.d.joinpath(*a)
        q.parent.mkdir(parents=True, exist_ok=True)
        return q


class PlanFlow(unittest.TestCase):
    """Một lượt chọn → đọc nguội trượt ở Short bắt buộc → chọn lại MỘT lần; Short thêm trượt thì bỏ."""
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        st = self.st = _St(self.tmp)
        script = ["[BEAT:1]"] + [f"[DẪN] Câu số {i}." for i in range(2, 60)]
        st.p("script.txt").write_text("\n".join(script) + "\n", encoding="utf-8")
        st.p("voice", "lines.json").write_text(json.dumps({"lines": [{"i": i, "lineno": i, "text": f"Câu số {i}.", "duration": 3.0,
                                                                     "file": f"lines/{i}.wav"} for i in range(2, 60)]}), encoding="utf-8")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_retry_once_then_drop_extra(self):
        first = {"shorts": [
            {"kind": "mo_man", "ids": list(range(3, 15)), "answer": 16, "title": "Mở màn", "gist": "g"},
            {"kind": "cao_trao", "ids": list(range(30, 42)), "answer": 44, "title": "Cao trào xấu", "gist": "g"},
            {"kind": "khac", "ids": list(range(50, 55)), "answer": 57, "title": "Thêm xấu", "gist": "g"}]}
        second = {"shorts": [{"kind": "cao_trao", "ids": list(range(20, 30)), "answer": 31, "title": "Cao trào tốt", "gist": "g"}]}
        calls = []

        def llm(self_, prompt, *, role, step, **kw):
            calls.append(step)
            if step.startswith("shorts pick"):
                return copy.deepcopy(second if "LẦN TRƯỚC TRƯỢT" in prompt else first)
            if step.startswith("shorts cold"):
                bad = "Câu số 30." in prompt or "Câu số 50." in prompt
                return {"ai": "không rõ" if bad else "hai chị em", "chuyen_gi": "x", "vi_sao_cang": "y", "ro": not bad}
            return {"khop": True, "title_ok": True, "ly_do": ""}
        with mock.patch.object(SP.Ctx, "llm", llm):
            P = SP.plan(CFG, self.st)
        self.assertEqual([s["kind"] for s in P["shorts"]], ["mo_man", "cao_trao"])
        self.assertEqual(P["shorts"][1]["title"], "Cao trào tốt")
        self.assertEqual(sum(1 for c in calls if c.startswith("shorts pick")), 2)
        self.assertTrue(any("bỏ Short khac" in w for w in P["warnings"]))
        self.assertTrue((self.tmp / "shorts" / "plan.md").exists())
        self.assertIn("Câu lời giải", (self.tmp / "shorts" / "plan.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
