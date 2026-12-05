"""Shorts = MỘT KHÚC TRUYỆN LIỀN (chủ kênh 02/12/2026, docs/RULES.md §7): nối tiếp từ câu truyện đầu tiên, không thiếu câu giữa,
câu lời giải ngay sau điểm cắt, ≤ 179 s (tăng tốc ≤ ×1,3), chọn lại một lần khi trượt, mỗi Short trang tô riêng. Model được giả."""
from __future__ import annotations

import copy
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from titi import shorts_plan as SP
from titi.config import load

CFG = load()


def BY(n=120, dur=3.0):
    return {i: {"id": i, "text": f"câu {i}", "line": f"[DẪN] câu {i}", "dur": dur, "file": f"lines/{i}.wav"} for i in range(1, n + 1)}


class CodeFix(unittest.TestCase):
    def fix(self, s, start=7, by=None, seq=None):
        by = by or BY()
        return SP.code_fix(s, start, seq or sorted(by), by, CFG)

    def test_contiguous_from_start_no_missing_middle(self):
        seq = [i for i in range(1, 60) if i not in (4, 5)]         # 4, 5 = câu ngoài truyện bỏ qua
        sh, err, _ = self.fix({"end": 20, "answer": 21, "title": "Cô ấy về nhà"}, start=7, seq=seq)
        self.assertEqual(err, [])
        self.assertEqual(sh["ids"], list(range(7, 21)))            # mọi câu 7..20, không thiếu câu giữa
        self.assertEqual(sh["answer"], 21)

    def test_answer_must_be_right_after_cut(self):
        sh, err, notes = self.fix({"end": 30, "answer": 25, "title": "Bí mật sắp lộ"})
        self.assertEqual(sh["ids"][-1], 24)                        # dời điểm cắt về ngay trước câu lời giải
        self.assertEqual(sh["answer"], 25)
        self.assertTrue(any("dời điểm cắt" in n for n in notes))

    def test_speed_up_to_fit_179_and_hard_cap(self):
        sh, err, _ = self.fix({"end": 7 + 62, "answer": 70, "title": "Dài vừa"})   # 63 câu × 3 s + nghỉ ≈ 206 s
        self.assertEqual(err, [])
        self.assertGreater(sh["speed"], 1.0)
        self.assertLessEqual(sh["speed"], 1.3)
        self.assertLessEqual(sh["est_s"], 179.05)
        built = (SP.PRE_S + 63 * 3.0 + 62 * sh["gap"] + SP.TAIL_S) / sh["speed"]   # đúng như titi.shorts.layout dựng
        self.assertLessEqual(built, 179.05)                       # Số 1 short 4 từng ra 180,3 s vì ước lượng thiếu lặng đầu/cuối
        _, err, _ = self.fix({"end": 7 + 80, "answer": 88, "title": "Quá dài"})    # ≈ 265 s
        self.assertTrue(any("trần" in e for e in err))

    def test_title_rules(self):
        _, err, _ = self.fix({"end": 10, "answer": 11, "title": "Anh ta định giết cả nhà tôi ngay đêm đó"})
        self.assertTrue(any("ký tự" in e for e in err))
        self.assertTrue(any("bạo lực" in e for e in err))


class Lint(unittest.TestCase):
    def test_lint_catches_gap_jump_and_wrong_start(self):
        seq = list(range(7, 100))
        ok = {"shorts": [{"k": 1, "ids": list(range(7, 20)), "answer": 20, "est_s": 50},
                         {"k": 2, "ids": list(range(20, 40)), "answer": 40, "est_s": 70}]}
        self.assertEqual(SP.lint_plan(ok, seq, 7, CFG), [])
        bad = copy.deepcopy(ok)
        bad["shorts"][0]["ids"] = [i for i in range(7, 20) if i != 12]          # thiếu câu giữa
        bad["shorts"][1]["ids"] = list(range(25, 40))                          # nhảy cóc
        bad["shorts"][1]["answer"] = 40
        errs = " | ".join(SP.lint_plan(bad, seq, 7, CFG))
        self.assertIn("không liền", errs)
        self.assertIn("bắt đầu ở 25, phải là 20", errs)
        one = {"shorts": [{"k": 1, "ids": list(range(8, 20)), "answer": 20, "est_s": 50}]}
        errs = " | ".join(SP.lint_plan(one, seq, 7, CFG))
        self.assertIn("1 Short", errs)
        self.assertIn("câu truyện đầu tiên", errs)


class _St:
    practice = True
    id = "000-thu"

    def __init__(self, d):
        self.d = d

    def p(self, *a):
        q = self.d.joinpath(*a)
        q.parent.mkdir(parents=True, exist_ok=True)
        return q


