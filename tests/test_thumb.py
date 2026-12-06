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
        ok = {"phrases": ["MẸ CHỒNG", "ĐUỔI TÔI", "GIỮA ĐÊM"], "highlights": ["MẸ CHỒNG", "KHÔNG CÓ"], "mascot": "gian"}
        s = TH.validate_spec(ok, hook, T)
        self.assertEqual(s["highlights"], ["MẸ CHỒNG"])            # từ khóa không có trong câu móc → bỏ
        self.assertEqual(s["accent"], "red")
        with self.assertRaises(AssertionError):                   # ghép lại sai câu móc
            TH.validate_spec({**ok, "phrases": ["MẸ CHỒNG", "ĐUỔI TÔI"]}, hook, T)
        with self.assertRaises(AssertionError):                   # cắt đôi "MẸ CHỒNG"
            TH.validate_spec({**ok, "phrases": ["MẸ", "CHỒNG ĐUỔI TÔI", "GIỮA ĐÊM"]}, hook, T)
        self.assertEqual(TH.validate_spec({**ok, "mascot": "lạ"}, hook, T)["mascot"], T["spec"]["mascot_default"])
        three = {**ok, "highlights": ["MẸ CHỒNG", "ĐUỔI TÔI", "GIỮA ĐÊM"]}
        self.assertEqual(len(TH.validate_spec(three, hook, T)["highlights"]), T["spec"]["max_highlights"])

    def test_negation_stays_with_phrase(self):
        hook = "SỐNG LẠI LẦN HAI, TÔI KHÔNG NHỊN NỮA ĐÂU"
        self.assertEqual(TH.extend_modifiers(hook, "NHỊN NỮA", T), "KHÔNG NHỊN NỮA")
        self.assertTrue(TH.highlight_problems(hook, ["NHỊN NỮA"], T))          # phủ định đứng trước không được tô → chặn
        self.assertEqual(TH.highlight_problems(hook, ["KHÔNG NHỊN NỮA"], T), [])
        s = TH.validate_spec({"phrases": ["SỐNG LẠI", "LẦN HAI,", "TÔI", "KHÔNG NHỊN NỮA", "ĐÂU"],
                              "highlights": ["SỐNG LẠI", "NHỊN NỮA"]}, hook, T)
        self.assertEqual(s["highlights"], ["SỐNG LẠI", "KHÔNG NHỊN NỮA"])

    def test_fit_breaks_only_between_phrases(self):
        ph = ["MẸ CHỒNG", "THIÊN VỊ", "EM DÂU,", "TÔI LIỀN", "CHO", "GIÚP VIỆC", "NGHỈ"]
        lay = TH.fit_try(ph, CARD["font"], 660, 420, CARD, sizes=(260, 60), lines=(3, 6), min_words=2)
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
            self.assertEqual(meta["badge"], "FULL")
            self.assertTrue(r["tests"]["full_va_nhan"]["ok"])
            self.assertTrue((Path(d) / "t_168x94.png").exists())

    def test_check_flags_unreadable(self):
        hook = "MẸ CHỒNG ĐUỔI TÔI GIỮA ĐÊM"
        spec = {"phrases": ["MẸ CHỒNG", "ĐUỔI TÔI", "GIỮA ĐÊM"], "highlights": ["MẸ CHỒNG"], "accent": "green"}
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "t.png"
            meta = TH.compose(Image.new("RGB", (600, 720), (200, 200, 200)), hook, spec, "Ti Ti Audio · Số 1", CARD, out)
            with mock.patch("titi.llm.see", side_effect=["MẸ CHỒNG ĐUỔI TÔI GIỮA ĐÊM", "MẸ CHỒNG", "MẸ CHỒNG"]),                     mock.patch("titi.thumb.red_only", return_value={"ok": True, "why": ""}):
                r = TH.check(C.load(), out, hook, meta, T)
            self.assertTrue(r["pass"])                                  # 168×94 nhiễu: chỉ cảnh báo (chủ kênh 05/12/2026)
            self.assertFalse(r["tests"]["doc_168x94"]["ok"])
            self.assertTrue(r["tests"]["doc_320x180"]["ok"])
            self.assertEqual(r["read"]["168x94"]["tries"], 2)       # trượt → đọc lại một lần, vẫn trượt

    def test_no_single_word_line(self):
        ph = ["SỐNG LẠI", "LẦN HAI,", "TÔI", "KHÔNG NHỊN NỮA", "ĐÂU"]
        lay = TH.fit_try(ph, CARD["font"], 640, 460, CARD, sizes=(260, 60), lines=(3, 6), min_words=2)
        self.assertTrue(all(len(x.split()) >= 2 for x in lay["lines"]), lay["lines"])


