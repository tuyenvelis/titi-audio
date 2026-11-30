"""Phản ví dụ cho kiểm chuyển thể (titi/adapt) — owner spec §12, bảng phủ: docs/CHECK-COVERAGE.md.

Mỗi file tests/fixtures/remake_errors/<NN>_<slug>.json chứa ĐÚNG MỘT lỗi (`input`) và bản sinh đôi đã sửa lỗi (`input_ok`).
Test chạy đúng hàm kiểm của pipeline (code thật; LLM được giả bằng câu trả lời ghi sẵn trong fixture) và khẳng định:
  - bản lỗi: có phát hiện `expected_check` ở mức chặn (S1/S2/"chặn"; riêng G0 "cần_duyệt" = plan_gate dừng),
             và (trừ khi fixture khai `allow_other`) KHÔNG có lỗi chặn nào khác → fixture đúng là "một lỗi";
  - bản sửa: không còn lỗi chặn nào của `expected_check` (và không còn lỗi chặn nào khác).
Kiểm mềm (LLM): chỉ kiểm được ống dẫn của code — phát hiện giữ khi trích đúng nguyên văn, bị hạ S4 / bỏ khi trích không có
trong kịch bản (bản sửa dùng lại đúng câu trả lời LLM của bản lỗi → trích không còn khớp).
Fixture có `known_gap` = lỗ hổng / lỗi kiểm đã biết: test được đánh dấu expectedFailure (sửa code xong sẽ báo "unexpected success").

Không gọi LLM thật, không ghi gì ngoài thư mục tạm.
"""
from __future__ import annotations

import copy
import json
import tempfile
import unittest
from pathlib import Path

from titi import config as C
from titi.adapt import clean as CL
from titi.adapt import dramatize as DR
from titi.adapt import g2 as G2
from titi.adapt import hard as H
from titi.adapt import translate as TR
from titi.adapt.common import Ctx, han_count
from titi.adapt.ledger import ent_keys, expected, settle
from titi.adapt.localize import bible_view
from titi.util import TitiError

FX = Path(__file__).parent / "fixtures" / "remake_errors"
CFG = C.load()
BLOCK = {"S1", "S2", "chặn", "cần_duyệt"}


# ---------------- dựng dữ liệu tối thiểu ----------------
def mk_loc(spec: dict | None) -> dict:
    """localization.json tối thiểu: fixture chỉ ghi phần cần, phần còn lại điền mặc định."""
    spec = copy.deepcopy(spec or {})
    persons = []
    for p in spec.get("persons") or []:
        name = p["name"]
        row = {"entity": p.get("entity", p["key"]), "key": p["key"], "name": name, "surname": name.split()[0],
               "given": p.get("given", " ".join(name.split()[-1:])), "gender": p.get("gender", "nữ"),
               "gender_src": p.get("gender_src", p.get("gender", "nữ")), "age": p.get("age", 30), "role_vn": p.get("role_vn", ""),
               "role_short": p.get("role_short", ""), "intro": p.get("intro", ""), "appearance": "", "voice": "NỮ_trẻ",
               "src": p.get("src", ""), "variants": p.get("variants", [p.get("src", "")] if p.get("src") else []),
               "narrator": bool(p.get("narrator"))}
        persons.append(row)
    nar = next((p for p in persons if p["narrator"]), None)
    loc = {"region": "nam", "setting_city": "Cần Thơ", "narrator": {"gender": (nar or {}).get("gender", "nữ"), "key": (nar or {}).get("key", "")},
           "persons": persons, "family": {}, "address": [], "companies": [], "places": [], "mechanisms": [], "money": [],
           "terms": [], "lexicon": {}, "scene_codes": {}}
    for k, v in spec.items():
        if k != "persons":
            loc[k] = v
    return loc


def mk_bible(loc: dict) -> dict:
    b = bible_view(loc)
    if not loc.get("family"):
        b.pop("family", None)        # không có cây gia phả → lint không kiểm gia phả/xưng hô (như truyện chưa khai)
    return b


class _St:
    def __init__(self, root: Path):
        self.root, self.id, self.practice, self.index = root, "fixture", True, None

    def p(self, *parts):
        return self.root.joinpath(*parts)


