"""Chống reup: lint câu nhắc tên kênh giữa video; quỹ đạo chữ trôi né vùng thẻ/vùng cấm."""
import unittest

from titi import config as C
from titi.lint import lint
from titi.script import parse

BIBLE = {"characters": [{"key": "Lan", "name": "Lan", "voice": "NỮ_trẻ"}]}
FILL = "[DẪN] " + "một hai ba bốn năm sáu bảy tám chín mười " * 2 + "."     # 20 âm tiết ≈ 5,2 s @ 230 âm tiết/phút


def story(mid: str, n_before: int = 100, n_after: int = 40, ad: bool = True) -> str:
    body = ["[PART:1]", "[BEAT:1]", "[SCENE:villa_living]", "[NL:VỪA]", "[SHOT: toàn | Lan | Lan ngồi một mình]"]
    body += [FILL] * n_before
    if ad:
        body.append("[AD_BREAK]")
    if mid:
        body.append(f"[DẪN] {mid}")
    body += [FILL] * n_after + ["[DẪN] Đây là Ti Ti Audio, truyện số một."]
    return "\n".join(body) + "\n"


def issues(text):
    rep = lint(parse(text), C.load(), BIBLE, index=1)
    return [i for i in rep.issues if i.rule == "nhắc_kênh"], rep


class ChannelMention(unittest.TestCase):
    def test_ok(self):
        iss, rep = issues(story("Bạn đang nghe Ti Ti Audio."))   # ~100 × 5,5 s ≈ 9 phút rồi AD_BREAK
        self.assertEqual(iss, [])
        self.assertEqual(rep.stats["nhắc_kênh"], 2)                # giữa video + câu nhãn cuối

    def test_missing(self):
        iss, _ = issues(story(""))
        self.assertTrue(any(i.level == "error" for i in iss))

    def test_too_early_far_long_and_twice(self):
        long = "Bạn đang nghe Ti Ti Audio, kênh kể những câu chuyện gia đình hào môn dài tập mỗi tối cho cả nhà cùng nghe."
        msgs = " ".join(i.message for i in issues(story(long))[0])
        self.assertIn("dài", msgs)
        early = "\n".join(["[PART:1]", "[BEAT:1]", "[SCENE:villa_living]", "[NL:VỪA]", "[SHOT: toàn | Lan | Lan]",
                           "[DẪN] Bạn đang nghe Ti Ti Audio."] + [FILL] * 100 + ["[AD_BREAK]"] + [FILL] * 40
                          + ["[DẪN] Bạn đang nghe Ti Ti Audio."] + [FILL] * 10 + ["[DẪN] Đây là Ti Ti Audio, truyện số một."])
        msgs = " ".join(i.message for i in issues(early)[0])
        self.assertIn("nên sau phút", msgs)
        self.assertIn("cách AD_BREAK", msgs)
        self.assertIn("2 lần", msgs)

    def test_short_story_not_required(self):
        iss, _ = issues(story("", n_before=20, n_after=10))         # ~3 phút → không bắt
        self.assertEqual(iss, [])


