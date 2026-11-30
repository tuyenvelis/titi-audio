"""titi/art/compose: bộ ghép trang (chủ thể × viền × nền × hoạ tiết) — đủ thư viện, đăng ký registry, số vùng 55–250,
không vùng nào mảnh hơn 1.5 × bề ngang bút, xác định theo seed, vân tay phân biệt.

Mặc định: mỗi chủ thể 1 trang (đổi tỉ lệ luân phiên). TITI_ART_FULL=1 → mỗi chủ thể 20 seed × (vuông, 4:5) (chạy song song).
"""
import os
import random
import unittest
from concurrent.futures import ProcessPoolExecutor

import numpy as np

from titi.art import registry as REG
from titi.art.compose import BGS, BORDERS, SCATTERS, SUBJECTS
from titi.art.compose import kit as K
from titi.art.compose.composer import min_width
from titi.art.compose.preview import _stat
from titi.art.compose.quality import thin_regions
from titi.art.conf import settings
from titi.art.families import build_page, build_sketch

A = settings()
FULL = os.environ.get("TITI_ART_FULL") == "1"


class TestLibrary(unittest.TestCase):
    def test_sizes(self):
        self.assertGreaterEqual(len(SUBJECTS), 60)
        self.assertGreaterEqual(len(BORDERS), 12)
        self.assertGreaterEqual(len([b for b in BGS if b != "plain"]), 10)
        self.assertGreaterEqual(len([s for s in SCATTERS if s != "none"]), 8)
        for n, sj in SUBJECTS.items():
            self.assertTrue(3 <= sj.variants <= 5, n)

    def test_registered_as_compose(self):
        comp = set(REG.names("compose"))
        self.assertEqual(comp, set(SUBJECTS))
        for n, sj in SUBJECTS.items():
            self.assertEqual(REG.group_of(n), sj.group)
        # chọn ngẫu nhiên vẫn tôn trọng nhóm bị loại
        rng = random.Random(3)
        for _ in range(50):
            n = REG.pick(rng, A, exclude_groups={"cat", "cup"})
            self.assertNotIn(REG.group_of(n), {"cat", "cup"})

    def test_every_variant_draws(self):
        from titi.art.compose.kit import Pen
        for n, sj in SUBJECTS.items():
            for v in range(sj.variants):
                P = Pen("s")
                sj.fn(P, random.Random(v), v)
                self.assertGreaterEqual(len(P.shapes), 2, f"{n} v{v}")
                lo, hi = P.bbox()
                self.assertTrue(np.isfinite(lo).all() and np.isfinite(hi).all(), f"{n} v{v}")


class TestPages(unittest.TestCase):
    def test_regions_and_min_width(self):
        lo, hi = A["pages"]["min_regions"], A["pages"]["max_regions"]
        names = sorted(SUBJECTS)
        if FULL:
            jobs = [(n, 1000 + 7 * k, asp) for n in names for k in range(20) for asp in ("square", "4:5")]
        else:
            jobs = [(n, 500 + i, "4:5" if i % 2 else "square") for i, n in enumerate(names)]
        with ProcessPoolExecutor(max_workers=max(2, min(16, (os.cpu_count() or 4) - 2))) as ex:
            res = list(ex.map(_stat, jobs, chunksize=2))
        bad = [r for r in res if r[4] or r[3] < lo or r[3] > hi or r[5]]
        self.assertFalse(bad, "\n".join(f"{n} {s} {a}: {N} vùng, {t} vùng mảnh {e}" for n, s, a, N, t, e, _ in bad[:20]))

    def test_min_width_on_page(self):
        pg = build_page("cat", 42, "4:5", A, "dao_xuan")
        u = min_width(pg.H, A)
        self.assertGreater(u, 1.4 * 14 * 1250 / 1080)     # ≥ 1.5 × bút (đã quy về đơn vị trang), không nhỏ hơn mức hợp lý
        self.assertEqual(thin_regions(pg, u), [])

    def test_deterministic_and_fingerprint(self):
        for n in ("teapot", "owl", "lighthouse", "mai_branch"):
            a = build_page(n, 777, "square", A, "dao_xuan")
            b = build_page(n, 777, "square", A, "dao_xuan")
            self.assertTrue(np.array_equal(a.alpha, b.alpha), n)
            self.assertTrue(np.array_equal(a.filled, b.filled), n)
            self.assertEqual(a.fingerprint(), b.fingerprint())
            fps = {build_sketch(n, s, "square").params.__repr__() for s in range(778, 784)}
            self.assertEqual(len(fps), 6, n)
            for k in ("subject", "v", "border", "bg", "scatter", "frame"):
                self.assertIn(k, a.params, n)

    def test_varied_combinations(self):
        seen = {"border": set(), "bg": set(), "scatter": set(), "v": set()}
        for s in range(30):
            p = build_sketch("cat", s, "square").params
            for k in seen:
                seen[k].add(p[k])
        self.assertGreaterEqual(len(seen["border"]), 8)
        self.assertGreaterEqual(len(seen["bg"]), 7)
        self.assertGreaterEqual(len(seen["scatter"]), 6)
        self.assertGreaterEqual(len(seen["v"]), SUBJECTS["cat"].variants - 1)


class TestKit(unittest.TestCase):
    def test_check_and_fix_remove_slivers(self):
        c = K.Comp(400, 400, 30, 400)
        c.add(K.rrect(20, 20, 380, 380), "panel", layer="panel")
        c.add(K.rrect(50, 50, 350, 200), "stripe", layer="bg", removable=True)
        c.add(K.rrect(50, 60, 350, 400), "subject", layer="subject")   # chừa dải 10 đơn vị của sọc → vùng mảnh
        res = K.check(c.ordered(), c.strokes, 400, 400, 30, 400)
        self.assertTrue(res.thin)
        res = K.fix(c)
        self.assertFalse(res.thin)
        self.assertNotIn("stripe", [it.group for it in c.items])

    def test_bandpath_slots_symmetric(self):
        mid = K.frame_poly("round", 100, 100, 900, 900, 80)
        bp = K.BandPath(mid, [(100, 100), (900, 100), (900, 900), (100, 900)])
        S = bp.slots(120)
        self.assertGreater(len(S), 20)
        d = np.diff(S)
        self.assertLess(d.max() / d.min(), 1.2)
        p = bp.at(S[0], 20)                # lệch vào trong
        self.assertTrue(K.G.inside(mid, p[None])[0])


if __name__ == "__main__":
    unittest.main()
