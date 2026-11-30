"""Provider claude_code (phân loại kết quả `claude -p`) và remake chạy tiếp sau khi hết hạn mức — không gọi LLM thật."""
import copy
import json
import re
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from titi import config as C
from titi import llm, remake
from titi.project import Story


def res(result, *, is_error=False, status=None, reason="completed", stop="end_turn"):
    return {"type": "result", "result": result, "is_error": is_error, "api_error_status": status,
            "terminal_reason": reason, "stop_reason": stop}


class Classify(unittest.TestCase):
    def test_kinds(self):
        self.assertEqual(llm.classify_cc(res("Xin chào"), "", ""), ("ok", "Xin chào"))
        self.assertEqual(llm.classify_cc(res("Not logged in · Please run /login", is_error=True, reason="api_error"), "", "")[0], "login")
        self.assertEqual(llm.classify_cc(res("Claude AI usage limit reached|1764412800", is_error=True), "", "")[0], "quota")
        self.assertEqual(llm.classify_cc(res("You've hit your limit · resets 3pm (Asia/Saigon)", is_error=True), "", "")[0], "quota")
        self.assertEqual(llm.classify_cc(res("API Error: 529 Overloaded", is_error=True, status=529), "", "")[0], "transient")
        self.assertEqual(llm.classify_cc(res("x", is_error=True, status=429), "", "")[0], "quota")
        self.assertEqual(llm.classify_cc(None, "", "Error: Claude AI usage limit reached")[0], "quota")
        self.assertEqual(llm.classify_cc(None, "", "something odd")[0], "error")

    def test_reset_time(self):
        self.assertRegex(llm.quota_reset("Claude AI usage limit reached|1764412800"), r"^\d\d:\d\d \d\d/\d\d$")
        self.assertEqual(llm.quota_reset("You've hit your limit · resets 3pm (Asia/Saigon)"), "3pm (Asia/Saigon)")
        self.assertEqual(llm.quota_reset("no info"), "")

    def test_call_no_tools_stdin(self):
        cfg = C.load()
        cfg = C.Config(**{**cfg.__dict__, "pipeline": {**cfg.pipeline, "llm": {**cfg.pipeline["llm"], "provider": "claude_code",
                                                                                 "claude_bin": "claude", "model": "sonnet"}}})
        seen = {}

        def fake_run(cmd, input=None, **kw):
            seen["cmd"], seen["input"] = cmd, input
            return mock.Mock(stdout=json.dumps(res("KẾT QUẢ")).encode(), stderr=b"", returncode=0)

        with mock.patch.object(llm.shutil, "which", return_value="claude"), mock.patch.object(llm.subprocess, "run", fake_run):
            self.assertEqual(llm.complete(cfg, "Viết một câu."), "KẾT QUẢ")
        cmd = seen["cmd"]
        self.assertIn("-p", cmd)
        self.assertEqual(cmd[cmd.index("--tools") + 1], "")          # không tool → không sửa file
        self.assertEqual(cmd[cmd.index("--model") + 1], "sonnet")
        self.assertEqual(seen["input"].decode("utf-8"), "Viết một câu.")   # prompt qua stdin

    def test_transient_retry_then_quota(self):
        cfg = C.load()
        cfg = C.Config(**{**cfg.__dict__, "pipeline": {**cfg.pipeline, "llm": {**cfg.pipeline["llm"], "provider": "claude_code",
                                                                                 "claude_bin": "claude", "retries": 2}}})
        outs = [res("API Error: 529 Overloaded", is_error=True, status=529), res("Claude AI usage limit reached|1764412800", is_error=True)]

        def fake_run(cmd, input=None, **kw):
            return mock.Mock(stdout=json.dumps(outs.pop(0)).encode(), stderr=b"", returncode=1)

        with mock.patch.object(llm.shutil, "which", return_value="claude"), mock.patch.object(llm.subprocess, "run", fake_run), \
                mock.patch.object(llm.time, "sleep") as sl:
            with self.assertRaises(llm.LLMQuotaError) as cm:
                llm.complete(cfg, "x")
        self.assertEqual(sl.call_count, 1)                           # quá tải: chờ rồi thử lại
        self.assertTrue(cm.exception.reset_at)                       # hết hạn mức: dừng ngay, có giờ


BIBLE = {"five_lines": ["a"] * 5, "twenty_lines": ["x"] * 20,
         "characters": [{"key": "Lan", "name": "Lan", "role": "con dâu", "archetype": "con_dau_que", "voice": "NỮ_trẻ"}],
         "loops": [{"id": "L0", "question": "?", "open_min": 0, "close_min": 1}],
         "beats": [{"n": i, "event": f"e{i}", "energy": "VỪA", "scene": "family_feast"} for i in (1, 2, 3)],
         "hook": {"peak_moment_beat": 2},
         "parts": [{"part": 1, "beats": [1], "target_min": 1}, {"part": 2, "beats": [2], "target_min": 1}, {"part": 3, "beats": [3], "target_min": 1}]}
