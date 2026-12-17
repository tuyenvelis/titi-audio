"""Lấy NGUYÊN VĂN luật viết từ docs/RULES.md mục 2 (+ Phụ lục) để đưa vào prompt — prompt không tự chế luật (RULES 2.8).

rules_text("2.3", "2.4", "C") → các mục "### 2.3 …", "### 2.4 …", "## Phụ lục C. …" ghép lại. Sửa luật ở RULES.md là prompt đổi
theo (khóa cache = prompt, nên lượt gọi sau khi sửa luật sẽ gọi lại model).
"""
from __future__ import annotations

import re
from functools import lru_cache

from ..util import ROOT, TitiError


@lru_cache(maxsize=1)
def _sections() -> dict[str, str]:
    text = (ROOT / "docs" / "RULES.md").read_text(encoding="utf-8")
    out: dict[str, str] = {}
    heads = [(m.start(), m.group(1), m.group(2)) for m in re.finditer(r"^(#{2,3}) (.+)$", text, re.M)]
    for i, (pos, hashes, title) in enumerate(heads):
        m = re.match(r"(\d+\.\d+)\s", title) if hashes == "###" else re.match(r"Phụ lục ([A-Z])\.", title)
        if not m:
            continue
        end = len(text)
        for pos2, h2, _ in heads[i + 1:]:
            if len(h2) <= len(hashes):
                end = pos2
                break
        out[m.group(1)] = text[pos:end].strip()
    return out


def rules_text(*keys: str) -> str:
    S = _sections()
    miss = [k for k in keys if k not in S]
    if miss:
        raise TitiError(f"docs/RULES.md không có mục {miss}")
    return "\n\n".join(S[k] for k in keys)
