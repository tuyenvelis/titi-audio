"""Gói A/B tiêu đề + thumbnail (chủ kênh 02/12/2026): 3 gói khác khuôn nhất, metadata hướng dẫn, titi iq ab học vòng lại.
Không gọi LLM / ComfyUI thật."""
import copy
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from titi import config as C
from titi import hooks
from titi.project import Story
from titi.util import TitiError, write_json

CFG = C.load()


class Packages(unittest.TestCase):
    def test_direction_of(self):
        from titi.iq.title_kb import direction_of
        self.assertEqual(direction_of("Trọng Sinh, Tôi Không Gánh Tội Thay Nữa"), "su_viec")
        self.assertEqual(direction_of("Vì Sao Người Thương Để Tôi Ngồi Tù"), "cau_hoi_dao_nguoc")
        self.assertEqual(direction_of("Tưởng Được Cưới, Hóa Ra Bị Lừa"), "cau_hoi_dao_nguoc")
        self.assertEqual(direction_of("Hy Sinh Cả Đời Cho Kẻ Phản Bội"), "cam_xuc")

    def test_ab_md(self):
        from titi.seo import ab_md
        md = "\n".join(ab_md([{"n": 1, "title": "A | Ti Ti Audio Số 3"}, {"n": 2, "title": "B | Ti Ti Audio Số 3"},
                              {"n": 3, "title": "C | Ti Ti Audio Số 3"}]))
        self.assertIn("gói 1", md)
        self.assertIn("upload/ab/goi_2/thumbnail.png", md)
        self.assertIn(r"A \| Ti Ti Audio Số 3", md)                       # dấu | của nhãn không làm vỡ bảng
        self.assertIn("máy tính", md)
        self.assertIn("Không đổi tiêu đề", md)
        self.assertIn("titi iq ab", md)
        self.assertEqual(ab_md([{"n": 1, "title": "A"}]), [])


