"""Việt hóa phần hình (config/vn_guard.yaml, config/scenes.yaml → vn_anchors) — giờ chỉ dùng cho THUMBNAIL (titi/thumb.py)
và cho lint/remake (từ cấm trong appearance của bible, danh xưng để nhận tên nhân vật).

- guard(): vn_guard.yaml (từ cấm/cảnh báo, negative chung, thay cụm rủi ro, câu chèn người Việt, danh xưng).
- negative_prompt(): chữ + Trung/Nhật/cổ trang + chống "ma quỷ"/biến dạng + chặn nét vẽ (chất liệu chân thật).
- vn_anchors(): 2 chi tiết Việt Nam hiện đại theo mã cảnh (+1 theo chủ đề), chọn xác định theo seed.
- age_hint(): tuổi bằng chữ tiếng Anh + mô tả cụ thể (model bỏ qua con số).
"""
from __future__ import annotations

import random
import re

from .config import Config
from .util import ROOT

_GUARD: dict | None = None


def guard() -> dict:
    """config/vn_guard.yaml (đọc một lần)."""
    global _GUARD
    if _GUARD is None:
        from .util import read_yaml
        _GUARD = read_yaml(ROOT / "config" / "vn_guard.yaml")
    return _GUARD


def banned_terms() -> list[str]:
    G = guard().get("banned", {})
    return [*G.get("vi", []), *G.get("en", [])]


def style_text(cfg: Config) -> str:
    """Chất liệu ảnh thumbnail (characters.yaml → style_prompt), đứng ĐẦU prompt."""
    return str(cfg.characters.get("style_prompt", ""))


def negative_prompt(cfg: Config, extra: str = "") -> str:
    """Negative chung (vn_guard.yaml → negative): chữ + Trung/Nhật/cổ trang + chống "ma quỷ"/biến dạng + chặn nét vẽ (`realistic`).
    Chỉ có tác dụng khi CFG > 1 (RealVisXL dự phòng); Z-Image CFG 1 bỏ qua negative."""
    N = guard().get("negative") or {}
    parts = [*N.get("text", []), *N.get("china", []), *N.get("horror", []), *N.get("realistic", [])]
    if extra:
        parts.append(extra.strip().strip(","))
    seen, out = set(), []
    for x in parts:
        if x and x.lower() not in seen:
            seen.add(x.lower())
            out.append(x)
    return ", ".join(out)


# Bối cảnh Việt: mô tả hay chỉ ghi "ao dai" → model vẽ thành kimono; ghi rõ dáng áo.
VN_TERMS = {
    "ao dai": "Vietnamese ao dai (long fitted tunic with high stand-up collar and side slits over loose trousers)",
}


def _wb(term: str) -> str:
    return rf"(?<!\w){re.escape(term)}(?!\w)"


def vn_text(text: str) -> str:
    text = re.sub(r"áo dài", "ao dai", text or "", flags=re.I)
    for k, v in VN_TERMS.items():
        if v not in text:
            text = re.sub(rf"\b{re.escape(k)}\b", v, text, flags=re.I)
    return text


def scrub_en(text: str) -> str:
    """Thay cụm tiếng Anh rủi ro (lantern, pagoda…) bằng chi tiết Việt hiện đại; bàn thờ → bàn thờ Việt có ảnh thờ, không chữ."""
    G = guard()
    for k, v in sorted((G.get("replace_en") or {}).items(), key=lambda kv: -len(kv[0])):
        text = re.sub(_wb(k), v, text, flags=re.I)
    alt = G.get("altar_en", "")
    if alt and re.search(r"\baltar\b", text, re.I) and not re.search(r"photo|portrait", text, re.I):
        text = re.sub(r"(?:(?:vietnamese|ancestral|family|wooden|small|the|an?) )*altar\b", alt, text, count=1, flags=re.I)
    return text


