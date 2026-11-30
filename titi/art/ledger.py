"""Chống trùng trang giữa các video: data/visual/used_art.json.

Mỗi trang ghi: truyện, chỉ số trang, họ, seed, tỉ lệ, bộ bút, vân tay (họ + băm tham số), dHash nét.
Loại và thử seed khác khi: trùng vân tay; dHash gần trang đã dùng; cùng họ với N trang gần nhất; cùng bộ bút với trang ngay trước.
Seed gốc = băm(id truyện, chỉ số trang) → render lại cùng truyện ra đúng trang cũ (đọc lại từ sổ).
"""
from __future__ import annotations

import time
from pathlib import Path

from ..util import ROOT, read_json, sha1, write_json
from .page import hamming


class Ledger:
    def __init__(self, path: Path | str | None = None, A: dict | None = None):
        from .conf import settings
        self.A = A or settings()
        p = Path(path or self.A["ledger"]["path"])
        self.path = p if p.is_absolute() else ROOT / p
        self.entries: list[dict] = (read_json(self.path, default={"pages": []}) or {}).get("pages", [])

    def save(self) -> None:
        write_json(self.path, {"pages": self.entries})

    def find(self, story: str, k: int) -> dict | None:
        for e in self.entries:
            if e["story"] == story and int(e["k"]) == int(k):
                return e
        return None

    def history(self, story: str, k: int) -> list[dict]:
        """Các trang "đã có trước" trang (story, k): mọi trang của truyện khác + trang < k của chính truyện."""
        return [e for e in self.entries if not (e["story"] == story and int(e["k"]) >= int(k))]

    def reject_reason(self, cand: dict, hist: list[dict]) -> str | None:
        L = self.A["ledger"]
        for e in hist:
            if e["fingerprint"] == cand["fingerprint"]:
                return f"trùng vân tay với {e['story']}#{e['k']}"
            if hamming(e["dhash"], cand["dhash"]) <= int(L["dhash_max_dist"]):
                return f"nét gần giống {e['story']}#{e['k']}"
        recent = hist[-int(L["recent_families"]):] if hist else []
        g = _group(cand)
        if any(_group(e) == g for e in recent):
            return f"cùng nhóm {g} với {len(recent)} trang gần nhất"
        if hist and hist[-1].get("palette") == cand.get("palette"):
            return "cùng bộ bút với trang ngay trước"
        return None

    def record(self, story: str, k: int, spec: dict) -> dict:
        e = {"story": story, "k": int(k), **{x: spec[x] for x in ("family", "seed", "aspect", "palette", "fingerprint", "dhash", "regions")},
             "group": _group(spec),
             "at": time.strftime("%Y-%m-%d %H:%M:%S")}
        self.entries = [x for x in self.entries if not (x["story"] == story and int(x["k"]) == int(k))] + [e]
        self.save()
        return e


def _group(e: dict) -> str:
    """Nhóm để so luật "không trùng 3 trang gần nhất": lấy từ registry (mặc định = tên bố cục)."""
    if e.get("group"):
        return e["group"]
    from .registry import group_of
    return group_of(e["family"])


def base_seed(story: str, k: int) -> int:
    return int(sha1("art", story, int(k)), 16) % 2_000_000_000


def choose(story: str, k: int, ledger: Ledger, *, aspect: str | None = None, build=None):
    """Chọn trang cho (story, k). Có sẵn trong sổ → dựng lại đúng trang đó. Trả (Page, entry).
    build(family, seed, aspect, palette) → Page (mặc định families.build_page) — test có thể thay."""
    import random as _r

    from .families import build_page
    A = ledger.A
    build = build or (lambda f, s, a, p: build_page(f, s, a, A, p))
    old = ledger.find(story, k)
    if old:
        return build(old["family"], old["seed"], old["aspect"], old["palette"]), old
    hist = ledger.history(story, k)
    from .registry import pick
    pals = list(A["palettes"])
    asp_w = A["pages"].get("aspects") or {"square": 1}
    s0 = base_seed(story, k)
    last = None
    for i in range(int(A["ledger"]["max_tries"])):
        seed = (s0 + i * 7919) % 2_000_000_000
        rng = _r.Random(seed)
        recent = {_group(e) for e in hist[-int(A["ledger"]["recent_families"]):]}
        fam = pick(rng, A, exclude_groups=recent)
        prev_pal = hist[-1]["palette"] if hist else None
        pal = rng.choice([p for p in pals if p != prev_pal] or pals)
        asp = aspect or rng.choices(list(asp_w), weights=list(asp_w.values()))[0]
        pg = build(fam, seed, asp, pal)
        spec = pg.spec()
        why = ledger.reject_reason(spec, hist)
        last = (pg, spec, why)
        if why is None:
            return pg, ledger.record(story, k, spec)
    pg, spec, why = last
    return pg, ledger.record(story, k, spec)   # hết lượt thử: dùng bản cuối (hiếm) — vẫn ghi sổ
