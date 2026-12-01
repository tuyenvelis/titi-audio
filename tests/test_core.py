"""Kiểm thử phần không cần GPU/LLM: python -m unittest discover tests"""
import unittest

from titi import config as C
from titi.lint import lint
from titi.script import parse, replace_beats
from titi.seo import check_title, full_title, title_core
from titi.textnorm import normalize_for_tts, read_int, syllables

SCRIPT = """[PART:1]
[BEAT:1]
[SCENE:villa_living]
[NL:CAO]
[DẪN] Đêm đó mưa rất to.
[NỮ:Lan|khóc] Mẹ ơi, con xin mẹ.
[LOOP_OPEN:L0]
[BEAT:2]
[NAM:Khang|giận] Em im đi! Ra khỏi cửa ngay!
[SFX:door_slam]
[LOOP_CLOSE:L0]
[DẪN] Đây là Ti Ti Audio, truyện số một.
"""
BIBLE = {"characters": [{"key": "Lan", "voice": "NỮ_trẻ"}, {"key": "Khang", "voice": "NAM_trẻ"}]}


class TextNorm(unittest.TestCase):
    def test_numbers(self):
        cases = {21: "hai mươi mốt", 24: "hai mươi tư", 15: "mười lăm", 105: "một trăm linh năm", 1005: "một nghìn không trăm linh năm",
                 2026: "hai nghìn không trăm hai mươi sáu", 1500000: "một triệu năm trăm nghìn", 5000000000: "năm tỷ"}
        for n, w in cases.items():
            self.assertEqual(read_int(n), w)

    def test_normalize(self):
        t = normalize_for_tts("Hẹn 7h30 ngày 12/3/2020, lãi 3,5%, CEO", {"CEO": "xi i âu"})
        self.assertIn("bảy giờ ba mươi", t)
        self.assertIn("ngày mười hai tháng ba năm hai nghìn không trăm hai mươi", t)
        self.assertNotIn("ngày ngày", t)
        self.assertIn("ba phẩy năm phần trăm", t)
        self.assertIn("xi i âu", t)

    def test_syllables(self):
        self.assertEqual(syllables("Cô ấy 27 tuổi."), 6)  # cô ấy hai mươi bảy tuổi


class Parser(unittest.TestCase):
    def test_parse(self):
        s = parse(SCRIPT)
        self.assertFalse(s.errors)
        sp = list(s.speech())
        self.assertEqual(sp[1].key, "Lan")
        self.assertEqual(sp[1].emotion, "khóc")

    def test_errors(self):
        s = parse("[NỮ] thiếu khóa\n[FOO:1]\nkhông tag\n[NL:SIÊU]")
        self.assertEqual(len(s.errors), 4)

    def test_replace_beats(self):
        out = replace_beats(SCRIPT, "[BEAT:2]\n[DẪN] Mới.\n")
        self.assertIn("[DẪN] Mới.", out)
        self.assertIn("Mẹ ơi", out)
        self.assertNotIn("Em im đi", out)


class Lint(unittest.TestCase):
    def test_ok(self):
        rep = lint(parse(SCRIPT), C.load(), BIBLE, index=1)
        self.assertTrue(rep.ok, rep.text())

    def test_loop_and_codes(self):
        bad = SCRIPT.replace("[LOOP_CLOSE:L0]", "").replace("door_slam", "khong_co")
        rep = lint(parse(bad), C.load(), BIBLE, index=1)
        rules = {i.rule for i in rep.errors}
        self.assertIn("vòng_lặp", rules)
        self.assertIn("mã_sfx", rules)

    def test_greeting(self):
        rep = lint(parse(SCRIPT.replace("Đêm đó mưa rất to.", "Xin chào các bạn.")), C.load(), BIBLE)
        self.assertIn("hook", {i.rule for i in rep.errors})