def is_exterior(cfg: Config, scene: str | None, text: str = "") -> bool:
    """Khung hình ngoài trời? Từ trong mô tả (scenes.yaml → exterior_words / interior_words) thắng cờ outdoor của cảnh."""
    low = (text or "").lower()
    ext = sum(1 for w in cfg.scenes.get("exterior_words") or [] if re.search(_wb(w.lower()), low))
    inn = sum(1 for w in cfg.scenes.get("interior_words") or [] if re.search(_wb(w.lower()), low))
    if ext != inn:
        return ext > inn
    return bool(((cfg.scenes.get("scenes") or {}).get(scene or "", {}) or {}).get("outdoor"))


def vn_anchors(cfg: Config, scene: str | None, seed: int, text: str = "", n: int = 2) -> list[str]:
    """n chi tiết Việt Nam hiện đại của mã cảnh (scenes.yaml → vn_anchors, đúng loại trong nhà / ngoài trời) + 1 chi tiết chủ đề
    (vn_topics: mâm cơm, Tết, cưới, bàn thờ) nếu mô tả nhắc tới. Chọn xác định theo seed."""
    rnd = random.Random(seed)
    sc = (cfg.scenes.get("scenes") or {}).get(scene or "", {}) or {}
    va = sc.get("vn_anchors") or []
    if isinstance(va, dict):
        kind = "exterior" if is_exterior(cfg, scene, text) else "interior"
        pool = list(va.get(kind) or va.get("interior" if kind == "exterior" else "exterior") or [])
    else:
        pool = list(va)
    low = (text or "").lower()
    topic = []
    for t in (cfg.scenes.get("vn_topics") or {}).values():
        if any(re.search(_wb(w.lower()), low) for w in t.get("when", [])):
            topic.append(rnd.choice(list(t.get("anchors") or [""])))
    out = rnd.sample(pool, min(n, len(pool))) + topic[:1]
    return [a for a in dict.fromkeys(out) if a]


# ---------------- tuổi ----------------
_ONES = ("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen "
         "eighteen nineteen").split()
_TENS = {2: "twenty", 3: "thirty", 4: "forty", 5: "fifty", 6: "sixty", 7: "seventy", 8: "eighty", 9: "ninety"}


def num_en(n: int) -> str:
    """56 → "fifty-six" (0–99; ngoài khoảng thì để số)."""
    if 0 <= n < 20:
        return _ONES[n]
    if 20 <= n < 100:
        t, o = divmod(n, 10)
        return _TENS[t] + (f"-{_ONES[o]}" if o else "")
    return str(n)


def _age(c: dict) -> int:
    try:
        return int(c.get("age") or 0)
    except (TypeError, ValueError):
        return 0


def is_female(c: dict) -> bool:
    v = str(c.get("voice", "")).upper()
    if v.startswith(("NỮ", "NU")):
        return True
    if v.startswith("NAM"):
        return False
    return bool(re.search(r"\b(woman|girl|mother|grandmother|lady)\b", str(c.get("appearance", "")), re.I))


def age_hint(c: dict) -> str:
    """Tuổi bằng chữ + mô tả ngắn (vd 56 tuổi: "fifty-six year old woman, smooth skin, light smile lines")."""
    age = _age(c)
    if age <= 0:
        return ""
    fem = is_female(c)
    w = "woman" if fem else "man"
    num = num_en(age)
    if age <= 12:
        return f"{num} year old Vietnamese {'girl' if fem else 'boy'}, small child body, childlike round face"
    if age <= 17:
        return f"{num} year old Vietnamese teenage {'girl' if fem else 'boy'}, youthful teenage face"
    if age < 30:
        return f"{num} year old young {w}, youthful smooth skin"
    if age < 45:
        return f"{num} year old {w}, smooth skin, youthful adult face"
    if age < 65:
        return f"{num} year old {w}, smooth skin, light smile lines"
    if age < 75:
        return f"{num} year old {w}, grey hair, some wrinkles"
    return f"elderly {num} year old {w}, white hair, wrinkled face"
