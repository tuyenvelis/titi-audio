"""Chủ kênh 18/12/2026: địa danh không gò bó, thứ trong nhà vào vai nhân vật (tên không là số), đọc tiền đơn vị lồng nhau,
lời nhắc bước kế theo verdict thật."""
import random
import tempfile
import unittest
from pathlib import Path

from titi.adapt.hard import money_in_table, strange_names
from titi.adapt.localize import pick_name
from titi.money import find_amounts, words_to_amount
from titi.write.outline import cap_runs, outline_places, thu_of


class Money(unittest.TestCase):
    def test_bigger_unit_after_smaller_multiplies(self):
        for t, v in (("một ngàn hai trăm bốn mươi tỷ", 1_240_000_000_000), ("hai nghìn tỷ", 2_000_000_000_000),
                     ("một tỷ bảy trăm triệu", 1_700_000_000), ("hai tỷ ba", 2_300_000_000), ("hai tỷ rưỡi", 2_500_000_000),
                     ("nửa tỷ", 500_000_000), ("ba trăm năm mươi nghìn", 350_000), ("một triệu hai trăm", 1_200_000),
                     ("một tỷ hai trăm năm mươi triệu ba trăm nghìn", 1_250_300_000), ("mười tám tỷ", 18_000_000_000)):
            self.assertEqual(words_to_amount(t), v, t)

    def test_revenue_line_matches_table(self):
        s = "Năm hai không hai lăm, doanh thu là một ngàn hai trăm bốn mươi tỷ."
        self.assertEqual(find_amounts(s), [("một ngàn hai trăm bốn mươi tỷ", 1_240_000_000_000)])
        self.assertEqual(money_in_table([(1, "[NAM:Vũ|bình_thường] " + s)], {"money": [{"vnd": 1_240_000_000_000}]}), [])


class Places(unittest.TestCase):
    def test_familiar_places_and_ordinals_pass_chinese_name_caught(self):
        L = [(1, "[DẪN] Tôi lớn lên ở miền Tây, nhà ở Cái Bè, lên Chợ Lớn gặp chú Ba với anh Hai, rồi về Mỹ Tho."),
             (2, "[DẪN] Nghe nói cô Út dọn lên Đà Lạt, còn dì Tư ở Gò Vấp."),
             (3, "[DẪN] Tôi gặp Trương Vĩ ở quán.")]
        F = strange_names(L, {})
        self.assertEqual([(f["line"], f["msg"].split("'")[1]) for f in F], [(3, "Trương"), (3, "Vĩ")])

    def test_outline_places_go_to_table(self):
        O = {"setting_city": "Quận 5 (Chợ Lớn), TP.HCM",
             "scenes": [{"n": 1, "place": "vườn sầu riêng ở Cái Bè, Tiền Giang", "summary": "Hà chở hàng lên Xóm Củi."}],
             "truth": [{"what": "Bà ra chợ Bình Tây mua đồ, ghé tiệm ở Hẻm Ba Bông."}],
             "schemes": [{"root": "Mượn Kinh Châu", "move": "mượn tiếng"}]}
        vn = [p["vn"] for p in outline_places(O)]
        for x in ("Quận 5 (Chợ Lớn), TP.HCM", "Xóm Củi", "Hẻm Ba Bông"):
            self.assertIn(x, vn)
        self.assertNotIn("Kinh Châu", " ".join(vn))                 # điển Tam Quốc của mưu không thành địa danh
        F = strange_names([(1, "[DẪN] Chiều đó tôi chạy xuống Xóm Củi, rồi vô Hẻm Ba Bông.")], {"places": outline_places(O)})
        self.assertEqual(F, [])

    def test_cap_runs_skips_sentence_start(self):
        self.assertEqual(cap_runs("Hà về Cái Bè, Tiền Giang. Sau đó ở Quận 5 gặp Phát Lộc."),
                         ["Cái Bè", "Tiền Giang", "Quận", "Phát Lộc"])


class Ordinals(unittest.TestCase):
    def test_thu_from_field_or_role(self):
        self.assertEqual(thu_of({"thu": "ba"}), "Ba")
        self.assertEqual(thu_of({"role_vn": "chú Ba, em ruột p2"}), "Ba")
        self.assertEqual(thu_of({"role_vn": "anh Hai ruột của p1"}), "Hai")
        self.assertEqual(thu_of({"role_vn": "con thứ Tư của p2"}), "Tư")
        self.assertEqual(thu_of({"role_vn": "thím Ba, vợ p6"}), "")      # thứ theo nhà chồng không phải thứ của người đó
        self.assertEqual(thu_of({"role_vn": "công chứng viên"}), "")

    def test_given_name_never_a_number(self):
        nums = {"một", "hai", "ba", "bốn", "tư", "năm", "lăm", "sáu", "bảy", "tám", "chín", "mười", "út", "cả", "mốt"}
        rng = random.Random(7)
        for g in ("nam", "nữ"):
            for age in (8, 25, 40, 60, 80):
                for region in ("nam", "bac"):
                    taken: set = set()
                    for _ in range(25):
                        _, _, given = pick_name(g, age, region, rng, taken, set(), set())
                        taken.add(given)
                        self.assertFalse(set(given.lower().split()) & nums, given)


class NextStep(unittest.TestCase):
    def test_message_follows_verdict(self):
        from titi.cli import next_step

        class St:
            ref = "p6"

            def __init__(self, d):
                self.d = Path(d)

            def p(self, *a):
                return self.d.joinpath(*a)
        with tempfile.TemporaryDirectory() as d:
            st = St(d)
            (st.d / "write").mkdir()
            self.assertIn("dừng ở DUYỆT 1", next_step(st, {"stage": "G2", "pass": True}))
            g2 = next_step(st, {"stage": "G2", "pass": False})
            self.assertIn("CHƯA tới DUYỆT 1", g2)
            self.assertIn("report.md", g2)
            g0 = next_step(st, {"stage": "G0", "pass": False})
            self.assertIn("chưa có kịch bản", g0)
            self.assertIn("outline_check.md", g0)
            self.assertNotIn("script.txt", g0)




class MoreFalsePositives(unittest.TestCase):
    def test_chuc_and_unaccented_names(self):
        self.assertEqual(find_amounts("Số tiền: hai triệu năm trăm năm chục ngàn. Tên"), [("hai triệu năm trăm năm chục ngàn", 2_550_000)])
        self.assertEqual(words_to_amount("ba chục triệu"), 30_000_000)
        self.assertEqual(strange_names([(1, "[DẪN] Tên người nhận: Nguyen Khanh Ngan.")], {"persons": [{"name": "Nguyễn Khánh Ngân"}]}), [])
        self.assertTrue(strange_names([(1, "[DẪN] Tên người nhận: Zhang Wei.")], {"persons": [{"name": "Nguyễn Khánh Ngân"}]}))


if __name__ == "__main__":
    unittest.main()
