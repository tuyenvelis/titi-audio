"""Kiểm mềm "ai đang nói" khi cả truyện đọc bằng MỘT giọng (docs/VOICE.md).

Người nghe không thấy tag [NAM:…]/[NỮ:…] — chỉ nghe một giọng. Hai lớp kiểm, kết quả là CẢNH BÁO (không chặn cổng nào):
- code (tất định): hai câu thoại liền nhau đổi người nói mà câu sau không có dẫn ngắn nêu tên người nói ngay sau nó, cũng
  không gọi tên/nhắc tên người trong cặp → ứng viên;
- LLM (models.check trong config/adapt.yaml): đọc theo cửa sổ cảnh, đã bỏ hết tag người nói, chỉ ra câu thoại mà người nghe
  không biết ai nói (id câu + lý do). Code chỉ nhận id thuộc đúng các câu thoại của cửa sổ.

id câu = số dòng (1-based) trong kịch bản, như titi/adapt/linefix. Ngưỡng ở config/voices.yaml → whospeaks.
"""
from __future__ import annotations

import dataclasses
import re
from concurrent.futures import ThreadPoolExecutor

from ..config import Config
from ..script import Event, parse
from ..textnorm import syllables
from ..util import log
from .common import acfg, tpl

SPLIT_KINDS = {"SCENE", "PART"}        # đổi cảnh/phần: mạch đối đáp bắt đầu lại


def W(cfg: Config) -> dict:
    return dict(cfg.voices.get("whospeaks") or {})


def name_forms(key: str) -> set[str]:
    """Các cách gọi một khóa nhân vật trong lời: "bà_Hồng" → {"bà Hồng", "Hồng"}."""
    k = (key or "").replace("_", " ").strip()
    if not k:
        return set()
    out = {k}
    parts = k.split()
    if len(parts) > 1:
        out.add(parts[-1])
    return out


def mentions(text: str, key: str) -> bool:
    t = text.lower()
    return any(re.search(rf"(?<!\w){re.escape(f.lower())}(?!\w)", t) for f in name_forms(key))


def _windows(events: list[Event], max_lines: int) -> list[list[Event]]:
    """Cửa sổ = một cảnh (các câu nói giữa hai [SCENE]/[PART]); cảnh dài hơn max_lines câu thì cắt."""
    out, cur = [], []
    for e in events:
        if e.kind in SPLIT_KINDS and cur:
            out.append(cur)
            cur = []
        if e.is_speech:
            cur.append(e)
            if len(cur) >= max_lines:
                out.append(cur)
                cur = []
    if cur:
        out.append(cur)
    return out


def code_check(cfg: Config, events: list[Event], lines: list[str]) -> list[dict]:
    """Đổi người nói giữa hai câu thoại liền nhau mà không có dấu hiệu đủ rõ → ứng viên."""
    mx = int(W(cfg)["short_narration_max_syllables"])
    out = []
    seq = [e for e in events if e.is_speech or e.kind in SPLIT_KINDS]
    for i in range(1, len(seq)):
        a, b = seq[i - 1], seq[i]
        if not (a.is_speech and b.is_speech) or a.speaker == "DẪN" or b.speaker == "DẪN" or a.key == b.key:
            continue
        nxt = seq[i + 1] if i + 1 < len(seq) else None
        tagged = (nxt is not None and nxt.is_speech and nxt.speaker == "DẪN" and syllables(nxt.text) <= mx
                  and mentions(nxt.text, b.key))
        named = mentions(b.text, b.key) or mentions(b.text, a.key) or bool(b.listener and mentions(b.text, b.listener))
        if tagged or named:
            continue
        out.append({"id": b.lineno, "line": lines[b.lineno - 1].strip(), "source": "code",
                    "reason": "đổi người nói ngay sau một câu thoại, không có dẫn ngắn nêu người nói và không gọi tên — "
                              "một giọng đọc nghe như cùng một người nói tiếp"})
    return out


def _check_cfg(cfg: Config) -> Config:
    """Bản cfg gọi LLM bằng model kiểm (config/adapt.yaml → models.check; rỗng → llm.model_check → llm.model)."""
    L = dict(cfg.pipeline["llm"])
    m = (acfg().get("models") or {}).get("check") or L.get("model_check") or L.get("model") or ""
    return dataclasses.replace(cfg, pipeline={**cfg.pipeline, "llm": {**L, "model": m}})


def _valid(d) -> None:
    assert isinstance(d, dict) and isinstance(d.get("unclear"), list), "thiếu unclear"


def llm_check(cfg: Config, events: list[Event], lines: list[str]) -> list[dict]:
    from .. import llm as L
    K = W(cfg)
    wins = _windows(events, int(K["window_max_lines"]))
    nctx = int(K.get("context_lines", 0))
    cast = ", ".join(sorted({e.key.replace("_", " ") for e in events if e.is_speech and e.speaker != "DẪN" and e.key})) or "(không có)"
    ccfg = _check_cfg(cfg)

    def body(evs: list[Event]) -> str:
        return "\n".join(f"{e.lineno} · {e.text}" for e in evs)

    def one(i: int) -> list[dict]:
        evs = wins[i]
        ids = [e.lineno for e in evs if e.speaker != "DẪN"]
        if not ids:
            return []
        prev = wins[i - 1][-nctx:] if i and nctx else []
        prompt = tpl("adapt_whospeaks", CAST=cast, CONTEXT=body(prev) or "(đầu cảnh)", SCRIPT=body(evs),
                     DIALOGUE_IDS=", ".join(map(str, ids)))
        d = L.complete_json(ccfg, prompt, validate=_valid)
        ok, out = set(ids), []
        for f in d.get("unclear") or []:
            try:
                n = int(f.get("id"))
            except (TypeError, ValueError, AttributeError):
                continue
            if n not in ok:                  # chỉ nhận id câu thoại của cửa sổ này
                continue
            why = str(f.get("reason") or "").strip() or "người nghe không biết ai đang nói"
            heard = str(f.get("heard_as") or "").strip()
            out.append({"id": n, "line": lines[n - 1].strip(), "source": "llm",
                        "reason": why + (f" (dễ nghe thành: {heard})" if heard else "")})
        return out

    n = max(1, int(acfg().get("parallel", 1) or 1))
    if n == 1 or len(wins) <= 1:
        res = [one(i) for i in range(len(wins))]
    else:
        with ThreadPoolExecutor(n) as ex:
            res = list(ex.map(one, range(len(wins))))
    return [x for r in res for x in r]


def check(cfg: Config, script_text: str, *, use_llm: bool | None = None) -> list[dict]:
    """→ [{id (số dòng), line (dòng kịch bản), reason, source: code|llm|code+llm}] — CẢNH BÁO mềm, sắp theo id."""
    sc = parse(script_text)
    lines = script_text.splitlines()
    found: dict[int, dict] = {}
    for f in code_check(cfg, sc.events, lines):
        found[f["id"]] = f
    on = bool(W(cfg).get("llm", True)) if use_llm is None else use_llm
    if on:
        for f in llm_check(cfg, sc.events, lines):
            if f["id"] in found:
                g = found[f["id"]]
                g["source"] = "code+llm" if g["source"] == "code" else g["source"]
                g["reason"] += " · LLM: " + f["reason"]
            else:
                found[f["id"]] = f
    out = [found[k] for k in sorted(found)]
    if out:
        log(f"  ⚠ ai đang nói: {len(out)} câu thoại có thể không rõ người nói (cảnh báo, không chặn)")
    return out