class FakeCtx(Ctx):
    """Ctx thật (thư mục tạm) nhưng .llm trả câu trả lời ghi sẵn theo bước; vẫn chạy validate như Ctx.llm thật
    (không hợp lệ → TitiError, như sau khi hết lượt gọi lại)."""

    DEFAULT = {"G2.knows": {"knows": []}, "G2.times": {"times": []}, "G2.soft": {"findings": []}, "G1.faithful": {"issues": []},
               "G1.settle": {"items": [], "extra": []}, "G2.settle": {"items": [], "extra": []}}

    def __init__(self, replies: dict | None, tmp: Path):
        super().__init__(CFG, _St(tmp), practice=True)
        self.replies = replies or {}
        self.prompts: list[tuple[str, str]] = []

    def llm(self, prompt, *, role, step, system="", as_json=False, validate=None, tries=2):
        self.prompts.append((step, prompt))
        key = next((k for k in (step, step.split(" ")[0], " ".join(step.split(" ")[:2])) if k in self.replies), None)
        if key is None:
            key2 = next((k for k in (step.split(" ")[0],) if k in self.DEFAULT), None)
            if key2 is None:
                raise AssertionError(f"fixture thiếu câu trả lời LLM cho bước '{step}'")
            d = copy.deepcopy(self.DEFAULT[key2])
        else:
            d = copy.deepcopy(self.replies[key])
        if validate:
            try:
                validate(d)
            except (ValueError, AssertionError, KeyError, TypeError) as e:
                raise TitiError(f"[{step}] LLM không trả kết quả hợp lệ: {e}") from e
        return d


# ---------------- chạy đúng hàm kiểm của pipeline ----------------
def run_g1(inp, ctx):
    loc = mk_loc(inp["loc"])
    src = {s["n"]: s["zh"] for s in inp["source"]}
    a, b = inp["pass"]["lines"]
    p = {"id": 1, "scenes": inp["pass"].get("scenes", [1]), "starts": inp["pass"].get("starts", [1]), "lines": [a, b],
         "han": sum(han_count(src.get(n, "")) for n in range(a, b + 1))}
    parsed = TR.parse_marked(inp["marked"])
    fails, stats = TR.g1_hard(ctx, loc, mk_bible(loc), p, parsed, inp.get("prev_text", ""))
    return fails


def run_g2(inp, ctx):
    loc = mk_loc(inp["loc"])
    smap = {"scenes": [], "secrets": []} | (inp.get("smap") or {})
    return G2.run_checks(ctx, inp["script"], loc, smap, inp.get("sents") or [], mk_bible(loc), bool(inp.get("partial")), soft=False)["failures"]


def run_soft(inp, ctx):
    return G2.soft_checks(ctx, inp["script"], mk_loc(inp["loc"]))


def run_act(inp, ctx):
    loc = mk_loc(inp["loc"])
    return DR.check_act(ctx, loc, mk_bible(loc), inp["faithful"], inp["dram"], inp["scenes"], bool(inp.get("cold")),
                        bool(inp.get("last")), inp.get("full_faithful") or inp["faithful"])


def run_judge(inp, ctx):
    jd = DR.judge(ctx, inp["a"], inp["b"], 1)
    # đúng như run_dramatize: mỗi sự thật bị đổi (trích đúng nguyên văn B) → chấm_cặp S2, và không chọn bản nâng
    out = [{"check": "chấm_cặp", "severity": "S2", "msg": c.get("what"), "quote": c.get("quote_b")} for c in jd["changed_facts"]]
    use_b = jd["better"] == "B" and jd["clearly"] and not jd["changed_facts"]
    out.append({"check": "chọn_bản", "severity": "S4", "msg": "nâng" if use_b else "trung_thành"})
    return out


def run_faithful(inp, ctx):
    loc = mk_loc(inp["loc"])
    a, b = inp["pass"]["lines"]
    p = {"id": 1, "lines": [a, b]}
    return TR.g1_faithful(ctx, loc, inp["sents"], p, inp["marked"], ent_keys(loc))


def run_settle(inp, ctx):
    loc = mk_loc(inp["loc"])
    exp = expected(inp["smap"], loc, set(inp["lines"]), inp.get("prev_day"))
    lines = H.numbered(inp["script"])
    return settle(ctx, loc, exp, lines, "G1.settle p1")["findings"]


def run_clean(inp, ctx):
    r = CL.check_chunk(inp["data"], inp["raw_lines"], inp["a"], inp["b"])
    # pipeline: check_chunk chạy trong validate của ctx.llm → không đạt = gọi lại, hết lượt = TitiError (dừng G0)
    return [{"check": "làm_sạch", "severity": "chặn", "msg": m} for m in r["problems"]]


def run_entities(inp, ctx):
    try:
        ents, nar = CL.entities_from_raw(ctx, inp["raw_lines"])
    except TitiError as e:
        return [{"check": "thực_thể", "severity": "chặn", "msg": str(e)}]
    # localize.build đưa mọi cờ của thực thể vào needs_review → plan_gate dừng G0 tới khi chủ kênh duyệt
    return [{"check": "cần_xác_nhận", "severity": "cần_duyệt", "msg": f"{e['canon']}: {f}"} for e in ents for f in e["flags"]]


