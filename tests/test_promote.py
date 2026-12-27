"""Đổi bài tập → truyện thật (`titi promote`, chủ kênh 27/12/2026) và tạm ngưng Short (`shorts.enabled: false`)."""
import json
import unittest
from unittest import mock

from tests.test_gates_practice import Base
from titi.util import read_json, read_text, write_json, write_text

OLD = "[DẪN] Đây là Ti Ti Audio, bài tập luyện chuyển thể."


class Promote(Base):
    def practice_story(self):
        from titi.adapt import gates
        st = self.story(practice=True)
        write_text(st.p("script.txt"), f"[PART:1]\n[BEAT:1]\n[DẪN] Câu móc.\n{OLD}\n[DẪN] Kết.\n{OLD}\n")
        write_text(st.p("write", "script_draft.txt"), f"{OLD}\n[DẪN] Kết.\n")
        write_json(st.p("adapt", "localization.json"), {"motifs": ["a"], "logline": "x", "keys": {}})
        write_json(st.p("write", "outline.json"), {"scenes": []})
        gates.write_verdict(st, "G2", [{"severity": "S4", "msg": "nhẹ", "line": 1}], [], practice=True)
        for s in ("ingest", "remake", "seo_plan", "gate1", "voice", "qa", "gate2"):
            st.mark(s)
        return st

    def run_promote(self, st, failures=()):
        from titi.promote import promote
        with mock.patch("titi.adapt.review.final_checks", return_value=list(failures)), \
             mock.patch("titi.write.check.trends_in_script", return_value=[]), \
             mock.patch("titi.write.outline.trends", return_value=[]), \
             mock.patch("titi.write.outline.record_outline") as ro, \
             mock.patch("titi.adapt.localize.record_used_names") as rn, \
             mock.patch("titi.adapt.localize.bible_view", return_value={}):
            new = promote(self.cfg, st)
        return new, ro, rn

    def test_promote_numbers_label_and_regate(self):
        st = self.practice_story()
        new, ro, rn = self.run_promote(st)
        self.assertFalse(new.practice)
        self.assertEqual(new.index, 1)
        self.assertTrue(new.dir.name.startswith("001-"))
        self.assertFalse(st.dir.exists())
        txt = read_text(new.p("script.txt"))
        self.assertNotIn("bài tập", txt)
        self.assertEqual(txt.count("[DẪN] Đây là Ti Ti Audio, truyện số một."), 2)
        self.assertNotIn("bài tập", read_text(new.p("write", "script_draft.txt")))
        from titi.adapt import gates
        v = gates.last_g2(new)
        self.assertTrue(v["pass"])
        self.assertFalse(v["practice"])
        self.assertEqual(v["inputs"]["promoted_from"], st.ref)
        ro.assert_called_once()
        rn.assert_called_once()
        reg = read_json(self.tmp / "r.json")
        self.assertEqual(reg["items"]["1"]["motifs"], ["a"])
        self.assertTrue(new.done("remake"))
        for s in ("gate1", "voice", "qa", "gate2"):
            self.assertFalse(new.done(s), s)          # duyệt 1/2 + thành phẩm làm lại

    def test_blocking_failure_keeps_not_pass(self):
        st = self.practice_story()
        new, ro, rn = self.run_promote(st, [{"severity": "chặn", "msg": "lỗi", "line": 3}])
        from titi.adapt import gates
        self.assertFalse(gates.last_g2(new)["pass"])
        ro.assert_not_called()

    def test_refuse_real_story(self):
        from titi.promote import promote
        from titi.util import TitiError
        with self.assertRaises(TitiError):
            promote(self.cfg, self.story(practice=False))



