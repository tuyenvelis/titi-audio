"""Duyệt trong chat (chủ kênh 05/12/2026): `titi approve N G --chat "<nguyên văn>"` — câu phải có "duyệt <G> … số <N>" đúng điểm
duyệt và số truyện; --force cần "bỏ qua QA"."""
import unittest
from types import SimpleNamespace

from titi.cli import chat_approval, chat_approval_all
from titi.util import TitiError

ST = SimpleNamespace(ref="1", index=1, practice=False)


class ChatApprove(unittest.TestCase):
    def test_ok(self):
        for q in ("duyệt 1 số 1", "Duyệt 1 Số 1", "ok duyệt gate 1 cho số 1 luôn"):
            self.assertIn(q, chat_approval(q, ST, "1", None))

    def test_wrong_gate_or_story_or_missing(self):
        for q, g in (("duyệt 2 số 1", "1"), ("duyệt 1 số 2", "1"), ("sửa toàn bộ, duyệt ở đây", "1"), ("ok làm đi", "1"),
                     ("duyệt 12 số 1", "1")):
            with self.assertRaises(TitiError, msg=q):
                chat_approval(q, ST, g, None)

    def test_force_needs_words(self):
        with self.assertRaises(TitiError):
            chat_approval("duyệt 2 số 1", ST, "2", "lý do")
        self.assertTrue(chat_approval("duyệt 2 số 1, bỏ qua QA", ST, "2", "lý do"))


    def test_bare_when_only_one_waiting(self):
        """Chủ kênh 18/12/2026: chỉ một truyện chờ điểm duyệt đó thì "duyệt 1" là đủ; nhiều truyện chờ thì vẫn phải có số."""
        self.assertIn("duyệt 1", chat_approval("duyệt 1", ST, "1", None, only=True))
        for q, g, only in (("duyệt 1", "1", False), ("duyệt 2", "1", True), ("ok làm đi", "1", True)):
            with self.assertRaises(TitiError, msg=q):
                chat_approval(q, ST, g, None, only=only)
        with self.assertRaises(TitiError):
            chat_approval("duyệt 2", ST, "2", "lý do", only=True)


class ApproveAll(unittest.TestCase):
    """Chủ kênh 28/12/2026: "Cho nhận duyệt gộp"."""
    def setUp(self):
        s = lambda n, p=False: SimpleNamespace(ref=str(n), index=n, practice=p)
        self.w = {"1": [s(21), s(22)], "2": [s(17), s(18), s(90, True)]}

    def got(self, q):
        return [(s.index, g) for s, g in chat_approval_all(q, self.w)]

    def test_all_and_one_gate(self):
        four = [(21, "1"), (22, "1"), (17, "2"), (18, "2")]
        for q in ("Duyệt hết cả 4", "duyệt hết", "ok duyệt tất cả luôn", "duyệt hết 4"):
            self.assertEqual(self.got(q), four, q)
        self.assertEqual(self.got("duyệt 2 hết"), four[2:])
        self.assertEqual(self.got("duyệt 1 hết cả 2"), four[:2])
        for q in ("Duyệt 2 cả 2", "duyệt 2 cả 2 đi", "duyệt 2 cả 2 truyện nhé."):      # chủ kênh 29/12/2026: "Duyệt 2 cả 5"
            self.assertEqual(self.got(q), four[2:], q)
        self.assertEqual(self.got("duyệt cả 4"), four)

    def test_refused(self):
        for q in ("duyệt hết cả 3", "duyệt hết chưa?", "chưa duyệt hết", "đừng duyệt hết", "duyệt hết trừ 21", "duyệt hết số 17", "ok làm đi",
                  "duyệt 1", "duyệt hết 2", "Duyệt 2 cả 4 đi", "duyệt 2 cả 2 và 5", "duyệt 2 cả 2?", "chưa duyệt 2 cả 2"):
            with self.assertRaises(TitiError, msg=q):
                self.got(q)
        with self.assertRaises(TitiError):
            chat_approval_all("duyệt hết", {"1": [], "2": []})


if __name__ == "__main__":
    unittest.main()
