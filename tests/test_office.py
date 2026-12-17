"""Văn phòng ảo (titi/office.py): sổ sự kiện, bảng trạng thái, lệnh được giao (không có duyệt / đăng / xóa)."""
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from titi import office
from titi.util import TitiError


class OfficeTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.p = [mock.patch.object(office, "DIR", self.tmp), mock.patch.object(office, "EVENTS", self.tmp / "e.jsonl"),
                  mock.patch.object(office, "TASKS", self.tmp / "t.json")]
        for x in self.p:
            x.start()

    def tearDown(self):
        for x in self.p:
            x.stop()

    def test_emit_and_board(self):
        office.emit("A2", "working", "Dựng dàn", story="p7", step="dàn", calls=2)
        office.emit("A2", "waiting", "Xong dàn", story="p7", to="A3")
        b = office.agent_board(office.read_events())
        self.assertEqual(b["A2"]["state"], "waiting")
        self.assertEqual(b["A2"]["calls_today"], 2)
        self.assertEqual(b["A5"]["state"], "idle")

    def test_emit_rejects_unknown(self):
        with self.assertRaises(TitiError):
            office.emit("X9", "working")
        with self.assertRaises(TitiError):
            office.emit("A1", "ngủ")

    def test_no_approve_publish(self):
        for k in office.ALLOWED:
            self.assertNotIn(office.ALLOWED[k][0][0], {"approve", "publish", "kho", "studio"})
        with self.assertRaises(TitiError):
            office.build_cmd("approve", "1 1")

    def test_arg_rules(self):
        with self.assertRaises(TitiError):
            office.build_cmd("run", "")
        with self.assertRaises(TitiError):
            office.build_cmd("run", "7; rm -rf /")
        self.assertEqual(office.build_cmd("run", "p7")[0], ["run", "p7"])
        self.assertEqual(office.build_cmd("go_practice", "")[0], ["go", "--practice"])

    def test_add_task_and_stop(self):
        t = office.add_task("status")
        self.assertEqual(t["status"], "chờ")
        office.stop_all()
        self.assertEqual(office.Queue.load()[0]["status"], "hủy")


if __name__ == "__main__":
    unittest.main()