class WriteFixlines(Base):
    """`titi fixlines` cho luồng sáng tác (truyện 2, 27/12/2026): trước đây chỉ chạy luồng chuyển thể → báo «chưa có kịch bản qua G2»."""
    def story_g2(self):
        from titi.adapt import gates
        st = self.story()
        write_text(st.p("script.txt"), "[BEAT:1]\n[DẪN] Câu một.\n[NAM:Bảo|sợ @Nhung] Mẹ ơi! Có chú lạ!\n[DẪN] Câu ba.\n")
        write_json(st.p("adapt", "localization.json"), {"motifs": ["a"], "logline": "x", "keys": {}, "persons": [], "family": []})
        write_json(st.p("write", "outline.json"), {"scenes": []})
        gates.write_verdict(st, "G2", [{"check": "lint:danh_xưng", "severity": "chặn", "msg": "chú", "line": 3}], [],
                            practice=False, inputs={"flow": "sáng_tác"})
        st.mark("remake", pass_=False)
        return st

    def run_fix(self, st, reply, after=()):
        from titi.write import fixlines
        with mock.patch("titi.write.WCtx.llm", return_value=reply), \
             mock.patch("titi.write.script.body_checks", return_value=[]), \
             mock.patch("titi.adapt.review.final_checks", return_value=list(after)), \
             mock.patch("titi.write.check.trends_in_script", return_value=[]), \
             mock.patch("titi.write.outline.trends", return_value=[]), \
             mock.patch("titi.write.outline.record_outline"), \
             mock.patch("titi.adapt.localize.record_used_names"), \
             mock.patch("titi.adapt.localize.bible_view", return_value={}):
            return fixlines(self.cfg, st, {3: "bỏ chữ chú"})

    def test_fixes_only_listed_line_and_regates(self):
        st = self.story_g2()
        r = self.run_fix(st, {"lines": {"3": "[NAM:Bảo|sợ @Nhung] Mẹ ơi! Có người lạ!"}})
        self.assertEqual(r["fixed"], [3])
        self.assertTrue(r["verdict"]["pass"])
        self.assertEqual(read_text(st.p("script.txt")).splitlines()[2], "[NAM:Bảo|sợ @Nhung] Mẹ ơi! Có người lạ!")
        self.assertTrue(st.done("remake"))

    def test_line_outside_list_cancels(self):
        st = self.story_g2()
        r = self.run_fix(st, {"lines": {"2": "[DẪN] Đổi lén.", "3": "[NAM:Bảo|sợ @Nhung] Mẹ ơi! Có người lạ!"}},
                         after=[{"check": "lint:danh_xưng", "severity": "chặn", "msg": "chú", "line": 3}])
        self.assertEqual(r["fixed"], [])
        self.assertFalse(r["verdict"]["pass"])
        self.assertIn("Có chú lạ", read_text(st.p("script.txt")))

class ShortsOff(Base):
    def test_short_items_empty_when_off(self):
        from titi.project import short_items, shorts_on
        st = self.story()
        write_json(st.p("shorts", "shorts.json"), [{"k": 1, "file": "short_1.mp4", "title": "t"}])
        write_text(st.p("shorts", "short_1.mp4"), "x")
        self.cfg.pipeline["shorts"]["enabled"] = True
        self.assertEqual(len(short_items(self.cfg, st)), 1)
        self.cfg.pipeline["shorts"]["enabled"] = False
        self.assertFalse(shorts_on(self.cfg))
        self.assertEqual(short_items(self.cfg, st), [])

    def test_goi_dang_drops_old_shorts_when_off(self):
        """Số 1: thư mục shorts/ cũ từ bản bài tập không được lọt vào gói đăng khi Short tạm ngưng."""
        from titi.goi_dang import build
        st = self.story()
        write_text(st.p("final.mp4"), "v")
        write_json(st.p("shorts", "shorts.json"), [{"k": 1, "file": "short_1.mp4", "title": "t"}])
        write_text(st.p("shorts", "short_1.mp4"), "x")
        write_text(st.p("goi_dang", "short_1.mp4"), "cũ")
        self.cfg.pipeline["shorts"]["enabled"] = False
        out = build(self.cfg, st)
        names = {f.name for f in out.iterdir()}
        self.assertIn("video_dai.mp4", names)
        self.assertFalse(any(n.startswith("short_") for n in names))
        self.assertNotIn("SHORTS", read_text(out / "GOI_DANG.txt"))


class OneClosingQuestion(unittest.TestCase):
    def test_commentary_question_dropped(self):
        """p7: lời bình tự kết bằng câu hỏi + câu hỏi bình luận của bước viết → chỉ giữ câu của bước viết."""
        from types import SimpleNamespace
        from titi.write import script as SC
        q = "[DẪN] Nếu là bạn, bạn có tha không?"
        body = ["[BEAT:1]", "[DẪN] Kết truyện.", q]
        seen = {}

        def fin(ctx, loc, core, comment=None, recheck=None):
            seen["comment"] = comment
            return core + comment, {"warnings": []}
        ctx = SimpleNamespace(cfg=SimpleNamespace(channel={"label": "Ti Ti Audio"}), st=SimpleNamespace(practice=False, index=1))
        with mock.patch("titi.adapt.commentary.make", return_value={"lines": ["[DẪN] Mình nghĩ vậy.", "[DẪN] Còn bạn, bạn có tha không?"]}), \
             mock.patch("titi.adapt.review.finalize", side_effect=fin):
            SC.finalize(ctx, {}, body, "", None)
        self.assertEqual(seen["comment"], ["[DẪN] Mình nghĩ vậy.", q])


if __name__ == "__main__":
    unittest.main()


class HooksStale(unittest.TestCase):
    def test_hooks_older_than_script_is_stale(self):
        import os
        import tempfile
        from pathlib import Path
        from titi.hooks import stale

        class S:
            def __init__(self, d):
                self.d = Path(d)

            def p(self, *a):
                return self.d.joinpath(*a)
        with tempfile.TemporaryDirectory() as d:
            st = S(d)
            st.p("upload").mkdir()
            st.p("upload", "hooks.json").write_text("{}", encoding="utf-8")
            st.p("script.txt").write_text("x", encoding="utf-8")
            os.utime(st.p("upload", "hooks.json"), (1000, 1000))
            self.assertTrue(stale(st))
            os.utime(st.p("upload", "hooks.json"), (4e9, 4e9))
            self.assertFalse(stale(st))
