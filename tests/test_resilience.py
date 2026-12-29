"""Tự xử lý lỗi (CLAUDE.md §VẬN HÀNH): `titi run` gặp việc hỏng thì làm tiếp việc không phụ thuộc rồi thử lại ở cuối;
câu móc vẫn ra khi bước kiểm phụ lỗi mãi (bỏ kiểm + cảnh báo). Không gọi LLM thật."""
import argparse
import copy
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from titi import config as C
from titi import resilience
from titi.project import Story
from titi.util import TitiError

CFG = C.load()


class TmpStory(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        pipe = copy.deepcopy(CFG.pipeline)
        pipe["paths"].update({"stories": str(self.tmp / "stories"), "registry": str(self.tmp / "registry.json"),
                              "cache": str(self.tmp / "cache")})
        pipe["shorts"]["enabled"] = True   # test có bước shorts
        self.cfg = C.Config(**{**CFG.__dict__, "pipeline": pipe})
        self.st = Story.create(self.cfg, "thử tự xử lý", practice=True)
        resilience._EVENTS.clear()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)
        resilience._EVENTS.clear()


class RunContinues(TmpStory):
    def test_failed_step_retried_at_end_and_others_continue(self):
        from titi import cli
        for s in ("remake", "seo_plan", "gate1"):
            self.st.mark(s)
        order, tries = [], {"visual": 0}

        def step(name):
            def fn(cfg, ns):
                order.append(name)
                if name == "visual":
                    tries["visual"] += 1
                    if tries["visual"] == 1:
                        raise TitiError("render lỗi tạm thời")
                Story(cfg, str(self.st.dir)).mark(name)
            return fn
        names = {"voice": "cmd_voice", "audio": "cmd_audio", "seo_pack": "cmd_seo_pack", "visual": "cmd_visual",
                 "shorts": "cmd_shorts", "thumb": "cmd_thumb", "qa": "cmd_qa"}
        patches = [mock.patch.object(cli, fn, step(s)) for s, fn in names.items()]
        patches += [mock.patch("titi.content_gate.status", return_value={"ok": True, "reason": ""}),
                    mock.patch("titi.content_gate.require", return_value=None),
                    mock.patch.object(cli, "auto_approve_practice", return_value=False)]
        for p in patches:
            p.start()
        try:
            cli.cmd_run(self.cfg, argparse.Namespace(id=str(self.st.dir), skip_check=True))
        finally:
            for p in patches:
                p.stop()
        # visual hỏng lần đầu → thumb (không phụ thuộc visual) vẫn chạy ngay; shorts/qa (phụ thuộc visual) chờ vòng cuối
        self.assertEqual(order[:4], ["voice", "audio", "seo_pack", "visual"])
        self.assertIn("thumb", order[4:5])
        self.assertLess(order.index("thumb"), order.index("visual", 4))
        self.assertEqual(tries["visual"], 2)
        st = Story(self.cfg, str(self.st.dir))
        for s in ("visual", "shorts", "thumb", "qa"):
            self.assertTrue(st.done(s), s)
        kinds = [e["kind"] for e in resilience.events()]
        for k in ("việc hỏng", "thử lại cuối", "xong sau khi thử lại"):
            self.assertIn(k, kinds)


