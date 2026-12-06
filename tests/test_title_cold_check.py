"""Đọc nguội tiêu đề phải nêu đúng "ai làm gì với ai, trớ trêu ở đâu"; sai vì cụm quan hệ mơ hồ → sửa đúng cụm đó (chủ kênh
06/12/2026, bài học Số 1: "…lại là vợ của bố" → "…lại là người vợ bị bố phản bội"). Model được giả."""
from __future__ import annotations

import unittest

from titi import config as C
from titi import hooks

CFG = C.load()
TITLE = "Bố ruột bỏ tôi ở công viên giữa đêm rét, người theo bế tôi về lại là vợ của bố"


class Ctx:
    def __init__(self):
        self.steps = []

    def llm(self, prompt, *, role, step, model=None, as_json=True, validate=None):
        self.steps.append(step)
        if step == "hook.cold_check":
            out = {"checks": [{"id": "c1", "dung": False, "thieu": "không biết người bế về là vợ cả bị bố phản bội",
                               "cum": "vợ của bố", "sua": "người vợ bị bố phản bội"},
                              {"id": "c2", "dung": True, "thieu": "", "cum": "", "sua": ""}]}
        else:   # đọc nguội lại
            out = {"answers": [{"id": "c1", "ai": "tôi và vợ cả bị bố phản bội", "chuyen_gi": "bố bỏ tôi, vợ bố bế về",
                                "cu_lat": "người cứu lại là người bị phản bội"}]}
        if validate:
            validate(out)
        return out


def cand(i, text):
    return {"id": i, "text": text, "names": [], "cues": {"ai": ["vợ"], "chuyen_gi": ["bế"]},
            "cold": {"answer": {"ai": "tôi và vợ của bố", "chuyen_gi": "bố bỏ tôi", "cu_lat": "không rõ"}, "ai": True, "chuyen_gi": False}}


class ColdCheck(unittest.TestCase):
    def test_fix_only_ambiguous_phrase_then_reread(self):
        ctx, warns = Ctx(), []
        cs = [cand("c1", TITLE), cand("c2", "Mẹ kế đuổi tôi khỏi nhà")]
        fixed = hooks.cold_fix(ctx, CFG, cs, "kịch bản", warns, check=lambda t, c: [])
        self.assertEqual([c["id"] for c in fixed], ["c1"])
        self.assertEqual(cs[0]["text"], "Bố ruột bỏ tôi ở công viên giữa đêm rét, người theo bế tôi về lại là người vợ bị bố phản bội")
        self.assertEqual(cs[0]["before_cold"], TITLE)                       # chỉ đổi đúng cụm, phần còn lại giữ nguyên
        self.assertEqual(cs[1]["text"], "Mẹ kế đuổi tôi khỏi nhà")
        self.assertEqual(ctx.steps, ["hook.cold_check", "hook.cold2"])     # đọc nguội lại chỉ tiêu đề đã sửa
        self.assertIn("phản bội", cs[0]["cold"]["answer"]["ai"])
        self.assertEqual(warns, [])

    def test_fix_breaking_hard_rules_is_not_applied(self):
        ctx, warns = Ctx(), []
        cs = [cand("c1", TITLE), cand("c2", "Mẹ kế đuổi tôi khỏi nhà")]
        fixed = hooks.cold_fix(ctx, CFG, cs, "kịch bản", warns, check=lambda t, c: ["quá dài"])
        self.assertEqual(fixed, [])
        self.assertEqual(cs[0]["text"], TITLE)
        self.assertTrue(any("quá dài" in w for w in warns))
        kept = hooks.drop_cold_wrong(cs, warns)                              # sai mà không sửa được → không vào gói A/B (Số 2)
        self.assertEqual([c["id"] for c in kept], ["c2"])

    def test_all_wrong_kept_with_warning(self):
        warns = []
        cs = [cand("c1", TITLE)]
        cs[0]["cold"]["dung"] = False
        self.assertEqual(hooks.drop_cold_wrong(cs, warns), cs)
        self.assertTrue(warns)


if __name__ == "__main__":
    unittest.main()
