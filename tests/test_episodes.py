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



class Ideas(unittest.TestCase):
    """Ý móc có hạng + cụm nhận diện (docs/TITLE.md §3–5): giữ ý gốc và đọc lạnh do CODE chấm, so khớp có dấu."""
    IDEAS = [{"text": "ngồi tù thay người mình thầm thương", "rank": "lõi", "slot": "chuyen_gi",
              "cues": [["ngồi tù thay", "đi tù thay", "gánh tội thay"], ["người mình thầm thương", "người thương"]]},
             {"text": "người ấy cưới cậu ấm", "rank": "lõi", "slot": "chuyen_gi", "cues": [["cưới", "lấy"], ["cậu ấm"]]},
             {"text": "kiếp này chỉ sống cho mình", "rank": "lõi", "slot": "cu_lat", "cues": [["sống cho mình", "sống vì mình"]]},
             {"text": "thật là đau lòng", "rank": "phụ", "slot": "khac", "cues": [["đau lòng"]]}]
    OPP = {"text": "người mình thầm thương", "cues": ["người mình thầm thương", "người thương", "người mình thương"]}

    def test_keep_core_only(self):
        ok = "Trọng Sinh, Đi Tù Thay Người Thương, Cô Ấy Lại Lấy Cậu Ấm, Kiếp Này Sống Vì Mình"
        self.assertEqual(hooks.keep_problems(ok, self.IDEAS), [])                 # ý phụ được bỏ
        miss = hooks.keep_problems("Trọng Sinh, Đi Tù Thay Người Thương, Kiếp Này Sống Vì Mình", self.IDEAS)
        self.assertTrue(miss and "cậu ấm" in miss[0])
        self.assertTrue(hooks.keep_problems("Trọng Sinh, Đi Tu Thay Nguoi Thuong, Lấy Cậu Ấm, Sống Vì Mình", self.IDEAS))  # có dấu

    def test_cold_by_cues(self):
        good = {"ai": "tôi và người thương", "chuyen_gi": "tôi đi tù thay người thương, người ấy lấy cậu ấm",
                "cu_lat": "kiếp này tôi sống vì mình"}
        self.assertEqual(hooks.cold_hits(good, self.IDEAS, self.OPP), {"ai": True, "chuyen_gi": True, "cu_lat": True})
        weak = {"ai": "một nhân viên", "chuyen_gi": "ngồi tù", "cu_lat": "không rõ"}          # trùng một chữ không đủ
        self.assertEqual(hooks.cold_hits(weak, self.IDEAS, self.OPP), {"ai": False, "chuyen_gi": False, "cu_lat": False})
        self.assertEqual(hooks.answer_key(self.IDEAS, self.OPP, True)["ai"], "tôi và người mình thầm thương")

    def test_cold_whole_answer_and_opposite_once(self):
        """Lần 5: người đọc kể ý cú lật ở ô "chuyện gì" và gọi "cô ấy" (vai đối diện đã nêu ở ý "ai") — vẫn phải đạt."""
        opp = {"text": "người mình thầm thương", "cues": ["người mình thầm thương", "người thương", "người tôi thương"]}
        ideas = [{"text": "ngồi tù thay người mình thầm thương", "rank": "lõi", "slot": "chuyen_gi",
                  "cues": [["ngồi tù thay", "đi tù thay", "gánh tội thay"], ["người mình thầm thương", "người thương", "người tôi thương"]]},
                 {"text": "cô ấy cưới cậu ấm hào môn", "rank": "lõi", "slot": "cu_lat", "cues": [["cưới cậu ấm", "lấy cậu ấm"]]},
                 {"text": "kiếp này chỉ sống cho mình", "rank": "phụ", "slot": "khac", "cues": [["sống cho mình"]]}]
        ans = {"ai": "tôi và người tôi thương", "chuyen_gi": "tôi đi tù thay cô ấy; cô ấy cưới cậu ấm",
               "cu_lat": "trọng sinh, sống lại; không rõ cụ thể"}
        self.assertEqual(hooks.cold_hits(ans, ideas, opp), {"ai": True, "chuyen_gi": True, "cu_lat": True})
        miss = {"ai": "tôi và người tôi thương", "chuyen_gi": "tôi bị oan", "cu_lat": "cô ấy cưới cậu ấm"}   # vẫn bắt đủ cụm nhận diện
        self.assertEqual(hooks.cold_hits(miss, ideas, opp), {"ai": True, "chuyen_gi": False, "cu_lat": True})

    def test_address_and_keyword_position(self):
        self.assertTrue(hooks.address_problems("Đi Tù Thay Người Thương, Nàng Lấy Cậu Ấm", ["nàng", "chàng"], "Việt Nam hiện đại"))
        self.assertEqual(hooks.address_problems("Đi Tù Thay Người Thương, Nàng Lấy Cậu Ấm", ["nàng"], "cổ trang"), [])
        self.assertEqual(hooks.kw_position_problems("Trọng Sinh, Tôi Không Đi Tù Thay Người Thương Nữa", ["trọng sinh"], "đầu"), [])
        self.assertTrue(hooks.kw_position_problems("Tôi Không Đi Tù Thay Người Thương Nữa, Trọng Sinh Rồi", ["trọng sinh"], "đầu"))
        self.assertTrue(hooks.kw_position_problems("Tôi Không Đi Tù Thay Người Thương Nữa", ["trọng sinh"], "đầu"))
        # p001 12/2026: vị trí đo theo đúng từ thể loại của nguồn (genre_word), không theo từ khóa gói xuất hiện sớm nhất
        t = "Nữ Cường: Cho Con Cá Không Bằng Cho Cần Câu, Tôi Cứu Con Gái Chủ Tịch Tập Đoàn"
        self.assertTrue(hooks.kw_position_problems(t, ["chủ tịch", "hào môn"], "đầu"))
        self.assertEqual(hooks.kw_position_problems(t, ["chủ tịch", "hào môn"], "đầu", "nữ cường"), [])
        # "Thần Y" là từ ghép, không phải cách gọi cổ "y"
        T = __import__("titi.iq.title_kb", fromlist=["tcfg"]).tcfg()["address"]
        self.assertEqual(hooks.address_problems("Nữ Cường Thần Y Cứu Con Gái Chủ Tịch", T["archaic"], "Việt Nam hiện đại", T["not_address"]), [])
        self.assertTrue(hooks.address_problems("Y Bỏ Tôi Lấy Cậu Ấm", T["archaic"], "Việt Nam hiện đại", T["not_address"]))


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
