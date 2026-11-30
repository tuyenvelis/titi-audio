"""Bài tập (--practice), cổng nội dung sau G2 (verdict theo mã băm script.txt), duyệt chỉ ở terminal, đóng băng chữ (seo.plan/pack),
REVIEW.md tách Kỹ thuật / Nội dung."""
import copy
import hashlib
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from titi import config as C
from titi.util import TitiError

LABEL = "| Ti Ti Audio Số {n}"
DRAFT = {
    "summary": "Tái sinh đúng đêm kỷ niệm công ty, Vy đòi lại chiếc đồng hồ và lật ngược cái bẫy đổ tội.",
    "title_options": [
        {"type": "x", "keyword": "mẹ chồng độc ác", "title": "Mẹ Chồng Ném Đồng Hồ Giữa Tiệc, Tôi Lật Ngược Ván Cờ {L}"},
        {"type": "x", "keyword": "tái sinh báo thù", "title": "Tái Sinh Giữa Tiệc 300 Khách, Tôi Đòi Lại Đồng Hồ 2,3 Tỷ Của Sếp {L}"},
        {"type": "x", "keyword": "báo thù", "title": "Kiếp Trước Gánh Tội Thay Sếp, Kiếp Này Tôi Báo Thù Bằng Giấy Tờ {L}"},
    ],
    "thumbnail_text_options": ["ĐỒNG HỒ 2,3 TỶ", "KIẾP NÀY KHÁC RỒI"],
    "hashtags": ["#TruyenBaoThu"],
    "chapters": [{"beat": 1, "label": "Đêm tiệc"}, {"beat": 2, "label": "Cái bẫy"}, {"beat": 3, "label": "Lật ngược"}],
}
BIBLE = {"logline": "Tái sinh đúng đêm kỷ niệm công ty, trưởng phòng Ngọc Vy đòi lại chiếc đồng hồ hai tỷ ba rồi lật ngược cái bẫy "
                    "đổ tội của sếp cũ, báo thù bằng giấy tờ.",
         "motif_tags": ["tái_sinh", "báo_thù", "phản_đòn_công_sở"],
         "characters": [{"key": "Vy", "name": "Phạm Ngọc Vy", "role": "trưởng phòng"}, {"key": "Minh", "name": "Trịnh Khải Minh", "role": "sếp"}],
         "family": {"persons": [], "parents": [], "marriages": []}}
SCRIPT = "[PART:1]\n[BEAT:1]\n[DẪN] Kiếp trước tôi gánh tội thay sếp. Kiếp này tôi tái sinh giữa tiệc ba trăm khách.\n"


class Base(unittest.TestCase):
    def setUp(self):
        p = mock.patch("titi.thumb.concepts", side_effect=TitiError("không gọi LLM trong test"))   # seo.plan → chữ seo_draft
        p.start()
        self.addCleanup(p.stop)
        self.tmp = Path(tempfile.mkdtemp())
        base = C.load()
        pipe = copy.deepcopy(base.pipeline)
        pipe["paths"].update({"stories": str(self.tmp / "stories"), "registry": str(self.tmp / "r.json"), "sfx": str(self.tmp / "sfx"),
                              "visual": str(self.tmp / "vis")})
        pipe["proof"] = {"auto": False, "commit": False}
        ch = copy.deepcopy(base.channel)
        ch["title"]["label_format"] = LABEL
        self.cfg = C.Config(**{**base.__dict__, "pipeline": pipe, "channel": ch})

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def story(self, practice=False):
        from titi.project import Story
        st = Story.create(self.cfg, "thử", practice=practice)
        lab = "| Ti Ti Audio · Bài tập" if practice else LABEL.format(n=st.index)
        d = json.loads(json.dumps(DRAFT, ensure_ascii=False).replace("{L}", lab))
        st.p("seo_draft.json").write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
        st.p("bible.json").write_text(json.dumps(BIBLE, ensure_ascii=False), encoding="utf-8")
        st.p("script.txt").write_text(SCRIPT, encoding="utf-8")
        st.mark("ingest")
        st.mark("remake")
        return Story(self.cfg, str(st.dir))

    def verdict(self, st, ok=True, stage="G2"):
        st.p("adapt").mkdir(exist_ok=True)
        sha = hashlib.sha1(st.p("script.txt").read_bytes()).hexdigest()
        st.p("adapt", "verdict.json").write_text(json.dumps({"stage": stage, "pass": ok, "script_sha": sha, "failures": [] if ok else
                                                             [{"check": "x", "severity": "S1", "msg": "sai nhân vật"}], "needs_review": []}),
                                                 encoding="utf-8")


