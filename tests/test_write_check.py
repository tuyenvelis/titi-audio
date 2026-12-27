"""Kiểm DÀN bằng code của luồng sáng tác (titi/write/check.py, RULES §2.8 bước 3) + lấy luật nguyên văn (titi/write/rules.py)."""
import copy
import unittest
from datetime import date

from titi.write import check as CK


def outline() -> dict:
    return {
        "today": "2026-05-10", "pov": "ngôi thứ nhất",
        "persons": [
            {"id": "p1", "narrator": True, "gender": "nữ", "age": 32, "role_vn": "vợ", "job": "kế toán",
             "years": [{"what": "làm kế toán", "from_age": 22, "n": 10}]},
            {"id": "p2", "gender": "nam", "age": 35, "role_vn": "chồng"},
            {"id": "p3", "gender": "nữ", "age": 26, "role_vn": "trợ lý", "job": "trợ lý giám đốc"},
        ],
        "scenes": [
            {"n": 1, "date": "2026-05-10", "present": ["p1", "p2"], "knows_used": [], "muon": "p1 muốn hỏi", "can": "p2 né", "nuoc": ["a", "b", "c"], "lat": "lộ", "cau_chot": "thôi"},
            {"n": 2, "date": "2026-05-11", "present": ["p1", "p3"], "knows_used": ["k1"], "muon": "p1 muốn hỏi", "can": "p2 né", "nuoc": ["a", "b", "c"], "lat": "lộ", "cau_chot": "thôi"},
            {"n": 3, "date": "2026-05-12", "present": ["p1", "p2", "p3"], "knows_used": ["k1", "k2"], "muon": "p1 muốn hỏi", "can": "p2 né", "nuoc": ["a", "b", "c"], "lat": "lộ", "cau_chot": "thôi"},
        ],
        "steps": [
            {"n": 1, "scene": 1, "actor": "p1", "knows": []},
            {"n": 2, "scene": 2, "actor": "p1", "knows": ["k1"]},
            {"n": 3, "scene": 3, "actor": "p1", "knows": ["k2"]},
        ],
        "knowledge": [
            {"id": "k1", "who": "p1", "fact": "chồng chuyển tiền", "scene": 1, "how": "thấy"},
            {"id": "k2", "who": "p1", "fact": "trợ lý nhận tiền", "scene": 2, "how": "nghe", "from": "p3"},
        ],
        "money": [
            {"id": "m1", "what": "tiền chuyển", "value": 450000000, "unit": "đồng", "calc": "450000000"},
            {"id": "m2", "what": "mỗi tháng", "value": 15000000, "unit": "đồng", "calc": "15000000"},
            {"id": "m3", "what": "một năm", "value": 180000000, "unit": "đồng", "calc": "m2 * 12"},
        ],
        "truth": [{"t": "2026-04-01", "who": ["p2", "p3"], "what": "chuyển tiền"}],
        "schemes": [{"move": "x"}], "appeal": {"a": 1},
        "signature": {"open_type": "câu nói lạ", "plot_type": "lật mặt", "scheme_spine": "điệu hổ ly sơn", "protagonist_type": "vợ hiền"},
        "trends": [],
    }


def checks(O, **kw):
    return CK.code_checks(O, recent=kw.get("recent", []), trends=kw.get("trends", []), today=date(2026, 5, 10))


class OutlineOK(unittest.TestCase):
    def test_clean_outline_passes(self):
        self.assertEqual(checks(outline()), [])

    def test_scene_must_be_a_duel(self):
        """RULES 2.3 "Cảnh = màn đối đầu": thiếu ô hoặc < 3 nước → chặn (thoại 21% ở Số 2 vì cảnh là danh sách sự việc)."""
        O = outline()
        O["scenes"][0].pop("lat")
        O["scenes"][1]["nuoc"] = ["chỉ một nước"]
        F = [f for f in checks(O) if f["check"] == "màn_đối_đầu"]
        self.assertEqual({f["where"] for f in F}, {"scenes.1", "scenes.2"})
        self.assertTrue(all(f["severity"] == "chặn" for f in F))


class Ages(unittest.TestCase):
    def test_years_exceed_age(self):
        O = outline()
        O["persons"][0]["years"] = [{"what": "làm kế toán", "from_age": 22, "n": 15}]
        F = CK.ages(O)
        self.assertEqual(len(F), 1)
        self.assertIn("37 tuổi > 32", F[0]["msg"])

    def test_missing_age_is_blocking(self):
        O = outline()
        del O["persons"][1]["age"]
        self.assertTrue(any(f["check"] == "tuổi" for f in CK.structure(O)))


