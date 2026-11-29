"""titi discover: lọc, gộp, xếp hạng, nhãn thị trường VN — dữ liệu giả, không gọi mạng."""
import copy
import shutil
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from titi import config as C
from titi import discover as D
from titi.util import write_json

NOW = 1_800_000_000
DAY = 86400


def cand(bv, play=10000, minutes=30, days=10, src="tìm:豪门/click"):
    return D.Cand(bv, f"Truyện {bv}", "kênh", 1, play, minutes, NOW - days * DAY, "", [src])


class Pure(unittest.TestCase):
    def setUp(self):
        self.S = D.settings(C.load())

    def test_parse_minutes(self):
        self.assertAlmostEqual(D.parse_minutes("41:37"), 41 + 37 / 60)
        self.assertAlmostEqual(D.parse_minutes("1:02:03"), 62.05)
        self.assertAlmostEqual(D.parse_minutes(2497), 2497 / 60)
        self.assertEqual(D.clean_title('<em class="keyword">豪门</em>真千金'), "豪门真千金")

    def test_merge_and_prefilter(self):
        cs = D.merge([cand("BV1", 5000), cand("BV1", 9000, src="kênh:9"), cand("BV2", 100000, days=2), cand("BV3", minutes=8),
                      cand("BV4", days=800), cand("BV5", 50000, days=50), cand("BVold")])
        b1 = next(c for c in cs if c.bvid == "BV1")
        self.assertEqual((b1.play, b1.sources), (9000, ["tìm:豪门/click", "kênh:9"]))
        top, why = D.prefilter(cs, self.S, {"BVold"}, now=NOW)
        self.assertEqual(why, {"known": 1, "short": 1, "old": 1})
        self.assertEqual([c.bvid for c in top], ["BV2", "BV5", "BV1"])     # theo lượt xem/ngày
        S2 = {**self.S, "pre_top": 2}
        self.assertEqual(len(D.prefilter(cs, S2, set(), now=NOW)[0]), 2)

    def test_motif_dup(self):
        recent = ["giả_nghèo", "con_dâu_quê", "di_chúc"]
        self.assertEqual(D.motif_dup(["giả nghèo", "di_chúc", "trọng_sinh"], recent, 2), ["di_chúc", "giả_nghèo"])
        self.assertEqual(D.motif_dup(["giả_nghèo", "ở_rể"], recent, 2), [])

    def test_vn_market_labels(self):
        S = self.S
        open_ = D.vn_market([300000] * 20, ["a", "b", "c", "d"] * 5, S)            # nhiều view, ít kênh
        self.assertEqual(open_["label"], "còn đất")
        sat = D.vn_market([800] * 20, [f"c{i}" for i in range(20)], S)              # ít view, mỗi video một kênh
        self.assertEqual(sat["label"], "bão hòa")
        crowd = D.vn_market([300000] * 20, [f"c{i}" for i in range(20)], S)         # nhiều view, nhiều kênh
        self.assertEqual(crowd["label"], "đông")
        self.assertGreater(open_["score"], crowd["score"])
        self.assertGreater(crowd["score"], sat["score"])
        few = D.vn_market([50000] * 3, ["a", "b", "c"], S)                          # ít video → ít người làm
        self.assertLess(few["competition"], 0.5)
        self.assertEqual(D.combine_vn([open_, crowd])["label"], "còn đất")
        self.assertIsNone(D.combine_vn([]))

    def test_total(self):
        self.assertEqual(D.total_score(80, 50, self.S), round(0.6 * 80 + 0.4 * 50, 1))
        self.assertEqual(D.total_score(72.3, None, self.S), 72.3)                  # không có YouTube → điểm Bilibili


