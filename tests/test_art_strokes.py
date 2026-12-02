"""Bút tô theo từng MẢNG LIỀN (chủ kênh 02/12/2026, titi/art/plan.py comp_paths): nét không bao giờ đi qua điểm ngoài mảng,
mảng cùng màu ở xa nhau tô riêng (nhấc bút giữa hai mảng), mỗi khung hình chỉ thêm mực trong mảng đang tô, seed cố định ra y hệt."""
import math
import unittest

import numpy as np

from titi.art import plan as PL
from titi.art.conf import settings
from titi.art.page import Page, Sketch
from titi.art.render import Driver, PageCanvas

A = settings()


def _sq(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def two_far_same_color(seed=3):
    """Hai ô vuông cùng màu cách xa nhau + một chữ U (vùng lõm) — trang tổng hợp nhỏ."""
    sk = Sketch(600, 400)
    sk.add(_sq(20, 120, 170, 300))                 # trái
    sk.add(_sq(430, 120, 580, 300))                # phải, cùng màu, cách 260 đơn vị
    sk.add([(220, 40), (380, 40), (380, 360), (330, 360), (330, 90), (270, 90), (270, 360), (220, 360)])   # chữ U ở giữa
    pg = Page(sk, "test", seed, "square", A)
    pg.colorize([(240, 120, 120), (120, 170, 240), (130, 200, 140)], A)
    pg.color[:] = np.where(np.arange(len(pg.color)) > 0, 0, pg.color)          # ép cả ba vùng cùng một màu bút
    pg.rgb[1:] = pg.rgb[1]
    return pg


class Components(unittest.TestCase):
    def test_same_color_far_regions_are_separate_components(self):
        pg = two_far_same_color()
        lab, info = PL.components(pg)
        self.assertEqual(len(info) - 1, 3)
        self.assertTrue(all(it["c"] == 0 for it in info[1:]))

    def test_every_segment_stays_inside_its_component(self):
        pg = two_far_same_color()
        lab, _ = PL.components(pg)
        plan = PL.build_plan(pg, A)
        ks = {o["k"] for o in plan["order"]}
        self.assertEqual(len(ks), 3)
        for o in plan["order"]:
            m = lab == o["k"]
            P = np.asarray(o["pts"], float)
            for a, b in zip(P[:-1], P[1:]):
                self.assertTrue(PL.seg_inside(m, a, b), (o["k"], a, b))
            if len(P) == 1:
                self.assertTrue(PL.seg_inside(m, P[0], P[0]))
        # một mảng tô xong mới sang mảng khác (không quay lại mảng cũ)
        seq = [o["k"] for o in plan["order"]]
        self.assertEqual([k for i, k in enumerate(seq) if i == 0 or k != seq[i - 1]], list(dict.fromkeys(seq)))

    def test_zigzag_follows_long_axis(self):
        """Mảng dài nằm ngang → nét chạy ngang (zigzag qua lại), không xéo cố định."""
        sk = Sketch(600, 200)
        sk.add(_sq(20, 60, 580, 140))
        pg = Page(sk, "test", 5, "square", A)
        pg.colorize([(240, 120, 120)], A)
        plan = PL.build_plan(pg, A)
        P = np.asarray(max(plan["order"], key=lambda o: o["len"])["pts"], float)
        d = np.diff(P, axis=0)
        long = d[np.hypot(*d.T) > 100]
        ang = np.degrees(np.arctan2(np.abs(long[:, 1]), np.abs(long[:, 0])))
        self.assertTrue((ang <= float(A["color"]["stroke_jitter_deg"]) + 1).all(), ang)
        self.assertTrue((np.sign(long[:, 0])[1:] != np.sign(long[:, 0])[:-1]).all())       # qua lại

    def test_seed_fixed_same_plan(self):
        a, b = PL.build_plan(two_far_same_color(), A), PL.build_plan(two_far_same_color(), A)
        self.assertEqual(a["order"], b["order"])


class Frames(unittest.TestCase):
    def test_each_frame_inks_only_the_active_component(self):
        pg = two_far_same_color()
        lab, _ = PL.components(pg)
        plan = PL.build_plan(pg, A)
        cv = PageCanvas(pg, plan, 1.0, np.full((pg.H, pg.W, 3), 230, np.uint8), A)
        ev = PL.schedule(plan, 24.0, A, seed=1)
        dr = Driver(ev, cv, plan)
        gap = np.zeros(lab.shape, bool)
        gap[:, 175:215] = True                                   # giữa ô trái và chữ U: không thuộc mảng nào
        gap[:, 385:425] = True
        prev = np.zeros(lab.shape, bool)
        fps, t0 = 15, 0.0
        for f in range(1, int(24 * fps) + 1):
            t = f / fps
            draws = {plan["order"][e["i"]]["k"] for e in ev if e["k"] == "draw" and e["t0"] <= t and e["t1"] >= t0}
            dr.advance(t)
            ink = (cv.base > 0) | ((cv.cur > 0) & (cv.rm == cv.active))
            new = ink & ~prev
            if new.any():
                self.assertTrue(set(np.unique(cv.rm[new]).tolist()) <= draws, (t, set(np.unique(cv.rm[new]).tolist()), draws))
            self.assertFalse((ink & gap).any(), t)
            # đầu bút khi đang tô nằm trong mảng đang tô (cho phép rung tay ≤ 2 đơn vị)
            e = ev[min(dr.ei, len(ev) - 1)]
            if e["k"] == "draw" and e["t0"] <= t <= e["t1"]:
                p = dr.pose(t)
                k = plan["order"][e["i"]]["k"]
                y0, x0 = int(p["y"]), int(p["x"])
                win = lab[max(0, y0 - 2):y0 + 3, max(0, x0 - 2):x0 + 3]
                self.assertTrue((win == k).any(), (t, p, k))
            prev, t0 = ink, t
        self.assertTrue(prev.any())


class RealPage(unittest.TestCase):
    def test_real_family_page_paths_inside(self):
        from titi.art.families import build_page
        pg = build_page("mountains", 11, "square", A, "may_chieu")
        lab, _ = PL.components(pg)
        plan = PL.build_plan(pg, A)
        bad = 0
        for o in plan["order"]:
            m = lab == o["k"]
            P = np.asarray(o["pts"], float)
            bad += any(not PL.seg_inside(m, a, b, step=1.0) for a, b in zip(P[:-1], P[1:]))
        self.assertEqual(bad, 0)
        self.assertGreater(plan["total_len"], 0)
        self.assertTrue(math.isfinite(plan["total_len"]))


if __name__ == "__main__":
    unittest.main()