def run_address(inp, ctx):
    from titi.adapt.localize import address_problems
    return [{"check": "xưng_hô", "severity": "chặn", "msg": m} for m in address_problems(inp["address"])]


RUNNERS = {"address": run_address, "g1": run_g1, "g2": run_g2, "soft": run_soft, "act": run_act, "judge": run_judge, "faithful": run_faithful,
           "settle": run_settle, "clean": run_clean, "entities": run_entities}


def _patch(obj, pairs):
    if isinstance(obj, str):
        for a, b in pairs:
            obj = obj.replace(a, b)
        return obj
    if isinstance(obj, list):
        return [_patch(x, pairs) for x in obj]
    if isinstance(obj, dict):
        return {k: _patch(v, pairs) for k, v in obj.items()}
    return obj


def ok_input(fx: dict) -> dict:
    """input_ok: dict đầy đủ, hoặc {"_patch": [[cũ, mới], …], "_set": {khóa: giá_trị}} áp lên input (thay chuỗi ở mọi trường)."""
    ok = fx["input_ok"]
    if "_patch" not in ok and "_set" not in ok:
        return ok
    inp = _patch(copy.deepcopy(fx["input"]), ok.get("_patch") or [])
    for k, v in (ok.get("_set") or {}).items():
        inp[k] = v
    return inp


def run(fx: dict, inp: dict) -> list[dict]:
    with tempfile.TemporaryDirectory() as td:
        ctx = FakeCtx(inp.get("llm"), Path(td))
        return RUNNERS[fx["runner"]](inp, ctx)


def load_all() -> list[dict]:
    return [json.loads(f.read_text(encoding="utf-8")) | {"_file": f.name} for f in sorted(FX.glob("*.json"))]


def blocking(fs, check=None):
    return [f for f in fs if f.get("severity") in BLOCK and (check is None or f["check"] == check)]


def _show(fs) -> str:
    return "\n".join(f"  [{f.get('severity')}] {f['check']}: {str(f.get('msg'))[:140]}" for f in fs)


# ---------------- sinh test cho từng fixture ----------------
class Fixtures(unittest.TestCase):
    def test_inventory(self):
        fxs = load_all()
        self.assertGreaterEqual(len(fxs), 30)
        ids = [f["id"] for f in fxs]
        self.assertEqual(len(ids), len(set(ids)))
        for f in fxs:
            self.assertEqual(f["_file"], f["id"] + ".json")
            for k in ("id", "error_type", "description", "expected_check", "mode", "runner", "input", "input_ok"):
                self.assertIn(k, f, f["id"])
            self.assertIn(f["mode"], ("cứng", "mềm (LLM mock)"), f["id"])
            self.assertIn(f["runner"], RUNNERS, f["id"])


def _make(fx: dict):
    def test(self):
        bad = run(fx, fx["input"])
        hit = blocking(bad, fx["expected_check"])
        self.assertTrue(hit, f"{fx['id']}: bản lỗi không bị '{fx['expected_check']}' chặn. Phát hiện:\n{_show(bad)}")
        allow = {fx["expected_check"], *fx.get("allow_other", [])}
        other = [f for f in blocking(bad) if f["check"] not in allow]
        self.assertFalse(other, f"{fx['id']}: bản lỗi còn lỗi chặn khác (fixture không phải 'một lỗi'):\n{_show(other)}")
        good = run(fx, ok_input(fx))
        still = blocking(good, fx["expected_check"])
        self.assertFalse(still, f"{fx['id']}: bản đã sửa vẫn bị '{fx['expected_check']}' chặn:\n{_show(still)}")
        rest = blocking(good)
        self.assertFalse(rest, f"{fx['id']}: bản đã sửa còn lỗi chặn khác:\n{_show(rest)}")
        for k, v in (fx.get("expect_ok_findings") or {}).items():     # vd mềm: bản sửa phải còn phát hiện nhưng hạ S4
            self.assertTrue(any(f["check"] == k and f.get("severity") == v for f in good), f"{fx['id']}: bản sửa thiếu {k}={v}:\n{_show(good)}")
    test.__doc__ = f"{fx['id']} · {fx['error_type']} → {fx['expected_check']} ({fx['mode']})"
    return unittest.expectedFailure(test) if fx.get("known_gap") else test


for _fx in load_all():
    setattr(Fixtures, "test_" + _fx["id"], _make(_fx))


if __name__ == "__main__":
    unittest.main()