class ShortCover(unittest.TestCase):
    """Bìa Short 9:16 cùng mẫu thumbnail (chủ kênh 03/12/2026): giấy trên – linh vật dưới, không nhãn PHẦN k, chữ = tiêu đề Short; xuống dòng ở
    ranh giới mệnh đề (sau dấu phẩy) dù phải co chữ chút."""
    def test_clause_break_preferred(self):
        lay = TH.fit_try(["BÀ NỘI ĐUỔI,", "BỐ", "MUỐN BỎ CON"], CARD["font"], 952, 900, CARD, sizes=(230, 60), lines=(2, 5), min_words=2)
        self.assertEqual(lay["lines"], ["BÀ NỘI ĐUỔI,", "BỐ MUỐN BỎ CON"])

    def test_vertical_cover(self):
        V = {**CARD, **T["short_cover"], "pill": {**CARD["pill"], **T["short_cover"]["pill"]}}
        hook = "BÀ NỘI ĐUỔI, BỐ MUỐN BỎ CON"
        spec = {"phrases": ["BÀ NỘI ĐUỔI,", "BỐ", "MUỐN BỎ CON"], "highlights": ["BỎ CON"], "accent": "red"}
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "c.png"
            meta = TH.compose_cover(lambda w, h: Image.new("RGB", (w, h), (30, 90, 160)), hook, spec, "Ti Ti Audio · Số 7",
                                    V, out, seed=3)
            im = Image.open(out)
            self.assertEqual(im.size, (1080, 1920))
            self.assertEqual(im.getpixel((540, 1880)), (30, 90, 160))          # phía dưới là hình
            self.assertTrue(all(r[3] < 1920 * meta["paper_frac"] for r in meta["rows"]))   # chữ nằm trên mép xé
            self.assertTrue(all(r[1] >= V["safe_top"] for r in meta["rows"]))   # lưới Shorts cắt đầu khung: chữ dưới vùng an toàn
            self.assertEqual(meta["lines"], ["BÀ NỘI ĐUỔI,", "BỐ MUỐN BỎ CON"])
            self.assertNotIn("badge", meta)                                     # mỗi Short một video độc lập, không "PHẦN k"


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


class RedAutofixWhenWarnOnly(unittest.TestCase):
    def test_red_fail_still_autofixes(self):
        """p001: chữ đỏ ghép lại đảo chủ thể — phép thử chỉ cảnh báo nhưng vẫn tự bớt cụm đỏ."""
        hook = "MẸ CHỒNG ĐUỔI TÔI GIỮA ĐÊM"
        spec = {"phrases": ["MẸ CHỒNG", "ĐUỔI TÔI", "GIỮA ĐÊM"], "highlights": ["MẸ CHỒNG", "GIỮA ĐÊM"], "accent": "red", "mascot": "soc"}
        st = mock.MagicMock()
        st.practice = True
        with tempfile.TemporaryDirectory() as d,                 mock.patch.object(TH, "card_spec", return_value=spec),                 mock.patch("titi.llm.see", return_value=hook),                 mock.patch.object(TH, "red_only", side_effect=lambda c, h, hl, K: {"ok": hl == ["MẸ CHỒNG"], "why": "x"}):
            _, meta, chk, _ = TH._card(None, st, hook, T, CARD, lambda sp: (Image.new("RGB", (600, 720), (200, 200, 200)), {"model": "m"}),
                                       Path(d) / "t.png", 1, None, True, Path(d) / "s.json")
        self.assertEqual(meta["highlights"], ["MẸ CHỒNG"])
        self.assertTrue(chk["tests"]["chi_doc_chu_do"]["ok"])


if __name__ == "__main__":
    unittest.main()


