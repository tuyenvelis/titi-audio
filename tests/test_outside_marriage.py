"""Con ngoài giá thú của chồng / mẹ nuôi chỉ khi nguồn nói rõ nhận nuôi (chủ kênh 06/12/2026, Số 1)."""
from __future__ import annotations

import unittest

from titi import config as C
from titi.kinship import Family
from titi.lint import lint
from titi.script import parse

CFG = C.load()


def fam(extra=None):
    f = {"vung": "bac", "goc_nhin": "ngôi thứ nhất:Thư",
         "persons": [{"key": "Khải", "ho_ten": "Phạm Văn Khải", "gioi": "nam", "tuoi": 58},
                     {"key": "Nhàn", "ho_ten": "Phan Thị Nhàn", "gioi": "nữ", "tuoi": 57},
                     {"key": "Tâm", "ho_ten": "Đinh Thị Tâm", "gioi": "nữ", "tuoi": 47},
                     {"key": "Tuấn", "ho_ten": "Phạm Đức Tuấn", "gioi": "nam", "tuoi": 33},
                     {"key": "Thư", "ho_ten": "Phạm Thu Thư", "gioi": "nữ", "tuoi": 27},
                     {"key": "Lan", "ho_ten": "Ngô Thị Lan", "gioi": "nữ", "tuoi": 50},
                     {"key": "Bé", "ho_ten": "Trần Văn Bé", "gioi": "nam", "tuoi": 20}],
         "parents": [{"con": "Tuấn", "bo": "Khải", "me": "Nhàn"}, {"con": "Thư", "bo": "Khải", "me": "Tâm"}],
         "marriages": [{"chong": "Khải", "vo": "Nhàn"}]}
    f.update(extra or {})
    return {"family": f, "characters": [{"key": k} for k in ("Khải", "Nhàn", "Tâm", "Tuấn", "Thư", "Lan", "Bé")]}


class OutsideMarriage(unittest.TestCase):
    def test_wife_of_father_di_con(self):
        F = Family.from_bible(fam())
        r = F.relation("Thư", "Nhàn")
        self.assertEqual((r.label, r.address, r.self_term), ("vợ của bố", "dì", "con"))
        r = F.relation("Nhàn", "Thư")
        self.assertEqual((r.label, r.address, r.self_term), ("con ngoài giá thú của chồng", "con", "dì"))

    def test_half_sibling_called_like_full(self):
        r = Family.from_bible(fam()).relation("Thư", "Tuấn")
        self.assertEqual((r.address, r.self_term), ("anh", "em"))
        self.assertIn("cùng cha khác mẹ", r.label)

    def test_stepmother_still_me_ke(self):
        b = fam()
        b["family"]["marriages"].append({"chong": "Khải", "vo": "Tâm"})          # Tâm là vợ → Nhàn với Thư là mẹ kế
        self.assertEqual(Family.from_bible(b).relation("Thư", "Nhàn").label, "mẹ kế")

    def test_adoption_only_without_blood(self):
        F = Family.from_bible(fam({"nhan_nuoi": [{"con": "Thư", "nguoi_nuoi": ["Nhàn"]}, {"con": "Bé", "nguoi_nuoi": ["Lan"]}]}))
        self.assertEqual(F.relation("Thư", "Nhàn").label, "vợ của bố")             # con ruột của chồng: không thành mẹ nuôi
        r = F.relation("Bé", "Lan")
        self.assertEqual((r.label, r.address, r.self_term), ("mẹ nuôi", "mẹ", "con"))


class Lint(unittest.TestCase):
    def errs(self, text, extra=None):
        rep = lint(parse(text), CFG, fam(extra))
        return [i for i in rep.errors if i.rule == "xưng_hô"]

    def test_me_nuoi_blocked_without_adoption(self):
        self.assertTrue(self.errs("[BEAT:1]\n[SCENE:apartment_small]\n[DẪN] Mẹ nuôi gắt lên từ phía ngoài.\n"))

    def test_nuoi_as_verb_not_flagged(self):
        e = self.errs("[BEAT:1]\n[SCENE:apartment_small]\n[NAM:Khải|khóc @Thư] Con nể công bố nuôi con ngần ấy năm.\n")
        self.assertFalse([i for i in e if "nuôi" in i.message])

    def test_me_nuoi_ok_with_adoption(self):
        e = self.errs("[BEAT:1]\n[SCENE:apartment_small]\n[DẪN] Mẹ nuôi gắt lên từ phía ngoài.\n",
                      {"nhan_nuoi": [{"con": "Bé", "nguoi_nuoi": ["Lan"]}]})
        self.assertFalse([i for i in e if "nuôi" in i.message])

    def test_narration_ba_name_for_wife_of_father(self):
        e = self.errs("[BEAT:1]\n[SCENE:apartment_small]\n[DẪN] Tôi nhìn bà Nhàn rất lâu.\n")
        self.assertTrue(any("bà Nhàn" in i.message for i in e))
        e = self.errs("[BEAT:1]\n[SCENE:apartment_small]\n[DẪN] Tôi nhìn dì Nhàn rất lâu.\n")
        self.assertFalse([i for i in e if "Nhàn" in i.message])

    def test_new_person_in_sentence_not_kin(self):
        # Số 1 câu 747: "chị ấy" = người yêu của Tuấn vừa nêu trong câu, không phải dì Nhàn ở câu trước
        e = self.errs("[BEAT:1]\n[SCENE:apartment_small]\n[DẪN] Hôm ấy dì Nhàn bật khóc.\n"
                      "[DẪN] Người yêu của anh Tuấn quý tôi lắm, mà tôi thì đương nhiên cũng quý chị ấy.\n")
        self.assertFalse(e)


class Localize(unittest.TestCase):
    def test_adoption_needs_source_words(self):
        from titi.adapt.localize import ADOPT_WORDS
        self.assertTrue(ADOPT_WORDS.search("她是我的养母"))
        self.assertTrue(ADOPT_WORDS.search("他大度收养了我"))
        self.assertFalse(ADOPT_WORDS.search("是阿姨把我养大的"))                 # "nuôi lớn" không phải nhận nuôi


if __name__ == "__main__":
    unittest.main()
