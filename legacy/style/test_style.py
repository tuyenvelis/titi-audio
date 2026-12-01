"""titi style: phân phối/percentile, tách câu vtt, chọn video, pick(motifs), schema benchmark.json."""
import copy
import tempfile
import unittest
from pathlib import Path

from titi.style import benchmark as B
from titi.style import genres as G
from titi.util import TitiError

VTT_ROLL = """WEBVTT
Kind: captions
Language: vi

00:00:00.000 --> 00:00:01.390 align:start position:0%

Các<00:00:00.200><c> bạn</c><00:00:00.360><c> đang</c><00:00:00.520><c> nghe</c><00:00:00.680><c> truyện.</c>

00:00:01.390 --> 00:00:01.400 align:start position:0%
Các bạn đang nghe truyện.


00:00:01.400 --> 00:00:03.350 align:start position:0%
Các bạn đang nghe truyện.
Tôi<00:00:01.560><c> mở</c><00:00:01.840><c> cửa</c><00:00:04.320><c> và</c><00:00:04.480><c> sững</c><00:00:04.640><c> người</c>

00:00:04.650 --> 00:00:04.660 align:start position:0%
Tôi mở cửa và sững người


00:00:04.660 --> 00:00:06.000 align:start position:0%
Tôi mở cửa và sững người
ai<00:00:05.000><c> đứng</c><00:00:05.200><c> đó?</c>
"""

VTT_PLAIN = """WEBVTT

00:00:00.000 --> 00:00:02.000
Dòng một nói xong.

00:00:02.000 --> 00:00:04.000
Dòng một nói xong.
Dòng hai chưa xong

00:00:04.000 --> 00:00:06.000
Dòng hai chưa xong
mà đã hết?
"""


class TestStats(unittest.TestCase):
    def test_percentile_linear(self):
        xs = [1, 2, 3, 4]
        self.assertAlmostEqual(B.percentile(xs, 50), 2.5)
        self.assertAlmostEqual(B.percentile(xs, 25), 1.75)
        self.assertAlmostEqual(B.percentile(xs, 75), 3.25)
        self.assertEqual(B.percentile([7], 25), 7)
        self.assertIsNone(B.percentile([], 50))
        self.assertAlmostEqual(B.percentile([10, 0, 5], 100), 10)

    def test_dist(self):
        d = B.dist([5, 1, None, 3])
        self.assertEqual(d["n"], 3)
        self.assertEqual((d["p25"], d["median"], d["p75"], d["min"], d["max"]), (2.0, 3.0, 4.0, 1.0, 5.0))
        self.assertEqual(B.dist([])["n"], 0)

    def test_syllables(self):
        self.assertEqual(B.syllables("Tôi mở cửa, và — sững người!"), 6)


class TestVtt(unittest.TestCase):
    def test_rolling_auto(self):
        w = B.parse_vtt(VTT_ROLL)
        self.assertEqual([x[1] for x in w][:5], ["Các", "bạn", "đang", "nghe", "truyện."])
        self.assertEqual(len(w), 14)                      # cue 10 ms lặp lại bị bỏ
        self.assertAlmostEqual(w[5][0], 1.4)              # chữ đầu dòng = mốc đầu cue
        s = B.split_sentences(w, gap_s=1.2, max_syl=60)
        self.assertEqual([x["text"] for x in s], ["Các bạn đang nghe truyện.", "Tôi mở cửa", "và sững người ai đứng đó?"])
        self.assertEqual(s[1]["syl"], 3)                  # tách ở khoảng lặng 2,5 s
        self.assertEqual([x["i"] for x in s], [0, 1, 2])

    def test_plain_vtt(self):
        w = B.parse_vtt(VTT_PLAIN)
        s = B.split_sentences(w, gap_s=5, max_syl=60)
        self.assertEqual([x["text"] for x in s], ["Dòng một nói xong.", "Dòng hai chưa xong mà đã hết?"])

    def test_long_sentence_cut(self):
        w = [(i * 0.2 + (3 if i == 10 else 0) + (3 if i > 10 else 0), "chữ") for i in range(20)]
        s = B.split_sentences(w, gap_s=99, max_syl=12)
        self.assertEqual([x["syl"] for x in s], [10, 10])


