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
        self.assertTrue(title_label(self.cfg, self.ep[0]).endswith("· Bài tập · Tập 1"))
        self.assertTrue(title_label(self.cfg, self.ep[1]).endswith("· Bài tập · Tập 2"))

    def test_episode2_reuses_episode1_hook(self):
        with self.assertRaises(TitiError):                     # tập 1 chưa có câu móc → báo, không tự dịch riêng
            hooks.propose(self.cfg, self.ep[1])
        self.ep[0].p("upload").mkdir(exist_ok=True)
        write_json(self.ep[0].p("upload", "hooks.json"), {"chosen": "Trọng Sinh, Tôi Chỉ Sống Cho Mình", "text": "x"})
        out = hooks.propose(self.cfg, self.ep[1])
        self.assertEqual(out["chosen"], "Trọng Sinh, Tôi Chỉ Sống Cho Mình")
        self.assertEqual(out["title"], "Trọng Sinh, Tôi Chỉ Sống Cho Mình | Ti Ti Audio · Bài tập · Tập 2")
        self.assertEqual(out["shared_from"], self.ep[0].id)
        self.assertEqual(hooks.chosen(self.ep[1]), out["chosen"])


if __name__ == "__main__":
    unittest.main()
