"""Tiêu đề (docs/TITLE.md): nhãn Số 0 · Tập k, nhiều tập chung tiêu đề, lọc bằng code, đọc lạnh có đáp án, kho kiến thức
tiêu đề + học vòng lại. Không gọi LLM thật."""
import copy
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from titi import config as C
from titi import hooks
from titi.iq import title_kb as KB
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

    def test_episode2_shares_episode1_title(self):
        with self.assertRaises(TitiError):                     # tập 1 chưa có tiêu đề → báo, không tự viết riêng
            hooks.propose(self.cfg, self.ep[1])
        self.ep[0].p("upload").mkdir(exist_ok=True)
        write_json(self.ep[0].p("upload", "hooks.json"), {"chosen": "Trọng Sinh, Tôi Chỉ Sống Cho Mình", "ranked": [], "facts": {}})
        out = hooks.propose(self.cfg, self.ep[1])
        self.assertEqual(out["chosen"], "Trọng Sinh, Tôi Chỉ Sống Cho Mình")
        self.assertEqual(out["title"], "Trọng Sinh, Tôi Chỉ Sống Cho Mình | Ti Ti Audio Số 0 · Tập 2")
        self.assertEqual(out["shared_from"], self.ep[0].id)
        self.assertEqual(hooks.chosen(self.ep[1]), out["chosen"])


class Filter(unittest.TestCase):
    KW = ["trọng sinh", "kiếp trước"]

    def probs(self, text, names=()):
        return hooks.filter_problems(text, title_len=len(text) + 26, max_chars=100, lo=40, hi=70, keywords=self.KW, names=list(names))

    def test_filter(self):
        self.assertEqual(self.probs("Trọng Sinh, Tôi Không Gánh Tội Thay Người Mình Thầm Thương Nữa"), [])
        self.assertTrue(any("từ khóa" in p for p in self.probs("Tôi Không Gánh Tội Thay Người Mình Thầm Thương Nữa Đâu")))
        self.assertTrue(any("chấm phẩy" in p for p in self.probs("Trọng Sinh; Tôi Không Gánh Tội Thay Người Mình Thầm Thương")))
        self.assertTrue(any("tên nhân vật" in p for p in self.probs("Trọng Sinh, Võ Đức Tú Không Gánh Tội Thay Người Thương", ["Võ Đức Tú"])))
        self.assertTrue(any("khoảng" in p for p in self.probs("Trọng Sinh, Tôi Đòi Lại")))
        self.assertTrue(any("Trung" in p for p in self.probs("Trọng Sinh, Tôi Không Làm Bạch Nguyệt Quang Của Anh Nữa Đâu")))

    def test_role_terms_from_kb(self):
        """'nữ + chức danh' kiểu dịch Trung: chỉ nhận cách gọi có trong kho tiêu đề ngách."""
        p = hooks.filter_problems("Trọng Sinh, Tôi Không Gánh Tội Thay Nữ Sếp Để Cô Ta Cưới Cậu Ấm", title_len=80, max_chars=100,
                                  lo=40, hi=70, keywords=self.KW, names=[], role_terms={"nữ tổng": 4})
        self.assertTrue(any("nữ sếp" in x for x in p))
        ok = hooks.filter_problems("Trọng Sinh, Tôi Không Gánh Tội Thay Nữ Tổng Tài Để Cô Ta Cưới Cậu Ấm", title_len=80, max_chars=100,
                                   lo=40, hi=70, keywords=self.KW, names=[], role_terms={"nữ tổng": 4})
        self.assertEqual(ok, [])

    def test_cold_match_relation(self):
        self.assertTrue(hooks.cold_match("tôi và người mình thầm thương", "tôi và người mình thương", 0.34))
        self.assertFalse(hooks.cold_match("tôi và người mình thầm thương", "nhân viên văn phòng", 0.34))

    def test_cold_match(self):
        self.assertTrue(hooks.cold_match("cô ấy lấy cậu ấm nhà giàu", "người yêu cũ đi lấy một cậu ấm giàu có", 0.34))
        self.assertFalse(hooks.cold_match("cô ấy lấy cậu ấm nhà giàu", "không rõ", 0.34))


class Knowledge(unittest.TestCase):
    def test_features(self):
        P = KB.packs()
        f = KB.features("[Truyện Audio] | Trọng Sinh, Kiếp Này Tôi Không Nhường Chồng Cho Em Gái Nữa | Kênh X Số 12", P)
        self.assertEqual(f["hook"], "Trọng Sinh, Kiếp Này Tôi Không Nhường Chồng Cho Em Gái Nữa")
        self.assertEqual(f["kw_pos"], "đầu")
        self.assertIn("thể_loại_mở_đầu", f["patterns"])
        self.assertEqual(f["caps"], "Hoa_Đầu_Từ")

    def test_learn_weights(self):
        own = {f"v{i}": {"patterns": ["câu_hỏi"], "ctr": 2.0} for i in range(3)}
        own |= {f"x{i}": {"patterns": ["ngôi_thứ_nhất"], "ctr": 6.0} for i in range(4)}
        w, low = KB.learn_weights(own, 3, 0.5)
        self.assertEqual(w, {"câu_hỏi": 0.5})
        self.assertEqual(low[0]["pattern"], "câu_hỏi")


if __name__ == "__main__":
    unittest.main()
