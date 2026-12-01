"""titi/brand/mascot: mỗi biểu cảm ra RGBA 1024×1024, góc trong suốt, giữa đục, vẽ tất định."""
import unittest

from titi.brand import mascot as M


class TestMascot(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.imgs = {e: M.draw(e) for e in M.EXPRS}

    def test_eight_expressions(self):
        self.assertEqual(M.EXPRS, ["vui", "khoc", "gian", "soc", "nghi", "dac_thang", "so", "tim"])

    def test_rgba_transparent_corners_opaque_center(self):
        for e, im in self.imgs.items():
            self.assertEqual(im.mode, "RGBA", e)
            self.assertEqual(im.size, (1024, 1024), e)
            for xy in ((0, 0), (1023, 0), (5, 5), (1018, 6)):
                self.assertEqual(im.getpixel(xy)[3], 0, (e, xy))
            self.assertEqual(im.getpixel((512, 512))[3], 255, e)
            self.assertEqual(im.getpixel((512, 1023))[3], 255, e)   # cắt ngang thân ở mép dưới

    def test_deterministic(self):
        self.assertEqual(M.draw("gian").tobytes(), self.imgs["gian"].tobytes())

    def test_unknown_expression(self):
        with self.assertRaises(ValueError):
            M.draw("khong_co")


if __name__ == "__main__":
    unittest.main()