class TestSelect(unittest.TestCase):
    G = {"priority": ["thien_kim_that_gia", "trong_sinh", "hao_mon"],
         "thien_kim_that_gia": {"title_words": ["thiên kim"]}, "trong_sinh": {"title_words": ["trọng sinh"]},
         "hao_mon": {"title_words": ["hào môn", "tổng tài"]}}

    def test_classify(self):
        self.assertEqual(B.classify_genre("TRỌNG SINH, thiên kim hào môn", self.G), "thien_kim_that_gia")
        self.assertEqual(B.classify_genre("Tổng Tài lạnh lùng", self.G), "hao_mon")
        self.assertIsNone(B.classify_genre("Chuyện làng quê", self.G))

    def test_is_story(self):
        b = {"story_words": ["truyện", "audio"], "exclude_words": ["phim", "hoạt hình"]}
        self.assertTrue(B.is_story("[Truyện Audio Full] abc", b))
        self.assertFalse(B.is_story("Phim hoạt hình AI", b))
        self.assertFalse(B.is_story("Vlog ăn uống", b))

    def test_select_caps(self):
        pool = [{"id": f"v{i}", "channel_id": "A" if i < 5 else f"C{i}", "ratio": 100 - i, "title": "",
                 "genre": "hao_mon" if i % 2 else "trong_sinh"} for i in range(12)]
        b = {"target_videos": 6, "per_genre": 2, "max_per_channel": 2}
        got = B.select_videos(pool, b, self.G, lambda c: c["id"] != "v3")
        self.assertEqual(len(got), 6)
        self.assertLessEqual(sum(1 for c in got if c["channel_id"] == "A"), 2)
        self.assertNotIn("v3", [c["id"] for c in got])
        self.assertEqual(sum(1 for c in got[:4] if c["genre"] == "trong_sinh"), 2)

    def test_windows(self):
        s = [{"i": i} for i in range(100)]
        w = B.dialogue_windows(s, 10, [0.25, 0.5, 0.75], 20)
        self.assertEqual(len(w), 3)
        for a, z in w:
            self.assertTrue(10 <= a < z <= 100 and z - a == 20)
        self.assertTrue(all(w[k][1] <= w[k + 1][0] for k in range(2)))

    def test_budget(self):
        bud = B.LLMBudget(1)
        bud.take("x")
        with self.assertRaises(TitiError):
            bud.take("x")


