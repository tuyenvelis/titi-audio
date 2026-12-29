"""titi/art: trang tô màu — xác định theo seed, chống trùng, chia khung, màu không lem qua nét, render đúng thời lượng, lật trang."""
import shutil
import tempfile
import unittest
from pathlib import Path

import cv2
import numpy as np

from titi.art import plan as PL
from titi.art.conf import settings
from titi.art.families import FAMILIES, build_page
from titi.art import registry as REG
from titi.art.ledger import Ledger, choose
from titi.art.page import hamming


A = settings()
PALS = list(A["palettes"])
_CACHE: dict = {}


def page(fam, seed, asp="square", pal=None):
    k = (fam, seed, asp, pal or PALS[seed % len(PALS)])
    if k not in _CACHE:
        _CACHE[k] = build_page(fam, seed, asp, A, k[3])
    return _CACHE[k]


class TestPages(unittest.TestCase):
    def test_same_seed_identical(self):
        for fam in FAMILIES:
            a = build_page(fam, 4242, "4:5", A, "dao_xuan")
            b = build_page(fam, 4242, "4:5", A, "dao_xuan")
            self.assertTrue(np.array_equal(a.alpha, b.alpha), fam)
            self.assertTrue(np.array_equal(a.filled, b.filled), fam)
            self.assertTrue(np.array_equal(a.rgb, b.rgb), fam)
            self.assertEqual(a.fingerprint(), b.fingerprint())
            c = build_page(fam, 4243, "4:5", A, "dao_xuan")
            self.assertNotEqual(a.fingerprint(), c.fingerprint(), fam)

    def test_region_counts_and_interface(self):
        lo, hi = A["pages"]["min_regions"], A["pages"]["max_regions"]
        for fam in FAMILIES:
            for s in (1, 2, 3):
                pg = page(fam, s, "4:5" if s % 2 else "square")
                self.assertTrue(lo <= pg.N <= hi, f"{fam}/{s}: {pg.N} vùng")
                self.assertEqual(pg.filled.max(), pg.N)
                self.assertEqual(pg.alpha.shape, (pg.H * 2, pg.W * 2))   # nét ≥ 2× độ phân giải trang
                self.assertEqual(pg.alpha.dtype, np.uint8)
                self.assertTrue((pg.area[1:] >= A["pages"]["min_region_units2"] * 0.5).all())

    def test_adjacent_regions_differ(self):
        for fam in FAMILIES:
            for s in (1, 2):
                pg = page(fam, s)
                for a, nb in pg.adj.items():
                    for b in nb:
                        self.assertNotEqual(pg.color[a], pg.color[b], f"{fam}/{s}: vùng {a}–{b}")
                # kề nhau trên bản đồ hiển thị cũng khác màu
                rm = cv2.resize(pg.filled, (int(round(pg.W * 0.86)), int(round(pg.H * 0.86))), interpolation=cv2.INTER_NEAREST)
                for x, y in ((rm[:, :-1], rm[:, 1:]), (rm[:-1, :], rm[1:, :])):
                    m = (x != y) & (x > 0) & (y > 0)
                    self.assertFalse((pg.color[x[m]] == pg.color[y[m]]).any(), fam)

    def test_color_never_crosses_strokes(self):
        from titi.art.render import PageCanvas
        from titi.art import scene as SC
        for fam in FAMILIES:
            pg = page(fam, 2)
            pl = PL.build_plan(pg, A)
            s = 0.86
            ph, pw = int(round(pg.H * s)), int(round(pg.W * s))
            cv = PageCanvas(pg, pl, s, SC.paper_texture(pw, ph, A["render"]["paper_rgb"], 1), A)
            # ranh giới vùng (hai bên khác nhãn) luôn nằm dưới nét
            rm, la = cv.rm, cv.la[..., 0]
            for x, y, lx, ly in ((rm[:, :-1], rm[:, 1:], la[:, :-1], la[:, 1:]), (rm[:-1, :], rm[1:, :], la[:-1, :], la[1:, :])):
                m = (x != y) & (x > 0) & (y > 0)
                under = np.maximum(lx[m], ly[m]) > 0.25
                self.assertGreater(under.mean(), 0.985, fam)
            # tô từng vùng riêng: mực chỉ nằm trong đúng vùng đó
            for i in range(0, len(pl["order"]), max(1, len(pl["order"]) // 12)):
                cv.base[:] = 0
                cv.draw_range(i, 0, cv.cum[i][-1] + 1)
                cv._commit()
                r = pl["order"][i]["k"]                    # mảng liền (component) đang tô
                inked = cv.base > 0
                self.assertTrue(inked.any())
                self.assertFalse((inked & (rm != r)).any(), f"{fam}: vùng {r} lem")


class TestLedger(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def _spec(self, fam, pal, fp, dh):
        return {"family": fam, "seed": 1, "aspect": "square", "palette": pal, "fingerprint": fp, "dhash": dh, "regions": 100}

    def test_rejections(self):
        L = Ledger(self.d / "used.json", A)
        h0 = "0" * 256
        L.record("s1", 0, self._spec("mandala", "dao_xuan", "mandala:aaa", h0))
        hist = L.history("s2", 0)
        far = "1" * 256
        self.assertIn("vân tay", L.reject_reason(self._spec("pattern", "men_su", "mandala:aaa", far), hist))
        near = "1" * 5 + "0" * 251
        self.assertIn("gần giống", L.reject_reason(self._spec("pattern", "men_su", "pattern:b", near), hist))
        self.assertIn("cùng nhóm", L.reject_reason(self._spec("mandala", "men_su", "mandala:c", far), hist))
        self.assertIn("bộ bút", L.reject_reason(self._spec("pattern", "dao_xuan", "pattern:d", far), hist))
        self.assertIsNone(L.reject_reason(self._spec("pattern", "men_su", "pattern:e", far), hist))
        # họ trùng với 1 trong 3 trang gần nhất
        L.record("s1", 1, self._spec("florals", "men_su", "florals:x", "01" * 128))
        L.record("s1", 2, self._spec("landscape", "bac_ha", "landscape:y", "10" * 128))
        hist = L.history("s2", 0)
        self.assertIn("cùng nhóm", L.reject_reason(self._spec("mandala", "hoa_cuc", "mandala:z", "0011" * 64), hist))
        # mandala rơi khỏi cửa sổ ledger.recent_families → được dùng lại
        fillers = [("pattern", "hoa_cuc", "1100"), ("stained_glass", "bac_ha", "1001"), ("florals", "men_su", "0101"),
                   ("landscape", "hoa_cuc", "1010"), ("pattern", "bac_ha", "0011"), ("stained_glass", "men_su", "1110")]
        cand = self._spec("mandala", "dao_xuan", "mandala:z", "0110" * 64)
        for i, (fam, pal, bits) in enumerate(fillers, start=3):
            if L.reject_reason(cand, L.history("s2", 0)) is None:
                break
            L.record("s1", i, self._spec(fam, pal, f"{fam}:f{i}", bits * 64))
        self.assertIsNone(L.reject_reason(cand, L.history("s2", 0)))

    def test_choose_records_and_reproduces(self):
        L = Ledger(self.d / "used.json", A)
        p0, e0 = choose("storyA", 0, L)
        p1, e1 = choose("storyA", 1, L)
        self.assertNotEqual(e0["family"], e1["family"])
        self.assertNotEqual(e0["palette"], e1["palette"])
        self.assertGreater(hamming(e0["dhash"], e1["dhash"]), A["ledger"]["dhash_max_dist"])
        L2 = Ledger(self.d / "used.json", A)       # đọc lại từ đĩa: ghi sổ ngay khi chọn
        self.assertEqual(len(L2.entries), 2)
        p0b, e0b = choose("storyA", 0, L2)
        self.assertEqual(e0b["fingerprint"], e0["fingerprint"])
        self.assertTrue(np.array_equal(p0b.alpha, p0.alpha))
        p2, e2 = choose("storyB", 0, L2)
        self.assertNotIn(e2["family"], {e0["family"], e1["family"]})
        self.assertNotEqual(e2["palette"], e1["palette"])


class TestPlan(unittest.TestCase):
    def test_pages_by_real_page_length(self):
        """Số trang theo độ dài nét THẬT của từng trang đã chọn (không có trang điển hình cố định); tổng gần giọng nhất; chỉ trần."""
        def count(duration, page_secs, cap=8):
            secs = []
            while PL.add_page(duration, secs, cap):
                secs.append(page_secs[len(secs) % len(page_secs)])
            return len(secs)
        self.assertEqual(count(300, [600]), 1)                                     # luôn có ít nhất 1 trang
        self.assertEqual(count(2400, [800, 800, 800, 800]), 3)
        self.assertEqual(count(2400, [500, 700, 600, 600]), 4)                     # trang ngắn → nhiều trang hơn
        self.assertEqual(count(1000, [600]), 2)                                     # 1000/1200 gần hơn 1000/600
        self.assertEqual(count(10 ** 6, [600], cap=8), 8)
        pl = PL.build_plan(page("mandala", 1), A)
        lo, hi = A["color"]["speed_units_s"]
        self.assertAlmostEqual(PL.plan_seconds(pl, A) / pl["total_len"],
                               (1 + A["color"]["switch_budget"] + A["color"]["move_budget"] + A["color"]["pause_share"]
                                + A["color"]["finish_share"]) / ((lo + hi) / 2))

    def test_split_windows(self):
        w = PL.split_windows(1800, 2, ad_breaks=[400, 940], scene_bounds=[880, 905])
        self.assertEqual(w[0][1], 940)            # AD_BREAK trong dung sai
        w = PL.split_windows(1800, 2, ad_breaks=[400], scene_bounds=[880, 1500])
        self.assertEqual(w[0][1], 880)            # không có AD_BREAK gần → SCENE gần nhất
        w = PL.split_windows(1800, 3)
        self.assertEqual([round(a) for a, _ in w], [0, 600, 1200])
        w = PL.split_windows(1800, 2, weights=[100000, 50000])         # khung tỉ lệ độ dài nét → cùng tốc độ tô
        self.assertEqual(round(w[0][1]), 1200)
        self.assertEqual(w[-1][1], 1800)

    def test_schedule_timing(self):
        pg = page("mandala", 1)
        pl = PL.build_plan(pg, A)
        for T in (20.0, 600.0):
            ev = PL.schedule(pl, T, A, intro=1.2)
            self.assertAlmostEqual(ev[-1]["t1"], T, places=2)
            self.assertFalse([e for e in ev if e["k"] == "trace"])                 # không đồ lại viền ở cuối
            self.assertEqual(sum(1 for e in ev if e["k"] == "draw"), len(pl["order"]))
            for a, b in zip(ev, ev[1:]):
                self.assertAlmostEqual(a["t1"], b["t0"], places=3)
            # đổi bút: số lần = số nhóm màu liên tiếp (+1 về bút kẻ)
            sw = [e for e in ev if e["k"] == "switch"]
            groups = 1 + sum(1 for x, y in zip(pl["order"], pl["order"][1:]) if x["c"] != y["c"])
            self.assertEqual(len(sw), groups + 1)

    def test_rhythm_human_not_periodic(self):
        """Nhịp như người: tốc độ ở khoảng tự nhiên với trang điển hình, có biến thiên (vùng to/chi tiết, đoạn dồn/chậm), nghỉ
        ngắn khác độ dài, không chu kỳ lặp đều; seed khác → nhịp khác."""
        pg = page("mandala", 1)
        pl = PL.build_plan(pg, A)
        T = PL.plan_seconds(pl, A)                                               # khung vừa trang này ở tốc độ giữa
        ev = PL.schedule(pl, T, A, seed=7)
        v = np.array([e["v"] for e in ev if e["k"] == "draw"])
        lo, hi = A["color"]["speed_units_s"]
        self.assertTrue(lo * 0.7 <= np.median(v) <= hi * 1.3, np.median(v))
        self.assertGreater(v.std() / v.mean(), 0.08)                             # có biến thiên
        pauses = [round(e["t1"] - e["t0"], 2) for e in ev if e.get("pause")]
        self.assertGreater(len(pauses), 3)
        self.assertGreater(len(set(pauses)), len(pauses) * 0.6)                  # độ dài nghỉ khác nhau
        d = v - v.mean()
        ac = [float(np.dot(d[:-k], d[k:]) / np.dot(d, d)) for k in range(2, 12)]
        self.assertLess(max(ac), 0.6)                                            # không chu kỳ lặp đều
        v2 = np.array([e["v"] for e in PL.schedule(pl, T, A, seed=8) if e["k"] == "draw"])
        self.assertFalse(np.allclose(v, v2))

    def test_overlay_avoids_cards(self):
        from titi.art.text import build_overlay, overlay_boxes
        cards = [{"at": 5 + 40 * i, "name": "Trần Minh Thư", "role": "con gái út"} for i in range(6)]
        tcs = [{"at": 22 + 50 * i, "text": "Năm năm sau"} for i in range(4)]
        ov = build_overlay("ngang", 260, A, seed="t", cards=cards, time_cards=tcs, num_text="Số 3")
        hits = 0
        for t in np.arange(0, 260, 0.25):
            bx = overlay_boxes(ov, float(t))
            wm = [b["box"] for b in bx if b["kind"] == "wm"][0]
            for b in bx:
                if b["kind"] != "wm":
                    x0, x1, y0, y1 = b["box"]
                    if wm[0] < x1 and wm[1] > x0 and wm[2] < y1 and wm[3] > y0:
                        hits += 1
        self.assertEqual(hits, 0)


class TestNotebook(unittest.TestCase):
    def test_notebook_fixed_across_pages(self):
        from titi.art import scene as SC
        for fmt, size in (("ngang", (1920, 1080)), ("doc", (1080, 1920)), ("ngang", (640, 360))):
            a = SC.layout(fmt, size, 1000, 1000)
            b = SC.layout(fmt, size, 1000, 1250)
            self.assertEqual(a.paper, b.paper)
            self.assertEqual(a.label, b.label)
            for L in (a, b):   # tranh nằm trong giấy, dưới dải nhãn
                x, y, w, h = L.page
                self.assertGreaterEqual(y, L.label[1] + L.label[3])
                self.assertLessEqual(x + w, L.paper[0] + L.paper[2])
                self.assertLessEqual(y + h, L.paper[1] + L.paper[3])
            self.assertGreaterEqual(a.label[3] / a.f, 120)

    def test_name_card_uses_short_role(self):
        """Thẻ tên hiện vai ngắn (role_short), không phải mô tả dài (p002: 'nữ thầy thuốc, đồ đệ của thầ…' bị cắt)."""
        from titi.art.story import cards_from_timeline
        bible = {"characters": [{"key": "Thảo", "name": "Nguyễn Thị Thảo", "role_short": "nữ thần y",
                                 "role": "nữ thầy thuốc, đồ đệ của thần y ẩn tu trên núi, bị phạt xuống núi hành y"},
                                {"key": "Cũ", "name": "Trần Văn A", "role": "anh trai"}]}
        tl = {"lines": [{"key": "Thảo", "start": 3.0}, {"key": "Cũ", "start": 5.0}, {"key": "Thảo", "start": 9.0}]}
        c = cards_from_timeline(tl, bible)
        self.assertEqual([(x["name"], x["role"]) for x in c], [("Nguyễn Thị Thảo", "nữ thần y"), ("Trần Văn A", "anh trai")])

    def test_book_library(self):
        """Thư viện bàn + sổ: cùng `desk` → cùng bộ; phủ đủ kiểu bàn / kiểu gáy; khổ ngang ≤ 800 (thẻ tên bên trái), dọc ≤ 1000;
        mọi khổ: tranh trong giấy, dưới dải nhãn, cùng khổ cho mọi trang; nhãn overlay khớp khổ."""
        from titi.art import scene as SC
        from titi.art.text import label_box
        self.assertEqual(SC.book_spec(123456789, A), SC.book_spec(123456789, A))
        specs = [SC.book_spec(d, A) for d in range(300)]
        self.assertEqual({s["desk"] for s in specs}, set(A["book"]["desks"]))
        self.assertEqual({s["binding"] for s in specs}, set(A["book"]["notebook"]["bindings"]))
        self.assertGreater(len({tuple(s["size"]["ngang"]) for s in specs}), 3)
        for d, s in list(enumerate(specs))[:40]:
            self.assertLessEqual(s["size"]["ngang"][0], 800)
            self.assertLessEqual(s["size"]["doc"][0], 1000)
            for fmt, size in (("ngang", (1920, 1080)), ("doc", (1080, 1920))):
                a = SC.layout(fmt, size, 1000, 1000, s)
                b = SC.layout(fmt, size, 1000, 800, s)
                self.assertEqual(a.paper, b.paper)
                self.assertEqual(a.label, b.label)
                for L in (a, b):
                    x, y, w, h = L.page
                    self.assertGreaterEqual(x, L.paper[0])
                    self.assertGreaterEqual(y, L.label[1] + L.label[3])
                    self.assertLessEqual(x + w, L.paper[0] + L.paper[2])
                    self.assertLessEqual(y + h, L.paper[1] + L.paper[3])
                    self.assertGreaterEqual(L.paper[1], 0)
                    self.assertLessEqual(L.paper[1] + L.paper[3], size[1])
                x, y, w, h = a.label
                self.assertEqual(label_box(fmt, d, A), (x, x + w, y, y + h))

    def test_every_desk_and_binding_draws_and_flips(self):
        from titi.art import scene as SC
        seen = {}
        for d in range(300):
            s = SC.book_spec(d, A)
            seen.setdefault(s["desk"], s)
            seen.setdefault(s["binding"], s)
        for key, s in seen.items():
            L = SC.layout("ngang", (480, 270), 1000, 1250, s)
            desk = SC.desk(L, s["tone"], 3, s["desk"])
            self.assertEqual(desk.shape, (270, 480, 3), key)
            self.assertTrue(np.isfinite(desk).all() and desk.min() >= 0 and desk.max() <= 255, key)
            self.assertLess(desk.mean(), 200, key)                  # mặt bàn tông trầm
            nb = SC.Notebook(L, s, 0)
            new, old = nb.sheet(1), nb.sheet(2) * 0.9
            fr = desk.copy()
            nb.composite(fr, new)
            for u in (0.3, 0.7):
                f2 = desk.copy()
                nb.flip(f2, new, old, u)
                self.assertTrue(np.isfinite(f2).all(), key)
        self.assertIn("da_thuoc", seen)
        self.assertIn("stitched", seen)

    def test_page_aspects_and_frames(self):
        from titi.art.families import ASPECT_H, build_sketch
        from titi.art.compose import kit as K
        from titi.art import geom as G
        for asp, h in ASPECT_H.items():
            self.assertEqual(build_sketch("pattern", 5, asp).H, h)
        self.assertEqual(set(A["pages"]["aspects"]), set(ASPECT_H))
        for kind in ("oval", "octagon", "round", "arch"):
            outer = K.frame_poly(kind, 45, 45, 955, 1205, 80)
            inner = K.inset_frame(kind, (45, 45, 955, 1205), 80, 40)
            self.assertGreater(abs(G.area(outer)), abs(G.area(inner)), kind)
            c = cv2.convexHull(outer.astype(np.float32))           # khung lồi (clip lồi dùng được)
            self.assertAlmostEqual(abs(cv2.contourArea(c)), abs(G.area(outer)), delta=abs(G.area(outer)) * 0.002, msg=kind)
            m = np.zeros((1300, 1000), np.uint8)
            cv2.fillPoly(m, [np.round(outer).astype(np.int32)], 255)
            self.assertTrue((m[np.round(inner[:, 1]).astype(int).clip(0, 1299), np.round(inner[:, 0]).astype(int).clip(0, 999)] > 0).all(), kind)

    def test_label_text(self):
        from titi.art.text import label_ink, story_name
        self.assertEqual(story_name("Đêm tân hôn | Ti Ti Audio 12"), "Đêm tân hôn")
        long = "Mẹ chồng ép tôi ký giấy ly hôn ngay trong đêm giao thừa và cái kết không ai ngờ | Ti Ti Audio 3"
        n = story_name(long)
        self.assertLessEqual(len(n), 45)
        self.assertTrue(n.endswith("…"))
        ink = label_ink(732, 128, 1.0, A, num_text="Số 12", title=long)
        dark = ink.mean(axis=2) < 0.6
        rows = np.flatnonzero(dark.any(axis=1))
        self.assertGreater(rows.max() - rows.min(), 60)          # hai dòng
        cols = np.flatnonzero(dark.any(axis=0))
        self.assertLess(cols.max(), 732)                          # không tràn khỏi dải
        ys = np.flatnonzero(dark[:, :300].any(axis=1))            # "Ti Ti Audio": chữ cao ≥ 40 px
        top = ys[ys < 70]
        self.assertGreaterEqual(top.max() - top.min(), 40)

    def test_short_label_breaks_like_thumbnail_and_sentence_case(self):
        """Nhãn Short: xuống dòng theo luật thumbnail (cụm nghĩa, ranh giới mệnh đề trước, không dòng một chữ); viết thường kiểu câu."""
        from titi.art.text import splits2
        from titi.textnorm import sentence_case
        name = "Tiểu thư thoát chết về nhà hỏi mẹ 'Còn con thì sao?', liền bị tát thẳng mặt"
        units = ["TIỂU THƯ", "THOÁT CHẾT", "VỀ NHÀ", "HỎI MẸ", "'CÒN CON", "THÌ SAO?',", "LIỀN BỊ", "TÁT THẲNG MẶT"]
        c = splits2(name, units)
        self.assertEqual(c[0], ["Tiểu thư thoát chết về nhà hỏi mẹ 'Còn con thì sao?',", "liền bị tát thẳng mặt"])
        for a, b in c:                                              # chỉ ở ranh giới cụm, không dòng một chữ, không giữa ngoặc
            self.assertGreaterEqual(min(len(a.split()), len(b.split())), 2)
            self.assertNotIn("Còn con thì", a + "|" if a.endswith("'Còn") else "")
            self.assertNotEqual(a.split()[-1], "'Còn")
        self.assertEqual(sentence_case("Tiểu Thư Thoát Chết Về Nhà Hỏi Mẹ 'Còn Con Thì Sao?', Liền Bị Tát Thẳng Mặt"), name)
        self.assertEqual(sentence_case("Chị Lê Thị Thảo Về Hà Nội. Ai Ngờ…", ["Lê Thị Thảo", "Hà Nội"]),
                         "Chị Lê Thị Thảo về Hà Nội. Ai ngờ…")

    def test_label_one_word_name_not_confused_with_common_word(self):
        """Nhân vật tên "Tài" không làm "nữ tổng tài" thành "nữ tổng Tài"; tên thật sự có trong tiêu đề vẫn viết hoa."""
        import json
        import tempfile
        from pathlib import Path
        from types import SimpleNamespace
        from titi.shorts import label_names
        from titi.textnorm import sentence_case
        with tempfile.TemporaryDirectory() as td:
            st = SimpleNamespace(p=lambda *a: Path(td).joinpath(*a))
            (Path(td) / "adapt").mkdir()
            (Path(td) / "upload").mkdir()
            (Path(td) / "adapt" / "localization.json").write_text(json.dumps(
                {"persons": [{"name": "Lê Hoàng Tài", "given": "Tài", "surname": "Lê"}], "places": [{"vn": "Hà Nội"}]}), encoding="utf-8")
            (Path(td) / "upload" / "hooks.json").write_text(json.dumps(
                {"candidates": [{"text": "Anh Tài Về Hà Nội", "names": ["Tài"]}]}), encoding="utf-8")
            for t, want in (("Vợ Tổng Tài Về Hà Nội", "Vợ tổng tài về Hà Nội"), ("Anh Tài Về Hà Nội", "Anh Tài về Hà Nội")):
                self.assertEqual(sentence_case(t, label_names(st, t)), want)

    def test_label_title_never_touches_stamp(self):
        """Tên truyện (kể cả dấu thanh, kể cả bản Shorts hiện trọn tên) không được có mực trong khung con dấu."""
        from titi.art.text import label_ink, splits2
        self.assertNotIn(["Hỏi Mẹ 'Còn", "Con Thì Sao?'"], splits2("Hỏi Mẹ 'Còn Con Thì Sao?'"))   # không tách giữa ngoặc
        titles = ["Tiểu Thư Thoát Chết Về Nhà Hỏi Mẹ 'Còn Con Thì Sao?', Liền Bị Tát Thẳng Mặt | Ti Ti Audio",
                  "Mẹ Chồng Ép Tôi Ký Giấy Ly Hôn Ngay Trong Đêm Giao Thừa, Ai Ngờ Cả Họ Nhà Chồng Quỳ Xin Tôi Ở Lại",
                  "Thuốc Chỉ Đủ Cứu Một Người"]
        for w, full, num in ((932, True, "Bài tập"), (732, False, "Số 12")):
            for t in titles:
                img = np.array([232, 224, 214], np.float32)[None, None] * label_ink(w, 128, 1.0, A, num_text=num, title=t, full=full)
                r, g = img[..., 0], img[..., 1]
                stamp = r - g > 40
                ys, xs = np.nonzero(stamp)
                brown = (img.mean(axis=2) < 150) & ~stamp & (r - g < 25)
                box = brown[max(0, ys.min() - 4):ys.max() + 5, max(0, xs.min() - 6):xs.max() + 7]
                self.assertEqual(int(box.sum()), 0, (w, t))
                self.assertLess(int(np.flatnonzero(brown.any(axis=1)).max()), 128)


class TestRender(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from titi.art.render import render_pages
        cls.d = Path(tempfile.mkdtemp())
        cls.fps = 10
        cls.dur = 4.3
        wins = [{"a": 0.0, "b": 2.0, "page": {"family": "mandala", "seed": 11, "aspect": "square", "palette": "dao_xuan"}},
                {"a": 2.0, "b": cls.dur, "page": {"family": "pattern", "seed": 12, "aspect": "4:5", "palette": "men_su"}}]
        cls.out = cls.d / "v.mp4"
        render_pages(wins, cls.out, size=(480, 270), fps=cls.fps, parallel=2, A=A)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.d, ignore_errors=True)

    def _frames(self):
        import cv2
        cap = cv2.VideoCapture(str(self.out))
        out = []
        while True:
            ok, f = cap.read()
            if not ok:
                break
            out.append(f.astype(np.float32))
        cap.release()
        return out

    def test_duration(self):
        from titi.art.render import probe_duration
        self.assertAlmostEqual(probe_duration(self.out), self.dur, delta=0.5 / self.fps)

    def test_page_turn_no_flicker(self):
        fr = self._frames()
        self.assertEqual(len(fr), round(self.dur * self.fps))
        k = round(2.0 * self.fps)
        # nối khung: khung cuối trang 1 và khung đầu trang 2 gần như giống hệt (tờ mới còn ngoài màn hình)
        # (khung đầu mỗi phần là keyframe → nhiễu nén nhỏ; so với chênh lệch thường ngày giữa các khung)
        base = np.median([np.abs(fr[i] - fr[i - 1]).mean() for i in range(k - 6, k - 1)])
        self.assertLess(np.abs(fr[k] - fr[k - 1]).mean(), max(2.5, 1.5 * base))
        # suốt lúc lật: vùng giữa sổ luôn là giấy (sáng), không lộ mặt bàn / khung đen
        from titi.art import scene as SC
        L = SC.layout("ngang", (480, 270), 1000, 1000)
        x, y, w, h = L.page
        for i in range(k - 3, min(len(fr), k + round(1.6 * self.fps))):
            c = fr[i][y + h // 3:y + 2 * h // 3, x + w // 3:x + 2 * w // 3]
            self.assertGreater(c.mean(), 90, f"khung {i}")
        # chỉ MỘT cuốn sổ: dải bàn sát hai bên mép giấy luôn là mặt bàn (tối) suốt lúc lật
        px, py, pw, ph = L.paper
        for i in range(k - 2, min(len(fr), k + round(1.4 * self.fps))):
            for xa, xb in ((px - 18, px - 6), (px + pw + 14, px + pw + 26)):
                strip = fr[i][py + ph // 4:py + 3 * ph // 4, xa:xb]
                self.assertLess(strip.mean(), 120, f"khung {i}: lộ sổ/giấy thứ hai")
        # khác biệt giữa hai khung liên tiếp bị chặn (lật mượt, không nhảy)
        diffs = [np.abs(fr[i + 1] - fr[i]).mean() for i in range(k - 2, min(len(fr) - 1, k + round(1.4 * self.fps)))]
        self.assertLess(max(diffs), 25)


if __name__ == "__main__":
    unittest.main()
