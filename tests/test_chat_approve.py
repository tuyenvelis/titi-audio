"""Duyệt trong chat (chủ kênh 05/12/2026): `titi approve N G --chat "<nguyên văn>"` — câu phải có "duyệt <G> … số <N>" đúng điểm
duyệt và số truyện; --force cần "bỏ qua QA"."""
import unittest
from types import SimpleNamespace

from titi.cli import chat_approval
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


if __name__ == "__main__":
    unittest.main()