class EpisodeBadge(__import__("unittest").TestCase):
    def test_episode_badge_and_auto_fit(self):
        """Huy hiệu "TẬP k" cạnh FULL; câu không vừa ở sàn 72 px của bản cũ giờ tự co giãn, không lỗi."""
        import tempfile
        from pathlib import Path as P_

        from PIL import Image as I_
        from titi import thumb
        ph = ["KIẾP TRƯỚC", "ĐI TÙ", "THAY NGƯỜI THƯƠNG,", "NÀNG LẠI", "LẤY CẬU ẤM,", "TRỌNG SINH", "VÌ MÌNH"]
        self.assertIsNone(thumb.fit_try(ph, CARD["font"], 589, 416, CARD, sizes=(260, 72), lines=(3, 5), min_words=2))
        lay = thumb.plan_layout(ph, CARD, lambda fr: (int(1280 * fr) - 102, 416))
        self.assertGreaterEqual(lay["size"], lay["read_floor"])
        hook = "MẸ CHỒNG ĐUỔI TÔI GIỮA ĐÊM"
        spec = {"phrases": ["MẸ CHỒNG", "ĐUỔI TÔI", "GIỮA ĐÊM"], "highlights": ["MẸ CHỒNG"], "accent": "red"}
        with tempfile.TemporaryDirectory() as d:
            meta = thumb.compose(I_.new("RGB", (600, 720), (200, 200, 200)), hook, spec, "Ti Ti Audio · Số 0", CARD,
                                 P_(d) / "t.png", episode=2)
        self.assertEqual(meta["episode_badge"], "TẬP 2")


class ReadRule(unittest.TestCase):
    """Chủ kênh 05/12/2026: 168×94 cho sai DẤU ≤ 1 từ (đúng mặt chữ), 320×180 vẫn đúng cả dấu; đọc lại một lần khi trượt."""
    H = "MỖI THÁNG CHĂM VỢ THỰC VẬT, ĐÃ TỈNH TỪ LÂU"

    def test_score_tone_vs_letters(self):
        s = TH.read_score(self.H, "MỖI THÁNG CHĂM VỢ THỰC VẬT, ĐÃ TÌNH TỪ LÂU")
        self.assertEqual((s["base"], s["tone_errors"]), (1.0, 1))
        self.assertTrue(TH.read_ok(s, {"tone_errors_max": 1}, 1.0))
        self.assertFalse(TH.read_ok(s, {}, 1.0))                                      # 320×180: phải đúng cả dấu
        s2 = TH.read_score(self.H, "MỖI THÁNG CHẤM VỢ THỰC VẬT, ĐÃ TÌNH TỪ LÂU")      # 2 từ sai dấu
        self.assertFalse(TH.read_ok(s2, {"tone_errors_max": 1}, 1.0))
        s3 = TH.read_score(self.H, "MỖI THÁNG CHĂM VỢ THỰC VẬT, ĐÃ TÌM TỪ LÂU")        # sai mặt chữ → trượt
        self.assertLess(s3["base"], 1.0)
        self.assertFalse(TH.read_ok(s3, {"tone_errors_max": 1}, 1.0))
        self.assertEqual(TH.read_score("ĐÒI", "DÒI")["tone_errors"], 1)               # Đ → D tính là sai dấu

    def test_second_read_when_first_fails(self):
        reads = iter(["MỖI THÁNG CHẤM VỢ THỰC VẬT, ĐÃ TÌNH TỪ LÂU", self.H])
        K = {**T["check"], "read_tries": 2}
        with tempfile.TemporaryDirectory() as d:
            png = Path(d) / "t.png"
            Image.new("RGB", (1280, 720), (240, 240, 240)).save(png)
            meta = {"rows": [], "image_x": 9999, "badge": "FULL", "pill": "x", "highlights": [], "lines": [self.H]}
            with mock.patch("titi.llm.see", side_effect=lambda *a, **k: next(reads)), \
                    mock.patch.object(TH, "red_only", return_value={"ok": True}):
                r = TH.check(None, png, self.H, meta, {**T, "check": {**K, "sizes": [[168, 94]]}})
        self.assertTrue(r["tests"]["doc_168x94"]["ok"])
        self.assertEqual(r["read"]["168x94"]["tries"], 2)