class HookStillProduced(TmpStory):
    """Chủ kênh 02/12/2026: tiêu đề không bao giờ dừng quy trình — lượt chấm lỗi mãi thì bỏ kiểm; trượt lọc cứng thì sửa đúng chỗ
    một vòng; vẫn trượt cả thì dùng ứng viên số 1 đã sửa."""
    TEXTS = ["Trọng Sinh, Tôi Đòi Lại Chiếc Vòng Vàng", "Sếp Đòi Tôi Gánh Tội Thay, Tôi Đưa Ra Đoạn Ghi Âm",
             "Mẹ Chồng Đòi Vòng Vàng, Tôi Bật Cười Mở Két"]

    def run_hook(self, fake_llm):
        from titi import hooks
        from titi.adapt.common import Ctx
        self.st.p("scout.json").write_text(json.dumps({"title": "重生后我要回了金镯子", "owner": "x"}, ensure_ascii=False), encoding="utf-8")
        kb = {"built": "x", "genres": {}, "overall": {"winners": [{"hook": "Trọng Sinh, Tôi Thắng", "lift": 3}], "patterns": []}}
        with mock.patch.object(Ctx, "llm", fake_llm), mock.patch.object(hooks, "loc_brief", return_value=""),                 mock.patch("titi.iq.title_kb.load", return_value=kb),                 mock.patch("titi.iq.title_kb.for_genre", return_value={**kb["overall"], "name": "chung", "keywords": ["hào môn"]}),                 mock.patch.object(hooks, "script_plain", return_value="kịch bản"):
            return hooks.propose(self.cfg, self.st)

    @staticmethod
    def write(texts):
        return {"genre_word": "trọng sinh", "candidates": [
            {"text": t, "kind": "bat_cong" if i == 0 else "tro_treo", "names": [],
             "cues": {"ai": ["sếp", "mẹ chồng"], "chuyen_gi": ["vòng vàng"]}} for i, t in enumerate(texts)]}

    def test_judges_fail_forever_three_packages(self):
        steps = []

        def fake_llm(self_ctx, prompt, *, role, step, **kw):
            steps.append(step)
            if step == "hook.write":
                d = HookStillProduced.write(HookStillProduced.TEXTS)
                kw["validate"](d)
                return d
            raise TitiError("model lỗi mãi")
        out = self.run_hook(fake_llm)
        self.assertEqual(len(out["packages"]), 3)                       # thiếu từ khóa gói "hào môn" → không loại
        # chủ kênh 29/12/2026: máy không chấm hay dở → giữ thứ tự lượt viết, không điểm cộng, không gọi đọc nguội / xếp hạng
        self.assertEqual(out["chosen"], self.TEXTS[0])
        self.assertEqual(out["packages"][0]["bonus"], {})
        self.assertFalse({"hook.cold", "hook.rank"} & set(steps))
        self.assertTrue(any("đối chiếu" in w for w in out["warnings"]))
        self.assertTrue(any(e["kind"] == "bỏ kiểm" for e in resilience.events()))

    def test_packages_take_different_angles(self):
        from titi.hooks import pick_packs
        r = [{"id": f"c{i}", "kind": k, "score": s} for i, (k, s) in enumerate([("a", 90), ("a", 80), ("b", 70), ("c", 60)])]
        self.assertEqual([c["id"] for c in pick_packs(r, 3)], ["c0", "c2", "c3"])
        self.assertEqual([c["id"] for c in pick_packs(r[:3], 3)], ["c0", "c1", "c2"])      # thiếu góc → lấy tiếp theo điểm

    def test_fix_only_failed_then_fallback_literal(self):
        seen = {}
        bad = ["Trọng Sinh, 我 Đòi Lại Chiếc Vòng", "Nàng Đòi Lại Vòng", "Ngươi Trả Vòng Đây"]

        def fake_llm(self_ctx, prompt, *, role, step, **kw):
            if step == "hook.write":
                return HookStillProduced.write(bad)
            if step == "hook.facts":
                return {"checks": [{"id": i, "ok": True, "sai": []} for i in ("c1", "c2", "c3") if i in prompt]}
            if step == "hook.fix":
                with self.assertRaises(AssertionError):                 # sửa câu ngoài danh sách lỗi → hủy lần sửa
                    kw["validate"]({"fixes": [{"id": "c1", "text": "x"}]})
                d = {"fixes": [{"id": i, "text": "Trọng Sinh, 我 Vẫn Sai"} for i in ("c1", "c2", "c3")]}
                kw["validate"](d)
                seen["fix"] = True
                return d
            raise TitiError("model lỗi mãi")
        out = self.run_hook(fake_llm)
        self.assertTrue(seen.get("fix"))
        self.assertEqual(len(out["packages"]), 1)                       # vẫn trượt cả → ứng viên số 1 đã sửa, không dừng
        self.assertEqual(out["packages"][0]["id"], "c1")
        self.assertTrue(any("ứng viên số 1" in w for w in out["warnings"]))


if __name__ == "__main__":
    unittest.main()