class PlanFlow(unittest.TestCase):
    """Short 1 bắt đầu ở câu truyện đầu tiên (bỏ câu ngoài truyện); lỗi code → chọn lại một lần, lấy bản tốt nhất. Không đọc nguội."""
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        st = self.st = _St(self.tmp)
        script = ["[BEAT:1]", "[DẪN] Câu móc mở đầu.", "[DẪN] Nghe cho trọn nhé.", "[DẪN] Truyện hay lắm."] + \
            [f"[DẪN] Câu số {i}." for i in range(5, 120)]
        st.p("script.txt").write_text("\n".join(script) + "\n", encoding="utf-8")
        st.p("voice", "lines.json").write_text(json.dumps({"lines": [{"i": i, "lineno": i, "text": script[i - 1][6:], "duration": 3.0,
                                                                     "file": f"lines/{i}.wav"} for i in range(2, 120)]}), encoding="utf-8")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_sequential_contiguous_retry_once(self):
        first = {"off_story": [3, 4], "first": 5, "shorts": [
            {"end": 30, "answer": 31, "title": "Mở đầu", "gist": "g"},
            {"end": 50, "answer": 51, "title": "Đẩy căng mà tiêu đề dài quá ba mươi ký tự", "gist": "g"}]}
        second = {"off_story": [3, 4], "first": 5, "shorts": [
            {"end": 30, "answer": 31, "title": "Mở đầu", "gist": "g"},
            {"end": 60, "answer": 61, "title": "Đẩy căng hơn", "gist": "g"}]}
        calls = []

        def llm(self_, prompt, *, role, step, **kw):
            calls.append(step)
            if step.startswith("shorts pick"):
                return copy.deepcopy(second if "LẦN TRƯỚC TRƯỢT" in prompt else first)
            raise AssertionError(f"không còn lượt gọi model nào ngoài chọn Short (đọc nguội đã bỏ): {step}")
        with mock.patch.object(SP.Ctx, "llm", llm):
            P = SP.plan(CFG, self.st)
        sh = P["shorts"]
        self.assertEqual(sh[0]["ids"], list(range(5, 31)))           # Short 1 = câu truyện đầu tiên, liền, bỏ câu ngoài truyện
        self.assertEqual(sh[1]["ids"][0], 31)                         # Short 2 bắt đầu ngay sau Short 1
        self.assertEqual(sh[1]["ids"], list(range(31, 61)))
        self.assertEqual(sh[1]["title"], "Đẩy căng hơn")              # bản chọn lại tốt hơn
        self.assertEqual(sum(1 for c in calls if c.startswith("shorts pick")), 2)
        self.assertEqual(P["lint"], [])
        self.assertEqual([x["id"] for x in P["off_story"]], [3, 4])
        md = (self.tmp / "shorts" / "plan.md").read_text(encoding="utf-8")
        self.assertIn("Câu lời giải (ngay sau", md)
        self.assertNotIn("Nghe cho trọn", md.split("Bỏ qua")[1].split("## Short 1")[1])


class Pages(unittest.TestCase):
    def test_each_short_gets_own_page(self):
        """Mỗi Short chọn trang qua sổ chống trùng với khóa riêng (story|shortk) → không trùng trang giữa các Short."""
        from titi import shorts as SH
        from titi.art.conf import settings
        from titi.art.ledger import Ledger
        tmp = Path(tempfile.mkdtemp())
        try:
            st = _St(tmp)
            A = settings()
            led = Ledger(A=A)
            led.path = tmp / "used.json"
            with mock.patch("titi.art.ledger.Ledger", return_value=led):
                w1 = SH.short_pages(CFG, st, 1, 120.0, A)
                w2 = SH.short_pages(CFG, st, 2, 150.0, A)
            k1 = {(w["page"]["family"], w["page"]["seed"]) for w in w1}
            k2 = {(w["page"]["family"], w["page"]["seed"]) for w in w2}
            self.assertTrue(w1 and w2)
            self.assertFalse(k1 & k2)
            self.assertAlmostEqual(w1[-1]["b"], 120.0, places=1)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


class Cover(unittest.TestCase):
    def test_cover_only_first_frames(self):
        """Bìa đè đúng `frames` khung đầu, từ khung kế giữ nguyên hình (chủ kênh 03/12/2026)."""
        import subprocess
        import numpy as np
        from PIL import Image
        from titi import shorts as SH
        from titi.art.conf import settings
        tmp = Path(tempfile.mkdtemp())
        try:
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=blue:s=108x192:r=15:d=1", "-c:v", "libx264",
                            "-pix_fmt", "yuv420p", str(tmp / "in.mp4")], check=True)
            Image.new("RGB", (1080, 1920), (255, 0, 0)).save(tmp / "c.png")
            SH.stamp_cover(tmp / "in.mp4", tmp / "c.png", tmp / "out.mp4", frames=5, A=settings())
            raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(tmp / "out.mp4"), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                                 capture_output=True, check=True).stdout
            fr = np.frombuffer(raw, np.uint8).reshape(-1, 192, 108, 3).astype(int)
            red = [bool(f[..., 0].mean() > 150 and f[..., 2].mean() < 100) for f in fr]
            self.assertEqual(red[:7], [True] * 5 + [False] * 2)
            self.assertEqual(len(fr), 15)                          # không chèn thêm khung, không lệch tiếng
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