class Watermark(unittest.TestCase):
    def setUp(self):
        from titi import watermark as WM
        self.WM = WM
        self.W = WM.settings(C.load())

    def path(self, traj, step=0.25):
        pts = traj["points"]
        t, out = 0.0, []
        while t <= pts[-1]["at"]:
            out.append((t, self.WM.position(pts, t)))
            t += step
        return out

    def test_deterministic_and_different(self):
        a = self.WM.trajectory(self.W, "ngang", 120, [], "truyen-1|main|ngang")
        b = self.WM.trajectory(self.W, "ngang", 120, [], "truyen-1|main|ngang")
        c = self.WM.trajectory(self.W, "ngang", 120, [], "truyen-2|main|ngang")
        self.assertEqual(a, b)
        self.assertNotEqual(a["points"], c["points"])
        self.assertTrue(2 <= len(a["nums"]) <= 3)

    def test_safe_zone_and_speed(self):
        for fmt in ("ngang", "doc"):
            tr = self.WM.trajectory(self.W, fmt, 300, [], f"x|{fmt}")
            sw, sh = self.W["size"][fmt]
            x0, x1, y0, y1 = self.W["safe"][fmt]
            for _, p in self.path(tr):
                self.assertTrue(x0 + sw / 2 - 1 <= p["x"] <= x1 - sw / 2 + 1, (fmt, p))
                self.assertTrue(y0 + sh / 2 - 1 <= p["y"] <= y1 - sh / 2 + 1, (fmt, p))
                self.assertTrue(0.14 - 1e-6 <= p["op"] <= 0.24 + 1e-6)
                self.assertTrue(-3.01 <= p["rot"] <= 3.01)
                self.assertTrue(0.95 - 1e-6 <= p["sc"] <= 1.05 + 1e-6)
            if fmt == "ngang":
                self.assertTrue(all(p["y"] + sh / 2 <= 980 + 1 for _, p in self.path(tr)))   # không vào thanh tua YouTube
            pts = tr["points"]
            speeds = [((b["x"] - a["x"]) ** 2 + (b["y"] - a["y"]) ** 2) ** 0.5 / (b["at"] - a["at"]) for a, b in zip(pts, pts[1:]) if b["at"] > a["at"]]
            self.assertLess(sorted(speeds)[len(speeds) // 2], 45)        # trung vị ~20–40 px/s

    def test_avoids_cards_while_shown(self):
        busy = self.WM.busy_from_cards([{"at": 10, "hold": 3.5}, {"at": 60, "hold": 3.5}], [{"at": 30, "hold": 2.8}], self.W, "ngang")
        tr = self.WM.trajectory(self.W, "ngang", 90, busy, "truyen-3|main|ngang")
        sw, sh = self.W["size"]["ngang"]
        for t, p in self.path(tr, 0.1):
            for b in busy:
                if b["start"] <= t <= b["end"]:
                    x0, x1, y0, y1 = b["box"]
                    inside = x0 - sw / 2 < p["x"] < x1 + sw / 2 and y0 - sh / 2 < p["y"] < y1 + sh / 2
                    self.assertFalse(inside, (t, p, b))

    def test_window_slices_continuous(self):
        tr = self.WM.trajectory(self.W, "ngang", 100, [], "y")
        w1 = self.WM.for_window(tr, 0, 40.5)
        w2 = self.WM.for_window(tr, 40.5, 100)
        self.assertEqual(w1["points"][0]["at"], 0.0)
        self.assertAlmostEqual(w1["points"][-1]["at"], 40.5, places=2)
        self.assertAlmostEqual(w1["points"][-1]["x"], w2["points"][0]["x"], places=2)   # liền mạch qua ranh giới cảnh
        self.assertAlmostEqual(w1["points"][-1]["y"], w2["points"][0]["y"], places=2)

    def test_long_time_card_widens_avoid_box(self):
        short = self.WM.tcard_box("Ba tháng sau", self.W, "ngang")
        long = self.WM.tcard_box("Mười lăm năm sau, ở Sài Gòn hoa lệ", self.W, "ngang")
        self.assertEqual(tuple(short), tuple(self.W["avoid"]["ngang"]["tcard"]))
        self.assertLess(long[0], short[0])
        self.assertGreater(long[1], short[1])
        self.assertAlmostEqual((long[0] + long[1]) / 2, 960, delta=1)       # thẻ căn giữa khung

    def test_nums_fit_inside_one_scene(self):
        bounds = [(0, 39.5), (39.5, 63.6), (63.6, 86)]
        got = self.WM.fit_nums([{"at": 37.0, "hold": 4}, {"at": 63.9, "hold": 4}, {"at": 64.5, "hold": 4}], bounds)
        self.assertEqual(len(got), 2)                                          # lần thứ 3 quá sát lần 2 → bỏ
        for n in got:
            self.assertTrue(any(a + 1.0 - 1e-6 <= n["at"] and n["at"] + n["hold"] <= b - 1.3 + 1e-6 for a, b in bounds), n)
        self.assertEqual(self.WM.fit_nums([{"at": 2, "hold": 4}], [(0, 5)]), [])   # cảnh quá ngắn → không hiện

    def test_template_has_watermark_layer(self):
        import re
        from titi.util import ROOT
        html = (ROOT / "render" / "templates" / "scene.html").read_text(encoding="utf-8")
        self.assertIn('<div id="wm">', html)
        self.assertLess(html.index('id="cards"'), html.index('<div id="wm">'))      # trên thẻ …
        self.assertLess(html.index('<div id="wm">'), html.index('<div id="fade">'))  # … dưới lớp fade
        css = re.search(r"#wm \{[^}]*\}", html).group(0)
        self.assertNotIn("transform", css)                                      # GSAP giữ toàn bộ transform
        block = html[html.index("const WM = V.watermark"):html.index("// Vào/ra cảnh.")]
        self.assertNotIn("tl.to(", block)                                       # chỉ fromTo tuyệt đối → tua khung nào cũng đúng
        self.assertEqual(block.count("immediateRender: false"), block.count("tl.fromTo("))


class Proof(unittest.TestCase):
    def test_pack(self):
        import copy
        import hashlib
        import json
        import shutil
        import tempfile
        from pathlib import Path
        from titi import proof
        from titi.project import Story
        tmp = Path(tempfile.mkdtemp())
        try:
            base = C.load()
            pipe = copy.deepcopy(base.pipeline)
            pipe["paths"].update({"stories": str(tmp / "stories"), "registry": str(tmp / "r.json")})
            cfg = C.Config(**{**base.__dict__, "pipeline": pipe})
            st = Story.create(cfg, "bằng chứng")
            for name, body in (("bible.json", "{}"), ("script.txt", "[PART:1]\n"), ("timeline.json", "{}")):
                st.p(name).write_text(body, encoding="utf-8")
            (st.p("voice", "lines")).mkdir(parents=True)
            st.p("voice", "lines", "a.wav").write_bytes(b"RIFF1234")
            st.p("final.mp4").write_bytes(b"\x00\x01video")
            d = proof.build(cfg, st, commit=True)            # nằm ngoài stories/ của repo → không commit
            m = json.loads((d / "manifest.json").read_text(encoding="utf-8"))
            got = {f["path"]: f["sha256"] for f in m["files"]}
            self.assertEqual(got["final.mp4"], hashlib.sha256(b"\x00\x01video").hexdigest())
            self.assertIn("voice/lines/a.wav", got)
            self.assertTrue((d / "script.txt").exists() and (d / "SHA256SUMS.txt").exists())
            self.assertFalse((d / "final.mp4").exists())       # không chép video nặng vào proof
            self.assertTrue(all("created" in f for f in m["files"]))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