class TestPractice(Base):
    def test_practice_story_no_number_no_registry(self):
        from titi.project import Story
        st = self.story(practice=True)
        self.assertTrue(st.practice)
        self.assertTrue(st.id.startswith("p001-"))
        self.assertEqual(st.num_text, "Bài tập")
        self.assertEqual(st.ref, "p1")
        self.assertFalse((self.tmp / "r.json").exists())                    # sổ số thật không đổi
        self.assertEqual(Story(self.cfg, "p1").dir, st.dir)
        real = Story.create(self.cfg, "thật")
        self.assertEqual(real.index, 1)                                     # số thật bắt đầu từ 1, không bị bài tập chiếm
        from titi.visual import label_of
        self.assertEqual(label_of(st)["num"], "Bài tập")
        from titi.seo import title_label
        self.assertNotIn("Số", title_label(self.cfg, st))

    def test_practice_writes_nothing_real(self):
        st = self.story(practice=True)
        from titi import ingest as I
        with mock.patch.object(I, "_record_used") as rec:
            I._used(st, story=st.id, bvid="BV1")
            rec.assert_not_called()
        from titi.proof import build
        with self.assertRaises(TitiError):
            build(self.cfg, st, commit=False)
        from titi.seo import plan
        P = plan(self.cfg, st)
        self.assertFalse((self.tmp / "r.json").exists())
        self.assertTrue(all("số" not in t for t in P["tags"][:3]))
        self.assertEqual(P["label"]["num"], "Bài tập")


class TestContentGate(Base):
    def test_verdict_hash(self):
        from titi import content_gate as G
        st = self.story()
        self.assertFalse(G.status(st)["ok"])
        with self.assertRaises(TitiError):
            G.require(self.cfg, st, "voice")
        self.verdict(st)
        self.assertTrue(G.status(st)["ok"])
        G.require(self.cfg, st, "voice")
        self.assertIn("khớp", G.review_line(st))
        st.p("script.txt").write_text(SCRIPT + "[DẪN] Thêm một câu.\n", encoding="utf-8")   # kịch bản đổi sau verdict
        s = G.status(st)
        self.assertFalse(s["ok"])
        self.assertFalse(s["current"])
        self.assertIn("không khớp", G.review_line(st))
        self.verdict(st, ok=False)
        self.assertIn("CHƯA ĐẠT", G.review_line(st))

    def test_cli_blocks_post_g2_commands(self):
        from titi import cli
        st = self.story()
        with mock.patch.object(C, "load", return_value=self.cfg), mock.patch("titi.cli.cmd_voice") as v:
            with self.assertRaises(SystemExit):
                cli.main(["voice", str(st.dir)])
            v.assert_not_called()


class TestApprove(Base):
    def test_approve_needs_tty(self):
        from titi import cli
        st = self.story()
        a = mock.Mock(id=str(st.dir), gate="1", note="", force=None)
        with mock.patch.object(cli, "_tty", return_value=False):
            with self.assertRaises(TitiError) as cm:
                cli.cmd_approve(self.cfg, a)
        self.assertIn("terminal", str(cm.exception))

    def test_approve_retype_and_gates(self):
        from titi import cli
        from titi.project import Story
        from titi.seo import plan
        st = self.story()
        a = mock.Mock(id=str(st.dir), gate="1", note="", force=None)
        with mock.patch.object(cli, "_tty", return_value=True), mock.patch("builtins.input", return_value="99"), \
                mock.patch("titi.lint.gate_errors", return_value=[]):
            with self.assertRaises(TitiError):                      # gõ sai số truyện
                cli.cmd_approve(self.cfg, a)
        with mock.patch.object(cli, "_tty", return_value=True), mock.patch("builtins.input", return_value=str(st.index)), \
                mock.patch("titi.lint.gate_errors", return_value=[]):
            with self.assertRaises(TitiError) as cm:                # chưa có verdict
                cli.cmd_approve(self.cfg, a)
            self.assertIn("G2", str(cm.exception))
            self.verdict(st)
            with self.assertRaises(TitiError):                      # chưa đóng băng chữ
                cli.cmd_approve(self.cfg, a)
            plan(self.cfg, Story(self.cfg, str(st.dir)))
            cli.cmd_approve(self.cfg, a)
        self.assertTrue(Story(self.cfg, str(st.dir)).done("gate1"))

    def test_gate2_content_not_forceable(self):
        from titi import cli
        from titi.project import Story
        st = self.story()
        st.mark("qa")
        st.p("qa_final.json").write_text(json.dumps({"pass": False, "errors": ["x"], "warnings": []}), encoding="utf-8")
        st = Story(self.cfg, str(st.dir))
        with self.assertRaises(TitiError):
            cli.approve_gate(self.cfg, st, "2", force="chấp nhận")       # nội dung chưa đạt → --force cũng không qua
        self.verdict(st)
        with self.assertRaises(TitiError):
            cli.approve_gate(self.cfg, st, "2")                          # QA kỹ thuật chưa đạt
        cli.approve_gate(self.cfg, st, "2", force="đã nghe lại, lỗi giả")
        self.assertTrue(Story(self.cfg, str(st.dir)).done("gate2"))

    def test_practice_auto_approve_still_gated(self):
        from titi import cli
        from titi.project import Story
        from titi.seo import plan
        st = self.story(practice=True)
        with mock.patch("titi.lint.gate_errors", return_value=[]):
            self.assertFalse(cli.auto_approve_practice(self.cfg, st, "1"))   # chưa có verdict → không tự duyệt
            self.verdict(st)
            plan(self.cfg, Story(self.cfg, str(st.dir)))
            self.assertTrue(cli.auto_approve_practice(self.cfg, Story(self.cfg, str(st.dir)), "1"))
        real = self.story()
        with self.assertRaises(TitiError):
            cli.auto_approve_practice(self.cfg, real, "1")


