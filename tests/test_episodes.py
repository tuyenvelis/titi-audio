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

    def test_title_failure_stops_all_episodes(self):
        """Tiêu đề tập 1 lỗi → mọi tập cùng nguồn không dùng lại tiêu đề cũ; bước phụ thuộc tiêu đề phải làm lại."""
        from unittest import mock
        for o in self.ep:
            o.p("upload").mkdir(exist_ok=True)
            write_json(o.p("upload", "hooks.json"), {"chosen": "Tiêu Đề Cũ", "ranked": []})
            o.mark("seo_plan")
            o.mark("thumb")
        with mock.patch.object(hooks, "_propose", side_effect=TitiError("chạm trần")):
            with self.assertRaises(TitiError):
                hooks.propose(self.cfg, self.ep[0])
        for o in self.ep:
            o2 = Story(self.cfg, str(o.dir))
            self.assertIsNone(hooks.chosen(o2))
            self.assertFalse(o2.done("seo_plan"))
            self.assertFalse(o2.done("thumb"))
        with self.assertRaises(TitiError) as cm:
            hooks.propose(self.cfg, Story(self.cfg, str(self.ep[1].dir)))
        self.assertIn("tập 1 lỗi", str(cm.exception))


class HardFilter(unittest.TestCase):
    """Chủ kênh 02/12/2026: LỌC CỨNG chỉ 4 điều (dài, Hán/pinyin + tên Việt hóa, sự việc có trong truyện, xưng hô hợp bối cảnh).
    Từ khóa thể loại, vị trí từ khóa, role_terms, tên nhân vật, chấm phẩy, khoảng độ dài kho — KHÔNG còn loại."""
    A = __import__("titi.iq.title_kb", fromlist=["tcfg"]).tcfg()["address"]

    def probs(self, text, *, used=(), ok=("Lâm Thanh Hương",), era="Việt Nam hiện đại", tl=None):
        return hooks.hard_problems(text, title_len=tl or len(text) + 26, max_chars=100, names_ok=list(ok), names_used=list(used),
                                   era=era, address=self.A)

    def test_only_four_rules(self):
        # p001: thiếu từ khóa gói, có "nữ cường", có tên Việt hóa, có chấm phẩy, rất ngắn → vẫn qua
        self.assertEqual(self.probs("Nữ Cường Thần Y Từ Chối Cho Cá, Chỉ Dạy Người Bệnh Cách Câu Cá"), [])
        self.assertEqual(self.probs("Lâm Thanh Hương; Nữ Sếp Đòi Lại", used=["Lâm Thanh Hương"]), [])
        self.assertTrue(any("100" in p for p in self.probs("Câu Dài", tl=101)))
        self.assertTrue(any("Hán" in p for p in self.probs("Trọng Sinh, Tôi Không Làm Bạch Nguyệt Quang Của Anh Nữa Đâu")))
        self.assertTrue(any("Hán" in p for p in self.probs("Thần Y 林清 Xuống Núi")))
        self.assertTrue(any("Việt hóa" in p for p in self.probs("Lin Qing Xuống Núi Chữa Bệnh", used=["Lin Qing"])))

    def test_address_both_ways(self):
        self.assertTrue(self.probs("Nàng Bỏ Tôi Lấy Cậu Ấm"))
        self.assertTrue(self.probs("Ngươi Dám Tát Mẹ Chồng Ta"))
        self.assertEqual(self.probs("Anh Ta Bỏ Tôi Lấy Cô Ta, Chúng Ta Tính Sao"), [])          # "ta" trong từ ghép hiện đại
        self.assertEqual(self.probs("Nữ Cường Thần Y Cứu Con Gái Chủ Tịch"), [])                # "thần y" không phải cách gọi "y"
        self.assertEqual(self.probs("Nàng Bỏ Ta Lấy Thái Tử", era="cổ trang"), [])
        self.assertTrue(self.probs("Sếp Bỏ Ta Lấy Thái Tử", era="cổ trang"))


class ColdAndBonus(unittest.TestCase):
    def test_cold_by_candidate_cues(self):
        cues = {"ai": ["cậu ấm", "thiếu gia"], "chuyen_gi": ["đòi cứu không công", "không trả tiền"]}
        good = {"ai": "thần y và thiếu gia", "chuyen_gi": "thiếu gia đòi cứu không công", "cu_lat": "bị từ chối"}
        self.assertEqual(hooks.cold_hits(good, cues), {"ai": True, "chuyen_gi": True})
        self.assertEqual(hooks.cold_hits({"ai": "không rõ", "chuyen_gi": "không rõ"}, cues), {"ai": False, "chuyen_gi": False})

    def test_bonus_light_never_filter(self):
        R = __import__("titi.iq.title_kb", fromlist=["tcfg"]).tcfg()["rank"]
        b = hooks.bonus("Thiếu Gia Đòi Cứu Không Công, Nữ Thần Y Từ Chối Thẳng", cold={"chuyen_gi": True},
                        roles=["thiếu gia"], keywords=["thiếu gia"], best_pos="đầu", R=R)
        self.assertEqual(set(b), {"vai_quen", "tinh_huong", "phan_ung", "tu_khoa", "vi_tri_tu_khoa"})
        self.assertLessEqual(sum(b.values()), 25)
        self.assertEqual(hooks.bonus("Cho Cá Không Bằng Dạy Câu Cá", cold={}, roles=["thiếu gia"], keywords=["hào môn"],
                                     best_pos="đầu", R=R), {})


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