class TestPick(unittest.TestCase):
    def test_pick_real_config(self):
        self.assertEqual(G.pick(["trọng_sinh_báo_thù"])["genre"], "trong_sinh")
        self.assertEqual(G.pick(["công_sở_đấu_trí"])["genre"], "cong_so_bao_thu")
        self.assertEqual(G.pick(["mẹ chồng nàng dâu", "hào môn thân phận ẩn", "mẹ_chồng_độc_ác"])["genre"], "me_chong_nang_dau")
        self.assertEqual(G.pick("thật giả thiên kim")["genre"], "thien_kim_that_gia")
        self.assertEqual(G.pick(["tổng_tài_lạnh_lùng"])["genre"], "hao_mon")       # khớp theo từ khóa
        self.assertIsNone(G.pick(["huyền_huyễn_tu_tiên"]))
        self.assertIsNone(G.pick([]))
        p = G.pick(["trọng_sinh_báo_thù"])
        self.assertTrue(p["path"].replace("\\", "/").startswith("config/genres/"))

    def test_title_keywords(self):
        t = ["Trọng Sinh, Em Gái Cướp Chồng | Kênh X", "trọng sinh em gái cướp chồng lần nữa", "Tổng tài trọng sinh"]
        kw = G.title_keywords(t, ["Kênh X"], ["trọng sinh", "sống lại"], min_titles=2)
        self.assertEqual(kw[0], "trọng sinh")
        self.assertIn("cướp chồng", " | ".join(kw))
        self.assertNotIn("sống lại", kw)

    def test_write_genre_keywords_idempotent(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "s.yaml"
            p.write_text("a: 1\n", encoding="utf-8")
            G.write_genre_keywords({"hao_mon": {"n_titles": 2, "keywords": ["hào môn"]}}, p)
            G.write_genre_keywords({"hao_mon": {"n_titles": 3, "keywords": ["tổng tài"]}}, p)
            s = p.read_text(encoding="utf-8")
            self.assertEqual(s.count(G.KW_BEGIN), 1)
            self.assertIn("tổng tài", s)
            self.assertNotIn("hào môn", s)
            import yaml
            self.assertEqual(yaml.safe_load(s)["genre_keywords"]["hao_mon"], ["tổng tài"])


def _fake_measure(i):
    return {"duration_s": 3000, "sentences": 900, "story_start_s": 5.0, "syllables_total": 13000,
            "sentence_syl": {"median": 12 + i, "p75": 18 + i}, "syl_per_min": 270,
            "dialogue": {"labeled": 120, "share_sent": 0.3 + i / 100, "share_syl": 0.35},
            "attribution": {"turns": 20, "truoc": 0.5, "sau": 0.1, "goi": 0.2, "ngucanh": 0.2},
            "opening_entities_120s": {"total": 3 + i, "ten_rieng": 3, "thuat_ngu": i},
            "opening_entities_300syl": {"total": 2 + i, "ten_rieng": 2, "thuat_ngu": i},
            "cliff": {"count": 10, "per_10min": 2.0, "first_s": 30, "gap_s": {"median": 120 + 10 * i}},
            "conflict_onset_s": 40 + i, "conflict_onset_video_s": 45 + i, "conflict_sentences": 8, "conflict_censored": False,
            "hook": {"opens_with": "kết quả/kết cục", "concrete_image": True, "conflict": i % 2 == 0, "stakes": False,
                     "open_question": True, "first_person": True, "sentences": 10, "seconds": 60, "pattern": ["a", "b", "c"]},
            "structure": {"escalations": 3, "reversals": 1, "beats": [{"kind": "xung đột chính", "pos": 0.02}],
                          "ending": {"kind": "trừng phạt/vả mặt", "has_lesson": False, "has_next_teaser": False}}}


class TestSchema(unittest.TestCase):
    def _doc(self):
        ms = [_fake_measure(i) for i in range(4)]
        agg = B.aggregate(ms)
        scfg = B.style_cfg()
        vids = [{"id": f"v{i}", "channel": "K", "channel_id": "UC", "genre": "hao_mon", "outlier_ratio": 3.0, "reason": "r",
                 "measures": m} for i, m in enumerate(ms)]
        return {"schema": B.SCHEMA_VERSION, "generated": "x", "method": B.method_doc(scfg), "selection": {}, "videos": vids,
                "aggregate": {"n": 4, **agg}, "by_genre": {}, "thresholds": B.thresholds(agg, scfg), "runs": {}}

    def test_aggregate_thresholds(self):
        d = self._doc()
        t = d["thresholds"]
        self.assertEqual(t["sentence_syl_median"]["target"], 13.5)
        self.assertEqual((t["sentence_syl_median"]["min"], t["sentence_syl_median"]["max"]), (12.75, 14.25))
        self.assertEqual(t["cliff_gap_s"]["n"], 4)
        self.assertIn("concrete_image", t["hook_required"])
        self.assertNotIn("stakes", t["hook_required"])
        self.assertNotIn("conflict", t["hook_required"])        # 2/4 = 0,5 < 0,6
        self.assertTrue(t["conflict_onset_s"]["max_only"])
        B.validate_benchmark(d)

    def test_validate_rejects(self):
        d = self._doc()
        bad = copy.deepcopy(d)
        del bad["thresholds"]
        with self.assertRaises(TitiError):
            B.validate_benchmark(bad)
        bad = copy.deepcopy(d)
        bad["thresholds"]["cliff_gap_s"]["min"] = 999
        with self.assertRaises(TitiError):
            B.validate_benchmark(bad)
        bad = copy.deepcopy(d)
        del bad["videos"][0]["genre"]
        with self.assertRaises(TitiError):
            B.validate_benchmark(bad)

    def test_committed_benchmark(self):
        if not B.BENCH_PATH.exists():
            self.skipTest("chưa có data/style/benchmark.json")
        d = __import__("json").loads(B.BENCH_PATH.read_text(encoding="utf-8"))
        if d.get("status"):
            self.skipTest("benchmark.json mới có danh sách (partial)")
        B.validate_benchmark(d)
        for v in d["videos"]:
            self.assertIsInstance(v["measures"]["sentences"], int)   # chỉ số đếm, không có câu chữ


if __name__ == "__main__":
    unittest.main()