class TestTextFreeze(Base):
    def test_plan_entities_and_freeze(self):
        from titi.project import Story
        from titi.seo import frozen, plan
        st = self.story()
        P = plan(self.cfg, st)
        self.assertNotIn("Mẹ Chồng", P["title"])                       # phương án có thực thể truyện không có → loại
        self.assertTrue(P["options"][0]["entity_errors"])
        self.assertNotIn("chồng", P["keyword"]["primary"])
        self.assertEqual(frozen(st)["title"], P["title"])
        self.assertIn("script.txt", P["inputs"])
        self.assertEqual(P["thumb_texts"][0]["text"], "ĐỒNG HỒ 2,3 TỶ")
        with self.assertRaises(TitiError):
            plan(self.cfg, Story(self.cfg, str(st.dir)), choose=0)      # chọn tay phương án sai thực thể → từ chối
        # đã dựng hình rồi đổi tiêu đề → báo bước phải làm lại + phút, cần xác nhận ở terminal
        st = Story(self.cfg, str(st.dir))
        for s in ("voice", "audio", "visual", "shorts"):
            st.state["steps"][s] = {"status": "done"}
        st.save()
        other = 2 if P["title_choice"] == 1 else 1
        with self.assertRaises(TitiError) as cm:
            plan(self.cfg, Story(self.cfg, str(st.dir)), choose=other)
        self.assertIn("visual", str(cm.exception))
        self.assertIn("phút", str(cm.exception))
        self.assertEqual(frozen(st)["title"], P["title"])               # chưa xác nhận → giữ bản cũ
        with mock.patch("sys.stdin.isatty", return_value=True), mock.patch("sys.stdout.isatty", return_value=True), \
                mock.patch("builtins.input", return_value=str(st.index)):
            P2 = plan(self.cfg, Story(self.cfg, str(st.dir)), choose=other)
        st = Story(self.cfg, str(st.dir))
        self.assertNotEqual(P2["title"], P["title"])
        self.assertEqual(st.state["steps"]["visual"]["status"], "stale")
        self.assertEqual(st.state["steps"]["shorts"]["status"], "stale")
        self.assertIn("visual", P2["rebuild"]["minutes"])

    def test_pack_uses_frozen(self):
        from titi.project import Story
        from titi.seo import pack, plan
        st = self.story()
        P = plan(self.cfg, st)
        st.p("timeline.json").write_text(json.dumps({"duration": 300.0, "beats": [{"n": 1, "at": 0}, {"n": 2, "at": 100}, {"n": 3, "at": 200}],
                                                    "lines": [{"start": 0.5, "end": 2.0, "text": "Xin chào."}], "ad_breaks": [150.0]}),
                                         encoding="utf-8")
        st = Story(self.cfg, str(st.dir))
        st.state["steps"]["audio"] = {"status": "done"}
        st.save()
        M = pack(self.cfg, Story(self.cfg, str(st.dir)))
        self.assertEqual(M["title"], P["title"])
        self.assertEqual(len(M["chapters"]), 3)
        self.assertTrue(st.p("upload", "captions.srt").exists())
        self.assertIn(P["title"], st.p("upload", "metadata.md").read_text(encoding="utf-8"))

    def test_old_state_seo_migrates(self):
        from titi.project import Story
        st = self.story()
        st.state["steps"]["seo"] = {"status": "done"}
        st.state["steps"].pop("seo_plan", None)
        st.save()
        st2 = Story(self.cfg, str(st.dir))
        self.assertTrue(st2.done("seo_plan") and st2.done("seo_pack"))


class TestReviewLines(Base):
    def test_review_md_two_lines(self):
        from titi.qa import _review_md
        st = self.story()
        self.verdict(st)
        from titi.content_gate import review_line
        res = {"pass": False, "errors": ["Độ lớn sai"], "warnings": [], "content": {"line": review_line(st)}}
        md = _review_md(self.cfg, st, {"duration": 100.0, "lines": []}, [], res, {"title": "T"})
        self.assertIn("- Kỹ thuật: CHƯA ĐẠT", md)
        self.assertIn("- Nội dung (verdict G2, mã băm khớp): ĐẠT", md)


if __name__ == "__main__":
    unittest.main()
