"""Kho đăng: gợi ý ngày trống, lịch 10 ngày, giờ Short — không mở máy chủ thật."""
import threading
import time
import unittest
from datetime import datetime
from unittest import mock

from titi import config as C
from titi import kho
from titi.publish import VN

CFG = C.load()


def row(i, state, n_shorts=2, long_at=None, shorts_at=()):
    return {"id": f"00{i}-x", "n": i, "ref": str(i), "title": f"Truyện {i}", "state": state, "n_shorts": n_shorts,
            "shorts": [{"k": k + 1, "title": f"Ngắn {k + 1}", "duration": 60} for k in range(n_shorts)],
            "published": {"long": {"at": long_at, "url": "u"} if long_at else None,
                          "shorts": [{"k": k + 1, "at": a} for k, a in enumerate(shorts_at)], "manual": []}}


class Kho(unittest.TestCase):
    def test_suggest_next_free_days_skips_scheduled(self):
        now = datetime(2026, 12, 6, 15, 0, tzinfo=VN)
        rows = [row(1, "hen", long_at="2026-12-06 18:00"), row(2, "san_sang"), row(3, "san_sang"), row(4, "chua_duyet")]
        plans = kho.suggest(CFG, rows, {"long_time": "18:00", "plan": {}}, now)
        self.assertEqual(plans["002-x"]["date"], "2026-12-07")
        self.assertEqual(plans["003-x"]["date"], "2026-12-08")
        self.assertNotIn("004-x", plans)

    def test_suggest_today_only_if_enough_lead(self):
        rows = [row(2, "san_sang")]
        p = kho.suggest(CFG, rows, {"long_time": "18:00", "plan": {}}, datetime(2026, 12, 6, 10, 0, tzinfo=VN))
        self.assertEqual(p["002-x"]["date"], "2026-12-06")
        p = kho.suggest(CFG, rows, {"long_time": "18:00", "plan": {}}, datetime(2026, 12, 6, 17, 45, tzinfo=VN))
        self.assertEqual(p["002-x"]["date"], "2026-12-07")

    def test_owner_plan_kept(self):
        rows = [row(2, "san_sang"), row(3, "san_sang")]
        sett = {"long_time": "18:00", "plan": {"002-x": {"date": "2026-12-09", "time": "20:00"}}}
        p = kho.suggest(CFG, rows, sett, datetime(2026, 12, 6, 10, 0, tzinfo=VN))
        self.assertEqual(p["002-x"], {"date": "2026-12-09", "time": "20:00"})
        self.assertEqual(p["003-x"]["date"], "2026-12-06")

    def test_short_times_and_calendar(self):
        self.assertEqual(kho.short_times(CFG, "2026-12-06", "18:00", 4),
                         ["2026-12-06 19:00", "2026-12-07 02:00", "2026-12-07 09:00", "2026-12-07 16:00"])
        rows = [row(1, "hen", 1, "2026-12-06 18:00", ["2026-12-06 19:00"]), row(2, "san_sang", 2)]
        plans = {"002-x": {"date": "2026-12-07", "time": "18:00"}}
        cal = kho.calendar(CFG, rows, plans, 3, datetime(2026, 12, 6, 9, 0, tzinfo=VN))
        d6 = [(e["at"][11:], e["kind"], e["n"], e["planned"]) for e in cal[0]["items"]]
        self.assertEqual(d6, [("18:00", "dai", 1, False), ("19:00", "ngan", 1, False)])
        d7 = [(e["at"][11:], e["kind"], e["n"]) for e in cal[1]["items"]]
        self.assertEqual(d7, [("18:00", "dai", 2), ("19:00", "ngan", 2)])
        self.assertEqual([(e["at"][11:], e["n"]) for e in cal[2]["items"]], [("16:00", 2)])


class LamBu(unittest.TestCase):
    def test_blocked_step_waits_other_steps_continue(self):
        """Ảnh bìa đang bị chặn: truyện kẹt ảnh bìa kế tiếp để lượt sau, truyện chỉ thiếu A/B vẫn làm."""
        S = lambda n: type("S", (), {"index": n, "practice": False})()
        miss = {27: ["ảnh bìa", "thử A/B"], 28: ["ảnh bìa"], 29: ["thử A/B"], 30: []}
        ran = []

        def launch(n, cmd, kind):
            ran.append(n)
            if n == "29":
                miss[29] = []
            return {"running": False}
        with mock.patch.object(kho, "_stories", lambda cfg: [(n, {}, S(n)) for n in miss]), \
             mock.patch.object(kho, "missing_steps", lambda cfg, st: miss[st.index]), mock.patch.object(kho.Job, "launch", launch):
            kho.auto_finish(CFG)
        self.assertEqual(ran, ["27", "29"])

    def test_second_kho_only_opens_page(self):
        with mock.patch.object(kho, "_running", lambda port: True), mock.patch.object(kho, "ThreadingHTTPServer") as srv:
            kho.serve(CFG, open_browser=False)
        srv.assert_not_called()


class HangCho(unittest.TestCase):
    """Bấm đăng khi đang bận → vào hàng chờ, việc trước xong (kể cả lỗi) thì tự chạy việc kế."""
    def setUp(self):
        self.J = type("J", (kho.Job,), {"cur": None, "queue": [], "failed": []})

    def wait(self, ok):
        for _ in range(400):
            if ok():
                return
            time.sleep(0.05)
        self.fail("quá 20 giây")

    def test_queue_runs_in_order_and_survives_failure(self):
        J, gate = self.J, threading.Event()

        class P:
            def __init__(self, cmd, **k):
                self.cmd, self.stdout = cmd, iter([])

            def wait(self):
                gate.wait(10)
                ran.append(self.cmd[4])
                return 1 if self.cmd[4] == "11" else 0
        ran = []
        with mock.patch.object(kho.subprocess, "Popen", P):
            J.start("10", "2027-01-01 18:00", [])
            for n in ("11", "12", "13"):
                v = J.start(n, "2027-01-02 18:00", [])
            self.assertEqual([q["story"] for q in v["queue"]], ["11", "12", "13"])
            for n in ("10", "12"):                       # đang đăng / đã xếp hàng: không nhận lần hai
                with self.assertRaises(kho.TitiError):
                    J.start(n, "2027-01-02 18:00", [])
            with self.assertRaises(kho.TitiError):       # việc làm bù không chen ngang
                J.launch("3", ["x"], "related")
            J.unqueue("12")
            gate.set()
            self.wait(lambda: len(ran) == 3 and not J.cur["running"])
        self.assertEqual(ran, ["10", "11", "13"])
        self.assertEqual([f["story"] for f in J.failed], ["11"])
        self.assertEqual(J.view()["queue"], [])
        with self.assertRaises(kho.TitiError):
            J.unqueue("13")


if __name__ == "__main__":
    unittest.main()
