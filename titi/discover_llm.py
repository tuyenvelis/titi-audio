"""LLM theo lô cho `titi discover` (provider mặc định claude_code = `claude -p`). Đếm số lần gọi để báo hạn mức đã dùng.

- motifs(): gắn key truyện cho ~50 tiêu đề / lần gọi (prompts/discover_motif.md).
- gate(): gộp phân loại thể loại + kiểm đã kết + chữ ký truyện + cờ Việt hóa cho nhiều video / lần gọi (prompts/discover_gate.md).
"""
from __future__ import annotations

import json

from .config import Config
from .util import ROOT, TitiError, log

CALLS = {"n": 0, "by": {}}
GENRES = ("story_audio", "manga_video", "short_drama", "clip_skit", "commentary", "compilation", "series")


def reset_counter() -> None:
    CALLS["n"] = 0
    CALLS["by"] = {}


def ask_json(cfg: Config, prompt: str, *, what: str, model: str = "", validate=None, retries: int = 1):
    from . import llm
    last = ""
    for attempt in range(retries + 1):
        p = prompt if attempt == 0 else prompt + f"\n\nLẦN TRƯỚC LỖI: {last}. Chỉ xuất JSON hợp lệ."
        CALLS["n"] += 1
        CALLS["by"][what] = CALLS["by"].get(what, 0) + 1
        if cfg.pipeline["llm"]["provider"] == "claude_code":
            import inspect   # bản llm.py cũ chưa có tham số model → dùng llm.model
            kw = {"model": model} if model and "model" in inspect.signature(llm._claude_code).parameters else {}
            txt = llm._claude_code(cfg, p, "", **kw)
        else:
            txt = llm.complete(cfg, p)
        try:
            data = llm.extract_json(txt)
            if validate:
                validate(data)
            return data
        except (ValueError, KeyError, TypeError, AssertionError) as e:
            last = str(e)[:200]
            log(f"  JSON chưa hợp lệ ({last}), gọi lại")
    raise TitiError(f"LLM không trả JSON hợp lệ ({what}): {last}")


def motifs(cfg: Config, items: list[dict], vocab: list[str], *, batch: int = 50, model: str = "") -> dict[str, str]:
    """items: [{bvid, title}] → {bvid: key}. Key ngoài danh sách → "khác"."""
    tpl = (ROOT / "prompts" / "discover_motif.md").read_text(encoding="utf-8")
    allowed = set(vocab) | {"khác", "không phải truyện"}
    out: dict[str, str] = {}
    for i in range(0, len(items), batch):
        part = items[i : i + batch]
        rows = [{"id": j, "title": it["title"][:80]} for j, it in enumerate(part)]
        prompt = tpl.replace("{{MOTIFS}}", "\n".join(f"- {m}" for m in [*vocab, "khác", "không phải truyện"])) \
                    .replace("{{ITEMS_JSON}}", json.dumps(rows, ensure_ascii=False))
        log(f"  LLM gắn key {i + 1}–{i + len(part)}/{len(items)} …")
        res = ask_json(cfg, prompt, what="motif", model=model, validate=lambda d: [int(x["id"]) for x in d])
        for x in res:
            j = int(x.get("id", -1))
            if 0 <= j < len(part):
                k = str(x.get("key", "")).strip()
                out[part[j]["bvid"]] = k if k in allowed else "khác"
    return out


def gate(cfg: Config, items: list[dict], *, batch: int = 6, model: str = "") -> dict[str, dict]:
    """items: [{bvid, title, desc, minutes, pages, head, tail}] → {bvid: kết quả kiểm}."""
    tpl = (ROOT / "prompts" / "discover_gate.md").read_text(encoding="utf-8")
    out: dict[str, dict] = {}
    for i in range(0, len(items), batch):
        part = items[i : i + batch]
        prompt = tpl.replace("{{ITEMS_JSON}}", json.dumps(part, ensure_ascii=False, indent=0))
        log(f"  LLM kiểm thể loại/đã kết/chữ ký {i + 1}–{i + len(part)}/{len(items)} …")
        res = ask_json(cfg, prompt, what="gate", model=model, validate=lambda d: [x["bvid"] for x in d])
        for x in res:
            if isinstance(x, dict) and x.get("bvid"):
                if x.get("the_loai") not in GENRES:
                    x["the_loai"] = "clip_skit" if not x.get("du_thong_tin", True) else str(x.get("the_loai") or "?")
                out[x["bvid"]] = x
    return out
