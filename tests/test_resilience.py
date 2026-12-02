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
    def test_check_fails_forever_hook_still_written(self):
        from titi import hooks
        from titi.adapt.common import Ctx
        self.st.p("scout.json").write_text(json.dumps({"title": "重生后我要回了金镯子", "owner": "某UP主"}, ensure_ascii=False),
                                           encoding="utf-8")

        texts = ["Trọng Sinh, Tôi Đòi Lại Chiếc Vòng Vàng Đã Cho Sếp Mượn", "Kiếp Trước Tôi Gánh Tội, Trọng Sinh Tôi Đòi Lại Tất Cả",
                 "Trọng Sinh Về Đêm Tiệc, Tôi Lấy Lại Chiếc Vòng Bạc Triệu", "Trọng Sinh, Sếp Muốn Tôi Gánh Tội Thay Lần Nữa",
                 "Trọng Sinh, Tôi Không Gánh Tội Thay Người Ta Nữa Đâu"]

        def fake_llm(self_ctx, prompt, *, role, step, **kw):
            if step == "hook.write":
                d = {"ideas": [{"text": "đòi lại chiếc vòng", "rank": "lõi", "slot": "cu_lat", "cues": [["đòi lại"]]}],
                     "opposite": {"text": "sếp", "cues": ["sếp"]}, "genre_in_source": False,
                     "candidates": [{"text": t, "pattern": "x", "direction": dr} for t, dr in
                                    zip(texts, ["su_viec", "cam_xuc", "su_viec", "cau_hoi_dao_nguoc", "su_viec"])]}
                kw.get("validate", lambda _: None)(d)
                return d
            raise TitiError("model lỗi mãi")
        kb = {"built": "x", "genres": {}, "overall": {"hook_len": [30, 70], "winners": [{"hook": "Trọng Sinh, Tôi Thắng", "lift": 3}],
                                                       "patterns": []}}
        with mock.patch.object(Ctx, "llm", fake_llm), mock.patch.object(hooks, "loc_brief", return_value=""), \
                mock.patch("titi.iq.title_kb.load", return_value=kb), \
                mock.patch("titi.iq.title_kb.for_genre", return_value={**kb["overall"], "name": "chung", "keywords": ["trọng sinh"]}), \
                mock.patch.object(hooks, "opening", return_value=""):
            out = hooks.propose(self.cfg, self.st)
        self.assertEqual(out["chosen"], texts[0])          # đọc lạnh + xếp hạng lỗi mãi → vẫn ra tiêu đề (ứng viên qua lọc đầu tiên)
        self.assertTrue(out["warnings"])
        self.assertTrue(all(p["direction"] for p in out["packages"]))                   # gói gắn hướng
        self.assertTrue(any("cau_hoi_dao_nguoc" in w for w in out["warnings"]))          # hướng thiếu ứng viên đạt → ghi rõ
        self.assertEqual(hooks.chosen(self.st), out["chosen"])
        self.assertTrue(any(e["kind"] == "bỏ kiểm" for e in resilience.events()))

    def test_write_validate_requires_package_keyword(self):
        """p001 12/2026: model coi chữ thể loại của nguồn ("nữ cường") là từ khóa, bỏ từ khóa gói → lọc loại cả 5. Kiểm đầu ra
        của lượt viết phải bắt để model sửa ngay trong lượt."""
        from titi import hooks
        from titi.adapt.common import Ctx
        self.st.p("scout.json").write_text(json.dumps({"title": "大女主：授人以鱼", "owner": "x"}, ensure_ascii=False), encoding="utf-8")
        seen = []

        def fake_llm(self_ctx, prompt, *, role, step, **kw):
            d = {"ideas": [{"text": "dạy câu cá", "rank": "lõi", "slot": "cu_lat", "cues": [["câu cá"]]}],
                 "opposite": {"text": "x", "cues": ["x"]}, "genre_in_source": True, "genre_word": "nữ cường",
                 "candidates": [{"text": f"Nữ Cường Thần Y Dạy Câu Cá Số {i}", "pattern": "x", "direction": dr}
                                for i, dr in enumerate(["su_viec", "cam_xuc", "cau_hoi_dao_nguoc", "su_viec", "su_viec"])]}
            try:
                kw["validate"](d)
            except AssertionError as e:
                seen.append(str(e))
            raise TitiError("dừng")
        kb = {"built": "x", "genres": {}, "overall": {"hook_len": [20, 70], "winners": [], "patterns": []}}
        with mock.patch.object(Ctx, "llm", fake_llm), mock.patch.object(hooks, "loc_brief", return_value=""),                 mock.patch("titi.iq.title_kb.load", return_value=kb),                 mock.patch("titi.iq.title_kb.for_genre", return_value={**kb["overall"], "name": "Hào môn", "keywords": ["hào môn", "chủ tịch"]}),                 mock.patch.object(hooks, "opening", return_value=""), self.assertRaises(TitiError):
            hooks.propose(self.cfg, self.st)
        self.assertTrue(seen and "thiếu từ khóa của gói" in seen[0] and "[1, 2, 3, 4, 5]" in seen[0], seen)


if __name__ == "__main__":
    unittest.main()
