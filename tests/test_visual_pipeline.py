"""Dựng hình nhanh + thứ tự bước: render song song theo đoạn thời gian khớp từng bit với render liền, chữ trôi né nhãn sổ,
seo chạy trước visual (không dựng lại vì nhãn), Short tối thiểu, từ khóa SEO phải hợp truyện (bộ full10: không có mẹ chồng)."""
import shutil
import tempfile
import unittest
from pathlib import Path

import numpy as np

from titi.art.conf import settings

A = settings()
PAGE1 = {"family": "mandala", "seed": 11, "aspect": "square", "palette": "dao_xuan"}
PAGE2 = {"family": "pattern", "seed": 12, "aspect": "4:5", "palette": "men_su"}


def _job(**kw):
    from titi.art.text import build_overlay
    ov = build_overlay("ngang", 12.0, A, seed="x", cards=[{"at": 5.0, "name": "Lan", "role": "con dâu"}], num_text="Số 3")
    j = {"fmt": "ngang", "size": (480, 270), "fps": 10, "a": 4.0, "b": 12.0, "page": PAGE2,
         "prev": {"page": PAGE1, "a": 0.0, "b": 4.0, "has_prev": False}, "overlay": ov, "label": {"num": "Số 3", "title": "Thử nhãn"},
         "desk": 1, "seed": 5, "A": A}
    j.update(kw)
    return j


class TestChunks(unittest.TestCase):
    def test_chunks_bit_exact(self):
        """Đoạn [f0, f1) phát lại nét trước f0 → khung giống hệt render liền (kể cả đoạn cắt giữa lúc lật trang)."""
        from titi.art.render import iter_frames
        job = _job()
        full = [f.copy() for f in iter_frames(job)]
        self.assertEqual(len(full), 80)
        for cuts in ([0, 5, 30, 80], [0, 12, 13, 47, 80], [0, 1, 79, 80]):
            got = []
            for a, b in zip(cuts, cuts[1:]):
                got += [f.copy() for f in iter_frames(job, a, b)]
            self.assertEqual(len(got), len(full))
            bad = [i for i, (x, y) in enumerate(zip(full, got)) if not np.array_equal(x, y)]
            self.assertEqual(bad, [], f"lệch ở khung {bad[:5]} (cắt {cuts})")

    def test_plan_chunks_balanced(self):
        from titi.art.render import plan_chunks
        p = plan_chunks([4530], 4, replay_cost=0.01)
        self.assertEqual(len(p[0]), 4)
        self.assertEqual(p[0][0][0], 0)
        self.assertEqual(p[0][-1][1], 4530)
        for (a, b), (c, d) in zip(p[0], p[0][1:]):
            self.assertEqual(b, c)                       # liền nhau, không hở/chồng
        sizes = [b - a for a, b in p[0]]
        self.assertLess(max(sizes) - min(sizes), 0.05 * 4530)
        two = plan_chunks([20000, 18000], 4)            # video 43 phút, 2 trang → mỗi trang 2 đoạn
        self.assertEqual([len(x) for x in two], [2, 2])
        self.assertEqual(plan_chunks([300], 4), [[(0, 300)]])   # quá ngắn: không chia

    def test_run_jobs_concat(self):
        """Video chia đoạn + nối -c copy: đủ khung, chỗ nối không nhảy (so với render một tiến trình)."""
        import cv2
        from titi.art.render import render_pages
        d = Path(tempfile.mkdtemp())
        try:
            wins = [{"a": 0.0, "b": 50.0, "page": PAGE1}]
            A2 = settings({"render": {"chunk_min_frames": 100}})
            render_pages(wins, d / "one.mp4", size=(320, 180), fps=10, parallel=1, A=A2, chunk=False)
            st = render_pages(wins, d / "par.mp4", size=(320, 180), fps=10, parallel=3, A=A2)
            self.assertEqual(len(st["parts"]), 3)

            def frames(p):
                cap = cv2.VideoCapture(str(p))
                out = []
                while True:
                    ok, f = cap.read()
                    if not ok:
                        break
                    out.append(f.astype(np.float32))
                return out
            a, b = frames(d / "one.mp4"), frames(d / "par.mp4")
            self.assertEqual(len(a), 500)
            self.assertEqual(len(b), 500)
            # khung trước mã hoá giống từng bit (test_chunks_bit_exact); sau mã hoá chỉ còn nhiễu nén (vị trí keyframe khác nhau)
            med = float(np.median([np.abs(x - y).mean() for x, y in zip(a, b)]))
            step = float(np.median([np.abs(b[i] - b[i - 1]).mean() for i in range(1, len(b))]))
            for s in st["parts"][1:]:
                k = s["f0"]
                for i in (k - 1, k, k + 1):
                    self.assertLess(np.abs(a[i] - b[i]).mean(), max(3.0, 2 * med), f"khung {i} (nối ở {k})")
                # bước nhảy ở chỗ nối ≈ bước nhảy ở một keyframe thường (x264 keyint 250) — không giật/nháy
                self.assertLess(np.abs(b[k] - b[k - 1]).mean(), max(4.0, 4 * step), f"nối ở {k}")
        finally:
            shutil.rmtree(d, ignore_errors=True)


