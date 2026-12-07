"""titi discover reddit — không gọi mạng/model thật: Reddit giả (opener) + model giả; sổ ghi vào thư mục tạm."""
import io
import json
import tempfile
import unittest
import urllib.parse
from pathlib import Path
from unittest import mock

from titi import config as C
from titi import discover_reddit as R
from titi import discover_store as U

NOW = 1_796_600_000.0
LONG = " ".join(["My mother-in-law moved in and took over the house."] * 400)   # 4000 từ


def post(i, sub, age_h, score, words_text=LONG, **kw):
    d = {"id": f"p{i}", "subreddit": sub, "title": f"Story {i} about my MIL", "author": f"u{i}", "created_utc": NOW - age_h * 3600,
         "score": score, "num_comments": score // 10, "upvote_ratio": 0.95, "selftext": words_text, "is_self": True, "over_18": False,
         "permalink": f"/r/{sub}/comments/p{i}/story_{i}/"}
    d.update(kw)
    return {"kind": "t3", "data": d}


def listing(children):
    return {"data": {"children": children, "after": None}}


class FakeOpen:
    """Trả listing theo path; ghi lại URL đã gọi."""

    def __init__(self, by_path):
        self.by_path, self.urls = by_path, []

    def __call__(self, req, timeout):
        url = req.full_url
        self.urls.append(url)
        path = urllib.parse.urlparse(url).path.removesuffix(".json")
        body = json.dumps(self.by_path.get(path, listing([]))).encode()
        r = io.BytesIO(body)
        r.__enter__ = lambda *a: r
        r.__exit__ = lambda *a: False
        return r


class Pure(unittest.TestCase):
    S = dict(R.DEFAULTS)

    def test_post_id(self):
        self.assertEqual(R.post_id("https://www.reddit.com/r/ProRevenge/comments/1abcde/my_story/"), "1abcde")
        self.assertEqual(R.post_id("https://redd.it/1abcde"), "1abcde")
        self.assertEqual(R.post_id("rd_1abcde"), "1abcde")
        self.assertEqual(R.post_id("https://www.bilibili.com/video/BV1xx411c7mD"), "")

    def test_cheap_gate(self):
        it = R.from_listing(post(1, "ProRevenge", 20, 900)["data"])
        self.assertEqual(R.cheap_gate(it, self.S), "")
        short = R.from_listing(post(2, "ProRevenge", 20, 900, words_text="too short")["data"])
        self.assertIn("quá ngắn", R.cheap_gate(short, self.S))
        self.assertEqual(R.cheap_gate(R.from_listing(post(3, "x", 20, 9, over_18=True)["data"]), self.S), "NSFW")
        self.assertEqual(R.cheap_gate(R.from_listing(post(4, "x", 20, 9, selftext="[removed]")["data"]), self.S), "bài đã xóa")
        self.assertEqual(R.cheap_gate(R.from_listing(post(5, "x", 20, 9, is_self=False)["data"]), self.S), "không phải bài chữ")

    def test_heat_relative_within_sub(self):
        items = []
        for i, (age, score) in enumerate([(20, 100), (20, 110), (20, 90), (20, 105), (20, 95), (20, 2000)]):
            it = R.from_listing(post(i, "JUSTNOMIL", age, score)["data"])
            it["age_h"], it["velocity"] = age, score / age
            items.append(it)
        subs = R.score_heat(items, self.S)
        self.assertEqual(subs["JUSTNOMIL"]["n"], 6)
        hot = max(items, key=lambda x: x["heat"])
        self.assertEqual(hot["id"], "p5")
        self.assertGreater(hot["rel_age"], 2)

    def test_gate_ok(self):
        S = self.S
        self.assertEqual(R.gate_ok({"the_loai": "truyen_ke", "da_ket": True, "thoi_dai": "đương_thời"}, S), "")
        self.assertIn("chưa kết", R.gate_ok({"the_loai": "truyen_ke", "da_ket": False, "thoi_dai": "đương_thời"}, S))
        self.assertIn("không xác định", R.gate_ok({"the_loai": "truyen_ke", "da_ket": None, "thoi_dai": "đương_thời"}, S))
        self.assertIn("không phải truyện", R.gate_ok({"the_loai": "hoi_y_kien", "da_ket": True, "thoi_dai": "đương_thời"}, S))
        self.assertIn("thời đại", R.gate_ok({"the_loai": "truyen_ke", "da_ket": True, "thoi_dai": "cổ_trang"}, S))


