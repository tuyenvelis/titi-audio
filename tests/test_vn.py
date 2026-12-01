"""Lint không còn luật shot, và luật DUYỆT 1 (chặn bằng cổng nội dung, chỉ chạy trong terminal). Phần Việt hóa ảnh thumbnail
mẫu B đã cất ở legacy/titi_thumb_b/. Không gọi LLM thật."""
import copy
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from titi import config as C
from titi.lint import lint
from titi.project import Story
from titi.script import parse
from titi.util import TitiError

CFG = C.load()
BIBLE = {"target_minutes": 1,
         "characters": [
             {"key": "Lan", "name": "Nguyễn Ngọc Lan", "age": 27, "voice": "NỮ_trẻ", "archetype": "con_dau_que",
              "appearance": "slender Vietnamese woman, 27, cream cotton blouse"},
             {"key": "Lan_8tuoi", "variant_of": "Lan", "age": 8, "appearance": "thin Vietnamese girl, 8, blue school uniform"},
             {"key": "bà_Hồng", "name": "Trần Thị Hồng", "age": 58, "voice": "NỮ_trung_niên", "archetype": "me_chong_quyen_quy",
              "appearance": "elegant Vietnamese woman, 58, dark green silk blouse"}],
         "beats": [{"n": 1, "scene": "villa_living"}, {"n": 2, "scene": "family_feast"}],
         "hook": {"peak_moment_beat": 2}}


def script(body: str) -> str:
    return "[PART:1]\n[BEAT:1]\n[SCENE:villa_living]\n[NL:VỪA]\n" + body + "\n[DẪN] Một câu.\n"


def issues(text: str, bible=None, rules=("việt_hóa", "nhân_vật")):
    rep = lint(parse(text), CFG, bible or BIBLE, index=1)
    return [i for i in rep.issues if i.rule in rules]


class LintVN(unittest.TestCase):
    def test_no_shot_rules(self):
        rep = lint(parse(script("[DẪN] Lan đứng dưới mưa.")), CFG, BIBLE, index=1)
        self.assertFalse({"shot", "shot_tuổi", "shot_nhân_vật", "cận_cảnh"} & {i.rule for i in rep.issues})
        self.assertNotIn("shots", rep.stats)


class TmpStory(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        pipe = copy.deepcopy(CFG.pipeline)
        pipe["paths"].update({"stories": str(self.tmp / "stories"), "registry": str(self.tmp / "registry.json"),
                              "cache": str(self.tmp / "cache")})
        self.cfg = C.Config(**{**CFG.__dict__, "pipeline": pipe})
        self.st = Story.create(self.cfg, "thử việt hóa")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)


class RemakeRules(TmpStory):
    def test_gate1_blocked_without_content_verdict(self):
        """Cổng lint trùng đã bỏ (audit mục 14): DUYỆT 1 chặn bằng cổng nội dung (verdict G2 + mã băm script)."""
        from titi import cli
        self.st.p("bible.json").write_text(json.dumps(BIBLE, ensure_ascii=False), encoding="utf-8")
        self.st.p("script.txt").write_text(script("[NAM:Minh|vui] Chào."), encoding="utf-8")
        self.st.mark("remake")
        a = mock.Mock(id=str(self.st.dir), gate="1", note="", force=None)
        with mock.patch.object(cli, "_tty", return_value=True), mock.patch("builtins.input", return_value=str(self.st.index)):
            with self.assertRaises(TitiError) as cm:
                cli.cmd_approve(self.cfg, a)
        self.assertIn("nội dung", str(cm.exception))
        self.assertFalse(Story(self.cfg, str(self.st.dir)).done("gate1"))

    def test_approve_refused_without_tty(self):
        from titi import cli
        self.st.mark("remake")
        a = mock.Mock(id=str(self.st.dir), gate="1", note="", force=None)
        with mock.patch.object(cli, "_tty", return_value=False):
            with self.assertRaises(TitiError) as cm:
                cli.cmd_approve(self.cfg, a)
        self.assertIn("terminal", str(cm.exception))
        self.assertFalse(Story(self.cfg, str(self.st.dir)).done("gate1"))


if __name__ == "__main__":
    unittest.main()