class LearnAB(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        pipe = copy.deepcopy(CFG.pipeline)
        pipe["paths"].update({"stories": str(self.tmp / "stories"), "registry": str(self.tmp / "r.json"), "cache": str(self.tmp / "cache")})
        self.cfg = C.Config(**{**CFG.__dict__, "pipeline": pipe})
        self.kb = self.tmp / "title_kb.json"

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_winner_patterns_boosted_practice_refused(self):
        from titi.iq import title_kb as KB
        st = Story.create(self.cfg, "thật")
        st.p("upload").mkdir(exist_ok=True)
        write_json(st.p("upload", "hooks.json"), {"packages": [
            {"n": 1, "text": "A", "patterns": ["ngôi_thứ_nhất"], "direction": "su_viec"},
            {"n": 2, "text": "B", "patterns": ["câu_hỏi", "ngôi_thứ_nhất"], "direction": "cau_hoi_dao_nguoc"},
            {"n": 3, "text": "C", "patterns": ["kể_thẳng"], "direction": "cam_xuc"}]})
        write_json(self.kb, {"weights": {}})
        with mock.patch.object(KB, "KB_PATH", self.kb), mock.patch("titi.iq.track.find_story", return_value=Story(self.cfg, str(st.dir))):
            KB.record_ab(self.cfg, "1", 2)
            kb = json.loads(self.kb.read_text("utf-8"))
            self.assertEqual(kb["ab_weights"], {"câu_hỏi": 1.25})          # chỉ khuôn riêng của gói thắng
            self.assertEqual(kb["ab_dir_weights"], {"cau_hoi_dao_nguoc": 1.25})   # hướng của gói thắng
            Gd = KB.for_genre({**kb, "overall": {"patterns": [], "directions": {
                "su_viec": {"n": 50, "median_lift": 1.1}, "cau_hoi_dao_nguoc": {"n": 20, "median_lift": 1.0},
                "cam_xuc": {"n": 2, "median_lift": 3.0}}}}, None)
            self.assertEqual(Gd["directions"]["cau_hoi_dao_nguoc"]["score"], 1.25)
            self.assertEqual(KB.best_direction(Gd), "cau_hoi_dao_nguoc")        # cam_xuc 2 video: chưa đủ để kết luận
            G = KB.for_genre({**kb, "overall": {"patterns": [{"pattern": "câu_hỏi", "median_lift": 1.0, "n": 9, "examples": []}]}}, None)
            self.assertEqual(G["patterns"][0]["score"], 1.25)
            with self.assertRaises(TitiError):
                KB.record_ab(self.cfg, "1", 9)
            p = Story.create(self.cfg, "bài tập", practice=True)
            with mock.patch("titi.iq.track.find_story", return_value=p), self.assertRaises(TitiError):
                KB.record_ab(self.cfg, "p1", 1)


class ThumbFit(unittest.TestCase):
    """Chủ kênh 02/12/2026: thumbnail tự co giãn cho vừa TRỌN câu móc (p001: câu 76–80 ký tự không vừa sàn 72 px cũ)."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        pipe = copy.deepcopy(CFG.pipeline)
        pipe["paths"].update({"stories": str(self.tmp / "stories"), "registry": str(self.tmp / "r.json"), "cache": str(self.tmp / "cache")})
        self.cfg = C.Config(**{**CFG.__dict__, "pipeline": pipe})
        self.st = Story.create(self.cfg, "bài tập", practice=True)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    HOOKS = [   # 76–95 ký tự (gói 1, 2 của p001 và câu dài hơn) + câu dài nhất 100 ký tự
        "Cậu Ấm Đòi Nuôi Nữ Thần Y Làm Vợ Bé Thay Tiền Thuốc, Bị Cô Đâm Thẳng Một Dao",
        "Con Gái Chủ Tịch Giả Làm Anh Trai Về Nhà, Mẹ Chỉ Hỏi Con Trai Rồi Tát Cô Một Cái",
        "Mẹ Chồng Đuổi Con Dâu Ra Khỏi Nhà Giữa Đêm Mưa, Sáng Hôm Sau Cả Họ Quỳ Trước Cổng Xin Về",
        "Kiếp Trước Đi Tù Thay Người Thương, Trọng Sinh Nàng Lấy Cậu Ấm Nhà Bên Rồi Tự Tay Báo Thù Cả Hai Kẻ!",
    ]

    def test_long_hooks_fit_readable(self):
        """Câu 76–95 ký tự và 100 ký tự đều ra thumbnail TRỌN câu (không cắt, không lỗi), chữ ≥ sàn đọc ở 320×180."""
        import numpy as np
        from PIL import Image
        from titi import thumb
        T = thumb.settings(self.cfg)
        C = T["card"]
        self.assertTrue(all(76 <= len(h) <= 95 for h in self.HOOKS[:-1]) and len(self.HOOKS[-1]) == 100, [len(h) for h in self.HOOKS])
        floor = thumb.read_floor(str(C["font"]), float(C["read_px"]), int(C["read_width"]))
        for hook in self.HOOKS:
            H = hook.upper()
            spec = {"phrases": H.split(), "highlights": [], "accent": "red"}
            with tempfile.TemporaryDirectory() as d:
                out = Path(d) / "t.png"
                meta = thumb.compose(Image.new("RGB", (600, 720), (30, 90, 160)), H, spec, "Ti Ti Audio · Số 0", C, out)
                self.assertEqual(" ".join(meta["lines"]), H)                          # trọn câu, không cắt
                self.assertFalse(meta["below_read_floor"], (hook, meta["size"], floor))
                self.assertGreaterEqual(meta["size"], floor)
                self.assertTrue(all(r[2] <= meta["image_x"] for r in meta["rows"]))   # chữ không đè hình
                # đo thật ở 320×180: chiều cao một dòng chữ (pixel mực) ≥ card.read_px
                sm = Image.open(out).convert("L").resize((320, 180), Image.LANCZOS)
                y0, y1 = meta["rows"][0][1], meta["rows"][0][3]
                x0, x1 = meta["rows"][0][0], meta["rows"][0][2]
                box = np.asarray(sm)[int(y0 * 0.25):int(y1 * 0.25) + 1, int(x0 * 0.25):int(x1 * 0.25) + 1]
                ink = np.where((box < 110).any(axis=1))[0]
                self.assertGreaterEqual(ink[-1] - ink[0] + 1, float(C["read_px"]) - 1, hook)

    def test_floor_is_measured_not_fixed(self):
        from titi import thumb
        C = thumb.settings(self.cfg)["card"]
        f = thumb.read_floor(str(C["font"]), 14.0, 320)
        self.assertLess(f, 72)                                    # sàn cố định 72 px cũ đã bỏ
        self.assertLess(thumb.read_floor(str(C["font"]), 14.0, 640), f)

    def test_stale_packages_removed(self):
        """p001 12/2026: chạy lại tiêu đề còn 1 gói, goi_2/goi_3 của tiêu đề cũ vẫn nằm trong upload/ab → dễ đăng nhầm."""
        from titi import thumb
        old = self.st.p("upload", "ab", "goi_3")
        old.mkdir(parents=True)
        (old / "title.txt").write_text("cũ", encoding="utf-8")

        def card(cfg, st, hook, T, C, panel_fn, png, *a, **kw):
            png.write_bytes(b"x")
            return {"mascot": "nghi"}, {"size": 80, "lines": ["A"]}, {"pass": True, "errors": [], "warnings": [], "read": {}}, {"model": "m"}
        with mock.patch("titi.seo.frozen", return_value={"ab": [{"n": 1, "hook": "CÂU", "title": "Câu | Ti Ti Audio Số 0"}]}),                 mock.patch.object(Story, "require"), mock.patch.object(thumb, "_card", card):
            thumb.make(self.cfg, self.st, use_llm=False)
        self.assertFalse(old.exists())
        self.assertTrue(self.st.p("upload", "ab", "goi_1", "thumbnail.png").exists())


if __name__ == "__main__":
    unittest.main()
