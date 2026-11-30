"""Thumbnail v2 (titi/thumb.py, config/thumb.yaml, prompts/thumb.md): concept, prompt ảnh ép bố cục, dàn trang, kiểm đọc được.
Không gọi LLM/ComfyUI thật."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from PIL import Image, ImageDraw

from titi import config as C
from titi import thumb
from titi.util import ROOT

CFG = C.load()
T = thumb.settings(CFG)
BIBLE = {"characters": [
    {"key": "Vy", "name": "Phạm Ngọc Vy", "age": 28, "voice": "NỮ_trẻ", "appearance": "slim Vietnamese woman, 28, white blouse"},
    {"key": "Khải_Minh", "name": "Trịnh Khải Minh", "age": 32, "voice": "NAM_trẻ", "appearance": "tall Vietnamese man, 32, charcoal suit"}],
    "beats": [{"n": 1, "scene": "party_wedding", "event": "Vy đòi lại đồng hồ"}], "hook": {"peak_moment_beat": 1}}
TITLE = "Tái Sinh Giữa Tiệc 300 Khách, Tôi Đòi Lại Đồng Hồ 2,3 Tỷ Của Sếp | Ti Ti Audio Số 1"


def concept(**kw):
    c = {"angle": "đối đầu", "moment": "m", "subject_side": "right", "shot": "close-up",
         "characters": [{"key": "Vy", "look": "28-year-old slim Vietnamese woman, tied-back hair",
                         "emotion": "cold stare, sweat on brow, veins on neck", "pose": "looking at camera"}],
         "prop": "gold wristwatch", "setting": "hotel ballroom in Saigon", "light": "warm key light",
         "hook": "ANH NHẬN LẦM NGƯỜI", "highlight": "LẦM NGƯỜI", "palette": "gold"}
    c.update(kw)
    return c


class Settings(unittest.TestCase):
    def test_thumb_yaml_wins(self):
        self.assertEqual(T["size"], [1280, 720])
        self.assertTrue(T["workflow"].endswith("comfy_workflow_zimage.json"))     # titi doctor đọc khóa gốc
        self.assertEqual(T["gen"]["workflow"], T["workflow"])
        self.assertTrue((ROOT / "prompts" / "thumb.md").exists())


class Concepts(unittest.TestCase):
    def data(self, *cs):
        return {"concepts": list(cs)}

    def test_valid(self):
        cs = [concept(), concept(hook="BA TÔI CÓ TỘI GÌ?", highlight="CÓ TỘI", subject_side="left"),
              concept(hook="6 THÁNG ĐÃ CÀI BẪY", highlight="CÀI BẪY")]
        self.assertEqual(len(thumb.validate_concepts(self.data(*cs), T, TITLE, BIBLE)), 3)

    def test_rejects(self):
        base = [concept(hook="BA TÔI CÓ TỘI GÌ?", highlight="CÓ TỘI"), concept(hook="6 THÁNG ĐÃ CÀI BẪY", highlight="CÀI BẪY")]
        bad = {"trùng tiêu đề": concept(hook="ĐÒI LẠI ĐỒNG HỒ", highlight="ĐỒNG HỒ"),
               "AI": concept(hook="MÁY CỦA AI TẠO?", highlight="CỦA AI"),
               "highlight ngắn": concept(hook="ANH CÓ NHẬN LẦM?", highlight="CÓ"),
               "highlight cắt từ": concept(hook="ANH NHẬN LẦM NGƯỜI", highlight="NHẬN LẦ"),
               "từ": concept(hook="MỘT HAI BA BỐN NĂM SÁU", highlight="SÁU"),
               "highlight": concept(highlight="KHÔNG CÓ"),
               "bible": concept(characters=[{"key": "Lan"}]),
               "subject_side": concept(subject_side="center")}
        for why, c in bad.items():
            with self.assertRaises(AssertionError, msg=why):
                thumb.validate_concepts(self.data(c, *base), T, TITLE, BIBLE)
        with self.assertRaises(AssertionError):                                  # hook trùng nhau
            thumb.validate_concepts(self.data(base[0], base[0], base[1]), T, TITLE, BIBLE)

    def test_legacy(self):
        cs = thumb.legacy_concepts({"thumbnail_scene": "Vy stands", "thumbnail_text_options": ["a b", "c d", "e f"]})
        self.assertEqual([c["hook"] for c in cs], ["A B", "C D", "E F"])
        self.assertEqual(len({c["palette"] for c in cs}), 3)


class Prompt(unittest.TestCase):
    def test_composition_forced(self):
        p = thumb.concept_prompt(CFG, BIBLE, concept(), T)
        self.assertIn("RIGHT", p)
        self.assertIn("LEFT side of the frame", p)
        self.assertIn("negative space", p)
        self.assertIn("no printed paper", p)
        self.assertIn("twenty-eight year old", p)
        self.assertNotIn("28", p)
        for w in ("sweat", "veins"):
            self.assertNotIn(w, p.lower())
        two = thumb.concept_prompt(CFG, BIBLE, concept(subject_side="left", characters=[{"key": "Vy"}, {"key": "Khải_Minh"}]), T)
        self.assertIn("Two people close together", two)
        self.assertIn("thirty-two year old", two)
        self.assertIn("RIGHT side of the frame", two)

    def test_legacy_prompt_side(self):
        p = thumb.concept_prompt(CFG, BIBLE, {"scene_text": "Vy stands", "hook": "X Y", "subject_side": "right"}, T)
        self.assertIn("right third", p)


class Lines(unittest.TestCase):
    def test_split_keeps_highlight(self):
        ls = thumb.split_lines("KIẾP NÀY TÔI KHÔNG NHỊN", 3, "KHÔNG NHỊN")
        self.assertIn("KHÔNG NHỊN", ls)
        self.assertEqual(thumb._line_spans(ls, "KHÔNG NHỊN"), [x == "KHÔNG NHỊN" for x in ls])
        self.assertEqual(thumb.split_lines("TRẢ LẠI", 3), ["TRẢ LẠI"])
        self.assertLessEqual(len(thumb.split_lines("MỘT HAI BA BỐN NĂM", 3)), 3)


def fake_photo(path: Path, face_x: int):
    """Nền tối + một 'mặt' màu da ở nửa trên."""
    im = Image.new("RGB", (1280, 720), (30, 28, 34))
    d = ImageDraw.Draw(im)
    d.ellipse([face_x, 120, face_x + 220, 400], fill=(224, 172, 140))
    im.save(path)


class Layout(unittest.TestCase):
    def test_compose_and_check(self):
        with tempfile.TemporaryDirectory() as d:
            base, out = Path(d) / "b.png", Path(d) / "t.png"
            fake_photo(base, 900)                                               # mặt bên phải → chữ bên trái
            meta = thumb.compose(base, concept(), T, out, index=7)
            with Image.open(out) as im:
                self.assertEqual(im.size, (1280, 720))
            self.assertEqual(meta["side"], "left")
            self.assertFalse(meta["flipped"])
            self.assertTrue(meta["faces"])
            self.assertTrue(any(r["boxed"] for r in meta["rows"]))
            chk = thumb.legibility(out, meta, T)
            self.assertEqual(chk["warnings"], [], chk)
            self.assertGreaterEqual(chk["sizes"]["168x94"]["cap_px"], 9)
            self.assertEqual(chk["face_overlap"], 0)
            self.assertEqual([p.name for p in thumb.previews(out, T)], ["t_320x180.png", "t_168x94.png"])

    def test_flip_when_face_on_text_side(self):
        with tempfile.TemporaryDirectory() as d:
            base, out = Path(d) / "b.png", Path(d) / "t.png"
            fake_photo(base, 120)                                               # concept nói người bên phải nhưng mặt nằm trái
            meta = thumb.compose(base, concept(), T, out)
            self.assertTrue(meta["flipped"])
            self.assertTrue(all(x > 640 for x, y, w, h in meta["faces"]))
            self.assertEqual(thumb.legibility(out, meta, T)["face_overlap"], 0)

    def test_contrast(self):
        self.assertAlmostEqual(thumb.contrast_ratio((255, 255, 255), (0, 0, 0)), 21, places=0)


class Make(unittest.TestCase):
    def test_make_no_comfy_uses_cached_concepts(self):
        from titi.project import Story
        with tempfile.TemporaryDirectory() as d:
            sd = Path(d) / "001-x"
            (sd / "upload").mkdir(parents=True)
            (sd / "bible.json").write_text(json.dumps(BIBLE, ensure_ascii=False), encoding="utf-8")
            (sd / "seo_draft.json").write_text(json.dumps({"title_options": [{"title": TITLE}]}, ensure_ascii=False), encoding="utf-8")
            (sd / "state.json").write_text(json.dumps({"index": 1, "steps": {}}), encoding="utf-8")
            st = Story(CFG, str(sd))
            cs = [concept(), concept(hook="BA TÔI CÓ TỘI GÌ?", highlight="CÓ TỘI", subject_side="left", palette="red"),
                  concept(hook="6 THÁNG ĐÃ CÀI BẪY", highlight="CÀI BẪY", palette="teal")]
            with mock.patch("titi.thumb.llm_concepts", return_value=cs) as llm, mock.patch.object(Story, "require", lambda *a: None), \
                    mock.patch.object(Story, "mark", lambda *a, **k: None):
                out = thumb.make(CFG, st, use_comfy=False)
                out2 = thumb.make(CFG, st, use_comfy=False)
            self.assertEqual(llm.call_count, 1)                                 # lần 2 dùng cache thumb_concepts.json
            self.assertEqual([p.name for p in out], ["thumbnail_1.png", "thumbnail_2.png", "thumbnail_3.png"])
            self.assertEqual(out, out2)
            rep = json.loads((sd / "upload" / "thumbnails.json").read_text(encoding="utf-8"))
            self.assertEqual([r["model"] for r in rep], ["plain"] * 3)
            self.assertEqual(rep[1]["layout"]["side"], "right")


if __name__ == "__main__":
    unittest.main()
