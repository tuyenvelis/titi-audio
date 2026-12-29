"""titi publish: lịch đăng, cắt tag, dựng job từ gói, ghi published.json — không gọi API/Node."""
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from titi import config as C
from titi import publish as P
from titi.util import TitiError, write_json

CFG = C.load()
CFG.pipeline.setdefault("shorts", {})["enabled"] = True   # test luồng có Short (config thật đang tạm ngưng Short)


class FakeStory:
    def __init__(self, d):
        self.dir, self.id, self.index, self.ref, self.practice = Path(d), "009-test", 9, "9", False

    def p(self, *parts):
        return self.dir.joinpath(*parts)


class Schedule(unittest.TestCase):
    def test_spread_example_owner(self):
        long_at = datetime(2026, 12, 6, 18, 0, tzinfo=P.VN)
        ts = P.spread_shorts(long_at, 4)
        self.assertEqual(ts[0], datetime(2026, 12, 6, 19, 0, tzinfo=P.VN))      # 1 giờ sau video dài
        self.assertEqual(ts[-1], datetime(2026, 12, 7, 16, 0, tzinfo=P.VN))     # 2 giờ trước video dài hôm sau
        self.assertEqual([t.strftime("%d %H:%M") for t in ts], ["06 19:00", "07 02:00", "07 09:00", "07 16:00"])

    def test_spread_counts_and_rounding(self):
        long_at = datetime(2026, 12, 6, 18, 0, tzinfo=P.VN)
        self.assertEqual(P.spread_shorts(long_at, 0), [])
        self.assertEqual(P.spread_shorts(long_at, 1), [datetime(2026, 12, 6, 19, 0, tzinfo=P.VN)])
        ts = P.spread_shorts(long_at, 3)
        self.assertTrue(all(t.minute % 5 == 0 for t in ts))
        self.assertEqual(len(P.spread_shorts(long_at, 6)), 6)

    def test_iso_utc(self):
        self.assertEqual(P.iso(datetime(2026, 12, 6, 18, 0, tzinfo=P.VN)), "2026-12-06T11:00:00.000Z")

    def test_parse(self):
        self.assertEqual(P.parse_hhmm("18:30"), (18, 30))
        with self.assertRaises(TitiError):
            P.parse_hhmm("25:00")
        self.assertEqual(P.parse_at("2026-12-06 18:00").hour, 18)
        with self.assertRaises(TitiError):
            P.parse_at("6/12 18h")


class Tags(unittest.TestCase):
    def test_trim_tags_limit_and_dedupe(self):
        tags = ["ti ti audio"] * 3 + [f"tag số {i}" for i in range(200)]
        out = P.trim_tags(tags)
        self.assertEqual(out.count("ti ti audio"), 1)
        cost = sum(len(t) + (2 if " " in t else 0) for t in out) + len(out) - 1
        self.assertLessEqual(cost, P.TAGS_MAX)


