"""Gói thể loại cho bước Việt hóa: motif của truyện → config/genres/<gói>.md (config/style.yaml → motif_to_genre, motif_keywords,
genres.priority). Phần đo benchmark và dựng gói (titi style) đã cất ở legacy/style/; luồng chỉ đọc DỮ LIỆU đã dựng."""
from __future__ import annotations

import re
from collections import Counter

from ..seo import ascii_fold
from ..util import ROOT, nfc, read_yaml

GENRE_DIR = ROOT / "config" / "genres"
GENRE_KEYS = ("trong_sinh", "me_chong_nang_dau", "hao_mon", "thien_kim_that_gia", "cong_so_bao_thu")


def style_cfg() -> dict:
    return read_yaml(ROOT / "config" / "style.yaml")


def _key(s: str) -> str:
    """'Trọng sinh báo-thù' → 'trong_sinh_bao_thu'."""
    return re.sub(r"[^a-z0-9]+", "_", ascii_fold(nfc(str(s))).lower()).strip("_")


def pick(motifs, scfg: dict | None = None) -> dict | None:
    """motifs (list hoặc chuỗi) → {genre, name, path, text, matched} hoặc None khi không khớp gói nào.
    Khớp đúng tên (motif_to_genre) được 3 điểm, khớp từ khóa (motif_keywords) 1 điểm; hòa → theo genres.priority."""
    scfg = scfg or style_cfg()
    if isinstance(motifs, str):
        motifs = [motifs]
    exact = {_key(k): v for k, v in (scfg.get("motif_to_genre") or {}).items()}
    kws = scfg.get("motif_keywords") or {}
    order = (scfg.get("genres") or {}).get("priority") or list(GENRE_KEYS)
    score, matched = Counter(), {}
    for m in motifs or []:
        k = _key(m)
        if not k:
            continue
        if k in exact:
            score[exact[k]] += 3
            matched.setdefault(exact[k], []).append(str(m))
            continue
        for g in order:
            if any(w in k for w in kws.get(g, [])):
                score[g] += 1
                matched.setdefault(g, []).append(str(m))
                break
    if not score:
        return None
    best = max(score, key=lambda g: (score[g], -order.index(g) if g in order else -99))
    p = GENRE_DIR / f"{best}.md"
    return {"genre": best, "name": ((scfg.get("genres") or {}).get(best) or {}).get("name", best), "path": str(p.relative_to(ROOT)),
            "text": p.read_text(encoding="utf-8") if p.exists() else "", "matched": matched[best]}
