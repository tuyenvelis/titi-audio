"""titi iq: chấm điểm từ khóa, gom n-gram, chọn tiêu đề, audit, giờ đăng — dữ liệu giả, không gọi mạng."""
import unittest
from datetime import datetime, timedelta, timezone

from titi import config as C
from titi.iq import audit as A
from titi.iq import keywords as K
from titi.iq import refs
from titi.iq import rivals as R
from titi.iq import titles as TT
from titi.iq.common import QuotaLedger, contains_phrase, fold, settings, strip_label
from titi.iq.track import line_at, parse_report, suggestions

NOW = datetime(2026, 11, 29, 12, 0, tzinfo=timezone.utc)


def vid(i, title, views, days, ch="c1", sub_ok=True):
    pub = (NOW - timedelta(days=days)).isoformat().replace("+00:00", "Z")
    return {"id": f"v{i}", "snippet": {"title": title, "publishedAt": pub, "channelId": ch}, "statistics": {"viewCount": str(views)}}


class Common(unittest.TestCase):
    def test_fold_and_phrase(self):
        self.assertEqual(fold("Mẹ Chồng  Độc Ác"), "me chong doc ac")
        self.assertTrue(contains_phrase("Mẹ Chồng Độc Ác Đuổi Con Dâu", "me chong"))
        self.assertFalse(contains_phrase("Mẹ Chồngg", "mẹ chồng"))
        self.assertEqual(strip_label("Bị Đuổi Giữa Đêm | Trạm Audio Số 12"), "Bị Đuổi Giữa Đêm")
        self.assertEqual(strip_label("KHOAI TÂY AUDIO SỐ 637 / CHỒNG SỮNG SỜ KHI TÔI GẬT ĐẦU LY HÔN  #truyenaudio #audio"),
                         "CHỒNG SỮNG SỜ KHI TÔI GẬT ĐẦU LY HÔN")
        self.assertEqual(strip_label("Trạm Audio #695 | Muốn lừa tôi về nhà đón tết sao?"), "Muốn lừa tôi về nhà đón tết sao?")
        self.assertEqual(strip_label("Mẹ Chồng Đuổi Tôi, Tôi Mua Lại Biệt Thự"), "Mẹ Chồng Đuổi Tôi, Tôi Mua Lại Biệt Thự")

    def test_quota_ledger(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as d:
            q = QuotaLedger(Path(d) / "q.json")
            q.add(100, "iq", day="2026-11-29")
            q.add(1, "discover", day="2026-11-29")
            self.assertEqual(q.used("2026-11-29"), 101)
            self.assertEqual(q.used("2026-11-29", "iq"), 100)


class Keywords(unittest.TestCase):
    def setUp(self):
        self.S = settings(C.load())

    def test_parse_suggest(self):
        yt = 'window.google.ac.h(["truyện mẹ chồng",[["truyện mẹ chồng độc ác",0,[512]],["truyện mẹ chồng lật mặt",0,[512]]],{"k":1}])'
        self.assertEqual(K.parse_suggest(yt, "youtube"), ["truyện mẹ chồng độc ác", "truyện mẹ chồng lật mặt"])
        ff = '["q",["a b","c d"],[],{}]'
        self.assertEqual(K.parse_suggest(ff, "firefox"), ["a b", "c d"])

    def test_expand(self):
        qs = [q for q, _ in K.expand_queries("truyện mẹ chồng", self.S)]
        self.assertIn("truyện mẹ chồng", qs)
        self.assertIn("truyen me chong", qs)
        self.assertIn("truyện mẹ chồng ă", qs)
        self.assertIn("truyện mẹ chồng trọn bộ", qs)
        self.assertIn("truyen me chong tron bo", qs)
        self.assertNotIn("truyen me chong ă", qs)

    def test_tally_and_demand(self):
        res = [("q1", 1, ["mẹ chồng độc ác", "mẹ chồng lật mặt"]), ("q2", 1, ["me chong doc ac", "mẹ chồng lật mặt"]),
               ("q3", 2, ["mẹ chồng độc ác"])]
        agg = K.tally(res)
        a = agg["me chong doc ac"]
        self.assertEqual(a["phrase"], "mẹ chồng độc ác")       # giữ dạng có dấu
        self.assertEqual(a["hits"], 3)
        self.assertAlmostEqual(a["rank_score"], 1 + 1 + 0.5)
        self.assertGreater(K.phrase_demand(a["rank_score"], a["hits"], self.S),
                           K.phrase_demand(agg["me chong lat mat"]["rank_score"], agg["me chong lat mat"]["hits"], self.S))
        self.assertEqual(K.phrase_demand(100, 100, self.S), 1.0)

    def test_competition_and_label(self):
        S = self.S
        # 20 video cũ, kênh nhỏ, không tiêu đề nào chứa đúng cụm → cạnh tranh thấp
        easy = [vid(i, f"Chuyện nhà số {i}", 30000, 200, ch=f"c{i}") for i in range(20)]
        m_easy = K.competition_metrics("mẹ chồng độc ác", easy, {f"c{i}": 1000 for i in range(20)}, S, now=NOW)
        # 20 video mới, kênh lớn, tiêu đề chứa đúng cụm → cạnh tranh cao
        hard = [vid(i, f"Mẹ Chồng Độc Ác tập {i}", 30000, 3, ch=f"c{i}") for i in range(20)]
        m_hard = K.competition_metrics("mẹ chồng độc ác", hard, {f"c{i}": 900000 for i in range(20)}, S, now=NOW)
        self.assertEqual(m_hard["exact_title"], 20)
        self.assertEqual(m_easy["small_channel_ratio"], 1.0)
        self.assertLess(m_easy["competition"], 0.2)
        self.assertGreater(m_hard["competition"], 0.9)
        self.assertEqual(K.label(0.8, m_easy["competition"], S), "còn đất")
        self.assertEqual(K.label(0.8, m_hard["competition"], S), "bão hòa")
        self.assertEqual(K.label(0.3, 0.5, S), "đông")
        self.assertEqual(K.label(0.9, None, S), "chưa đo cạnh tranh")
        self.assertGreater(K.kw_score(0.8, m_easy["competition"], S), K.kw_score(0.8, m_hard["competition"], S))
        self.assertTrue(0 <= K.kw_score(1, 0, S) <= 100)


class NgramsStructures(unittest.TestCase):
    WIN = ["Mẹ Chồng Đuổi Tôi Giữa Đêm Mưa, Tôi Quay Về Mua Cả Biệt Thự | Trạm Audio Số 3",
           "Mẹ chồng đuổi tôi ra khỏi nhà, tôi là con gái tập đoàn nghìn tỷ | Khoai Tây Audio Số 9",
           "Me Chong Duoi Toi Di, Toi Lay Lai Tat Ca"]
    OTHER = ["Chồng Ngoại Tình Với Bạn Thân | Trạm Audio Số 4", "Tổng Tài Lạnh Lùng Sủng Vợ | Bắp Nhỏ Audio Số 1",
             "Cô Gái Nghèo Và Chàng Trai | Trạm Audio Số 5"]

    def test_winning_ngrams_fold(self):
        g = TT.winning_ngrams(self.WIN, self.OTHER, 2, 4, top=10, min_count=2)
        top = [x["ngram"] for x in g]
        self.assertIn("me chong duoi", top)              # gom có dấu + không dấu; n-gram không kết thúc bằng đại từ
        self.assertEqual(g[0]["count"], 3)
        self.assertNotIn("me chong", top)                # n-gram con cùng số lần bị gộp vào cụm dài hơn
        disp = {x["ngram"]: x["display"] for x in g}
        self.assertIn("mẹ chồng", disp["me chong duoi"])

    def test_structures(self):
        self.assertIn("xung_đột_phản_đòn", TT.structures(self.WIN[0]))
        self.assertIn("ngôi_thứ_nhất", TT.structures(self.WIN[0]))
        self.assertNotIn("xung_đột_phản_đòn", TT.structures(self.OTHER[0]))
        st = TT.structure_stats(self.WIN, self.OTHER)
        self.assertEqual(st[0]["structure"] in ("xung_đột_phản_đòn", "ngôi_thứ_nhất"), True)

    def test_rival_analysis(self):
        S = settings(C.load())
        rows = [R.video_row({"id": f"v{i}", "snippet": {"title": t, "publishedAt": (NOW - timedelta(days=d)).isoformat()},
                             "statistics": {"viewCount": str(v)}, "contentDetails": {"duration": "PT45M"}}, NOW, S)
                for i, (t, v, d) in enumerate([(self.WIN[0], 90000, 2), (self.OTHER[0], 10000, 3), (self.OTHER[1], 12000, 10),
                                               (self.OTHER[2], 9000, 20), (self.WIN[1], 50000, 25)])]
        summ = R.analyze_channel(rows, S)
        self.assertEqual(summ["median_views"], 12000)
        self.assertTrue(rows[0]["outlier"])               # 90k ≥ 2×12k, 2 ngày
        self.assertTrue(rows[4]["winner"] and not rows[4]["outlier"])   # thắng nhưng > 7 ngày
        agg = R.aggregate([{"name": "Trạm", "videos": rows}], S)
        self.assertEqual([r["id"] for r in agg["outliers"]], ["v0"])
        self.assertTrue(agg["post_windows"])
        txt = refs.title_refs(None, ["mẹ_chồng"], data={"date": "x", "outliers": agg["outliers"], "winners": agg["winners"],
                                                       "structures": agg["structures"], "ngrams": agg["ngrams"]})
        self.assertIn("KHÔNG chép nguyên văn", txt)
        self.assertIn("Mẹ Chồng Đuổi Tôi", txt)
        self.assertEqual(refs.title_refs(None, data={}), refs.EMPTY)


class TitleChoice(unittest.TestCase):
    def setUp(self):
        self.cfg = C.load()
        self.S = settings(self.cfg)
        self.label = self.cfg.channel["title"]["label_format"].format(n=20)

    def test_score_title(self):
        good = f"Mẹ Chồng Độc Ác Đuổi Tôi Giữa Đêm, Tôi Mua Lại Cả Biệt Thự {self.label}"
        late = f"Bị Đuổi Giữa Đêm Mưa Năm Ấy, Năm Năm Sau Tôi Trở Về Và Mẹ Chồng Độc Ác {self.label}"
        dup = f"Mẹ Chồng Độc Ác Đuổi Tôi Giữa Đêm, Tôi Mua Lại Cả Biệt Thự {self.label}"
        kw = dict(label=self.label, primary="mẹ chồng độc ác", intent_words=self.S["intent_words"], rival_titles=[], S=self.S)
        a = TT.score_title(good, own_titles=[], **kw)
        b = TT.score_title(late, own_titles=[], **kw)
        c = TT.score_title(dup, own_titles=["Mẹ Chồng Độc Ác Đuổi Tôi Giữa Đêm, Tôi Mua Lại Cả Biệt Thự | Ti Ti Audio Số 3"], **kw)
        self.assertGreater(a["score"], b["score"])        # từ khóa chính trong 45 ký tự đầu
        self.assertGreater(a["score"], c["score"])        # trùng tiêu đề cũ của kênh
        self.assertTrue(any("45 ký tự" in r for r in a["reasons"]))
        e = TT.score_title(good, own_titles=[], errors=["phải kết thúc bằng …"], **kw)
        self.assertLess(e["score"], a["score"])

    def test_pick_keywords_and_analyze(self):
        store = {"truyen me chong doc ac": {"phrase": "truyện mẹ chồng độc ác", "score": 70, "label": "còn đất"},
                 "me chong doc ac": {"phrase": "mẹ chồng độc ác", "score": 60, "label": "đông"},
                 "truyen tong tai": {"phrase": "truyện tổng tài", "score": 90, "label": "đông"}}
        k = TT.pick_keywords(["mẹ_chồng", "giả_nghèo"], ["mẹ chồng độc ác", "giả nghèo"], store, self.S["intent_words"])
        self.assertEqual(k["primary"], "truyện mẹ chồng độc ác")     # cụm kho iq liên quan, điểm cao nhất
        self.assertNotIn("truyện tổng tài", k["secondary"])           # không liên quan motif
        self.assertIn("giả nghèo", k["secondary"])
        self.assertTrue(2 <= len(k["secondary"]) + 1 <= 5)
        from titi.iq import seo_iq
        opts = [{"title": f"Cô Gái Nghèo Và Bí Mật Năm Ấy Không Ai Ngờ {self.label}", "keyword": "giả nghèo", "errors": []},
                {"title": f"Truyện Mẹ Chồng Độc Ác Đuổi Tôi, Tôi Là Con Gái Nghìn Tỷ {self.label}", "keyword": "mẹ chồng độc ác", "errors": []}]
        iq = seo_iq.analyze(self.cfg, 20, opts, ["mẹ_chồng"], store=store, rivals={}, own_titles=[])
        self.assertEqual(iq["best"], 1)
        md = "\n".join(seo_iq.md_section(iq, iq["best"], []))
        self.assertIn("Từ khóa chính", md)
        self.assertIn("← chọn", md)

    def test_tags_and_description(self):
        from titi.seo import build_tags
        t = build_tags(self.cfg, 7, ["giả_nghèo"], ["mẹ chồng độc ác"], ["truyện mẹ chồng độc ác", "giả nghèo"])
        for want in ("ti ti audio số 7", "truyện mẹ chồng độc ác", "truyen me chong doc ac", "giả nghèo", "gia ngheo", "truyện audio"):
            self.assertIn(want, t)
        self.assertLessEqual(len(", ".join(t)), 480)
        w = TT.check_description("Truyện mẹ chồng độc ác trọn bộ.", "Lan bị đuổi. Cô giả nghèo để thử lòng.", "mẹ chồng độc ác", ["giả nghèo", "nghìn tỷ"])
        self.assertEqual(len(w), 1)
        self.assertIn("nghìn tỷ", w[0])
        self.assertTrue(TT.check_description("Một đêm mưa.", "", "mẹ chồng độc ác", [])[0].startswith("dòng đầu"))


class Hours(unittest.TestCase):
    def test_best_hours(self):
        w = TT.best_hours([20, 20, 21, 20, 7, 7, 12])
        self.assertEqual(w[0]["start"], 20)
        self.assertEqual(TT.fmt_window(w[0]), "20:00–22:00")
        self.assertTrue(all(abs(((a["start"] - b["start"]) + 12) % 24 - 12) >= 2 for a in w for b in w if a is not b))
        w2 = TT.best_hours([20, 20], own=[(7, 3.0), (7, 3.0)], own_weight=2.0)
        self.assertEqual(w2[0]["start"], 7)                # số liệu kênh mình nặng hơn
        self.assertEqual(TT.best_hours([]), [])


class Audit(unittest.TestCase):
    def setUp(self):
        self.cfg = C.load()
        self.S = settings(self.cfg)

    def test_good_video(self):
        desc = ("Truyện mẹ chồng độc ác trọn bộ, con dâu phản công.\n\nLan bị đuổi giữa đêm.\n\n⏱ Chương:\n0:00 Đêm mưa\n"
                "2:10 Bí mật\n9:30 Trở về\n\n#TiTiAudio #TruyenAudio #MeChongNangDau")
        v = {"id": "x", "title": "Mẹ Chồng Đuổi Tôi Giữa Đêm, Tôi Mua Lại Biệt Thự | Ti Ti Audio Số 12", "description": desc,
             "tags": ["ti ti audio số 12", "truyện audio"], "sec": 1800}
        r = A.audit_video(self.cfg, v, True, self.S)
        self.assertEqual(r["n"], 12)
        self.assertEqual(r["issues"], [])

    def test_bad_video(self):
        desc = "Kênh này ra truyện mỗi ngày\n0:05 Mở đầu\n0:10 Hai\n#truyện #TiTiAudio"
        v = {"id": "y", "title": "Mẹ Chồng Đuổi Tôi | Ti Ti Audio 12", "description": desc, "tags": [], "sec": 1800}
        iss = " ; ".join(A.audit_video(self.cfg, v, False, self.S)["issues"])
        for want in ("thiếu nhãn", "0:00", "≥ 3", "< 10 s", "không đứng đầu", "có dấu", "không có tag", "câu cấm", "danh sách phát"):
            self.assertIn(want, iss)

    def test_chapters(self):
        self.assertEqual(A.chapter_issues("0:00 a\n1:00 b\n1:00:05 c"), [])
        self.assertEqual(A.chapter_issues("không có"), ["mô tả không có chương"])


class Track(unittest.TestCase):
    def test_parse_and_suggest(self):
        out = ("# T\n- Hiển thị 1.000 · CTR 2,5 %\n- Giữ ở 0:30: 62 % (mốc: ≥ 70 % ổn)\n\n## Điểm rơi lớn (tra SHOTBOOK)\n"
               "| Giây | Rơi | So với | Chương |\n|---|---|---|---|\n| 1:05 | 12,4 % | dưới mức chung | — |\n| 10:00 | 3 % | ngang | — |\n")
        rep = parse_report(out)
        self.assertEqual(rep["ctr"], 2.5)
        self.assertEqual(rep["hold30"], 62.0)
        self.assertEqual(rep["drops"], [{"sec": 65, "drop": 12.4}, {"sec": 600, "drop": 3.0}])
        tl = {"lines": [{"start": 0, "end": 5, "text": "Đêm đó mưa rất to.", "speaker": "DẪN", "key": None},
                        {"start": 60, "end": 70, "text": "Mẹ ơi, con xin mẹ.", "speaker": "NỮ", "key": "Lan"}],
              "beats": [{"n": 1, "at": 0}, {"n": 4, "at": 55}]}
        self.assertEqual(line_at(tl, 65)["beat"], 4)
        S = settings(C.load())
        sg = suggestions(S, ratio=0.4, age_h=30, ctr=rep["ctr"], hold30=rep["hold30"], drops=rep["drops"], tl=tl,
                         alts={"titles": ["A | Ti Ti Audio Số 1", "B | Ti Ti Audio Số 1"], "thumb_texts": ["X", "Y"]})
        txt = " ".join(sg)
        self.assertIn("Test & Compare", txt)
        self.assertIn("«A | Ti Ti Audio Số 1»", txt)
        self.assertIn("sửa hook", txt)
        self.assertIn("Mẹ ơi, con xin mẹ.", txt)        # câu thoại tại điểm rơi 1:05
        self.assertNotIn("10:00", txt)                    # rơi nhỏ bỏ qua


class DiscoverHot(unittest.TestCase):
    def test_hot_bonus(self):
        from titi import discover as D
        hot = [{"ngram": "me chong duoi", "display": "mẹ chồng đuổi"}]
        self.assertEqual(D.iq_hot({"motif_tags": ["mẹ_chồng_đuổi"], "keywords_vi": []}, hot, 5)["bonus"], 5)
        self.assertIsNone(D.iq_hot({"motif_tags": ["tổng_tài"], "keywords_vi": ["sủng vợ"]}, hot, 5))


class ExactChannelName(unittest.TestCase):
    def test_match(self):
        self.assertTrue(R.name_match("Quýt mỏ giãn Audio", "Quýt mỏ giãn audio"))
        self.assertTrue(R.name_match("Khoai Tây Audio", "KHOAI TÂY  AUDIO"))
        self.assertFalse(R.name_match("Quýt mỏ giãn Audio", "Quýt Mỏ Hỗn Audio"))    # khác dấu = khác kênh
        self.assertFalse(R.name_match("Trạm Audio", "Trạm Audio Số 1"))             # không nhận "gần giống"

    def test_legacy_migration_no_guess(self):
        """Danh sách tên cũ → ghim chỉ khi có VIDEO mà channelTitle khớp chính xác; không chắc → bỏ, không đoán."""
        import tempfile
        from pathlib import Path

        from titi.util import write_json

        class FakeYT:
            ok = True

            def get(self, res, params):
                assert res == "search" and params["type"] == "video"
                if params["q"] == "Quýt mỏ giãn Audio":
                    return {"items": [{"id": {"videoId": "v_hon"}, "snippet": {"channelId": "UC_hon", "channelTitle": "Quýt Mỏ Hỗn Audio", "title": "x"}},
                                      {"id": {"videoId": "v_gian"}, "snippet": {"channelId": "UC_gian", "channelTitle": "Quýt mỏ giãn audio", "title": "Mẹ chồng"}}]}
                return {"items": [{"id": {"videoId": "v1"}, "snippet": {"channelId": "UC_x", "channelTitle": "Túi Mù Audio Official", "title": "y"}}]}

            def videos(self, ids, part=""):
                return [{"id": ids[0], "snippet": {"channelId": "UC_tram", "channelTitle": "Trạm Audio", "title": "z"}}]

        with tempfile.TemporaryDirectory() as td:
            write_json(Path(td) / "UC_old.json", {"videos": {"vid1": {}}})
            d = {"pin": [], "exclude": [], "legacy": [{"name": "Trạm Audio", "channel_id": "UC_old"},
                                                      {"name": "Quýt mỏ giãn Audio", "channel_id": ""},
                                                      {"name": "Túi Mù Audio", "channel_id": ""}]}
            log = R.migrate_legacy(FakeYT(), d, snap_dir=Path(td))
        self.assertEqual([x["channel_id"] for x in d["pin"]], ["UC_tram", "UC_gian"])   # id lấy từ video của chính kênh
        self.assertTrue(log[0]["changed"])                                              # id cũ khác → báo
        self.assertEqual(log[2]["status"], "bỏ")                                        # "Túi Mù Audio Official" ≠ tên → bỏ
        self.assertIn("Túi Mù Audio Official", log[2]["reason"])
        self.assertNotIn("legacy", d)

    def test_parse_ref_rejects_names(self):
        self.assertEqual(R.parse_ref("https://www.youtube.com/channel/UC2bAObEVwDsqwpm06ulTjiw"), {"channel_id": "UC2bAObEVwDsqwpm06ulTjiw"})
        self.assertEqual(R.parse_ref("https://youtu.be/ddvRXl1RX-U"), {"video_id": "ddvRXl1RX-U"})
        from titi.util import TitiError
        with self.assertRaises(TitiError):
            R.parse_ref("Trạm Audio")
        with self.assertRaises(TitiError):
            R.parse_ref("@tramaudio")


def vrow(i, title, views, days, sec=2400, desc="", tags=None):
    S = settings(C.load())
    v = {"id": f"v{i}", "snippet": {"title": title, "publishedAt": (NOW - timedelta(days=days)).isoformat(), "description": desc, "tags": tags or []},
         "statistics": {"viewCount": str(views)}, "contentDetails": {"duration": f"PT{sec}S"}}
    return R.video_row(v, NOW, S)


class RivalDiscovery(unittest.TestCase):
    def setUp(self):
        self.S = settings(C.load())

    def direct_channel(self, game=False):
        d = "Chơi SortPuz cùng nghe truyện" if game else ""
        return [vrow(i, f"Mẹ Chồng Đuổi Tôi Đi, Tôi Lật Mặt Tập {i} | Truyện Audio", 5000 + 1000 * i, 2 + 3 * i, desc=d) for i in range(6)] + \
            [vrow(10, "Ngắn", 999, 1, sec=50)]

    def test_classify_labels_and_format(self):
        S = self.S
        c = R.classify(self.direct_channel(), S)
        self.assertEqual(c["label"], "đối thủ trực tiếp")
        self.assertIn("mẹ chồng", c["motifs"])
        self.assertEqual(c["format"], "chưa rõ")
        self.assertEqual(R.classify(self.direct_channel(game=True), S)["format"], "nền game")
        near = [vrow(i, f"Trọng Sinh Ngôn Tình Cổ Đại Tập {i} | Truyện Audio Full", 3000, 2 + i) for i in range(5)]
        self.assertEqual(R.classify(near, S)["label"], "đối thủ gần")
        music = [vrow(i, f"Nhạc Trữ Tình Bolero {i}", 3000, 2 + i) for i in range(5)]
        self.assertIsNone(R.classify(music, S)["label"])                               # không phải truyện audio
        old = [vrow(i, f"Truyện Mẹ Chồng {i}", 3000, 40 + i) for i in range(6)]          # cũ hơn 30 ngày
        self.assertIsNone(R.classify(old, S)["label"])
        self.assertIn("video dài", R.classify(old, S)["why"])
        short = [vrow(i, f"Truyện Mẹ Chồng {i}", 3000, 2 + i, sec=900) for i in range(6)]  # 15 phút < 20 phút
        self.assertIsNone(R.classify(short, S)["label"])

    def test_rank(self):
        S = self.S
        big = R.rank_metrics([vrow(i, "t", 40000 if i else 200000, 1 + 4 * i) for i in range(6)], S)
        small = R.rank_metrics([vrow(i, "t", 800, 1 + 4 * i) for i in range(6)], S)
        self.assertGreater(R.rank_score(big, S), R.rank_score(small, S))
        self.assertGreater(big["outlier_rate"], 0)
        self.assertTrue(0 <= R.rank_score(big, S) <= 100)

    def test_gather_uses_channel_ids(self):
        sr = {"truyện mẹ chồng": [{"id": "a", "ch": "UC1", "cht": "Kênh Một", "title": "t1", "views": 9},
                                 {"id": "b", "ch": "UC2", "cht": "Kênh Hai", "title": "t2", "views": 9}],
              "truyện hào môn": [{"id": "c", "ch": "UC1", "cht": "Kênh Một (đổi tên)", "title": "t3", "views": 9}]}
        c = R.gather(sr, [{"ch": "UC3", "cht": "Ba", "keyword": "kw", "x": 3.1, "title": "vượt trội"}])
        self.assertEqual(set(c), {"UC1", "UC2", "UC3"})
        self.assertEqual(c["UC1"]["hits"], 2)
        self.assertEqual(c["UC1"]["keywords"], {"truyện mẹ chồng": 1, "truyện hào môn": 1})
        self.assertIn("discover", c["UC3"]["sources"][0])

    def test_top_state_keep_and_drop(self):
        S = {**self.S, "rival_top": 2, "rival_keep_days": 30}

        def ev(cid, sc, lab="đối thủ trực tiếp"):
            return {"channel_id": cid, "name": cid, "label": lab, "format": "chưa rõ", "score": sc}

        state: dict = {}
        top, drop = R.update_state(state, [ev("A", 90), ev("B", 80), ev("C", 70), ev("X", 99, None)], {"P"}, "2026-11-01", S)
        self.assertEqual([t["channel_id"] for t in top], ["A", "B"])                  # X không đúng ngách, C ngoài top
        self.assertNotIn("C", state["channels"])
        top, drop = R.update_state(state, [ev("A", 50), ev("B", 80), ev("C", 70)], {"P"}, "2026-11-02", S)
        self.assertEqual([t["channel_id"] for t in top], ["B", "C"])
        self.assertEqual([d["channel_id"] for d in drop], ["A"])
        self.assertEqual(state["channels"]["A"]["status"], "dropped")                 # giữ lịch sử
        self.assertEqual(len(state["channels"]["A"]["history"]), 2)
        R.update_state(state, [ev("B", 80), ev("C", 70)], set(), "2026-12-05", S)     # > 30 ngày sau lần cuối trong top
        self.assertNotIn("A", state["channels"])
        pinned = ev("P", 10, "ghim (ngoài ngách)")
        top, _ = R.update_state(state, [ev("B", 80), ev("C", 70), pinned], {"P"}, "2026-12-06", S)
        self.assertEqual([t["channel_id"] for t in top], ["B", "C", "P"])             # ghim luôn theo dõi, không chiếm chỗ top


if __name__ == "__main__":
    unittest.main()
