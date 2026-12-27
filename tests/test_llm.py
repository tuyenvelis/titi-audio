"""Provider claude_code (phân loại kết quả `claude -p`) (remake mới: tests/test_adapt*.py) — không gọi LLM thật."""
import copy
import json
import re
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from titi import config as C
from titi import llm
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

        def fake_stream(cmd, data, cwd, stall_s, label=""):
            seen["cmd"], seen["input"] = cmd, data
            return json.dumps(res("KẾT QUẢ")) + "\n", "", False

        with mock.patch.object(llm.shutil, "which", return_value="claude"), mock.patch.object(llm, "_run_stream", fake_stream):
            self.assertEqual(llm.complete(cfg, "Viết một câu."), "KẾT QUẢ")
        cmd = seen["cmd"]
        self.assertIn("-p", cmd)
        self.assertEqual(cmd[cmd.index("--tools") + 1], "")          # không tool → không sửa file
        self.assertEqual(cmd[cmd.index("--model") + 1], "sonnet")
        self.assertEqual(seen["input"].decode("utf-8"), "Viết một câu.")   # prompt qua stdin

    def _cfg(self, **llm_over):
        cfg = C.load()
        return C.Config(**{**cfg.__dict__, "pipeline": {**cfg.pipeline, "llm": {**cfg.pipeline["llm"], "provider": "claude_code",
                                                                                 "claude_bin": "claude", "model": "opus", **llm_over}}})

    def _run(self, cfg, outs):
        seen = []

        def fake_stream(cmd, data, cwd, stall_s, label=""):
            seen.append(cmd[cmd.index("--model") + 1] if "--model" in cmd else "")
            o = outs.pop(0)
            return ("", "", True) if o == "STALL" else (json.dumps(o) + "\n", "", False)
        with mock.patch.object(llm.shutil, "which", return_value="claude"), mock.patch.object(llm, "_run_stream", fake_stream), \
                mock.patch.object(llm.time, "sleep") as sl:
            try:
                out = llm.complete(cfg, "x")
            except llm.LLMQuotaError as e:
                out = e
        return out, seen, sl

    def test_transient_retry_then_ok(self):
        """Quá tải: chờ tăng dần rồi thử lại cùng model, không dừng chờ người."""
        over = res("API Error: 529 Overloaded", is_error=True, status=529)
        out, seen, sl = self._run(self._cfg(retries=2, fallback={}), [over, res("KẾT QUẢ")])
        self.assertEqual(out, "KẾT QUẢ")
        self.assertEqual(seen, ["opus", "opus"])
        self.assertEqual(sl.call_count, 1)

    def test_stall_retries_no_deadline(self):
        """Không có thời hạn tổng: chỉ khi đứng im (kẹt) mới thử lại; lệnh gọi dùng stream-json để soát kẹt."""
        out, seen, sl = self._run(self._cfg(retries=2, fallback={}), ["STALL", res("KẾT QUẢ")])
        self.assertEqual(out, "KẾT QUẢ")
        self.assertEqual(seen, ["opus", "opus"])

    def test_run_stream_long_but_alive_not_killed(self):
        """Tiến trình chạy lâu hơn stall_s nhưng vẫn đẩy dữ liệu → không bị dừng, lấy được kết quả."""
        import sys
        code = ("import sys,time,json\n"
                "for i in range(4):\n print(json.dumps({'type':'stream_event','event':{'delta':{'text':'ab'}}}),flush=True); time.sleep(0.6)\n"
                "print(json.dumps({'type':'result','result':'XONG','is_error':False}),flush=True)\n")
        out, err, stalled = llm._run_stream([sys.executable, "-c", code], b"", Path.cwd(), 1.5)
        self.assertFalse(stalled)
        self.assertEqual(llm._stream_result(out)["result"], "XONG")

    def test_run_stream_silent_is_stall(self):
        import sys
        out, err, stalled = llm._run_stream([sys.executable, "-c", "import time; time.sleep(30)"], b"", Path.cwd(), 1)
        self.assertTrue(stalled)

    def test_fallback_model_after_retries(self):
        """Hết lượt thử với model chính → model dự phòng (llm.fallback)."""
        over = res("API Error: 529 Overloaded", is_error=True, status=529)
        out, seen, sl = self._run(self._cfg(retries=1, fallback={"opus": ["sonnet"]}), [over, over, res("OK")])
        self.assertEqual(out, "OK")
        self.assertEqual(seen, ["opus", "opus", "sonnet"])

    def test_quota_waits_then_continues(self):
        """Hết hạn mức: tự chờ (có trần) rồi gọi lại đúng lượt đó — không tính là một lần thử."""
        q = res("Claude AI usage limit reached|1764412800", is_error=True)
        out, seen, sl = self._run(self._cfg(retries=0, fallback={}, quota_wait=True, quota_wait_max_h=1), [q, res("OK")])
        self.assertEqual(out, "OK")
        self.assertEqual(seen, ["opus", "opus"])
        self.assertGreaterEqual(sl.call_count, 1)

    def test_quota_stops_cleanly_when_wait_off(self):
        """Tắt quota_wait (hoặc chờ quá trần) → dừng sạch bằng LLMQuotaError có giờ có lại."""
        q = res("Claude AI usage limit reached|1764412800", is_error=True)
        out, seen, sl = self._run(self._cfg(retries=2, fallback={}, quota_wait=False), [q])
        self.assertIsInstance(out, llm.LLMQuotaError)
        self.assertTrue(out.reset_at)
        self.assertEqual(sl.call_count, 0)


BIBLE = {"five_lines": ["a"] * 5, "twenty_lines": ["x"] * 20,
         "characters": [{"key": "Lan", "name": "Lan", "role": "con dâu", "archetype": "con_dau_que", "voice": "NỮ_trẻ"}],
         "loops": [{"id": "L0", "question": "?", "open_min": 0, "close_min": 1}],
         "beats": [{"n": i, "event": f"e{i}", "energy": "VỪA", "scene": "family_feast"} for i in (1, 2, 3)],
         "hook": {"peak_moment_beat": 2},
         "parts": [{"part": 1, "beats": [1], "target_min": 1}, {"part": 2, "beats": [2], "target_min": 1}, {"part": 3, "beats": [3], "target_min": 1}]}
QA = {"pass": True, "issues": [], "rewrite_beats": [], "title_options": [{"type": "tò_mò", "title": "Tiêu đề | Ti Ti Audio 1"}],
      "summary": "s", "thumbnail_text_options": ["A"], "chapters": [], "shorts": [], "hashtags": ["#TiTiAudio"], "scores": {}}


if __name__ == "__main__":
    unittest.main()
