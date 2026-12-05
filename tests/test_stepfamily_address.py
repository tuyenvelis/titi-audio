"""Xưng hô mẹ kế – con riêng theo CÂY (không thêm cặp "cô/cháu" ngoài gia đình), lời dẫn ngôi thứ nhất nhắc họ hàng bằng đúng danh
xưng, trẻ con đối đầu xưng "mày/tao" (Số 1, 05/12/2026: dì Nhàn bị gọi lẫn dì/cô/bà, Thư lúc "con" lúc "cháu"). Không gọi LLM."""
import unittest

from titi import config as C
from titi.adapt.localize import address_problems
from titi.kinship import Family
from titi.lint import lint
from titi.script import parse

CFG = C.load()


def bible(ties=None) -> dict:
    chars = [("Thư", "nữ", 27), ("ông_Khải", "nam", 58), ("Tâm", "nữ", 47), ("bà_Nhàn", "nữ", 57), ("Nhân", "nam", 28),
             ("bà_Hoa", "nữ", 58)]
    return {"characters": [{"key": k, "name": k, "gender": g, "age": a, "role": "", "role_short": ""} for k, g, a in chars],
            "family": {"vung": "bac", "goi_bo_me": "bố/mẹ", "goc_nhin": "ngôi thứ nhất:Thư",
                       "persons": [{"key": "Thư", "ho_ten": "Phạm Thu Thư", "gioi": "nữ", "tuoi": 27},
                                   {"key": "ông_Khải", "ho_ten": "Phạm Văn Khải", "gioi": "nam", "tuoi": 58},
                                   {"key": "Tâm", "ho_ten": "Đinh Thị Tâm", "gioi": "nữ", "tuoi": 47},
                                   {"key": "bà_Nhàn", "ho_ten": "Phan Thị Nhàn", "gioi": "nữ", "tuoi": 57},
                                   {"key": "Nhân", "ho_ten": "Trần Quốc Nhân", "gioi": "nam", "tuoi": 28},
                                   {"key": "bà_Hoa", "ho_ten": "Huỳnh Thị Hoa", "gioi": "nữ", "tuoi": 58}],
                       "parents": [{"con": "Thư", "bo": "ông_Khải", "me": "Tâm"}, {"con": "Nhân", "me": "bà_Hoa"}],
                       "marriages": [{"chong": "ông_Khải", "vo": "bà_Nhàn", "ly_do": ""}],
                       "ties": ties if ties is not None else [{"a": "Thư", "b": "Nhân", "quan_he": ["đối_đầu"], "tre_con": True},
                                                              {"a": "Thư", "b": "bà_Hoa", "quan_he": ["lạ"]}]}}


def errs(text: str, b: dict) -> list:
    return [i for i in lint(parse(text), CFG, b, index=1).errors if i.rule in ("xưng_hô", "danh_xưng")]


HEAD = "[BEAT:1]\n[SCENE:apartment_small]\n"


class StepFamily(unittest.TestCase):
    def test_tree_gives_di_con(self):
        F = Family.from_bible(bible())
        r = F.relation("Thư", "bà_Nhàn")
        self.assertEqual((r.address, r.self_term), ("dì", "con"))
        self.assertEqual(F.relation("bà_Nhàn", "Thư").address, "con")

    def test_stepmother_calling_chau_blocked(self):
        t = HEAD + "[NỮ:bà_Nhàn|lạnh_lùng @Thư] Cháu cũng ngốc, không biết đường mà kêu cứu à?\n"
        self.assertTrue(any("cháu" in i.message.lower() for i in errs(t, bible())))
        ok = HEAD + "[NỮ:bà_Nhàn|lạnh_lùng @Thư] Con cũng ngốc, không biết đường mà kêu cứu à?\n"
        self.assertFalse(errs(ok, bible()))

    def test_stepchild_self_chau_blocked(self):
        t = HEAD + "[NỮ:Thư|bình_thường @bà_Nhàn] Dạ, cháu biết rồi ạ.\n"
        self.assertTrue(errs(t, bible()))

    def test_narration_co_for_stepmother_blocked(self):
        t = (HEAD + "[NỮ:bà_Nhàn|lạnh_lùng @Thư] Con ở đây đến năm mười tám tuổi thôi.\n"
             "[DẪN] Cô nhìn tôi, giọng đều đều.\n")
        e = errs(t, bible())
        self.assertTrue(any("bà_Nhàn" in i.message and "\"dì\"" in i.message for i in e))

    def test_narration_di_or_ba_ok(self):
        for w in ("Dì", "Bà"):
            t = (HEAD + "[NỮ:bà_Nhàn|lạnh_lùng @Thư] Con ở đây đến năm mười tám tuổi thôi.\n"
                 f"[DẪN] {w} nhìn tôi, giọng đều đều.\n")
            self.assertFalse(errs(t, bible()), w)

    def test_narration_ong_for_father_ok(self):
        t = (HEAD + "[NAM:ông_Khải|bình_thường @Thư] Ăn đi con.\n"
             "[DẪN] Ông gắp lia lịa vào bát tôi.\n")
        self.assertFalse(errs(t, bible()))


class KidsRivals(unittest.TestCase):
    def test_kid_rivals_may_tao(self):
        F = Family.from_bible(bible())
        a = F.address("Nhân", "Thư")
        self.assertEqual((a["calls"], a["self"]), (["mày"], ["tao"]))

    def test_adult_style_blocked_between_kids(self):
        t = HEAD + "[NAM:Nhân|mỉa_mai @Thư] Không thì làm sao cô vào nổi cái trường này?\n"
        self.assertTrue(errs(t, bible()))
        ok = HEAD + "[NAM:Nhân|mỉa_mai @Thư] Không thì làm sao mày vào nổi cái trường này?\n"
        self.assertFalse(errs(ok, bible()))

    def test_adults_rivals_unchanged(self):
        F = Family.from_bible(bible([{"a": "Thư", "b": "Nhân", "quan_he": ["đối_đầu"]}]))
        self.assertIn("tôi", F.address("Nhân", "Thư")["self"])

    def test_may_tao_pair_symmetric(self):
        rows = [{"a": "Thư", "b": "Nhân", "a_goi_b": "mày", "a_xung": "tao"},
                {"a": "Nhân", "b": "Thư", "a_goi_b": "mày", "a_xung": "tao"}]
        self.assertEqual(address_problems(rows), [])


class UsedNames(unittest.TestCase):
    def test_own_names_not_avoided(self):
        import json
        import tempfile
        from pathlib import Path
        from unittest import mock
        from titi.adapt import localize as Lz
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "used_names.json"
            p.write_text(json.dumps({"names": ["Phạm Thu Thư", "Lê Văn A"], "by_story": {"001-x": ["Phạm Thu Thư"]}}), encoding="utf-8")
            with mock.patch.object(Lz, "_used_names_path", return_value=p):
                self.assertEqual(Lz.used_names("001-x"), {"Lê Văn A"})
                self.assertEqual(Lz.used_names("002-y", {"Lê Văn A"}), {"Phạm Thu Thư"})
                Lz.record_used_names({"persons": [{"name": "Trần B"}]}, "002-y")
                self.assertEqual(json.loads(p.read_text(encoding="utf-8"))["by_story"]["002-y"], ["Trần B"])


if __name__ == "__main__":
    unittest.main()
