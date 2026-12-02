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
    D = ["su_viec", "cam_xuc", "cau_hoi_dao_nguoc"]

    def test_pick_best_per_direction(self):
        """Chủ kênh 02/12/2026: 3 gói = ứng viên tốt nhất của MỖI hướng (ranked đã qua lọc + đọc lạnh, xếp hạng); gói 1 = hạng cao nhất."""
        r = [{"id": "c1", "text": "A", "direction": "su_viec"}, {"id": "c2", "text": "B", "direction": "su_viec"},
             {"id": "c3", "text": "C", "direction": "cau_hoi_dao_nguoc"}, {"id": "c4", "text": "D", "direction": "cam_xuc"},
             {"id": "c5", "text": "E", "direction": "cam_xuc"}]
        got, notes = hooks.pick_packages(r, self.D, 3)
        self.assertEqual([c["id"] for c in got], ["c1", "c3", "c4"])
        self.assertEqual([c["package_direction"] for c in got], ["su_viec", "cau_hoi_dao_nguoc", "cam_xuc"])
        self.assertEqual(notes, [])

    def test_missing_direction_substituted_and_noted(self):
        r = [{"id": "c1", "text": "A", "direction": "su_viec"}, {"id": "c2", "text": "B", "direction": "su_viec"},
             {"id": "c3", "text": "C", "direction": "cam_xuc"}]
        got, notes = hooks.pick_packages(r, self.D, 3)
        self.assertEqual([c["id"] for c in got], ["c1", "c2", "c3"])
        sub = [c for c in got if c.get("substitute")]
        self.assertEqual([(c["id"], c["package_direction"]) for c in sub], [("c2", "cau_hoi_dao_nguoc")])
        self.assertTrue(notes and "cau_hoi_dao_nguoc" in notes[0] and "c2" in notes[0])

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
    """p001 12/2026: tiêu đề dài 75–81 ký tự qua lọc nhưng không vừa khối chữ thumbnail → gói 1, 2 không có ảnh mà bước vẫn ✔."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        pipe = copy.deepcopy(CFG.pipeline)
        pipe["paths"].update({"stories": str(self.tmp / "stories"), "registry": str(self.tmp / "r.json"), "cache": str(self.tmp / "cache")})
        self.cfg = C.Config(**{**CFG.__dict__, "pipeline": pipe})
        self.st = Story.create(self.cfg, "bài tập", practice=True)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_fit_problem_used_by_title_filter(self):
        from titi.thumb import fit_problem
        self.assertIsNone(fit_problem(self.cfg, self.st, "Nữ Cường Thần Y Và Con Gái Chủ Tịch: Cho Cá Không Bằng Dạy Cách Câu Cá"))
        self.assertTrue(fit_problem(self.cfg, self.st, "Nữ Cường Thần Y: Vì Sao Với Con Gái Chủ Tịch, Tôi Không Cho Cá Mà Dạy Cách Câu?"))

    def test_hook_capacity_from_samples(self):
        """Sức chứa = phần đầu dài nhất còn vừa của câu mẫu dài; câu mẫu ngắn (vừa trọn) không tính."""
        from titi.thumb import fit_problem, hook_capacity
        long_ = "Trọng Sinh Về Ngày Cưới, Tôi Xé Hợp Đồng Hôn Nhân Trước Mặt Cả Nhà Chồng Hào Môn Rồi Bỏ Đi Không Một Lời Từ Biệt"
        cap = hook_capacity(self.cfg, self.st, [long_, "Trọng Sinh, Tôi Thắng"])
        self.assertTrue(cap and 40 < cap < len(long_), cap)
        self.assertIsNone(fit_problem(self.cfg, self.st, long_[:cap]))
        self.assertIsNone(hook_capacity(self.cfg, self.st, ["Trọng Sinh, Tôi Thắng"]))

    def test_thumb_step_fails_when_a_package_has_no_image(self):
        from titi import thumb
        packs = [{"n": k, "hook": f"CÂU {k}", "title": f"Câu {k} | Ti Ti Audio Số 0"} for k in (1, 2, 3)]

        def card(cfg, st, hook, T, C, panel_fn, png, *a, **kw):
            if hook == "CÂU 2":
                raise thumb.TextTooLong("Câu móc quá dài")
            png.write_bytes(b"x")
            return {"mascot": "nghi"}, {"size": 80, "lines": ["A"]}, {"pass": True, "errors": [], "warnings": [], "read": {}}, {"model": "mascot:nghi"}
        with mock.patch("titi.seo.frozen", return_value={"ab": packs}), mock.patch.object(Story, "require"), \
                mock.patch.object(thumb, "_card", card), self.assertRaises(TitiError) as e:
            thumb.make(self.cfg, self.st, use_llm=False)
        self.assertIn("gói 2", str(e.exception))
        self.assertTrue(self.st.p("upload", "thumbnails.json").exists())       # báo cáo vẫn ghi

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
