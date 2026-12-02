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
    def test_pick_most_different(self):
        r = [{"id": "c1", "text": "Trọng Sinh, Tôi Đi Tù Thay Người Thương, Cô Ấy Cưới Cậu Ấm", "patterns_code": ["ngôi_thứ_nhất", "thể_loại_mở_đầu"]},
             {"id": "c2", "text": "Trọng Sinh, Tôi Đi Tù Thay Người Thương, Cô Ta Cưới Cậu Ấm", "patterns_code": ["ngôi_thứ_nhất", "thể_loại_mở_đầu"]},
             {"id": "c3", "text": "Vì Sao Người Thương Để Tôi Ngồi Tù Rồi Cưới Cậu Ấm Hào Môn?", "patterns_code": ["câu_hỏi", "ngôi_thứ_nhất"]},
             {"id": "c4", "text": "Kiếp Trước Gánh Tội Thay Nàng, Kiếp Này Tôi Sống Cho Mình", "patterns_code": ["xung_đột_phản_đòn"]}]
        got = [c["id"] for c in hooks.pick_packages(r, 3)]
        self.assertEqual(got[0], "c1")                     # gói 1 = xếp hạng cao nhất
        self.assertNotIn("c2", got)                        # câu na ná gói 1 không được chọn
        self.assertEqual(set(got), {"c1", "c3", "c4"})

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
            {"n": 1, "text": "A", "patterns": ["ngôi_thứ_nhất"]}, {"n": 2, "text": "B", "patterns": ["câu_hỏi", "ngôi_thứ_nhất"]},
            {"n": 3, "text": "C", "patterns": ["kể_thẳng"]}]})
        write_json(self.kb, {"weights": {}})
        with mock.patch.object(KB, "KB_PATH", self.kb), mock.patch("titi.iq.track.find_story", return_value=Story(self.cfg, str(st.dir))):
            KB.record_ab(self.cfg, "1", 2)
            kb = json.loads(self.kb.read_text("utf-8"))
            self.assertEqual(kb["ab_weights"], {"câu_hỏi": 1.25})          # chỉ khuôn riêng của gói thắng
            G = KB.for_genre({**kb, "overall": {"patterns": [{"pattern": "câu_hỏi", "median_lift": 1.0, "n": 9, "examples": []}]}}, None)
            self.assertEqual(G["patterns"][0]["score"], 1.25)
            with self.assertRaises(TitiError):
                KB.record_ab(self.cfg, "1", 9)
            p = Story.create(self.cfg, "bài tập", practice=True)
            with mock.patch("titi.iq.track.find_story", return_value=p), self.assertRaises(TitiError):
                KB.record_ab(self.cfg, "p1", 1)


if __name__ == "__main__":
    unittest.main()