class Timeline(unittest.TestCase):
    def test_scene_goes_back_without_flashback(self):
        O = outline()
        O["scenes"][2]["date"] = "2026-05-01"
        F = CK.timeline(O)
        self.assertTrue(any("lùi về trước" in f["msg"] for f in F))

    def test_flashback_allowed(self):
        O = outline()
        O["scenes"][2].update(date="2026-04-01", flashback=True)
        self.assertEqual(CK.timeline(O), [])

    def test_flashback_after_previous_is_error(self):
        O = outline()
        O["scenes"][2].update(date="2026-06-01", flashback=True)
        self.assertTrue(CK.timeline(O))

    def test_bad_date(self):
        O = outline()
        O["scenes"][0]["date"] = "mùng 5"
        self.assertTrue(any(f["check"] == "mốc_thời_gian" for f in CK.timeline(O)))

    def test_steps_out_of_scene_order(self):
        O = outline()
        O["steps"][1]["scene"], O["steps"][2]["scene"] = 3, 2
        self.assertTrue(any("thứ tự cảnh" in f["msg"] for f in CK.timeline(O)))


class Knowledge(unittest.TestCase):
    def test_used_before_learned_in_step(self):
        O = outline()
        O["knowledge"][1]["scene"] = 3
        O["steps"][2]["scene"] = 3
        O["steps"][1]["knows"] = ["k2"]           # bước 2 ở cảnh 2 dùng điều tới cảnh 3 mới biết
        F = CK.knowledge(O)
        self.assertTrue(any(f["check"] == "biết_sớm" for f in F))

    def test_used_before_learned_in_scene(self):
        O = outline()
        O["scenes"][0]["knows_used"] = ["k2"]
        self.assertTrue(any(f["check"] == "biết_sớm" and "cảnh 1" in f["msg"] for f in CK.knowledge(O)))

    def test_actor_uses_someone_elses_knowledge(self):
        O = outline()
        O["knowledge"][0]["who"] = "p2"
        self.assertTrue(any("biết từ đâu" in f["msg"] for f in CK.knowledge(O)))

    def test_learner_absent(self):
        O = outline()
        O["knowledge"][1]["who"] = "p2"           # p2 không có ở cảnh 2
        O["steps"][2]["knows"] = []
        self.assertTrue(any(f["check"] == "có_mặt" for f in CK.knowledge(O)))

    def test_learner_absent_but_phone_ok(self):
        O = outline()
        O["knowledge"][1].update(who="p2", how="điện thoại")
        O["steps"][2]["knows"] = []
        self.assertFalse([f for f in CK.knowledge(O) if f["check"] == "có_mặt"])

    def test_actor_absent(self):
        O = outline()
        O["steps"][1]["actor"] = "p2"
        O["steps"][1]["knows"] = []
        self.assertTrue(any("không có mặt" in f["msg"] for f in CK.knowledge(O)))

    def test_narrator_must_be_in_every_scene(self):
        O = outline()
        O["scenes"][1]["present"] = ["p3"]
        O["knowledge"][1]["how"] = "tin nhắn"
        O["steps"][1]["actor"] = "p3"
        O["steps"][1]["knows"] = []
        F = CK.knowledge(O)
        self.assertTrue(any("người kể" in f["msg"] for f in F))

    def test_unknown_knowledge_id(self):
        O = outline()
        O["steps"][0]["knows"] = ["k9"]
        self.assertTrue(any(f["check"] == "biết_từ_đâu" for f in CK.knowledge(O)))


class Money(unittest.TestCase):
    def test_wrong_arithmetic(self):
        O = outline()
        O["money"][2]["value"] = 170000000
        F = CK.money(O)
        self.assertEqual(len(F), 1)
        self.assertIn("180,000,000", F[0]["msg"])

    def test_missing_calc(self):
        O = outline()
        O["money"][0]["calc"] = ""
        self.assertTrue(any("chưa có phép tính" in f["msg"] for f in CK.money(O)))

    def test_bad_unit(self):
        O = outline()
        O["money"][0]["unit"] = "tệ"
        self.assertTrue(any("đơn vị" in f["msg"] for f in CK.money(O)))

    def test_calc_thousand_separators(self):
        self.assertEqual(CK.calc("15.000.000 × 12", {}), 180000000)
        self.assertEqual(CK.calc("(m1 - 50000000) / 2", {"m1": 450000000}), 200000000)

    def test_calc_rejects_code(self):
        with self.assertRaises(ValueError):
            CK.calc("__import__('os')", {})


class Signature(unittest.TestCase):
    def test_same_as_recent(self):
        rec = [{"story": "1", "signature": {"plot_type": "Lật mặt"}}]
        F = CK.signature(outline(), rec)
        self.assertTrue(any("trùng truyện 1" in f["msg"] for f in F))

    def test_only_last_three(self):
        rec = [{"story": "1", "signature": {"plot_type": "lật mặt"}}] + [{"story": str(i), "signature": {}} for i in range(2, 5)]
        self.assertEqual(CK.signature(outline(), rec), [])

    def test_missing_signature(self):
        O = outline()
        O["signature"]["scheme_spine"] = ""
        self.assertTrue(CK.signature(O, []))