class Job(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        st = self.st = FakeStory(self.td.name)
        (st.dir / "upload").mkdir(); (st.dir / "shorts").mkdir()
        (st.dir / "final.mp4").write_bytes(b"x")
        (st.dir / "upload" / "captions.srt").write_text("1\n00:00:00,000 --> 00:00:01,000\nA\n", encoding="utf-8")
        (st.dir / "shorts" / "short_1.mp4").write_bytes(b"x")
        (st.dir / "shorts" / "short_2.mp4").write_bytes(b"x")
        write_json(st.p("upload", "metadata.json"), {"title": "Truyện Thử | Ti Ti Audio Số 9", "description": "Mô tả.",
                                                     "tags": ["ti ti audio", "truyện audio"], "hashtags": ["#TiTiAudio"],
                                                     "post_windows": [{"start": 18, "end": 20, "weight": 70}]})
        write_json(st.p("shorts", "shorts.json"), [{"k": 1, "file": "short_1.mp4", "title": "Câu Móc Một | Ti Ti Audio Số 9"},
                                                   {"k": 2, "file": "short_2.mp4", "title": "Câu Móc Hai | Ti Ti Audio Số 9"},
                                                   {"k": 3, "file": "short_3.mp4", "title": "Thiếu file | Ti Ti Audio Số 9"}])

    def tearDown(self):
        self.td.cleanup()

    def test_job_items_and_links(self):
        job = P.build_job(CFG, self.st, datetime(2026, 12, 6, 18, 0, tzinfo=P.VN), now=datetime(2026, 12, 6, 10, 0, tzinfo=P.VN))
        keys = [it["key"] for it in job["items"]]
        self.assertEqual(keys, ["long", "short_1", "short_2"])          # Short thiếu file bị bỏ
        lo, s1 = job["items"][0], job["items"][1]
        self.assertEqual(lo["publishAt"], "2026-12-06T11:00:00.000Z")
        self.assertTrue(lo["captions"].endswith("captions.srt"))
        self.assertIn("{LONG_URL}", s1["description"])
        self.assertIn("Truyện Thử | Ti Ti Audio Số 9", s1["description"])
        self.assertTrue(s1["description"].rstrip().endswith("#Shorts"))
        self.assertEqual(s1["publishAt"], "2026-12-06T12:00:00.000Z")          # 19:00 VN
        self.assertEqual(job["items"][2]["publishAt"], "2026-12-07T09:00:00.000Z")  # 16:00 VN hôm sau
        self.assertTrue(s1["thumbnail_optional"])

    def test_missing_metadata_is_error(self):
        write_json(self.st.p("upload", "metadata.json"), {})
        with self.assertRaises(TitiError):
            P.build_job(CFG, self.st, None)

    def test_published_from_state(self):
        job = P.build_job(CFG, self.st, None, now=datetime(2026, 12, 6, 10, 0, tzinfo=P.VN))
        pub = P.published_from_state(job, {"items": {"long": {"id": "ocO32vgOtDc"}, "short_2": {"id": "19uJNExFX2Q"}}})
        self.assertEqual(pub["long"]["url"], "https://youtu.be/ocO32vgOtDc")
        self.assertEqual([(s["k"], s["id"]) for s in pub["shorts"]], [(2, "19uJNExFX2Q")])
        from titi import studio
        write_json(self.st.p("upload", "published.json"), pub)
        self.assertEqual(studio.published(self.st), {"long": "ocO32vgOtDc", "shorts": {2: "19uJNExFX2Q"}})

    def test_missing_steps_after_youtube_limit(self):
        """29/12/2026: YouTube chặn ảnh bìa (429) → biết còn thiếu gì để làm bù; đặt xong hết thì không còn gì."""
        job = P.build_job(CFG, self.st, None, now=datetime(2026, 12, 6, 10, 0, tzinfo=P.VN))
        job["items"][0]["thumbnail"] = "thumb.png"
        self.assertEqual(P.missing_steps(CFG, self.st), [])                      # chưa đăng: không phải việc làm bù
        write_json(self.st.p("upload", "publish_job.json"), job)
        meta = {"title": "T", "description": "M", "ab": [{"n": 1, "title": "a"}, {"n": 2, "title": "b"}]}
        write_json(self.st.p("upload", "metadata.json"), meta)
        put = lambda done: write_json(self.st.p("upload", "publish_state.json"), {"items": {"long": {"id": "ocO32vgOtDc", "done": done}}})
        put(["upload", "captions", "playlist"])
        self.assertEqual(P.missing_steps(CFG, self.st), ["ảnh bìa", "thử A/B"])
        put(["upload", "thumbnail", "captions", "playlist"])
        write_json(self.st.p("upload", "studio.json"), {"abtest": {"ocO32vgOtDc": {"state": "limit"}}})
        self.assertEqual(P.missing_steps(CFG, self.st), ["thử A/B"])
        write_json(self.st.p("upload", "studio.json"), {"abtest": {"ocO32vgOtDc": {"state": "set"}}})
        self.assertEqual(P.missing_steps(CFG, self.st), [])

    def test_practice_and_gate_refused(self):
        self.st.practice = True
        with self.assertRaises(TitiError):
            P.run_publish(CFG, self.st)
        self.st.practice = False
        self.st.done = lambda step: False
        with self.assertRaises(TitiError):
            P.run_publish(CFG, self.st)


if __name__ == "__main__":
    unittest.main()


class PastTimeMeansNow(unittest.TestCase):
    def test_past_long_time_publishes_now(self):
        with tempfile.TemporaryDirectory() as d:
            st = FakeStory(d)
            (st.dir / "upload").mkdir(); (st.dir / "final.mp4").write_bytes(b"x")
            write_json(st.p("upload", "metadata.json"), {"title": "T | Ti Ti Audio Số 9", "description": "M"})
            job = P.build_job(CFG, st, datetime(2026, 12, 6, 9, 0, tzinfo=P.VN), now=datetime(2026, 12, 6, 10, 0, tzinfo=P.VN))
            self.assertIsNone(job["items"][0]["publishAt"])