class TestLabelAvoid(unittest.TestCase):
    def test_watermark_avoids_label(self):
        from titi.art.text import build_overlay, label_box, overlay_boxes
        for fmt, dur in (("ngang", 400), ("doc", 60)):
            lb = label_box(fmt)
            self.assertGreater(lb[1] - lb[0], 500)
            for seed in ("a", "b", "c"):
                ov = build_overlay(fmt, dur, A, seed=seed, num_text="Số 7")
                self.assertEqual(tuple(ov["label_box"]), lb)
                for t in np.arange(0, dur, 0.25):
                    bx = overlay_boxes(ov, float(t))
                    self.assertTrue(any(b["kind"] == "label" for b in bx))
                    w = [b["box"] for b in bx if b["kind"] == "wm"][0]
                    self.assertFalse(w[0] < lb[1] and w[1] > lb[0] and w[2] < lb[3] and w[3] > lb[2],
                                     f"{fmt}/{seed}: chữ trôi chồng nhãn sổ ở {t:.2f}s")

    def test_label_box_matches_layout(self):
        from titi.art import scene as SC
        from titi.art.text import label_box
        x, y, w, h = SC.layout("ngang", (1920, 1080), 1000, 1250).label
        self.assertEqual(label_box("ngang"), (x, x + w, y, y + h))


class TestOrderAndShorts(unittest.TestCase):
    def test_seo_before_visual(self):
        from titi.cli import AUTO
        from titi.project import STEPS
        self.assertLess(STEPS.index("seo_plan"), STEPS.index("voice"))        # chữ đóng băng trước voice
        self.assertLess(STEPS.index("seo_pack"), STEPS.index("visual"))
        self.assertLess(AUTO.index("seo_pack"), AUTO.index("visual"))
        self.assertLess(AUTO.index("visual"), AUTO.index("shorts"))

    def test_short_min_length(self):
        from titi.shorts import fit_min
        lines = [{"start": s, "end": s + 3.5} for s in np.arange(0, 100, 4.0)]
        self.assertEqual(fit_min(10.0, 40.0, lines, 100.0, 15), (10.0, 40.0))
        a, b = fit_min(20.0, 27.0, lines, 100.0, 15)                 # 7 s → nới tới hết câu sau mốc 35 s
        self.assertEqual(a, 20.0)
        self.assertGreaterEqual(b - a, 15)
        self.assertAlmostEqual(b, 35.55, places=2)
        a, b = fit_min(92.0, 99.0, lines, 100.0, 15)                 # sát cuối → nới về trước
        self.assertGreaterEqual(b - a, 15)
        self.assertLessEqual(b, 100.0)
        self.assertIsNone(fit_min(1.0, 5.0, lines[:2], 9.0, 15))     # video ngắn hơn mức tối thiểu → bỏ


