"""Thumbnail mẫu kênh (titi/thumb.py, config/thumb.yaml, docs/THUMB.md): câu móc = tiêu đề, ngắt theo cụm, font đủ glyph,
chữ không đè hình, đo đọc được, phân tích LLM bị kiểm."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from PIL import Image

from titi import thumb as TH
from titi import config as C

T = TH.settings(C.load())
CARD = T["card"]


class Hook(unittest.TestCase):
    def test_hook_of_title(self):
        self.assertEqual(TH.hook_of("[Truyện Audio Full] Sống Lại Lần Hai, Tôi Không Nhịn Nữa Đâu | Ti Ti Audio Số 7"),
                         "SỐNG LẠI LẦN HAI, TÔI KHÔNG NHỊN NỮA ĐÂU")
        self.assertEqual(TH.hook_of("Mẹ chồng đuổi tôi | Ti Ti Audio · Bài tập"), "MẸ CHỒNG ĐUỔI TÔI")

    def test_font_has_vietnamese(self):
        vn = "ÀÁẢÃẠĂẰẮẲẴẶÂẦẤẨẪẬĐÈÉẺẼẸÊỀẾỂỄỆÌÍỈĨỊÒÓỎÕỌÔỒỐỔỖỘƠỜỚỞỠỢÙÚỦŨỤƯỪỨỬỮỰỲÝỶỸỴ"
        for f in (CARD["font"], CARD["ui_font"]):
            self.assertEqual(TH.font_missing(TH._wf(f), vn + vn.lower() + "·"), [], f)
        self.assertTrue(TH.font_missing(TH._wf(CARD["font"]), "漢"))

    def test_read_ratio(self):
        h = "SỐNG LẠI LẦN HAI, TÔI KHÔNG NHỊN NỮA ĐÂU"
        self.assertEqual(TH.read_ratio(h, "Sống lại lần hai,\ntôi không nhịn nữa đâu"), 1.0)
        self.assertLess(TH.read_ratio(h, "SONG LAI LAN HAI"), 0.2)   # mất dấu = đọc sai
        self.assertAlmostEqual(TH.read_ratio(h, "SỐNG LẠI ... NHỊN NỮA ĐÂU"), 5 / 9, places=3)


class Phrases(unittest.TestCase):
    def test_fallback_keeps_compounds(self):
        ph = TH.fallback_phrases("MẸ CHỒNG THIÊN VỊ EM DÂU, TÔI LIỀN CHO GIÚP VIỆC NGHỈ", T)
        self.assertIn("MẸ CHỒNG", ph)
        self.assertIn("EM DÂU,", ph)
        self.assertEqual(" ".join(ph), "MẸ CHỒNG THIÊN VỊ EM DÂU, TÔI LIỀN CHO GIÚP VIỆC NGHỈ")

    def test_validate_spec(self):
        hook = "MẸ CHỒNG ĐUỔI TÔI GIỮA ĐÊM"
        ok = {"phrases": ["MẸ CHỒNG", "ĐUỔI TÔI", "GIỮA ĐÊM"], "highlights": ["MẸ CHỒNG", "KHÔNG CÓ"], "accent": "red", "mascot": "gian"}
        s = TH.validate_spec(ok, hook, T)
        self.assertEqual(s["highlights"], ["MẸ CHỒNG"])            # từ khóa không có trong câu móc → bỏ
        with self.assertRaises(AssertionError):                   # ghép lại sai câu móc
            TH.validate_spec({**ok, "phrases": ["MẸ CHỒNG", "ĐUỔI TÔI"]}, hook, T)
        with self.assertRaises(AssertionError):                   # cắt đôi "MẸ CHỒNG"
            TH.validate_spec({**ok, "phrases": ["MẸ", "CHỒNG ĐUỔI TÔI", "GIỮA ĐÊM"]}, hook, T)
        self.assertEqual(TH.validate_spec({**ok, "mascot": "lạ", "accent": "tím"}, hook, T)["mascot"], T["spec"]["mascot_default"])

    def test_fit_breaks_only_between_phrases(self):
        ph = ["MẸ CHỒNG", "THIÊN VỊ", "EM DÂU,", "TÔI LIỀN", "CHO", "GIÚP VIỆC", "NGHỈ"]
        lay = TH.fit_text(ph, CARD["font"], 660, 420, CARD)
        self.assertTrue(3 <= len(lay["lines"]) <= 6)
        joined = [" ".join(ph[:i]) for i in range(len(ph) + 1)]
        acc = ""
        for line in lay["lines"][:-1]:
            acc = (acc + " " + line).strip()
            self.assertIn(acc, joined)                            # mỗi chỗ xuống dòng là ranh giới cụm
        self.assertLessEqual(max(lay["widths"]), 660)


class Compose(unittest.TestCase):
    def test_layout_text_left_image_right(self):
        hook = "SỐNG LẠI LẦN HAI, TÔI KHÔNG NHỊN NỮA ĐÂU"
        spec = {"phrases": ["SỐNG LẠI", "LẦN HAI,", "TÔI", "KHÔNG", "NHỊN NỮA", "ĐÂU"], "highlights": ["SỐNG LẠI"], "accent": "red"}
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "t.png"
            panel = Image.new("RGB", (600, 720), (30, 90, 160))
            meta = TH.compose(panel, hook, spec, "Ti Ti Audio · Số 7", CARD, out, seed=3)
            im = Image.open(out)
            self.assertEqual(im.size, (1280, 720))
            self.assertTrue(all(r[2] <= meta["image_x"] for r in meta["rows"]))   # chữ không đè hình
            self.assertGreaterEqual(meta["size"], CARD["size_min"])
            self.assertEqual(im.getpixel((1200, 360)), (30, 90, 160))           # bên phải là hình
            with mock.patch("titi.llm.see") as see:
                r = TH.check(C.load(), out, hook, meta, T, use_llm=False)
            see.assert_not_called()
            self.assertTrue(r["pass"], r)
            self.assertTrue((Path(d) / "t_168x94.png").exists())

    def test_check_flags_unreadable(self):
        hook = "MẸ CHỒNG ĐUỔI TÔI GIỮA ĐÊM"
        spec = {"phrases": ["MẸ CHỒNG", "ĐUỔI TÔI", "GIỮA ĐÊM"], "highlights": ["MẸ CHỒNG"], "accent": "green"}
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "t.png"
            meta = TH.compose(Image.new("RGB", (600, 720), (200, 200, 200)), hook, spec, "Ti Ti Audio · Số 1", CARD, out)
            with mock.patch("titi.llm.see", side_effect=["MẸ CHỒNG ĐUỔI TÔI GIỮA ĐÊM", "MẸ CHỒNG"]):
                r = TH.check(C.load(), out, hook, meta, T)
            self.assertFalse(r["pass"])
            self.assertTrue(any("168x94" in e for e in r["errors"]))

    def test_shorten(self):
        self.assertEqual(TH.shorten("SỐNG LẠI ĐÊM TIỆC ĐÒI VÒNG VÀNG, PHẢN ĐÒN SẾP"), "SỐNG LẠI ĐÊM TIỆC ĐÒI VÒNG VÀNG")
        self.assertIsNone(TH.shorten("MẸ CHỒNG ĐUỔI TÔI"))


class Spec(unittest.TestCase):
    def test_llm_failure_falls_back(self):
        st = mock.MagicMock()
        with tempfile.TemporaryDirectory() as d:
            st.p.side_effect = lambda *a: Path(d, *a)
            Path(d, "upload").mkdir()
            json.dump({"logline": "x"}, open(Path(d, "upload", "x.json"), "w"))
            with mock.patch("titi.llm.complete_json", side_effect=RuntimeError("hết hạn mức")):
                s = TH.card_spec(C.load(), st, "MẸ CHỒNG ĐUỔI TÔI GIỮA ĐÊM", T)
            self.assertEqual(s["source"], "fallback")
            self.assertIn("MẸ CHỒNG", s["phrases"])
            self.assertIn("MẸ CHỒNG", s["highlights"])


if __name__ == "__main__":
    unittest.main()
