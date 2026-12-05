"""`titi fixlines`: sửa theo câu do người soát chỉ ra (chủ kênh 05/12/2026, Số 1) — chỉ các dòng trong danh sách, một vòng, rồi
kiểm lại G2; từ chối sau DUYỆT 1 và dòng không phải câu đọc. Model / cổng được giả."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from titi import config as C
from titi.util import TitiError

CFG = C.load()
SCRIPT = ["[BEAT:1]", "[SCENE:apartment_small]", "[DẪN] Câu một.", "[NAM:Khải|khóc @Thư] Con không nỡ nhìn bố vợ con chia lìa.",
          "[DẪN] Câu ba."]


class _St:
    practice = False
    index = 1
    id = "001-thu"
    ref = "1"

    def __init__(self, d: Path, approved=False):
        self.dir, self.approved = d, approved

    def p(self, *parts):
        return self.dir.joinpath(*parts)

    def done(self, step):
        return self.approved and step == "gate1"


class FixLines(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        (self.tmp / "adapt").mkdir()
        (self.tmp / "script.txt").write_text("\n".join(SCRIPT) + "\n", encoding="utf-8")
        (self.tmp / "adapt" / "script_marked.txt").write_text("\n".join(SCRIPT) + "\n", encoding="utf-8")
        (self.tmp / "adapt" / "verdict.json").write_text(json.dumps({"stage": "G2", "pass": True, "inputs": {
            "start_line": 1, "end_line": 9, "partial": False}}), encoding="utf-8")
        (self.tmp / "adapt" / "localization.json").write_text("{}", encoding="utf-8")

    def _run(self, st, notes):
        import titi.adapt as AD
        seen = {}

        def fake_round(ctx, loc, bible, sents, keys, marked, script, F, partial, step):
            seen["F"] = F
            new = list(script)
            new[3] = "[NAM:Khải|khóc @Thư] Con không nỡ nhìn bố với dì chia lìa."
            return new, new, [4], {}
        with mock.patch("titi.adapt.regate.fix_round", side_effect=fake_round), \
             mock.patch("titi.adapt.clean.load_clean", return_value=[]), \
             mock.patch("titi.adapt.common.ent_keys", return_value={}), \
             mock.patch("titi.adapt.localize.bible_view", return_value={}), \
             mock.patch.object(AD, "regate_existing", return_value={"pass": True}) as rg:
            r = AD.fix_operator_lines(CFG, st, notes)
        return r, seen, rg

    def test_only_listed_lines_then_regate(self):
        r, seen, rg = self._run(_St(self.tmp), {4: "'bố vợ' sai nghĩa"})
        self.assertEqual([(f["line"], f["where"], f["severity"]) for f in seen["F"]], [(4, "script.txt", "chặn")])
        self.assertEqual(r["fixed"], [4])
        self.assertIn("bố với dì", (self.tmp / "script.txt").read_text(encoding="utf-8"))
        rg.assert_called_once()
        row = json.loads((self.tmp / "adapt" / "operator_fixes.jsonl").read_text(encoding="utf-8").splitlines()[-1])
        self.assertEqual(row["rows"][0]["reason"], "'bố vợ' sai nghĩa")

    def test_refuse_after_gate1(self):
        with self.assertRaises(TitiError):
            self._run(_St(self.tmp, approved=True), {4: "x"})

    def test_refuse_non_speech_line_or_empty_reason(self):
        with self.assertRaises(TitiError):
            self._run(_St(self.tmp), {1: "beat"})
        with self.assertRaises(TitiError):
            self._run(_St(self.tmp), {99: "ngoài"})
        with self.assertRaises(TitiError):
            self._run(_St(self.tmp), {4: "  "})


if __name__ == "__main__":
    unittest.main()