class Structure(unittest.TestCase):
    def test_unknown_person_in_scene(self):
        O = outline()
        O["scenes"][0]["present"].append("p9")
        self.assertTrue(any(f["check"] == "người_lạ" for f in CK.structure(O)))

    def test_two_narrators(self):
        O = outline()
        O["persons"][1]["narrator"] = True
        self.assertTrue(any(f["check"] == "người_kể" for f in CK.structure(O)))

    def test_scene_numbers_gap(self):
        O = outline()
        O["scenes"][2]["n"] = 5
        self.assertTrue(any(f["check"] == "cảnh" for f in CK.structure(O)))


TRENDS = [{"phrase": "Ủa alo?", "meaning": "ngạc nhiên", "fits": {"age": [16, 35], "roles": ["trợ lý", "sinh viên"]},
           "expires": "2026-12-31"},
          {"phrase": "Hết cứu", "fits": {}, "expires": "2026-01-01"}]


class Trends(unittest.TestCase):
    def test_fits(self):
        O = outline()
        O["trends"] = [{"phrase": "ủa  alo?", "speaker": "p3", "scene": 2}]
        self.assertEqual(checks(O, trends=TRENDS), [])

    def test_not_in_list(self):
        O = outline()
        O["trends"] = [{"phrase": "đỉnh nóc kịch trần", "speaker": "p3", "scene": 2}]
        self.assertTrue(any("không có trong config/trends.yaml" in f["msg"] for f in checks(O, trends=TRENDS)))

    def test_expired(self):
        O = outline()
        O["trends"] = [{"phrase": "Hết cứu", "speaker": "p3", "scene": 2}]
        self.assertTrue(any("hết hạn" in f["msg"] for f in checks(O, trends=TRENDS)))

    def test_wrong_role(self):
        O = outline()
        O["trends"] = [{"phrase": "Ủa alo?", "speaker": "p1", "scene": 2}]       # p1 là kế toán / vợ
        self.assertTrue(any("hợp vai" in f["msg"] for f in checks(O, trends=TRENDS)))

    def test_wrong_age(self):
        O = outline()
        O["persons"][2]["age"] = 50
        O["trends"] = [{"phrase": "Ủa alo?", "speaker": "p3", "scene": 2}]
        self.assertTrue(any("hợp tuổi" in f["msg"] for f in checks(O, trends=TRENDS)))

    def test_speaker_absent(self):
        O = outline()
        O["trends"] = [{"phrase": "Ủa alo?", "speaker": "p3", "scene": 1}]
        self.assertTrue(any("không có mặt" in f["msg"] for f in checks(O, trends=TRENDS)))

    def test_script_wrong_speaker(self):
        bible = {"characters": [{"key": "Lan", "age": 32, "gender": "nữ", "role": "vợ, kế toán"},
                                {"key": "Vy", "age": 26, "gender": "nữ", "role": "trợ lý giám đốc"}],
                 "family": {"goc_nhin": "ngôi thứ nhất:Lan"}}
        lines = [(3, "[NỮ:Vy|ngạc_nhiên] Ủa alo? Chị nói gì vậy?"), (5, "[NỮ:Lan|bình_thường] Ủa alo? Em đứng lại."),
                 (7, "[DẪN] Ủa alo, tôi nghĩ.")]
        F = CK.trends_in_script(lines, bible, TRENDS, date(2026, 5, 10))
        self.assertEqual(sorted(f["line"] for f in F), [5, 7])

    def test_script_expired(self):
        bible = {"characters": [{"key": "Vy", "age": 26, "gender": "nữ", "role": "trợ lý"}], "family": {}}
        F = CK.trends_in_script([(2, "[NỮ:Vy|buồn] Hết cứu rồi.")], bible, TRENDS, date(2026, 5, 10))
        self.assertEqual(len(F), 1)
        self.assertIn("hết hạn", F[0]["msg"])


class Rules(unittest.TestCase):
    def test_sections_verbatim(self):
        from titi.util import ROOT
        from titi.write.rules import rules_text
        doc = (ROOT / "docs" / "RULES.md").read_text(encoding="utf-8")
        t = rules_text("2.5")
        self.assertTrue(t.startswith("### 2.5"))
        self.assertIn(t, doc)
        self.assertNotIn("### 2.6", t)
        c = rules_text("C")
        self.assertTrue(c.startswith("## Phụ lục C"))

    def test_missing_section(self):
        from titi.util import TitiError
        from titi.write.rules import rules_text
        with self.assertRaises(TitiError):
            rules_text("9.9")


class Copy(unittest.TestCase):
    def test_checks_do_not_mutate(self):
        O = outline()
        before = copy.deepcopy(O)
        checks(O, trends=TRENDS)
        self.assertEqual(O, before)


if __name__ == "__main__":
    unittest.main()