class Run(unittest.TestCase):
    """Chạy cả luồng với Bilibili/LLM/YouTube giả."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        base = C.load()
        pipe = copy.deepcopy(base.pipeline)
        pipe["paths"].update({"stories": str(self.tmp / "stories"), "registry": str(self.tmp / "registry.json")})
        pipe["discover"] = {**pipe.get("discover", {}), "orders": ["click"], "ranking_rids": [], "llm_top": 4, "report_top": 3, "pre_top": 5}
        self.cfg = C.Config(**{**base.__dict__, "pipeline": pipe})
        write_json(self.tmp / "registry.json", {"next": 3, "items": {"1": {"motifs": ["giả_nghèo", "di_chúc"], "source_bvid": "BVmade"},
                                                                       "2": {"motifs": []}}})
        self.p = [mock.patch.object(D, "data_dir", lambda cfg: self.tmp / "discover"),
                  mock.patch.object(D, "ROOT", self.tmp)]
        for x in self.p:
            x.start()

    def tearDown(self):
        for x in self.p:
            x.stop()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_run(self):
        now = time.time()
        found = [D.Cand(bv, f"T {bv}", "k", 7, play, 30, int(now - 5 * DAY), "", ["tìm:豪门/click"])
                 for bv, play in (("BVa", 90000), ("BVb", 50000), ("BVc", 30000), ("BVmade", 999999), ("BVd", 1000))]
        scores = {"BVa": 82, "BVb": 70, "BVc": 65, "BVd": 30}

        def fake_info(cli, ref, with_channel=True):
            return mock.Mock(bvid=ref["bvid"], mid=7, owner="k")

        def fake_score(cfg, v):
            sc = scores[v.bvid]
            return {"score": sc, "verdict": "WIN" if sc >= 60 else "BỎ"}

        def fake_llm(cfg, cands, cli):
            m = {"BVa": ["giả_nghèo", "di_chúc"], "BVb": ["trọng_sinh"], "BVc": ["ở_rể"], "BVd": ["x"]}
            for c in cands:
                c.llm = {"motif_tags": m[c.bvid], "keywords_vi": ["mẹ chồng độc ác"], "phu_hop": c.bvid != "BVc", "tom_tat": "t"}

        with mock.patch.object(D, "search", lambda cli, kw, order, page=1: list(found)), \
                mock.patch("titi.bilibili.fetch_info", fake_info), mock.patch("titi.bilibili.score", fake_score), \
                mock.patch.object(D, "llm_motifs", fake_llm), mock.patch("titi.bilibili.Client"):
            res = D.run(self.cfg, keywords=["豪门"], use_yt=False, today="2026-11-29")
        self.assertEqual([c["bvid"] for c in res["top"]], ["BVb", "BVd"])     # BVa trùng motif, BVc không hợp, BVmade đã làm
        notes = {d["bvid"]: d["note"] for d in res["dropped_motif"]}
        self.assertIn("trùng", notes["BVa"])
        self.assertIn("không hợp", notes["BVc"])
        md = (self.tmp / "discover" / "2026-11-29.md").read_text(encoding="utf-8")
        self.assertIn("titi go https://www.bilibili.com/video/BVb", md)
        self.assertTrue((self.tmp / "discover" / "sources.json").exists())    # kênh có video WIN được thêm
        self.assertEqual(len(D.load_sources(self.cfg)), 1)

        # ngày hôm sau: BV đã lên báo cáo không lặp lại
        with mock.patch.object(D, "search", lambda cli, kw, order, page=1: list(found)), \
                mock.patch("titi.bilibili.fetch_info", fake_info), mock.patch("titi.bilibili.score", fake_score), \
                mock.patch.object(D, "llm_motifs", fake_llm), mock.patch("titi.bilibili.Client"), \
                mock.patch.object(D, "channel_videos", lambda cli, mid, n: []):
            res2 = D.run(self.cfg, keywords=["豪门"], use_yt=False, today="2026-11-30")
        self.assertNotIn("BVb", [c["bvid"] for c in res2["top"]])


if __name__ == "__main__":
    unittest.main()
