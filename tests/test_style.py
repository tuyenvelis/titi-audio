"""Chọn gói thể loại từ motif (titi/adapt/genre.py). Phần benchmark phong cách đã cất ở legacy/style/."""
import unittest

from titi.adapt import genre as G


class TestPick(unittest.TestCase):
    def test_pick_real_config(self):
        self.assertEqual(G.pick(["trọng_sinh_báo_thù"])["genre"], "trong_sinh")
        self.assertEqual(G.pick(["công_sở_đấu_trí"])["genre"], "cong_so_bao_thu")
        self.assertEqual(G.pick(["mẹ chồng nàng dâu", "hào môn thân phận ẩn", "mẹ_chồng_độc_ác"])["genre"], "me_chong_nang_dau")
        self.assertEqual(G.pick("thật giả thiên kim")["genre"], "thien_kim_that_gia")
        self.assertEqual(G.pick(["tổng_tài_lạnh_lùng"])["genre"], "hao_mon")       # khớp theo từ khóa
        self.assertIsNone(G.pick(["huyền_huyễn_tu_tiên"]))
        self.assertIsNone(G.pick([]))
        p = G.pick(["trọng_sinh_báo_thù"])
        self.assertTrue(p["path"].replace("\\", "/").startswith("config/genres/"))


if __name__ == "__main__":
    unittest.main()
