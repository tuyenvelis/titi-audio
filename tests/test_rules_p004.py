"""Ba luật chủ kênh 03/12/2026 sau p004:
A. từ điển phát âm khớp đúng hoa thường ("AI" ≠ đại từ "ai"), chặn trước khi đọc giọng khi chữ Việt bị đổi;
B. âm lượng mọi câu cùng mức (không theo cảm xúc), qa cảnh báo câu lệch quá ±2 dB;
C. bối cảnh thời đại nhất quán (G0 chọn thời đại theo bảng đạo cụ; kiểm thời đại cả hai chiều; tiêu đề / chữ đăng theo thời đại).
Model được giả; không gọi GPU."""
from __future__ import annotations

import unittest

import numpy as np

from titi import audio as A
from titi.adapt import era as E
from titi.adapt import translate as TR
from titi.adapt.localize import money_map
from titi.textnorm import apply_lexicon, changed_vn_words, is_caps_key, lexicon_key, normalize_for_tts


class LexiconCase(unittest.TestCase):
    LEX = {"AI": "ây ai", "CEO": "xi i âu", "email": "i meo"}

    def test_caps_key_matches_exact_case_only(self):
        self.assertEqual(apply_lexicon("Một AI bên ngoài.", self.LEX), "Một ây ai bên ngoài.")
        self.assertEqual(apply_lexicon("Ai cũng biết, ai cũng thấy.", self.LEX), "Ai cũng biết, ai cũng thấy.")
        self.assertEqual(normalize_for_tts("Không ai cũng được.", self.LEX), "Không ai cũng được.")
        self.assertEqual(apply_lexicon("AI CŨNG BIẾT HẾT!", self.LEX), "AI CŨNG BIẾT HẾT!")      # câu hét: không đổi chữ Việt
        self.assertEqual(apply_lexicon("Gửi Email cho CEO", self.LEX), "Gửi i meo cho xi i âu")   # mục thường vẫn khớp mọi hoa thường

    def test_loose_key_never_replaces_vietnamese_word(self):
        self.assertEqual(apply_lexicon("anh ấy đến", {"anh": "en"}), "anh ấy đến")

    def test_g0_key_upper_when_vietnamese(self):
        self.assertEqual(lexicon_key("ai"), "AI")
        self.assertEqual(lexicon_key("Anh"), "ANH")
        self.assertEqual(lexicon_key("email"), "email")
        self.assertTrue(is_caps_key("TP.HCM") and not is_caps_key("Ai"))

    def test_changed_vietnamese_words_blocked(self):
        self.assertEqual(changed_vn_words("ai cũng biết", "ây ai cũng biết"), ["ai"])
        self.assertEqual(changed_vn_words("Một AI bên ngoài.", "Một ây ai bên ngoài."), [])
        self.assertEqual(changed_vn_words("Gửi CEO 5 tỷ lúc 7h30, 50%",
                                          "Gửi xi i âu năm tỷ lúc bảy giờ ba mươi, năm mươi phần trăm"), [])

    def test_voice_step_blocks_before_reading(self):
        import tempfile
        from pathlib import Path
        from unittest import mock

        from titi import config as C
        from titi import tts
        from titi.util import TitiError
        cfg = C.load()
        with tempfile.TemporaryDirectory() as t:
            d = Path(t)
            (d / "script.txt").write_text("[BEAT:1]\n[SCENE:office_open]\n[DẪN] Ai cũng biết chuyện đó.\n", encoding="utf-8")
            st = mock.MagicMock()
            st.p = lambda *a: d.joinpath(*a)
            with mock.patch.object(tts, "story_lexicon", return_value={"ai": "ây ai"}), \
                    mock.patch("titi.textnorm.apply_lexicon", side_effect=lambda t, lx: t.replace("Ai", "Ây ai")), \
                    mock.patch.object(tts, "_gpu_rounds") as gpu:
                with self.assertRaises(TitiError) as e:
                    tts.synth(cfg, st)
                gpu.assert_not_called()
            self.assertIn("đổi chữ tiếng Việt", str(e.exception))