class Run(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.p = mock.patch.object(U, "store_dir", lambda: Path(self.tmp.name))
        self.p.start()
        self.cfg = C.load()
        self.cfg.pipeline.setdefault("discover", {})["reddit"] = {"subreddits": ["JUSTNOMIL"], "pages": 1, "delay_s": 0,
                                                                  "block_waits_s": [], "top_week": False}

    def tearDown(self):
        self.p.stop()
        self.tmp.cleanup()

    def fake_gate(self, cfg, prompt, **kw):
        ids = [x["id"] for x in json.loads(prompt.split("<items>")[1].split("</items>")[0])]
        out = []
        for i in ids:
            ok = i != "rd_p6"            # p6: model nói chưa kết
            out.append({"id": i, "the_loai": "truyen_ke", "da_ket": ok, "thoi_dai": "đương_thời", "viet_hoa": 5,
                        "nhan_vat": [f"N{i}"], "tien_de": "mẹ chồng", "tom_tat": "tóm tắt", "motif": "mẹ chồng nàng dâu"})
        return out

    def test_end_to_end(self):
        kids = [post(i, "JUSTNOMIL", 20, 100 + i) for i in range(5)]
        kids += [post(5, "JUSTNOMIL", 20, 3000), post(6, "JUSTNOMIL", 20, 2500),        # 2 bài nổ
                 post(7, "JUSTNOMIL", 2, 50),                                              # < 6 giờ → theo dõi
                 post(8, "JUSTNOMIL", 20, 900, selftext="short"),                          # quá ngắn
                 post(9, "JUSTNOMIL", 200, 9000)]                                          # ngoài cửa sổ
        opener = FakeOpen({"/r/JUSTNOMIL/new": listing(kids)})
        S = R.settings(self.cfg)
        api = R.Api(S, opener=opener)
        api.cid = api.secret = ""
        with mock.patch("titi.discover_llm.ask_json", side_effect=self.fake_gate):
            res = R.run(self.cfg, now=NOW, stamp="2026-12-07_1500", api=api)
        self.assertEqual([x["id"] for x in res["top"]], ["p5"])
        reasons = {r["bvid"]: r["reason"] for r in res["rejected"]}
        self.assertIn("chưa kết", reasons["rd_p6"])
        self.assertIn("quá ngắn", reasons["rd_p8"])
        self.assertNotIn("rd_p9", reasons)                       # ngoài cửa sổ: không vào mẫu
        self.assertEqual([x["id"] for x in res["watch"]], ["p7"])
        self.assertTrue((Path(self.tmp.name) / "text" / "2026-12-07_1500_reddit.md").exists())
        self.assertTrue(all("www.reddit.com/r/JUSTNOMIL/new.json" in u for u in opener.urls))
        # lần 2: p5 đã hiện → ẩn; p6 đã bị loại ở cổng → nhớ 7 ngày, không gọi model lại
        with mock.patch("titi.discover_llm.ask_json", side_effect=self.fake_gate) as m:
            res2 = R.run(self.cfg, now=NOW + 60, stamp="2026-12-07_1501", api=api)
        self.assertEqual(res2["top"], [])
        self.assertEqual(m.call_count, 0)

    def test_used_story_is_skipped(self):
        U.record_used(story="003-reddit-p5", bvid="rd_p5", title="x")
        kids = [post(i, "JUSTNOMIL", 20, 100 + i) for i in range(5)] + [post(5, "JUSTNOMIL", 20, 3000)]
        api = R.Api(R.settings(self.cfg), opener=FakeOpen({"/r/JUSTNOMIL/new": listing(kids)}))
        api.cid = api.secret = ""
        with mock.patch("titi.discover_llm.ask_json", side_effect=self.fake_gate):
            res = R.run(self.cfg, now=NOW, stamp="2026-12-07_1502", api=api)
        self.assertEqual(res["top"], [])
        self.assertTrue(any(r["bvid"] == "rd_p5" and "đã dùng" in r["reason"] for r in res["rejected"]))


class Ingest(unittest.TestCase):
    def test_ingest_reddit_writes_source_and_marks_used(self):
        from titi import ingest as I
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        st = mock.MagicMock()
        st.id = "009-reddit-p5"
        st.state = {}
        st.p = lambda *a: Path(tmp.name, *a)
        it = R.from_listing(post(5, "JUSTNOMIL", 20, 3000)["data"])
        calls = []
        with mock.patch.object(R, "fetch_post", return_value=it), \
             mock.patch.object(I, "_used", side_effect=lambda st, **kw: calls.append(kw)):
            I.ingest(C.load(), st, "https://www.reddit.com/r/JUSTNOMIL/comments/p5/story_5/")
        txt = Path(tmp.name, "source.txt").read_text(encoding="utf-8")
        self.assertTrue(txt.startswith("Story 5 about my MIL\n\nMy mother-in-law"))
        self.assertEqual(st.state["source"]["type"], "reddit")
        self.assertEqual(calls[0]["bvid"], "rd_p5")          # sổ đã dùng ghi NGAY, trước mạng
        st.mark.assert_called_once()


if __name__ == "__main__":
    unittest.main()