# rút từ .cache/e2e/full10 (truyện công sở: tái sinh, đồng hồ 2,3 tỷ, bẫy đổ tội — không có mẹ chồng / hôn nhân)
FULL10 = {
    "logline": "Tái sinh đúng đêm kỷ niệm công ty, trưởng phòng Ngọc Vy đòi lại chiếc đồng hồ hai tỷ ba trước ba trăm người rồi từng bước "
               "lật ngược cái bẫy đổ tội mà sếp cũ đã dựng sẵn từ nửa năm trước.",
    "title_seed": "Tái sinh đòi lại đồng hồ 2,3 tỷ giữa tiệc, sếp tưởng tôi tỏ tình nhưng 6 tháng trước ông ta đã chọn tôi gánh tội",
    "motif_tags": ["tái_sinh", "đồng_hồ_hai_tỷ_ba", "bản_cam_kết_tạo_sẵn", "phản_đòn_công_sở", "chủ_tịch_cài_bẫy"],
    "characters": [{"name": "Phạm Ngọc Vy", "role": "trưởng phòng thẩm định, người kể chuyện"},
                   {"name": "Trịnh Khải Minh", "role": "tổng giám đốc Trịnh Gia Land"},
                   {"name": "Phạm Văn Tâm", "role": "ba của Vy, ở Cần Thơ"}],
    "family": {"persons": [], "parents": [{"con": "Vy", "bo": "ông_Tâm"}], "marriages": []},
}
FULL10_OPTIONS = [
    ("tái sinh báo thù", "Tái Sinh Giữa Tiệc 300 Khách, Tôi Đòi Lại Đồng Hồ 2,3 Tỷ Của Sếp | Ti Ti Audio Số 1"),
    ("báo thù", "Kiếp Trước Gánh Tội Thay Sếp, Kiếp Này Tôi Báo Thù Bằng Giấy Tờ | Ti Ti Audio Số 1"),
    ("nhân quả", "Sáu Tháng Dựng Bẫy Đổ Tội Nhân Viên, Tổng Giám Đốc Nhận Nhân Quả | Ti Ti Audio Số 1"),
    ("trọn bộ", "Trọn Bộ: Dòng Rủi Ro Nào Khiến Tổng Giám Đốc Không Chờ Nổi Đến Sáng? | Ti Ti Audio Số 1"),
]
STORE = {  # kho iq thật hôm chạy full10: cụm 'mẹ chồng … trọn bộ' điểm cao nhất
    "truyen ve me chong tron bo": {"phrase": "truyện về mẹ chồng trọn bộ", "score": 92, "label": "còn đất"},
    "truyen me chong gap duoc quy nhan": {"phrase": "truyện mẹ chồng gặp được quý nhân", "score": 80, "label": "đông"},
    "truyen tong tai yeu em hon ca sinh menh": {"phrase": "truyện tổng tài yêu em hơn cả sinh mệnh", "score": 85, "label": "đông"},
    "truyen hao mon gap bao thu": {"phrase": "truyện hào môn gặp báo thủ", "score": 70, "label": "đông"},
    "truyen tai sinh bao thu": {"phrase": "truyện tái sinh báo thù", "score": 60, "label": "còn đất"},
    "truyen bao thu tron bo": {"phrase": "truyện báo thù trọn bộ", "score": 55, "label": "đông"},
}


class TestKeywordRelevance(unittest.TestCase):
    def corpus(self):
        from titi.iq.titles import story_corpus
        b = FULL10
        texts = [b["logline"], b["title_seed"], " ".join(b["motif_tags"]), *[f"{c['name']} {c['role']}" for c in b["characters"]],
                 *[t for _, t in FULL10_OPTIONS]]
        return story_corpus(texts, b["family"])

    def test_relevant_rules(self):
        from titi.iq.titles import relevant
        c = self.corpus()
        self.assertFalse(relevant("truyện về mẹ chồng trọn bộ", c)[0])        # không hôn nhân, không có cụm 'mẹ chồng'
        self.assertFalse(relevant("trọn bộ", c)[0])                            # chỉ từ vỏ
        self.assertFalse(relevant("truyện tổng tài yêu em hơn cả sinh mệnh", c)[0])
        self.assertTrue(relevant("truyện tái sinh báo thù", c)[0])
        self.assertTrue(relevant("nhân quả", c)[0])
        self.assertTrue(relevant("phản đòn công sở", c)[0])
        married = {**c, "married": True}
        self.assertFalse(relevant("mẹ chồng độc ác", married)[0])             # có hôn nhân nhưng truyện không nói 'mẹ chồng'

    def test_full10_primary_keyword(self):
        from titi.iq import seo_iq
        from titi.iq.titles import fold_words
        cfg = __import__("titi.config", fromlist=["load"]).load()
        opts = [{"title": t, "keyword": k, "errors": []} for k, t in FULL10_OPTIONS]
        iq = seo_iq.analyze(cfg, 1, opts, FULL10["motif_tags"], store=STORE, rivals={}, own_titles=[], corpus=self.corpus())
        for k in [iq["primary"]] + iq["secondary"]:
            self.assertNotIn("chong", fold_words(k), k)
            self.assertNotIn("hao", fold_words(k), k)
        self.assertEqual(iq["primary"], "truyện tái sinh báo thù")
        self.assertTrue(any("mẹ chồng" in r["phrase"] for r in iq["rejected"]))
        self.assertIn("Bỏ (không hợp truyện)", "\n".join(seo_iq.md_section(iq, iq["best"], [])))

    def test_no_corpus_keeps_old_behaviour(self):
        from titi.iq.titles import pick_keywords
        k = pick_keywords(["mẹ_chồng"], ["mẹ chồng độc ác"], {"truyen me chong doc ac": {"phrase": "truyện mẹ chồng độc ác", "score": 70}}, [])
        self.assertEqual(k["primary"], "truyện mẹ chồng độc ác")


if __name__ == "__main__":
    unittest.main()