class WarnOnly(unittest.TestCase):
    def test_noisy_checks_warn_not_block(self):
        """Chủ kênh 05/12/2026: đọc 168×94 trượt → cảnh báo; 320×180 trượt và chữ đỏ nói sai vẫn chặn."""
        H = "MẸ CHỒNG ĐUỔI TÔI GIỮA ĐÊM"
        with tempfile.TemporaryDirectory() as d:
            png = Path(d) / "t.png"
            Image.new("RGB", (1280, 720), (240, 240, 240)).save(png)
            meta = {"rows": [], "image_x": 9999, "badge": "FULL", "pill": "x", "highlights": [], "lines": [H]}
            K = {**T["check"], "read_tries": 1}
            with mock.patch("titi.llm.see", side_effect=[H, "MẸ CHỒNG"]), mock.patch.object(TH, "red_only", return_value={"ok": True}):
                r = TH.check(None, png, H, meta, {**T, "check": K})
            self.assertTrue(r["pass"], r["errors"])
            self.assertFalse(r["tests"]["doc_168x94"]["ok"])
            self.assertEqual(len(r["warnings"]), 1)
            with mock.patch("titi.llm.see", side_effect=[H, H]), mock.patch.object(TH, "red_only", return_value={"ok": False, "why": "đổi chủ thể"}):
                r = TH.check(None, png, H, meta, {**T, "check": K})
            self.assertFalse(r["pass"])                                   # chữ đỏ nói sai → chặn
            with mock.patch("titi.llm.see", side_effect=["MẸ CHỒNG", H]), mock.patch.object(TH, "red_only", return_value={"ok": True}):
                r = TH.check(None, png, H, meta, {**T, "check": K})
            self.assertFalse(r["pass"])


class HighlightNotSplit(unittest.TestCase):
    """p005: model chia "CHĂM VỢ" | "THỰC VẬT," trong khi tô đỏ "VỢ THỰC VẬT," → xuống dòng cắt đôi cụm đỏ. Code gộp cụm."""
    PH = ["MỖI THÁNG", "NHẬN LƯƠNG KHỦNG", "CHĂM VỢ", "THỰC VẬT,", "TIẾNG LÒNG", "CÔ ẤY BẢO:", "ĐÃ TỈNH", "TỪ LÂU"]
    HL = ["VỢ THỰC VẬT,", "ĐÃ TỈNH TỪ LÂU"]

    def test_keep_highlights_merges_units(self):
        self.assertEqual(TH.keep_highlights(self.PH, self.HL),
                         ["MỖI THÁNG", "NHẬN LƯƠNG KHỦNG", "CHĂM VỢ THỰC VẬT,", "TIẾNG LÒNG", "CÔ ẤY BẢO:", "ĐÃ TỈNH TỪ LÂU"])
        self.assertEqual(TH.keep_highlights(["A", "B", "C"], []), ["A", "B", "C"])
        self.assertEqual(TH.keep_highlights("CHO VỢ THỰC VẬT, CHỒNG".split(), ["VỢ THỰC VẬT,"]), ["CHO", "VỢ THỰC VẬT,", "CHỒNG"])

    def test_layout_never_breaks_inside_highlight(self):
        for w in (560, 700, 900):
            lay = TH.plan_layout(self.PH, CARD, lambda fr, w=w: (w, 420), self.HL)
            for h in self.HL:
                self.assertTrue(any(h in ln for ln in lay["lines"]), (w, lay["lines"]))


