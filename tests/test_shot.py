"""Cú pháp [SHOT: góc | nhân vật | mô tả | đồ vật] và luật lint SHOT."""
import unittest

from titi import config as C
from titi.lint import lint
from titi.script import parse, parse_shot

BIBLE = {"characters": [{"key": "Lan", "name": "Nguyễn Ngọc Lan", "voice": "NỮ_trẻ"}, {"key": "Hồng", "name": "Trần Thị Hồng", "voice": "NỮ_trung_niên"}]}


def script(body: str) -> str:
    return "[PART:1]\n[BEAT:1]\n[SCENE:villa_living]\n[NL:VỪA]\n" + body


class Syntax(unittest.TestCase):
    def test_structured(self):
        sh = parse_shot("cận cảnh | Lan, Hồng | Bà Hồng ném phong bì, Lan cúi mặt | phong bì đỏ")
        self.assertEqual((sh["angle"], sh["chars"], sh["props"]), ("cận", ["Lan", "Hồng"], "phong bì đỏ"))
        self.assertIn("ném phong bì", sh["desc"])
        self.assertEqual(parse_shot("toàn | - | Cổng biệt thự trong mưa")["chars"], [])

    def test_free_text(self):
        sh = parse_shot("Lan đứng một mình giữa phòng khách rộng")
        self.assertFalse(sh["structured"])
        self.assertEqual(sh["desc"], "Lan đứng một mình giữa phòng khách rộng")

    def test_errors(self):
        self.assertFalse(parse(script("[SHOT: cận | Lan | Lan khóc]\n[DẪN] a.\n")).errors)
        bad = parse(script("[SHOT: xa | Lan | Lan khóc]\n[SHOT]\n[SHOT: trung | Lan |  ]\n[DẪN] a.\n")).errors
        self.assertEqual(len(bad), 3)
        self.assertIn("góc máy", bad[0].message)


class Lint(unittest.TestCase):
    def issues(self, text, rule="shot"):
        rep = lint(parse(text), C.load(), BIBLE, index=1)
        return [i for i in rep.issues if i.rule == rule], rep

    def test_beat_without_shot(self):
        iss, _ = self.issues(script("[SHOT: cận | Lan | Lan khóc]\n[DẪN] a.\n[BEAT:2]\n[DẪN] b.\n"))
        self.assertEqual([(i.level, "BEAT 2" in i.message) for i in iss], [("error", True)])

    def test_unknown_char(self):
        iss, _ = self.issues(script("[SHOT: trung | Lan, Minh | hai người cãi nhau]\n[DẪN] a.\n"))
        self.assertTrue(any("Minh" in i.message and i.level == "error" for i in iss))

    def test_gap_and_merge(self):
        long_narr = "\n".join(["[DẪN] " + "một hai ba bốn năm sáu bảy tám chín mười " * 3 + "."] * 12)   # ~12 × 30 âm tiết ≈ 94 s
        iss, rep = self.issues(script("[SHOT: toàn | - | phòng khách vắng]\n" + long_narr + "\n[SHOT: cận | Lan | Lan khóc]\n"
                                      "[SHOT: cận | Hồng | bà Hồng cười]\n[DẪN] a.\n"))
        msgs = " ".join(i.message for i in iss)
        self.assertIn("không có SHOT", msgs)
        self.assertIn("gộp", msgs)
        self.assertEqual(rep.stats["shots"], 3)


if __name__ == "__main__":
    unittest.main()