class Seo(unittest.TestCase):
    def test_title(self):
        cfg = C.load()
        P = "[Truyện Audio Full] "
        self.assertEqual(check_title(cfg, P + "Bị Đuổi Giữa Đêm Mưa, 5 Năm Sau Tôi Trở Về | Ti Ti Audio Số 20", 20), [])
        self.assertTrue(check_title(cfg, "Bị Đuổi Giữa Đêm Mưa, 5 Năm Sau Tôi Trở Về | Ti Ti Audio Số 20", 20))   # thiếu tiền tố
        self.assertTrue(check_title(cfg, P + "Bị Đuổi Giữa Đêm Mưa, 5 Năm Sau Tôi Trở Về | Ti Ti Audio 20", 20))   # thiếu "Số"
        self.assertTrue(check_title(cfg, P + "Bị Đuổi Giữa Đêm | Ti Ti Audio Số 2", 20))
        self.assertTrue(check_title(cfg, P + "x" * 120 + " | Ti Ti Audio Số 20", 20))
        self.assertTrue(check_title(cfg, (P + "MẸ CHỒNG ĐUỔI TÔI GIỮA ĐÊM MƯA | Ti Ti Audio Số 20").upper(), 20))   # không viết hoa toàn bộ
        t = full_title(cfg, title_core("[Truyện Audio] Mẹ Chồng Đuổi Tôi Giữa Đêm | Ti Ti Audio Số 3"), "| Ti Ti Audio Số 20")
        self.assertEqual(t, "[Truyện Audio Full] Mẹ Chồng Đuổi Tôi Giữa Đêm | Ti Ti Audio Số 20")

    def test_hashtags(self):
        from titi.seo import build_hashtags, norm_hashtag
        cfg = C.load()
        self.assertEqual(norm_hashtag("#truyện hào môn"), "#TruyenHaoMon")
        self.assertEqual(norm_hashtag("mẹ_chồng nàng-dâu"), "#MeChongNangDau")
        self.assertEqual(norm_hashtag("#TiTiAudio"), "#TiTiAudio")
        self.assertEqual(norm_hashtag("#truyệnaudio"), "#Truyenaudio")
        h = build_hashtags(cfg, ["#truyện báo thù", "#TruyenHaoMon", "#TiTiAudio"], ["mẹ_chồng", "giả_nghèo", "di_chúc"], ["đêm khuya"])
        self.assertEqual(h[:2], ["#TiTiAudio", "#TruyenAudio"])
        self.assertEqual(h[2:], ["#MeChongNangDau", "#TruyenDemKhuya", "#TruyenBaoThu"])
        self.assertLessEqual(len(h), cfg.channel["hashtags_max"])
        self.assertTrue(all(x.isascii() for x in h))

    def test_description(self):
        from titi.seo import description_line1, strip_banned
        cfg = C.load()
        txt, drop = strip_banned("Lan bị đuổi giữa đêm. Bà Hồng không biết một bí mật. Hãy tìm số truyện ở cuối video! Kênh này sẽ ra truyện mỗi ngày.",
                                 cfg.channel["description_banned"])
        self.assertEqual(txt, "Lan bị đuổi giữa đêm. Bà Hồng không biết một bí mật.")
        self.assertEqual(len(drop), 2)
        hook = "Mẹ Chồng Đuổi Tôi Giữa Đêm, Tôi Mua Lại Biệt Thự"
        self.assertEqual(description_line1(hook, "mẹ chồng độc ác"), hook + " – Mẹ chồng độc ác")
        self.assertNotEqual(description_line1(hook, "", hook), hook)                       # không lặp nguyên văn tiêu đề
        self.assertEqual(description_line1(hook, "x", "Truyện mẹ chồng độc ác trọn bộ."), "Truyện mẹ chồng độc ác trọn bộ.")
        d = cfg.channel["description_template"]
        self.assertIn("Giọng đọc được tạo bằng AI.", d)
        self.assertNotIn("hình ảnh", d)
        self.assertNotIn("{label} {n}", d)

    def test_tags(self):
        from titi.seo import build_tags
        cfg = C.load()
        t = build_tags(cfg, 7, ["giả_nghèo", "con_dâu_quê"], ["mẹ chồng độc ác"])
        for want in ("ti ti audio số 7", "ti ti audio so 7", "titi audio so 7", "mẹ chồng độc ác", "giả nghèo", "con dâu quê", "truyện audio"):
            self.assertIn(want, t)
        self.assertNotIn("truyện hào môn", t)
        self.assertNotIn("truyện gia đình", t)

    def test_thumb_text_is_title_hook(self):
        from titi.thumb import hook_of
        self.assertEqual(hook_of("[Truyện Audio Full] Mẹ Chồng Đuổi Con Dâu Giữa Đêm | Ti Ti Audio Số 3"), "MẸ CHỒNG ĐUỔI CON DÂU GIỮA ĐÊM")


if __name__ == "__main__":
    unittest.main()


class Bilibili(unittest.TestCase):
    def test_parse(self):
        from titi.bilibili import parse_ref
        self.assertEqual(parse_ref("https://www.bilibili.com/video/BV1xx411c7mD?p=3&spm=1"), {"bvid": "BV1xx411c7mD", "p": 3})
        self.assertEqual(parse_ref("av170001")["aid"], 170001)

    def test_wbi_sign(self):
        # ví dụ trong tài liệu bilibili-API-collect
        from titi.bilibili import MIXIN, Client
        raw = "7cd084941338484aae1ad9425b84077c" + "4932caff0ff746eab6f01bf08b70ac45"
        mixin = "".join(raw[i] for i in MIXIN)[:32]
        cli = Client.__new__(Client)
        out = cli.sign({"foo": "114", "bar": "514", "zab": 1919810}, wts=1702204169, mixin=mixin)
        self.assertEqual(out["w_rid"], "8f6f2b5b3d485fe1886cec6a0be8c5d4")

    def test_score(self):
        import time
        from titi.bilibili import VideoInfo, score
        v = VideoInfo("BV1", 1, "t", "o", 1, int(time.time()) - 10 * 86400, 3600, [{"page": 1, "duration": 3600}],
                      {"view": 300000, "like": 15000, "coin": 3000, "favorite": 9000, "reply": 800}, followers=50000, channel_median=60000, channel_sample=30)
        s = score(C.load(), v)
        self.assertEqual(s["verdict"], "WIN")
        v.stat = {"view": 2000, "like": 10, "coin": 0, "favorite": 5}
        v.channel_median = 20000
        self.assertEqual(score(C.load(), v)["verdict"], "BỎ")