class MainThumbQA(unittest.TestCase):
    """QA chặn khi ảnh chính upload/thumbnail.png là gói A/B trượt kiểm (chủ kênh 03/12/2026 sau p004)."""

    def _story(self, d: Path):
        return type("St", (), {"p": lambda self, *a: d.joinpath(*a)})()

    def test_main_is_failed_pack_blocks(self):
        from titi.qa import main_thumb_failed
        with tempfile.TemporaryDirectory() as t:
            d = Path(t)
            for n, body in ((1, b"A"), (2, b"B")):
                (d / "upload" / "ab" / f"goi_{n}").mkdir(parents=True)
                (d / "upload" / "ab" / f"goi_{n}" / "thumbnail.png").write_bytes(body)
            packs = [{"pack": 1, "file": "ab/goi_1/thumbnail.png", "check": {"pass": False, "errors": ["chi_doc_chu_do: sai chủ thể"]}},
                     {"pack": 2, "file": "ab/goi_2/thumbnail.png", "check": {"pass": True, "errors": []}}]
            (d / "upload" / "thumbnails.json").write_text(json.dumps(packs), encoding="utf-8")
            st = self._story(d)
            (d / "upload" / "thumbnail.png").write_bytes(b"A")
            msg = main_thumb_failed(st)
            self.assertIn("gói 1", msg)
            self.assertIn("ab/goi_2/thumbnail.png", msg)
            (d / "upload" / "thumbnail.png").write_bytes(b"B")
            self.assertEqual(main_thumb_failed(st), "")
            (d / "upload" / "thumbnail.png").write_bytes(b"tay")       # chủ kênh tự thay ảnh ngoài gói → không xét
            self.assertEqual(main_thumb_failed(st), "")

    def test_qa_outdated_when_main_thumb_replaced(self):
        """titi run chạy lại qa khi ảnh chính đổi sau lần qa trước; qa cũ chưa ghi mã băm → không xét."""
        from titi.qa import outdated, thumb_sha
        with tempfile.TemporaryDirectory() as t:
            d = Path(t)
            (d / "upload").mkdir()
            (d / "upload" / "thumbnail.png").write_bytes(b"A")
            St = type("St", (), {"p": lambda self, *a: d.joinpath(*a),
                                 "done": lambda self, s: (self.state["steps"].get(s) or {}).get("status") == "done"})
            st = St()
            st.state = {"steps": {"qa": {"status": "done"}}}
            self.assertEqual(outdated(st), "")                           # qa cũ không có mã băm
            st.state["steps"]["qa"]["thumb_sha"] = thumb_sha(st)
            self.assertEqual(outdated(st), "")
            (d / "upload" / "thumbnail.png").write_bytes(b"B")           # chép gói khác vào ảnh chính
            self.assertIn("đã đổi", outdated(st))
            st.state["steps"]["qa"]["status"] = "stale"
            self.assertEqual(outdated(st), "")

    def test_qa_outdated_when_product_step_reruns(self):
        """Chủ kênh 05/12/2026: dựng lại Shorts (bìa) sau qa → titi run chạy lại qa, duyệt 2 theo qa mới."""
        from titi.qa import outdated, thumb_sha
        with tempfile.TemporaryDirectory() as t:
            d = Path(t)
            St = type("St", (), {"p": lambda self, *a: d.joinpath(*a),
                                 "done": lambda self, s: (self.state["steps"].get(s) or {}).get("status") == "done"})
            st = St()
            st.state = {"steps": {"shorts": {"status": "done", "at": "2026-12-05T09:10:00"},
                                  "qa": {"status": "done", "at": "2026-12-05T09:14:41"}}}
            st.state["steps"]["qa"]["thumb_sha"] = thumb_sha(st)
            self.assertEqual(outdated(st), "")
            st.state["steps"]["shorts"]["at"] = "2026-12-05T09:18:31"
            self.assertIn("shorts", outdated(st))


class RedRepick(unittest.TestCase):
    def test_repick_when_subsets_fail(self):
        """p001: bớt cụm vẫn trượt (thiếu chủ thể) → model chọn lại cụm nguyên văn, chấm lại đạt thì dùng."""
        hook = "MẸ CHỈ HỎI CON TRAI ĐÂU RỒI TÁT THẲNG MẶT NÀNG"
        spec = {"highlights": ["CON TRAI", "TÁT THẲNG MẶT NÀNG"]}
        chk = {"tests": {"chi_doc_chu_do": {"ok": False, "why": "đảo chủ thể"}}}
        with mock.patch.object(TH, "red_only", side_effect=lambda c, h, hl, K: {"ok": hl == ["MẸ", "TÁT THẲNG MẶT NÀNG"]}),                 mock.patch("titi.adapt.common._complete", return_value='{"highlights": ["mẹ", "tát thẳng mặt nàng", "KHÔNG CÓ"]}'):
            sp, _, fixed = TH.autofix_layout(None, hook, spec, CARD, chk, T)
        self.assertEqual(sp["highlights"], ["MẸ", "TÁT THẲNG MẶT NÀNG"])
        self.assertTrue(fixed and "chọn lại" in fixed[-1])