class LevelCase(unittest.TestCase):
    def test_whisper_line_same_rms_as_normal(self):
        sr = A.SR
        tone = np.sin(np.linspace(0, 2 * np.pi * 220, sr)).astype(np.float32)
        normal, _ = A.level_line(tone * 0.3, -20, -1)
        whisper, lv = A.level_line(tone * 0.02, -20, -1)       # câu thì thầm đã bị hạ −7 dB ở bản cũ
        self.assertAlmostEqual(A.db(A.rms_active(normal)), A.db(A.rms_active(whisper)), places=1)
        self.assertAlmostEqual(lv, -20, places=1)

    def test_qa_warns_off_lines(self):
        from titi.qa import line_level_warning
        self.assertEqual(line_level_warning({}), "")
        w = line_level_warning({"line_level": {"target_db": -20, "tol_db": 2, "off": [{"lineno": 12, "db": -24.1}]}})
        self.assertIn("1 câu", w)
        self.assertIn("12", w)


class EraCase(unittest.TestCase):
    P_KEY = {"kind": "tình_huống", "src": "攻城", "then_chot": True, "hien_dai": "không có", "co_trang": "công thành"}
    P_OK = {"kind": "đi_lại_liên_lạc", "src": "手机", "then_chot": False, "hien_dai": "điện thoại", "co_trang": "thư"}
    P_MINOR = {"kind": "vũ_khí", "src": "剑", "then_chot": False, "hien_dai": "không có", "co_trang": "kiếm"}

    def test_key_prop_without_equivalent_keeps_ancient(self):
        era, why = E.decide([self.P_KEY, self.P_OK], 4)
        self.assertEqual(era, E.ANCIENT)
        self.assertIn("攻城", why)

    def test_all_equivalent_goes_modern(self):
        self.assertEqual(E.decide([self.P_OK], 5)[0], E.MODERN)
        self.assertEqual(E.decide([self.P_OK, self.P_MINOR], 4)[0], E.MODERN)     # đạo cụ phụ "không có" → bỏ / kể lại

    def test_low_viet_hoa_leans_ancient(self):
        self.assertEqual(E.decide([self.P_OK, self.P_MINOR], 2)[0], E.ANCIENT)
        era, why = E.decide([self.P_OK], 2)                                           # bảng chứng minh chuyển được
        self.assertEqual(era, E.MODERN)
        self.assertIn("chứng minh", why)

    def test_props_vn_by_era(self):
        self.assertEqual([p["vn"] for p in E.with_vn([self.P_KEY, self.P_OK], E.ANCIENT)], ["công thành", "thư"])
        self.assertEqual([p["vn"] for p in E.with_vn([self.P_KEY, self.P_OK], E.MODERN)], ["", "điện thoại"])
        self.assertIn("CỔ TRANG", E.era_block({"era": E.ANCIENT, "props": E.with_vn([self.P_KEY], E.ANCIENT)}))

    def test_ancient_money_in_gold(self):
        """Luật đơn vị tiền của kênh (chủ kênh 05/12/2026): cổ trang nói chỉ / cây vàng (1 lạng bạc ≈ 1 chỉ, 1 lạng vàng ≈ 1 cây)."""
        rows, _ = money_map({"money": [{"line": 5, "zh": "白银1200两", "cny": 1_200_000, "what": "tiền thưởng", "kind": "bạc"}]},
                            "cổ_trang")
        self.assertEqual(rows[0]["words"], "một trăm hai mươi cây vàng")
        rows, _ = money_map({"money": [{"line": 7, "zh": "120", "cny": 120, "what": "giá nhà (120 lạng bạc)", "kind": ""}]}, "cổ_trang")
        self.assertEqual(rows[0]["words"], "mười hai cây vàng")     # model ghi cny = số lạng nguồn → vẫn đúng số nguồn

    def test_ancient_money_p001(self):
        """p001: phụ đề tự động chép 一百两 thành "120" — cùng khoản với 百两白银 → 100 lạng (không 102 / 120); vàng vạn lạng."""
        rows, _ = money_map({"money": [{"line": 1, "zh": "百两白银", "cny": 100_000, "kind": "bạc"},
                                       {"line": 2, "zh": "120白银", "cny": 100_000, "kind": "bạc"},
                                       {"line": 3, "zh": "52银子", "cny": 50_000, "kind": "bạc"},
                                       {"line": 4, "zh": "1万2黄金", "cny": 100_000_000, "kind": "vàng"},
                                       {"line": 5, "zh": "几文钱", "cny": 300, "kind": ""}]}, "cổ_trang")
        self.assertEqual([r["words"] for r in rows], ["ba trăm đồng", "năm cây vàng", "mười cây vàng", "mười nghìn cây vàng"])

    def test_gold_said_in_table(self):
        from titi.adapt import hard
        loc = {"era": "cổ_trang", "money": [{"chi": 100, "words": "mười cây vàng"}, {"chi": 52, "words": "năm cây hai chỉ vàng"}]}
        L = [(1, "[DẪN] Em đưa chị mười cây vàng."), (2, "[DẪN] Thêm năm cây hai chỉ vàng."), (3, "[DẪN] Thêm mười hai cây vàng.")]
        self.assertEqual([f["line"] for f in hard.money_in_table(L, loc)], [3])

    def test_modern_money_table_with_gold_row(self):
        from titi.adapt import hard        # Số 3 (27/12): bảng tiền thời nay có khoản vàng (unit chỉ, không vnd) → KeyError
        loc = {"money": [{"vnd": 200000000, "words": "hai trăm triệu"}, {"chi": 5, "unit": "chỉ", "words": "năm chỉ"}]}
        L = [(1, "[DẪN] Nó dụ tôi hai trăm triệu."), (2, "[DẪN] Nó đòi ba trăm triệu.")]
        self.assertEqual([f["line"] for f in hard.money_in_table(L, loc)], [2])

    def test_uncle_pair_valid(self):
        from titi.adapt.localize import address_problems         # cậu ruột / cậu của vợ ↔ cháu (p005)
        self.assertEqual(address_problems([{"a": "Q", "b": "T", "a_goi_b": "cậu", "a_xung": "cháu"},
                                           {"a": "T", "b": "Q", "a_goi_b": "cháu", "a_xung": "cậu"}]), [])

    def test_model_check_era_issue_always_s1(self):
        class Ctx:
            def llm(self, *a, **k):
                return {"issues": [{"id": 1, "type": "lệch_thời_đại", "severity": "S3", "quote": "",
                                    "problem": "tập đoàn đem quân", "fix": "…"}]}
        loc = {"era": E.MODERN, "props": [], "persons": [], "companies": [], "places": [], "address": [], "money": []}
        out = TR.model_check(Ctx(), loc, [{"n": 1, "speaker": "", "listener": "", "kind": "dẫn", "zh": "攻城"}],
                             {"lines": [1, 1]}, ["[DẪN] Hai trăm nghìn quân trấn phía bắc."], {}, "test")
        self.assertEqual(out[0]["severity"], "S1")

    def test_title_era_filter(self):
        from titi.hooks import hard_problems
        kw = dict(title_len=40, max_chars=100, names_ok=[], names_used=[], address={})
        self.assertTrue(any("thời đại" in x for x in hard_problems("Nữ Đế Lật Đổ Tập Đoàn Hào Môn", era=E.era_text({"era": E.ANCIENT}), **kw)))
        self.assertFalse(any("thời đại" in x for x in hard_problems("Nữ Đế Lên Ngôi", era=E.era_text({"era": E.ANCIENT}), **kw)))
        self.assertTrue(any("thời đại" in x for x in hard_problems("Giám Đốc Rút Thanh Kiếm", era=E.era_text({}), **kw)))


if __name__ == "__main__":
    unittest.main()
