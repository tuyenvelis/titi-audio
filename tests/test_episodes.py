"""Nguồn chia nhiều tập (chủ kênh 02/12/2026): các tập CHUNG câu móc, tiêu đề thêm nhãn tập. Không gọi LLM."""
import copy
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from titi import config as C
from titi import hooks
from titi.project import Story
from titi.seo import title_label
from titi.util import TitiError, write_json

CFG = C.load()


class Episodes(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        pipe = copy.deepcopy(CFG.pipeline)
        pipe["paths"].update({"stories": str(self.tmp / "stories"), "registry": str(self.tmp / "registry.json"),
                              "cache": str(self.tmp / "cache")})
        self.cfg = C.Config(**{**CFG.__dict__, "pipeline": pipe})
        self.ep = []
        for n in (1, 2):
            st = Story.create(self.cfg, f"tap {n}", practice=True)
            st.p("scout.json").write_text(json.dumps({"bvid": "BV1xx", "title": "重生后我只为自己而活"}, ensure_ascii=False),
                                          encoding="utf-8")
            st.state["episode"] = {"n": n, "total": 2}
            st.save()
            self.ep.append(Story(self.cfg, str(st.dir)))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_label_has_episode(self):
        self.assertEqual(title_label(self.cfg, self.ep[0]), "| Ti Ti Audio Số 0 · Tập 1")     # bài tập: số giả, không "Bài tập"
        self.assertEqual(title_label(self.cfg, self.ep[1]), "| Ti Ti Audio Số 0 · Tập 2")

    def test_episode2_reuses_episode1_hook(self):
        with self.assertRaises(TitiError):                     # tập 1 chưa có câu móc → báo, không tự dịch riêng
            hooks.propose(self.cfg, self.ep[1])
        self.ep[0].p("upload").mkdir(exist_ok=True)
        parts = [{"text": "Trọng Sinh", "priority": 2, "order": 0}, {"text": "Tôi Chỉ Sống Cho Mình", "priority": 1, "order": 1}]
        write_json(self.ep[0].p("upload", "hooks.json"), {"parts": parts, "chosen_parts": [0, 1], "chosen": "Trọng Sinh, Tôi Chỉ Sống Cho Mình"})
        out = hooks.propose(self.cfg, self.ep[1])
        self.assertEqual(out["chosen"], "Trọng Sinh, Tôi Chỉ Sống Cho Mình")
        self.assertEqual(out["title"], "Trọng Sinh, Tôi Chỉ Sống Cho Mình | Ti Ti Audio Số 0 · Tập 2")
        self.assertEqual(out["shared_from"], self.ep[0].id)
        self.assertEqual(hooks.chosen(self.ep[1]), out["chosen"])


class Parts(unittest.TestCase):
    """Câu móc = vế + code ghép: giữ nguyên chữ từng vế, bỏ NGUYÊN vế không vừa, theo ưu tiên; cấm dấu chấm phẩy."""
    P = [{"text": "Trọng Sinh", "priority": 2, "order": 0},
         {"text": "Kiếp Trước Tôi Ngồi Tù Thay Người Mình Thầm Thương", "priority": 1, "order": 1},
         {"text": "Cô Ấy Lại Lấy Cậu Ấm Hào Môn", "priority": 3, "order": 2},
         {"text": "Kiếp Này Tôi Chỉ Sống Cho Mình", "priority": 4, "order": 3}]

    def test_compose_by_priority_drop_whole_part(self):
        c = hooks.combos(self.P, 70)
        self.assertEqual(hooks.join_parts(c[0]), "Trọng Sinh, Kiếp Trước Tôi Ngồi Tù Thay Người Mình Thầm Thương")
        self.assertTrue(all(len(hooks.join_parts(x)) <= 70 for x in c))
        for x in c:                                       # chữ từng vế giữ nguyên
            self.assertTrue(all(p in self.P for p in x))
        full = hooks.combos(self.P, 200)[0]
        self.assertEqual(len(full), 4)
        self.assertEqual(hooks.join_parts(full).split(", ")[0], "Trọng Sinh")      # ghép theo THỨ TỰ ĐỌC

    def test_validate_parts(self):
        ok = {"parts": [{"text": "Trọng Sinh", "priority": 2}, {"text": "Tôi Ngồi Tù Thay Người Ta", "priority": 1}]}
        self.assertEqual(len(hooks.validate_parts(ok, ["trọng sinh", "kiếp trước"])), 2)
        with self.assertRaises(AssertionError):           # cấm dấu chấm phẩy
            hooks.validate_parts({"parts": [{"text": "A; B", "priority": 1}]}, [])
        with self.assertRaises(AssertionError):           # thiếu từ khóa thể loại của gói
            hooks.validate_parts({"parts": [{"text": "Tôi Ngồi Tù Thay Người Ta", "priority": 1}]}, ["trọng sinh"])


if __name__ == "__main__":
    unittest.main()
