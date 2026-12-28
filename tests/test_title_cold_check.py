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
        if step.startswith("hook.cold_check"):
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
        fixed = hooks.cold_fix(ctx, cs, "kịch bản", warns, check=lambda t, c: [])
        self.assertEqual([c["id"] for c in fixed], ["c1"])
        self.assertEqual(cs[0]["text"], "Bố ruột bỏ tôi ở công viên giữa đêm rét, người theo bế tôi về lại là người vợ bị bố phản bội")
        self.assertEqual(cs[0]["before_cold"], TITLE)                       # chỉ đổi đúng cụm, phần còn lại giữ nguyên
        self.assertEqual(cs[1]["text"], "Mẹ kế đuổi tôi khỏi nhà")
        self.assertEqual(ctx.steps, ["hook.cold_check", "hook.cold2"])     # đọc nguội lại chỉ tiêu đề đã sửa
        self.assertIn("phản bội", cs[0]["cold"]["answer"]["ai"])
        self.assertEqual(warns, [])

    def test_enough_good_titles_drops_wrong_without_patching(self):
        ctx, warns = Ctx(), []
        cs = [cand("c1", TITLE), cand("c2", "Mẹ kế đuổi tôi khỏi nhà")]
        self.assertEqual(hooks.cold_fix(ctx, cs, "kịch bản", warns, check=lambda t, c: [], keep=1), [])
        self.assertEqual(cs[0]["text"], TITLE)                               # không vá cụm vào câu
        self.assertEqual([c["id"] for c in hooks.drop_cold_wrong(cs, warns)], ["c2"])

    def test_fix_breaking_hard_rules_is_not_applied(self):
        ctx, warns = Ctx(), []
        cs = [cand("c1", TITLE), cand("c2", "Mẹ kế đuổi tôi khỏi nhà")]
        fixed = hooks.cold_fix(ctx, cs, "kịch bản", warns, check=lambda t, c: ["quá dài"])
        self.assertEqual(fixed, [])
        self.assertEqual(cs[0]["text"], TITLE)
        self.assertEqual(ctx.steps, ["hook.cold_check", "hook.cold_check2"])   # sửa 2 lần rồi mới thôi
        self.assertTrue(any("quá dài" in w for w in warns))
        kept = hooks.drop_cold_wrong(cs, warns)                              # phương án cuối: sửa 2 lần vẫn trượt
        self.assertEqual([c["id"] for c in kept], ["c2"])

    def test_failed_fix_is_retried_with_reason_not_dropped(self):
        """Số 2: bản sửa vượt 100 ký tự → hỏi lại kèm lỗi lần trước, bản sửa ngắn hơn đạt → vào gói, không bị loại."""
        seen = []

        class Ctx2(Ctx):
            def llm(self, prompt, *, role, step, model=None, as_json=True, validate=None):
                if step == "hook.cold_check2":
                    seen.append(prompt)
                    out = {"checks": [{"id": "c1", "dung": False, "thieu": "", "cum": "vợ của bố", "sua": "vợ bị bố phụ"}]}
                    if validate:
                        validate(out)
                    self.steps.append(step)
                    return out
                return super().llm(prompt, role=role, step=step, model=model, as_json=as_json, validate=validate)
        ctx, warns = Ctx2(), []
        cs = [cand("c1", TITLE), cand("c2", "Mẹ kế đuổi tôi khỏi nhà")]
        fixed = hooks.cold_fix(ctx, cs, "kịch bản", warns, check=lambda t, c: ["vượt 100 ký tự"] if "phản bội" in t else [])
        self.assertEqual([c["id"] for c in fixed], ["c1"])
        self.assertTrue(cs[0]["text"].endswith("lại là vợ bị bố phụ"))
        self.assertIn("lan_truoc", seen[0])
        self.assertIn("vượt 100 ký tự", seen[0])
        self.assertEqual(ctx.steps, ["hook.cold_check", "hook.cold_check2", "hook.cold2"])
        self.assertEqual(warns, [])
        self.assertEqual([c["id"] for c in hooks.drop_cold_wrong(cs, warns)], ["c1", "c2"])

    def test_all_wrong_kept_with_warning(self):
        warns = []
        cs = [cand("c1", TITLE)]
        cs[0]["cold"]["dung"] = False
        self.assertEqual(hooks.drop_cold_wrong(cs, warns), cs)
        self.assertTrue(warns)


if __name__ == "__main__":
    unittest.main()
