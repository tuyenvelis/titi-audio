"""titi studio (A/B tiêu đề+thumbnail, Video liên quan cho Short): phần đọc gói/mã video — không mở trình duyệt."""
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from titi import studio
from titi.util import TitiError, write_json


class FakeStory:
    def __init__(self, d):
        self.dir, self.id, self.index = Path(d), "009-test", 9

    def p(self, *parts):
        return self.dir.joinpath(*parts)


def make_pack(st, n, title, color, big=False):
    d = st.p("upload", "ab", f"goi_{n}")
    d.mkdir(parents=True, exist_ok=True)
    size = (1280, 720)
    if big:   # ảnh nhiễu → PNG > 2 MB
        import os
        im = Image.frombytes("RGB", size, os.urandom(size[0] * size[1] * 3))
    else:
        im = Image.new("RGB", size, color)
    im.save(d / "thumbnail.png")


class StudioPure(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.st = FakeStory(self.td.name)
        self.st.p("upload").mkdir(parents=True)

    def tearDown(self):
        self.td.cleanup()

    def meta(self, packs):
        write_json(self.st.p("upload", "metadata.json"), {"title": packs[0]["title"] if packs else "", "ab": packs})

    def test_ab_packs_pairs_title_and_image_same_number(self):
        T = ["Bố Ruột Bỏ Tôi Ở Công Viên | Ti Ti Audio Số 9", "Tôi Lặng Lẽ Khóc | Ti Ti Audio Số 9", "Bố Đòi Vợ Ra Đi | Ti Ti Audio Số 9"]
        self.meta([{"n": i + 1, "title": t} for i, t in enumerate(T)])
        for i, c in enumerate(["red", "green", "blue"]):
            make_pack(self.st, i + 1, T[i], c)
        packs = studio.ab_packs(self.st)
        self.assertEqual([p["n"] for p in packs], [1, 2, 3])
        self.assertEqual([p["title"] for p in packs], T)
        self.assertTrue(all(p["thumb"].parent.name == f"goi_{p['n']}" for p in packs))

    def test_ab_packs_missing_image_is_error(self):
        self.meta([{"n": 1, "title": "A | Ti Ti Audio Số 9"}, {"n": 2, "title": "B | Ti Ti Audio Số 9"}])
        make_pack(self.st, 1, "A", "red")
        with self.assertRaises(TitiError):
            studio.ab_packs(self.st)

    def test_ab_packs_duplicate_title_or_image_is_error(self):
        self.meta([{"n": 1, "title": "A"}, {"n": 2, "title": "A"}])
        make_pack(self.st, 1, "A", "red"); make_pack(self.st, 2, "A", "green")
        with self.assertRaises(TitiError):
            studio.ab_packs(self.st)
        self.meta([{"n": 1, "title": "A"}, {"n": 2, "title": "B"}])
        make_pack(self.st, 2, "B", "red")
        with self.assertRaises(TitiError):
            studio.ab_packs(self.st)

    def test_ab_packs_needs_two(self):
        self.meta([{"n": 1, "title": "A"}])
        with self.assertRaises(TitiError):
            studio.ab_packs(self.st)

    def test_fit_thumb_compresses_over_2mb(self):
        self.meta([])
        make_pack(self.st, 1, "A", None, big=True)
        src = self.st.p("upload", "ab", "goi_1", "thumbnail.png")
        self.assertGreater(src.stat().st_size, studio.MAX_THUMB)
        with tempfile.TemporaryDirectory() as td:
            out = studio.fit_thumb(src, Path(td))
            self.assertLessEqual(out.stat().st_size, studio.MAX_THUMB)
            self.assertEqual(Image.open(out).size, (1280, 720))

    def test_long_video_sources(self):
        with self.assertRaises(TitiError):
            studio.long_video(None, self.st)
        write_json(self.st.p("upload", "published.json"), {"long": {"id": "ocO32vgOtDc"}, "shorts": [{"k": 1, "id": "3KFMz_XBpHo"}]})
        self.assertEqual(studio.long_video(None, self.st), "ocO32vgOtDc")
        self.assertEqual(studio.long_video(None, self.st, "19uJNExFX2Q"), "19uJNExFX2Q")   # --video thắng
        with self.assertRaises(TitiError):
            studio.long_video(None, self.st, "bad id")

    def test_shorts_plan_overrides_and_titles(self):
        write_json(self.st.p("upload", "published.json"), {"long_id": "ocO32vgOtDc", "shorts": {"1": "3KFMz_XBpHo", "2": "19uJNExFX2Q"}})
        self.st.p("shorts").mkdir()
        write_json(self.st.p("shorts", "shorts.json"), [{"k": 1, "title": "Bị vợ bố ép đuổi khỏi nhà | Ti Ti Audio Số 9"},
                                                        {"k": 2, "title": "Về đâu cũng bị xua đuổi | Ti Ti Audio Số 9"}])
        rows = studio.shorts_plan(self.st, studio.parse_short_args(["2=q8_lNBHMB4c", "3=QPSbjzzetFQ"]))
        self.assertEqual([(r["k"], r["id"]) for r in rows], [(1, "3KFMz_XBpHo"), (2, "q8_lNBHMB4c"), (3, "QPSbjzzetFQ")])
        self.assertTrue(rows[0]["title"].startswith("Bị vợ bố"))
        with self.assertRaises(TitiError):
            studio.parse_short_args(["1:abc"])

    def test_shorts_plan_empty_is_error(self):
        with self.assertRaises(TitiError):
            studio.shorts_plan(self.st)

    def test_title_key_and_long_title(self):
        t = "Bố Ruột Bỏ Tôi Ở Công Viên Giữa Đêm Rét, Người Theo Bế Tôi Về Lại Là Vợ Của Bố | Ti Ti Audio Số 1"
        self.assertEqual(studio.title_key(t), t[:40].rstrip())
        self.assertLessEqual(len(studio.title_key(t)), 40)
        self.meta([{"n": 1, "title": t}, {"n": 2, "title": "X"}])
        self.assertEqual(studio.long_title(self.st), t)

    def test_record_ledger(self):
        studio.record(self.st, "related", "3KFMz_XBpHo", "saved", {"k": 1})
        studio.record(self.st, "abtest", "ocO32vgOtDc", "dry")
        from titi.util import read_json
        d = read_json(self.st.p("upload", "studio.json"))
        self.assertEqual(d["related"]["3KFMz_XBpHo"]["state"], "saved")
        self.assertEqual(d["abtest"]["ocO32vgOtDc"]["state"], "dry")

    def test_profile_name_guard(self):
        with self.assertRaises(TitiError):
            studio.check_profile_name("../x")
        self.assertEqual(studio.check_profile_name("titi"), "titi")

    def test_select_all_key_by_platform(self):
        self.assertIn(studio._select_all(), ("Control+A", "Meta+A"))


if __name__ == "__main__":
    unittest.main()


class LinkedEmptyTest(unittest.TestCase):
    def test_empty_with_label(self):
        from titi.studio import linked_empty
        for t in ["Video có liên quan Không có", "Related video None", "Không có", "", "Video liên quan  Thêm"]:
            self.assertTrue(linked_empty(t), t)
        for t in ["Video có liên quan Nhận Lương Khủng Chăm Vợ", "Related video Some other video"]:
            self.assertFalse(linked_empty(t), t)