QA = {"pass": True, "issues": [], "rewrite_beats": [], "title_options": [{"type": "tò_mò", "title": "Tiêu đề | Ti Ti Audio 1"}],
      "summary": "s", "thumbnail_text_options": ["A"], "chapters": [], "shorts": [], "hashtags": ["#TiTiAudio"], "scores": {}}


class Resume(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        base = C.load()
        pipe = copy.deepcopy(base.pipeline)
        pipe["paths"].update({"stories": str(self.tmp / "stories"), "registry": str(self.tmp / "registry.json")})
        pipe["remake"]["max_fix_rounds"] = 0
        pipe["remake"]["part_rewrite"] = False   # kịch bản giả rất ngắn: không viết lại theo ngân sách âm tiết
        pipe["remake"]["logic_audit"] = False    # bible giả: không gọi vòng kiểm logic / sửa bible (đếm lần gọi bible)
        pipe["remake"]["bible_fix_rounds"] = 0
        self.cfg = C.Config(**{**base.__dict__, "pipeline": pipe})
        self.st = Story.create(self.cfg, "thử chạy tiếp")
        (self.st.p("source.txt")).write_text("原文", encoding="utf-8")
        self.st.mark("ingest")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_quota_mid_write_then_resume(self):
        calls = {"bible": 0, "part": [], "qa": 0}

        def cj(cfg, prompt, **kw):
            if kw.get("temperature") == 0.3:
                calls["qa"] += 1
                return QA
            calls["bible"] += 1
            return copy.deepcopy(BIBLE)

        def make_complete(fail_on):
            def comp(cfg, prompt, **kw):
                m = re.search(r"Phần cần viết: (\d+)", prompt)
                n = int(m.group(1)) if m else 0
                if n == fail_on:
                    raise llm.LLMQuotaError("Hết hạn mức Claude: usage limit reached", "15:00 29/11")
                calls["part"].append(n)
                return f"[PART:{n}]\n[BEAT:{n}]\n[SCENE:family_feast]\n[NL:VỪA]\n[DẪN] Phần {n}.\n"
            return comp

        with mock.patch.object(llm, "complete_json", cj), mock.patch.object(llm, "complete", make_complete(2)):
            with self.assertRaises(llm.LLMQuotaError) as cm:
                remake.remake(self.cfg, self.st)
        msg = str(cm.exception)
        self.assertIn(f"titi remake {self.st.index}", msg)
        self.assertIn("15:00 29/11", msg)
        self.assertIn("part_01.txt", msg)
        self.assertTrue(self.st.p("bible.json").exists())
        self.assertTrue(remake.part_file(self.st, 1).exists())
        self.assertFalse(remake.part_file(self.st, 2).exists())
        self.assertEqual((calls["bible"], calls["part"]), (1, [1]))

        with mock.patch.object(llm, "complete_json", cj), mock.patch.object(llm, "complete", make_complete(-1)):
            remake.remake(self.cfg, Story(self.cfg, str(self.st.dir)))
        self.assertEqual(calls["bible"], 1)                 # bible không gọi lại
        self.assertEqual(calls["part"], [1, 2, 3])          # phần 1 không viết lại
        self.assertEqual(calls["qa"], 1)
        text = self.st.p("script.txt").read_text(encoding="utf-8")
        self.assertEqual([l for l in text.splitlines() if l.startswith("[PART")], ["[PART:1]", "[PART:2]", "[PART:3]"])

        with mock.patch.object(llm, "complete_json", cj), mock.patch.object(llm, "complete", make_complete(-1)):
            remake.remake(self.cfg, Story(self.cfg, str(self.st.dir)), from_step="qa")
        self.assertEqual((calls["part"], calls["qa"]), ([1, 2, 3], 2))   # --from qa: chỉ chấm lại

    def test_qa_reused_when_script_unchanged(self):
        calls = {"qa": 0}

        def cj(cfg, prompt, **kw):
            if kw.get("temperature") == 0.3:
                calls["qa"] += 1
                return QA
            return copy.deepcopy(BIBLE)

        comp = lambda cfg, prompt, **kw: "[PART:1]\n[BEAT:1]\n[DẪN] x.\n"  # noqa: E731
        with mock.patch.object(llm, "complete_json", cj), mock.patch.object(llm, "complete", comp):
            b = remake.run_bible(self.cfg, self.st)
            remake.run_qa(self.cfg, self.st, b, "[PART:1]\n[DẪN] a.\n")
            remake.run_qa(self.cfg, self.st, b, "[PART:1]\n[DẪN] a.\n")
            self.assertEqual(calls["qa"], 1)
            remake.run_qa(self.cfg, self.st, b, "[PART:1]\n[DẪN] b.\n")
            self.assertEqual(calls["qa"], 2)


if __name__ == "__main__":
    unittest.main()
