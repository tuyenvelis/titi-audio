"""Kiểm mềm "ai đang nói" (titi/adapt/whospeaks.py) — code tất định + LLM giả."""
import unittest
from unittest import mock

from titi import config as C
from titi.adapt import whospeaks as WS
from titi.adapt.common import acfg

SCRIPT = """[PART:1]
[BEAT:1]
[SCENE:villa_living]
[DẪN] Bữa cơm tối hôm đó im lặng lạ thường.
[NỮ:Lan|bình_thường] Con mời mẹ ăn cơm.
[NỮ:bà_Hồng|lạnh_lùng] Ăn đi, nhìn tôi làm gì.
[NAM:Khang|giận] Mẹ nói vậy là sao?
[DẪN] Khang đặt đũa xuống.
[NAM:Khang|giận] Con hỏi thật đấy.
[NỮ:Lan|sợ] Thôi anh.
[DẪN] Lan nói khẽ.
[NỮ:Vy|mỉa_mai] Chị Lan sợ gì chứ?
[SCENE:office]
[NAM:Khang|bình_thường] Chào cô.
[NỮ:Vy|vui] Chào anh, hôm nay trời đẹp quá.
"""


class CodeCheck(unittest.TestCase):
    def setUp(self):
        self.cfg = C.load()

    def test_candidates(self):
        got = WS.check(self.cfg, SCRIPT, use_llm=False)
        ids = [g["id"] for g in got]
        self.assertIn(6, ids)            # Lan → bà_Hồng, không dẫn, không gọi tên
        self.assertNotIn(7, ids)         # bà_Hồng → Khang: có dẫn ngắn ngay sau nêu "Khang"
        self.assertNotIn(5, ids)         # sau lời dẫn
        self.assertNotIn(9, ids)         # cùng người nói (Khang nói tiếp)
        self.assertNotIn(10, ids)        # đổi người nhưng có dẫn ngắn ngay sau nêu tên "Lan"
        self.assertNotIn(12, ids)        # Vy gọi tên Lan (người trong cặp)
        self.assertNotIn(14, ids)        # cảnh mới
        self.assertIn(15, ids)           # Khang → Vy: "anh" không phải tên, không dẫn → ứng viên
        lines = SCRIPT.splitlines()
        for g in got:
            self.assertEqual(g["line"], lines[g["id"] - 1])
            self.assertEqual(g["source"], "code")
            self.assertTrue(g["reason"])

    def test_name_forms(self):
        self.assertEqual(WS.name_forms("bà_Hồng"), {"bà Hồng", "Hồng"})
        self.assertTrue(WS.mentions("Thưa bà Hồng, con về.", "bà_Hồng"))
        self.assertTrue(WS.mentions("Hồng à?", "bà_Hồng"))
        self.assertFalse(WS.mentions("Hồngkông", "bà_Hồng"))

    def test_old_script_without_bible(self):
        self.assertEqual(WS.check(self.cfg, "[PART:1]\n[BEAT:1]\n[DẪN] Một.\n", use_llm=False), [])


class LlmCheck(unittest.TestCase):
    def test_mock_llm_windows_model_and_filter(self):
        cfg = C.load()
        calls = []

        def fake(c, prompt, **kw):
            calls.append((c.pipeline["llm"]["model"], prompt))
            self.assertNotIn("[NỮ:", prompt)                     # đã bỏ tag người nói
            self.assertNotIn("[NAM:", prompt)
            if "Bữa cơm" in prompt:
                kw["validate"]({"unclear": []})
                return {"unclear": [{"id": 6, "reason": "không rõ ai đáp", "heard_as": "Lan"},
                                    {"id": 4, "reason": "lời dẫn — phải bị bỏ"},
                                    {"id": 999, "reason": "id lạ"},
                                    {"id": 12, "reason": "ba người đang nói"}]}
            return {"unclear": []}

        with mock.patch("titi.llm.complete_json", side_effect=fake):
            got = WS.check(cfg, SCRIPT, use_llm=True)
        want_model = (acfg().get("models") or {}).get("check") or cfg.pipeline["llm"].get("model_check") or cfg.pipeline["llm"]["model"]
        self.assertTrue(calls and all(m == want_model for m, _ in calls))
        self.assertEqual(len(calls), 2)                            # hai cửa sổ cảnh
        by = {g["id"]: g for g in got}
        self.assertNotIn(4, by)
        self.assertNotIn(999, by)
        self.assertEqual(by[6]["source"], "code+llm")
        self.assertIn("không rõ ai đáp", by[6]["reason"])
        self.assertEqual(by[12]["source"], "llm")
        self.assertEqual(by[12]["line"], SCRIPT.splitlines()[11])
        self.assertEqual([g["id"] for g in got], sorted(by))

    def test_window_split(self):
        cfg = C.load()
        from titi.script import parse
        sc = parse(SCRIPT)
        self.assertEqual([len(w) for w in WS._windows(sc.events, 1000)], [9, 2])
        self.assertEqual([len(w) for w in WS._windows(sc.events, 4)], [4, 4, 1, 2])


if __name__ == "__main__":
    unittest.main()
