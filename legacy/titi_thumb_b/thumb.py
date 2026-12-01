"""Thumbnail 1280×720 — MẪU CỐ ĐỊNH CỦA KÊNH (docs/THUMB.md, config/thumb.yaml).

Trái ~60%: tờ giấy kẻ ô sáng, mép phải xé, in CÂU MÓC của tiêu đề (IN HOA, 3–6 dòng ngắt theo cụm từ, dòng dài gần bằng nhau, tự co
cỡ chữ), 1–3 cụm từ khóa tô đỏ/xanh lá; huy hiệu "FULL" góc trên; nhãn viên thuốc "Ti Ti Audio · Số N" + logo nhỏ dưới khối chữ.
Phải ~40%: hình — 3 phương án cho A/B của YouTube:
  A linh vật Ti Ti (assets/brand/mascot/<biểu cảm>.png, vẽ bằng code titi/brand/mascot.py)
  B minh họa nhân vật/cảnh then chốt (Z-Image, phong cách tranh, không ảnh như người thật)
  C đồ vật biểu tượng của truyện trên nền giấy kraft (Z-Image)
Chữ thumbnail = câu móc của tiêu đề đã đóng băng ở seo.plan ("CÂU MÓC | Ti Ti Audio Số N").
Một lượt LLM (prompts/thumb.md) phân tích câu móc: cụm từ, từ khóa tô màu, màu nhấn, biểu cảm linh vật, cảnh B, vật C.
Kiểm tự động: font đủ glyph tiếng Việt (fontTools), chữ không đè hình (dàn trang), claude -p đọc bản 320×180 và 168×94 phải đúng
≥ 80% chữ câu móc, hình sinh không có chữ rác. Trượt → co câu móc (bỏ vế sau dấu phẩy) rồi dựng lại; vẫn trượt → cảnh báo.
"""
from __future__ import annotations

import json
import random
import re
import time
from pathlib import Path

from .config import Config
from .project import Story
from .util import ROOT, TitiError, gpu_lock, log, nfc, read_json, read_yaml, sha1, write_json
from .vnguard import age_hint, guard, negative_prompt, scrub_en, style_text, vn_anchors, vn_text

COMPOSITION = ("dramatic thumbnail composition, strong facial emotion, main subject on the left third, "
               "empty dark negative space on the right side")
_GEN = {"workflow": "config/comfy_workflow_zimage.json", "cfg": 1.0, "base_pixels": 1024 * 768, "mult": 16,
        "fallback_workflow": "config/comfy_workflow_realvis.json", "fallback_cfg": 1.5, "fallback_base_pixels": 1024 * 768,
        "fallback_mult": 64, "negative_extra": ""}
_LEGACY = ("workflow", "cfg", "base_pixels", "mult", "fallback_workflow", "fallback_cfg", "fallback_base_pixels", "fallback_mult",
           "negative_extra")
VARIANTS = {"A": "linh vật", "B": "minh họa"}
_FILE: dict | None = None


def _file() -> dict:
    global _FILE
    if _FILE is None:
        p = ROOT / "config" / "thumb.yaml"
        _FILE = read_yaml(p) if p.exists() else {}
    return _FILE


def settings(cfg: Config) -> dict:
    """config/thumb.yaml (thắng) ← khối `thumb:` cũ trong pipeline.yaml. Khóa sinh ảnh có cả ở gốc (cho `titi doctor`) và ở `gen`."""
    F = json.loads(json.dumps(_file()))
    old = cfg.pipeline.get("thumb") or {}
    gen = {**_GEN, **{k: old[k] for k in _LEGACY if k in old}, **(F.get("gen") or {})}
    T = {**F, "gen": gen, **gen}
    T["size"] = list(F.get("size") or [1280, 720])
    T["card"] = bench_layout(T.get("card") or {}, T["size"])
    return T


def bench_layout(C: dict, size: list) -> dict:
    """Thông số dàn trang lấy từ phân phối đo thumbnail video thắng (data/style/thumb_bench.json, `python -m titi.thumb_bench`):
    bề ngang tờ giấy = trung vị bề ngang khối chữ + 2 lề; số dòng = [p25, p75]; cỡ chữ tối thiểu = chữ hoa cao bằng p25.
    Chưa có file đo → dùng giá trị dự phòng trong config/thumb.yaml (card.fallback)."""
    import math
    C = {**(C.get("fallback") or {}), **C}
    B = (read_json(_wf(C.get("bench") or "data/style/thumb_bench.json"), default={}) or {}).get("derived") or {}
    if not B.get("text_width_pct", {}).get("n"):
        C["layout_source"] = "fallback (chưa đo benchmark)"
        return C
    W, H = size
    M = int(C.get("margin", 44))
    C["paper_frac"] = round(B["text_width_pct"]["median"] / 100 + 2 * M / W, 3)
    lo = max(2, math.floor(B["lines"]["p25"]))
    C["lines"] = [lo, max(lo, math.ceil(B["lines"]["p75"]))]
    cap_px = B["cap_height_pct"]["p25"] / 100 * H
    f = _font(C["font"], 100)
    cap_ratio = (f.getbbox("H")[3] - f.getbbox("H")[1]) / 100
    C["size_min"] = int(cap_px / cap_ratio)
    C["max_highlights_bench"] = int(round(B.get("highlight_count", {}).get("p75") or 2))
    C["layout_source"] = f"benchmark n={B['text_width_pct']['n']}"
    return C


def _wf(p: str) -> Path:
    q = Path(p)
    return q if q.is_absolute() else ROOT / q


# ----------------------------------------------------------------------------------------------------------------------
# 1. câu móc + phân tích
# ----------------------------------------------------------------------------------------------------------------------
def hook_of(title: str) -> str:
    """'[Truyện Audio Full] Câu Móc | Ti Ti Audio Số 3' → 'CÂU MÓC' (bỏ tiền tố [..] và mọi thứ sau dấu '|')."""
    t = nfc(title).split("|")[0]
    t = re.sub(r"^\s*(?:\[[^\]]*\]|\([^)]*\))\s*", "", t)
    return re.sub(r"\s+", " ", t).strip(" -–—").upper()


def _words(s: str) -> list[str]:
    return [w for w in (re.sub(r"[^\w]", "", x) for x in nfc(s).upper().split()) if w]


def font_missing(font_path, text: str) -> list[str]:
    """Ký tự của `text` không có glyph trong font (Pillow sẽ vẽ ô trống / rơi về font khác) — rỗng là đủ."""
    from fontTools.ttLib import TTFont
    cmap = TTFont(str(font_path), lazy=True).getBestCmap()
    return sorted({c for c in nfc(text) if not c.isspace() and ord(c) not in cmap})


def fallback_phrases(hook: str, T: dict) -> list[str]:
    """Không có LLM: chữ đơn, gộp các cụm trong `compounds` (ưu tiên cụm dài), dấu câu dính chữ trước."""
    ws = hook.split()
    comp = sorted({nfc(c).upper() for c in T.get("compounds") or []}, key=lambda c: -len(c.split()))
    out, i = [], 0
    while i < len(ws):
        for c in comp:
            k = len(c.split())
            if " ".join(re.sub(r"[^\w]", "", w) for w in ws[i:i + k]) == c and all(not re.search(r"[,.;:!?]$", w) for w in ws[i:i + k - 1]):
                out.append(" ".join(ws[i:i + k]))
                i += k
                break
        else:
            out.append(ws[i])
            i += 1
    return out


def _bare(s: str) -> str:
    return " ".join(_words(s))


def validate_spec(d: dict, hook: str, T: dict) -> dict:
    """Kiểm kết quả LLM; sai thì AssertionError (complete_json gọi lại)."""
    S = T.get("spec") or {}
    ph = [nfc(str(p)).strip().upper() for p in d.get("phrases") or [] if str(p).strip()]
    assert ph and " ".join(ph).split() == hook.split(), "phrases ghép lại phải đúng câu móc"
    assert all(len(p.split()) <= 5 for p in ph), "mỗi cụm tối đa 5 chữ"
    for c in T.get("compounds") or []:   # cụm ghép không bị cắt đôi
        cw = _words(c)
        if len(cw) > 1 and _bare(" ".join(cw)) in _bare(hook):
            assert any(_bare(c) in _bare(p) for p in ph) or any(_bare(p) in _bare(c) and len(_words(p)) > 1 for p in ph), f"cụm «{c}» bị tách"
    hl = [nfc(str(h)).strip().upper() for h in d.get("highlights") or [] if str(h).strip()]
    hl = [h for h in hl if _bare(h) and f" {_bare(h)} " in f" {_bare(hook)} "]
    hl = [extend_modifiers(hook, h, T) for h in hl][: int(S.get("max_highlights", 2))]   # không tách phủ định/mức độ khỏi cụm
    assert hl, "highlights phải lấy nguyên văn từ câu móc"
    mas = d.get("mascot") if d.get("mascot") in S.get("mascots", []) else S.get("mascot_default", "nghi")
    return {"phrases": ph, "highlights": hl, "accent": "red", "mascot": mas, "mascot_reason": str(d.get("mascot_reason") or "").strip(),
            "scene_en": str(d.get("scene_en") or "").strip(), "people": [str(p) for p in d.get("people") or []][:2]}


def _mods(T: dict) -> set[str]:
    return {nfc(w).upper() for w in (T.get("modifiers") or [])}


def extend_modifiers(hook: str, h: str, T: dict) -> str:
    """Cụm tô màu phải TRỌN NGHĨA: kéo theo từ phủ định / mức độ đứng ngay trước nó (vd. "KHÔNG" + "NHỊN NỮA")."""
    ws, hb, mods = _words(hook), _words(h), _mods(T)
    for i in range(len(ws) - len(hb) + 1):
        if ws[i:i + len(hb)] == hb:
            j = i
            while j > 0 and ws[j - 1] in mods:
                j -= 1
            return " ".join(hook.split()[j:i + len(hb)])
    return h


def highlight_problems(hook: str, highlights: list[str], T: dict) -> list[str]:
    """Code chặn: ngay trước cụm tô là từ phủ định/mức độ không được tô; quá số cụm cho phép."""
    ws, mods, out = _words(hook), _mods(T), []
    for h in highlights:
        hb = _words(h)
        for i in range(len(ws) - len(hb) + 1):
            if ws[i:i + len(hb)] == hb and i > 0 and ws[i - 1] in mods:
                out.append(f"cụm tô «{h}» tách khỏi «{ws[i - 1]}» đứng trước")
    if len(highlights) > int((T.get("spec") or {}).get("max_highlights", 2)):
        out.append(f"tô {len(highlights)} cụm (tối đa {(T.get('spec') or {}).get('max_highlights', 2)})")
    return out


def fallback_spec(hook: str, T: dict) -> dict:
    gw = sorted({nfc(g).upper() for g in T.get("genre_words") or []}, key=len, reverse=True)
    hl = [g for g in gw if f" {g} " in f" {_bare(hook)} "][:2] or [max(fallback_phrases(hook, T), key=len)]
    return {"phrases": fallback_phrases(hook, T), "highlights": [extend_modifiers(hook, h, T) for h in hl], "accent": "red",
            "mascot": (T.get("spec") or {}).get("mascot_default", "nghi"), "mascot_reason": "mặc định (LLM lỗi)",
            "scene_en": "", "people": [], "source": "fallback"}


def card_spec(cfg: Config, st: Story, hook: str, T: dict, *, use_llm: bool = True) -> dict:
    """Một lượt LLM (cache upload/thumb_spec.json theo băm câu móc + facts + prompt)."""
    facts = read_json(st.p("adapt", "content_facts.json"), default={}) or {}
    b = st.bible() if st.p("bible.json").exists() else {}
    brief = {"logline": facts.get("logline") or b.get("logline", ""), "motifs": facts.get("motifs") or b.get("motif_tags", []),
             "peak_moment": facts.get("peak_moment"),
             "characters": [{k: c.get(k) for k in ("key", "name", "age", "gender", "role", "appearance")}
                            for c in b.get("characters", []) if isinstance(c, dict)][:8]}
    S = T.get("spec") or {}
    tpl = (ROOT / "prompts" / f"{S.get('prompt', 'thumb')}.md").read_text(encoding="utf-8")
    prompt = (tpl.replace("{{CHANNEL}}", cfg.channel["name"]).replace("{{HOOK}}", hook)
              .replace("{{FACTS}}", json.dumps(brief, ensure_ascii=False, indent=1)).replace("{{MASCOTS}}", ", ".join(S.get("mascots", []))))
    key = sha1(prompt, T.get("compounds"))[:12]
    cache = st.p("upload", "thumb_spec.json")
    old = read_json(cache, default={}) or {}
    if old.get("key") == key and old.get("source") == "llm":
        return old
    spec = None
    if use_llm:
        from .llm import complete_json
        try:
            spec = {**complete_json(cfg, prompt, validate=lambda d: validate_spec(d, hook, T)), "source": "llm"}
            spec = {**validate_spec(spec, hook, T), "source": "llm"}
        except Exception as e:  # noqa: BLE001 — LLM lỗi thì dựng theo luật
            log(f"  ⚠ phân tích câu móc bằng LLM lỗi ({str(e)[:100]}) — cắt cụm theo bảng")
    spec = spec or fallback_spec(hook, T)
    spec.update({"key": key, "hook": hook})
    write_json(cache, spec)
    return spec


# ----------------------------------------------------------------------------------------------------------------------
# 2. ngắt dòng theo cụm + cỡ chữ
# ----------------------------------------------------------------------------------------------------------------------
def _font(path, size: int):
    from PIL import ImageFont
    return ImageFont.truetype(str(_wf(str(path))), size)


def _metrics(f) -> tuple[int, int]:
    """(đỉnh dấu cao nhất, đáy chữ hoa) so với gốc vẽ — chữ hoa tiếng Việt có dấu chồng (Ễ, Ỗ)."""
    return f.getbbox("ỄỖẤ")[1], f.getbbox("HĐQ,ỊỤỌ")[3]


def _partitions(widths: list[float], k: int, space: float, wc: list[int] | None = None, min_words: int = 1) -> list[int] | None:
    """Chia dãy cụm thành k dòng liên tiếp (mỗi dòng ≥ min_words chữ), cực tiểu dòng dài nhất rồi lệch nhỏ nhất. Trả điểm cắt / None."""
    n = len(widths)
    if k > n:
        return None
    wc = wc or [1] * n
    pre, cw = [0.0], [0]
    for w, c in zip(widths, wc):
        pre.append(pre[-1] + w)
        cw.append(cw[-1] + c)

    def lw(i, j):   # bề ngang dòng gồm cụm i..j-1
        return pre[j] - pre[i] + space * (j - i - 1)
    from functools import lru_cache

    @lru_cache(None)
    def best(i, k):   # (max, -min, cuts) | None
        if k == 1:
            if cw[n] - cw[i] < min_words:
                return None
            w = lw(i, n)
            return (w, -w, ())
        res = None
        for j in range(i + 1, n - k + 2):
            if cw[j] - cw[i] < min_words:
                continue
            sub = best(j, k - 1)
            if sub is None:
                continue
            w = lw(i, j)
            cand = (max(w, sub[0]), max(-w, sub[1]), (j,) + sub[2])
            if res is None or (cand[0], cand[1]) < (res[0], res[1]):
                res = cand
        return res
    r = best(0, k)
    return None if r is None else list(r[2])


def fit_text(phrases: list[str], font_path, box_w: int, box_h: int, C: dict) -> dict:
    """Cỡ chữ lớn nhất mà câu móc vừa khối (số dòng trong khoảng benchmark), chỉ ngắt ở ranh giới cụm, KHÔNG dòng một chữ;
    cùng cỡ thì chọn cách ngắt đều nhất. Không được thì nới dần: ngắt giữa cụm → cho phép dòng một chữ (câu móc quá ngắn)."""
    lo, hi = (C.get("lines") or [3, 5])
    words = " ".join(phrases).split()
    for units, min_words in ((list(phrases), 2), (words, 2), (list(phrases), 1), (words, 1)):
        wc = [len(u.split()) for u in units]
        for size in range(int(C.get("size_max", 260)), int(C.get("size_min", 60)) - 1, -2):
            f = _font(font_path, size)
            top, bot = _metrics(f)
            lh = bot - top
            gap = int(size * float(C.get("line_gap", 0.02)))
            ws = [f.getlength(u) for u in units]
            sp = f.getlength(" ")
            best = None
            for k in range(min(lo, len(units)), min(hi, len(units)) + 1):
                if k * lh + (k - 1) * gap > box_h:
                    break
                cuts = _partitions(ws, k, sp, wc, min_words)
                if cuts is None:
                    continue
                idx = [0] + cuts + [len(units)]
                lines = [" ".join(units[a:b]) for a, b in zip(idx, idx[1:])]
                lw = [f.getlength(x) for x in lines]
                if max(lw) > box_w:
                    continue
                imb = (max(lw) - min(lw)) / max(lw)
                score = (imb > float(C.get("balance_tol", 0.30)), imb)
                if best is None or score < best[0]:
                    best = (score, {"size": size, "lines": lines, "widths": [round(x) for x in lw], "line_h": lh, "gap": gap,
                                    "top": top, "imbalance": round(imb, 3), "split_inside_phrase": units is words,
                                    "single_word_lines_allowed": min_words == 1})
            if best:
                return best[1]
    raise TitiError(f"Câu móc quá dài, không vừa khối chữ ở cỡ {C.get('size_min')} px: {' '.join(phrases)}")


# ----------------------------------------------------------------------------------------------------------------------
# 3. vẽ
# ----------------------------------------------------------------------------------------------------------------------
def _hex(c: str) -> tuple[int, int, int]:
    c = c.lstrip("#")
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))


def _tear(H: int, x0: int, amp: int, seed: int) -> list[tuple[int, int]]:
    rnd = random.Random(seed)
    pts, x = [], 0.0
    for y in range(0, H + 9, 9):
        x = max(-amp, min(amp, x * 0.6 + rnd.uniform(-amp, amp) * 0.8))
        pts.append((int(x0 + x), y))
    return pts


def paper(W: int, H: int, color: str, grid: str | None, step: int, seed: int):
    """Giấy sáng có thớ + kẻ ô (RGB)."""
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter
    rng = np.random.default_rng(seed)
    base = np.array(_hex(color), dtype=np.float32)[None, None, :] * np.ones((H, W, 1), np.float32)
    grain = rng.normal(0, 1, (H // 4 + 1, W // 4 + 1)).astype(np.float32)
    grain = np.array(Image.fromarray(((grain * 25) + 128).clip(0, 255).astype("uint8")).resize((W, H), Image.BICUBIC).filter(
        ImageFilter.GaussianBlur(1.2)), np.float32) - 128
    img = Image.fromarray((base + grain[..., None] * 0.18 + rng.normal(0, 2.2, (H, W, 1))).clip(0, 255).astype("uint8"))
    if grid:
        d = ImageDraw.Draw(img)
        g = _hex(grid)
        for x in range(step // 2, W, step):
            d.line([(x, 0), (x, H)], fill=g, width=1)
        for y in range(step // 2, H, step):
            d.line([(0, y), (W, y)], fill=g, width=1)
    return img


def _cover(img, w: int, h: int, focus_y: float = 0.4):
    from PIL import Image
    s = max(w / img.width, h / img.height)
    im = img.resize((max(w, round(img.width * s)), max(h, round(img.height * s))), Image.LANCZOS)
    x = (im.width - w) // 2
    y = int((im.height - h) * focus_y)
    return im.crop((x, y, x + w, y + h))


def _grad(w: int, h: int, top: str, bot: str):
    import numpy as np
    from PIL import Image
    t = np.linspace(0, 1, h)[:, None, None]
    a, b = np.array(_hex(top), float), np.array(_hex(bot), float)
    return Image.fromarray((a * (1 - t) + b * t).repeat(w, 1).astype("uint8"))


def panel_mascot(png: Path, w: int, h: int, colors: list[str]):
    from PIL import Image
    bg = _grad(w, h, colors[0], colors[1]).convert("RGBA")
    m = Image.open(png).convert("RGBA")
    m = m.crop(m.getbbox() or (0, 0, m.width, m.height))
    hid = 50   # phần mép trái bị tờ giấy che
    s = min(h * 0.90 / m.height, (w - hid) * 1.0 / m.width)
    m = m.resize((round(m.width * s), round(m.height * s)), Image.LANCZOS)
    bg.alpha_composite(m, (hid + (w - hid - m.width) // 2, h - m.height))
    return bg.convert("RGB")


def _logo(C: dict, d: int):
    """Logo kênh tròn: assets/brand/logo.png, không có thì đầu linh vật "vui" trên nền trắng."""
    from PIL import Image, ImageDraw
    p = _wf(C.get("logo") or "assets/brand/logo.png")
    src = None
    if p.exists():
        src = Image.open(p).convert("RGBA")
    else:
        m = _wf(C.get("mascot_dir", "assets/brand/mascot")) / "vui.png"
        if not m.exists():
            return None
        im = Image.open(m).convert("RGBA")
        x0, y0, x1, y1 = im.getbbox() or (0, 0, im.width, im.height)
        side = x1 - x0
        src = Image.new("RGBA", (side, side), (255, 255, 255, 255))
        src.alpha_composite(im.crop((x0, y0, x1, y0 + side)))
    src = _cover(src.convert("RGB"), d, d)
    mask = Image.new("L", (d, d), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, d - 1, d - 1), fill=255)
    out = Image.new("RGBA", (d + 6, d + 6), (0, 0, 0, 0))
    ImageDraw.Draw(out).ellipse((0, 0, d + 5, d + 5), fill=(255, 255, 255, 255))
    out.paste(src, (3, 3), mask)
    return out


def compose(panel, hook: str, spec: dict, label: str, C: dict, out: Path, seed: int = 0) -> dict:
    """Ghép: giấy trái (chữ) + hình phải. Trả meta (vùng chữ, vùng hình, cỡ chữ, dòng)."""
    from PIL import Image, ImageDraw, ImageFilter
    W, H = 1280, 720
    x0 = int(W * float(C.get("paper_frac", 0.6)))
    amp = int(C.get("tear_amp", 14))
    M = int(C.get("margin", 44))
    canvas = Image.new("RGB", (W, H), (0, 0, 0))
    px = x0 - amp - 30
    canvas.paste(_cover(panel, W - px, H), (px, 0))
    pts = _tear(H, x0, amp, seed)
    poly = [(0, 0)] + pts + [(0, H)]
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).polygon(poly, fill=255)
    shadow = Image.new("L", (W, H), 0)
    ImageDraw.Draw(shadow).polygon([(x + 7, y + 3) for x, y in poly], fill=140)
    canvas.paste((20, 14, 10), (0, 0), shadow.filter(ImageFilter.GaussianBlur(9)))
    fiber = Image.new("L", (W, H), 0)
    ImageDraw.Draw(fiber).polygon([(x + 5, y) for x, y in poly], fill=255)
    canvas.paste((252, 249, 240), (0, 0), fiber.filter(ImageFilter.GaussianBlur(0.8)))
    canvas.paste(paper(W, H, C.get("paper", "#F6EFDF"), C.get("grid"), int(C.get("grid_step", 34)), seed), (0, 0), mask)
    d = ImageDraw.Draw(canvas)
    # huy hiệu FULL
    B = C.get("badge") or {}
    bf = _font(C["ui_font"], int(B.get("size", 58)))
    tw = bf.getlength(B.get("text", "FULL"))
    bt, bb = _metrics(bf)
    bw, bh = int(tw + 40), int(bb - bt + 22)
    badge = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
    bd = ImageDraw.Draw(badge)
    bd.rounded_rectangle((0, 0, bw - 1, bh - 1), radius=10, fill=_hex(B.get("fill", "#D7192A")))
    bd.text((20, 11 - bt), B.get("text", "FULL"), font=bf, fill=_hex(B.get("ink", "#FFFFFF")))
    badge = badge.rotate(float(B.get("angle", -4)), expand=True, resample=Image.BICUBIC)
    canvas.paste(badge, (M - 6, M - 14), badge)
    badge_bottom = M - 14 + badge.height
    # nhãn viên thuốc + logo
    P = C.get("pill") or {}
    pf = _font(C["ui_font"], int(P.get("size", 34)))
    pt, pb = _metrics(pf)
    ph = int(pb - pt + 20)
    pw = int(pf.getlength(label) + 44)
    logo = _logo(C, ph + 14)
    group_w = pw + ((logo.width + 12) if logo else 0)
    text_right = x0 - amp - M
    gap = int(C.get("block_gap", 18))
    lh_pill = max(ph, logo.height if logo else 0)
    # khối chữ: sát dưới FULL, tự tăng cỡ tới giới hạn khối; nhãn viên thuốc nằm ngay dưới khối chữ
    box = (M, badge_bottom + gap, text_right, H - M - lh_pill - gap)
    lay = fit_text(spec["phrases"], C["font"], box[2] - box[0], box[3] - box[1], C)
    total_h = len(lay["lines"]) * lay["line_h"] + (len(lay["lines"]) - 1) * lay["gap"]
    py = box[1] + total_h + gap + (lh_pill - ph) // 2
    gx = M + ((text_right - M) - group_w) // 2
    if logo:
        canvas.paste(logo, (gx, py + (ph - logo.height) // 2), logo)
        gx += logo.width + 12
    d.rounded_rectangle((gx, py, gx + pw, py + ph), radius=ph // 2, fill=_hex(P.get("fill", "#141B34")))
    d.text((gx + 22, py + 10 - pt), label, font=pf, fill=_hex(P.get("ink", "#FFFFFF")))
    f = _font(C["font"], lay["size"])
    ink = _hex(C.get("ink", "#141B34"))
    acc = _hex((C.get("accents") or {}).get(spec.get("accent", "red"), "#D7192A"))
    hw = hook.split()
    hot = [False] * len(hw)
    bare = [re.sub(r"[^\w]", "", w) for w in hw]
    for h in spec.get("highlights") or []:
        hb = _words(h)
        for i in range(len(bare) - len(hb) + 1):
            if bare[i:i + len(hb)] == hb:
                for j in range(i, i + len(hb)):
                    hot[j] = True
    y = box[1]
    sp = f.getlength(" ")
    k = 0
    rects = []
    for line, lw in zip(lay["lines"], lay["widths"]):
        x = box[0] + ((box[2] - box[0]) - lw) / 2
        for w in line.split():
            d.text((x, y - lay["top"]), w, font=f, fill=acc if hot[k] else ink)
            x += f.getlength(w) + sp
            k += 1
        rects.append((int(box[0] + ((box[2] - box[0]) - lw) / 2), y, int(box[0] + ((box[2] - box[0]) + lw) / 2), y + lay["line_h"]))
        y += lay["line_h"] + lay["gap"]
    canvas.save(out)
    return {"text_box": box, "rows": rects, "image_x": x0 - amp, "size": lay["size"], "lines": lay["lines"], "imbalance": lay["imbalance"],
            "highlights": spec.get("highlights"), "accent": spec.get("accent"), "badge": B.get("text", "FULL"), "pill": label,
            "badge_bottom": badge_bottom, "text_top": box[1]}


# ----------------------------------------------------------------------------------------------------------------------
# 4. sinh ảnh (Z-Image → RealVisXL)
# ----------------------------------------------------------------------------------------------------------------------
def generate(cfg: Config, prompt: str, out: Path, seed: int, size: tuple[int, int] | None = None) -> str:
    """Z-Image trước; lỗi → RealVisXL. Trả tên model đã dùng. Luôn /free sau cùng."""
    from .comfy import comfy_free, comfy_run, fill_workflow, gen_size
    T = settings(cfg)
    G = T["gen"]
    w, h = size or T["size"]
    neg = negative_prompt(cfg, G.get("negative_extra") or "")
    plans = [("zimage", G["workflow"], G["cfg"], G["base_pixels"], G["mult"])]
    if G.get("fallback_workflow"):
        plans.append(("realvis", G["fallback_workflow"], G["fallback_cfg"], G["fallback_base_pixels"], G["fallback_mult"]))
    last = None
    try:
        with gpu_lock(cfg, "thumb"):
            for name, wf, c, bp, mult in plans:
                gw, gh = gen_size(w, h, int(bp), int(mult))
                try:
                    comfy_run(cfg, fill_workflow(_wf(wf), {"PROMPT": prompt, "NEG": neg, "SEED": seed, "W": w, "H": h,
                                                           "GW": gw, "GH": gh, "CFG": float(c)}), out, ("images",))
                    return name
                except TitiError as e:
                    last = e
                    log(f"  ⚠ thumbnail {name} lỗi: {str(e)[:160]}")
                    comfy_free(cfg)
    finally:
        comfy_free(cfg)
    raise TitiError(f"Không sinh được ảnh thumbnail: {last}")


def _strip(text: str, T: dict) -> str:
    for w in sorted(T.get("strip_en") or [], key=len, reverse=True):
        text = re.sub(rf"(?<!\w){re.escape(w)}(?!\w)", "", text, flags=re.I)
    return re.sub(r"\s+([,.;])", r"\1", re.sub(r"\s{2,}", " ", text)).strip(" ,;")


def scene_prompt(b: dict, spec: dict, T: dict) -> str:
    chars = {c.get("key"): c for c in b.get("characters", []) if isinstance(c, dict)}
    people = []
    for k in spec.get("people") or []:
        c = chars.get(k)
        if c:
            look = _strip(scrub_en(vn_text(str(c.get("appearance") or ""))), T)
            look = re.sub(r"(?<!\w)\d{1,2}(?:[- ]years?[- ]old)?(?!\w),?\s*", "", look, flags=re.I).strip(" ,")
            people.append(", ".join(x for x in (age_hint(c).split(",")[0], look) if x))
    who = "; ".join(f"({p})" for p in people) or "Vietnamese characters"
    return (T.get("art") or {}).get("scene", "{scene}. {people}.").format(scene=_strip(scrub_en(spec["scene_en"]), T).rstrip("."), people=who)


def thumb_prompt(cfg: Config, b: dict, scene_text: str, seed: int, side: str = "left") -> str:
    """Prompt ảnh từ một đoạn mô tả tiếng Anh + neo Việt hóa (vn_guard) — giữ cho `titi doctor`/kiểm Việt hóa."""
    G = guard()
    scene = peak_scene(b)
    people = [", ".join(x for x in (age_hint(c), scrub_en(vn_text(str(c.get("appearance") or "")))) if x) for c in mentioned(b, scene_text)]
    parts = [style_text(cfg), scrub_en(vn_text(scene_text))]
    if people:
        parts.append("; ".join(people))
    parts.append(G.get("people_en", ""))
    parts += [vn_text(a) for a in vn_anchors(cfg, scene, seed, scene_text)]
    comp = COMPOSITION if side == "left" else COMPOSITION.replace("left third", "right third").replace("right side", "left side")
    parts += [G.get("context_en", ""), comp, "no text, no letters, no printed paper"]
    return ", ".join(p.strip().rstrip(",.") for p in parts if p and p.strip())


def mentioned(b: dict, text: str, limit: int = 2) -> list[dict]:
    """Nhân vật bible được nhắc trong mô tả (key, key bỏ "_", tên gọi cuối); tối đa `limit`."""
    low = (text or "").lower()
    out = []
    for c in b.get("characters", []) or []:
        if not isinstance(c, dict) or not c.get("key"):
            continue
        names = {c["key"].lower(), c["key"].replace("_", " ").lower(), str(c.get("name") or "").split()[-1:][0].lower() if c.get("name") else ""}
        if any(n and re.search(rf"(?<!\w){re.escape(n)}(?!\w)", low) for n in names):
            out.append(c)
    return out[:limit]


def peak_scene(b: dict) -> str | None:
    beats = b.get("beats") or []
    pk = (b.get("hook") or {}).get("peak_moment_beat")
    return next((x.get("scene") for x in beats if x.get("n") == pk), beats[0].get("scene") if beats else None)


# ----------------------------------------------------------------------------------------------------------------------
# 5. kiểm
# ----------------------------------------------------------------------------------------------------------------------
def read_ratio(hook: str, read: str) -> float:
    """Phần chữ câu móc đọc đúng (theo thứ tự, có dấu) = LCS(từ) / số từ câu móc."""
    a, b = _words(hook), _words(read)
    if not a:
        return 1.0
    dp = [[0] * (len(b) + 1) for _ in range(len(a) + 1)]
    for i in range(len(a)):
        for j in range(len(b)):
            dp[i + 1][j + 1] = dp[i][j] + 1 if a[i] == b[j] else max(dp[i][j + 1], dp[i + 1][j])
    return dp[-1][-1] / len(a)


def previews(png: Path, T: dict) -> list[Path]:
    from PIL import Image
    im = Image.open(png)
    out = []
    for sw, sh in (T.get("check") or {}).get("sizes") or [[320, 180], [168, 94]]:
        p = png.with_name(f"{png.stem}_{sw}x{sh}.png")
        im.resize((sw, sh), Image.LANCZOS).save(p)
        out.append(p)
    return out


READ_PROMPT = ("Đây là thumbnail YouTube ở cỡ rất nhỏ như trên điện thoại. Chép lại NGUYÊN VĂN, có dấu tiếng Việt, mọi chữ to ở khối chữ "
               "chính mà bạn đọc được chắc chắn, theo thứ tự. Chữ nào không đọc rõ thì bỏ, đừng đoán. Chỉ trả chữ, không giải thích.")
PANEL_PROMPT = ('Ảnh minh họa này có chữ, ký tự, con số, chữ ký hay logo nào không (kể cả chữ vô nghĩa, nét giống chữ)? '
                'Trả JSON: {"text": true|false, "what": "mô tả ngắn"}')


RED_PROMPT = """Câu móc của một truyện audio: «{hook}».
Trên thumbnail chỉ các cụm sau được tô ĐỎ: {red}. Người lướt điện thoại thường chỉ kịp đọc chữ đỏ.
Ghép riêng các cụm đỏ theo thứ tự thành một câu: «{joined}». Câu đó có cùng nghĩa (hoặc đúng một phần nghĩa) với câu móc không,
hay bị NGƯỢC nghĩa / VÔ NGHĨA / gây hiểu sai? Trả JSON: {{"ok": true|false, "why": "một câu"}}"""


def red_only(cfg: Config, hook: str, highlights: list[str], K: dict) -> dict:
    """Phép thử "chỉ đọc chữ đỏ" — model chấm riêng (không phải lượt đã chọn cụm)."""
    from .adapt.common import _complete
    from .llm import extract_json
    order = sorted(highlights, key=lambda h: _bare(hook).find(_bare(h)))
    txt = _complete(cfg, RED_PROMPT.format(hook=hook, red=" · ".join(order), joined=" ".join(order)), "", K.get("judge_model", "sonnet"))
    return extract_json(txt) or {}


def check(cfg: Config, png: Path, hook: str, meta: dict, T: dict, *, title_hook: str | None = None, panel: Path | None = None,
          use_llm: bool = True) -> dict:
    """Mọi phép kiểm của một thumbnail → {tests: {tên: {ok, ...}}, errors, warnings, pass}."""
    C = T.get("card") or {}
    K = T.get("check") or {}
    res = {"warnings": [], "errors": [], "read": {}, "tests": {}}

    def test(name: str, ok: bool, msg: str = "", **kw):
        res["tests"][name] = {"ok": bool(ok), **({"msg": msg} if msg and not ok else {}), **kw}
        if not ok:
            res["errors"].append(f"{name}: {msg}")
    miss = font_missing(_wf(C["font"]), hook)
    test("font_glyph", not miss, f"thiếu glyph {''.join(miss)}")
    test("chu_khong_de_hinh", all(r[2] <= meta["image_x"] for r in meta["rows"]), "chữ đè lên hình")
    test("full_va_nhan", bool(meta.get("badge")) and bool(meta.get("pill")), "thiếu huy hiệu FULL hoặc nhãn kênh",
         badge=meta.get("badge"), pill=meta.get("pill"))
    test("trung_tieu_de", title_hook is None or hook == title_hook, f"câu móc thumbnail «{hook}» khác tiêu đề «{title_hook}»")
    hp = highlight_problems(hook, meta.get("highlights") or [], T)
    test("to_mau_cum_tron_nghia", not hp, "; ".join(hp), highlights=meta.get("highlights"))
    lines = meta.get("lines") or []
    one = [x for x in lines if len(x.split()) < 2]
    test("khong_dong_mot_chu", not one or len(hook.split()) < 2 * max(1, len(lines)), f"dòng một chữ: {one}", lines=lines)
    pv = previews(png, T)
    if use_llm:
        from .llm import see
        for p in pv:
            sz = p.stem.split("_")[-1]
            try:
                txt = see(cfg, READ_PROMPT, [p], model=K.get("model", "sonnet"))
                r = round(read_ratio(hook, txt), 3)
                res["read"][sz] = {"text": txt.strip(), "ratio": r}
                test(f"doc_{sz}", r >= float(K.get("read_min", 1.0)), f"chỉ đọc đúng {r:.0%} câu móc", ratio=r, text=txt.strip())
            except TitiError as e:
                res["warnings"].append(f"không kiểm đọc được {sz}: {str(e)[:100]}")
        try:
            j = red_only(cfg, hook, meta.get("highlights") or [], K)
            test("chi_doc_chu_do", bool(j.get("ok")), str(j.get("why") or ""), why=j.get("why"))
        except Exception as e:  # noqa: BLE001
            res["warnings"].append(f"không chấm được phép thử chữ đỏ: {str(e)[:100]}")
        if panel is not None and panel.exists():
            try:
                from .llm import extract_json
                j = extract_json(see(cfg, PANEL_PROMPT, [panel], model=K.get("model", "sonnet"))) or {}
                test("hinh_khong_chu", not j.get("text"), f"hình sinh có chữ: {j.get('what', '')}")
            except Exception as e:  # noqa: BLE001
                res["warnings"].append(f"không soi được chữ trong hình: {str(e)[:100]}")
    res["pass"] = not res["errors"]
    return res


# ----------------------------------------------------------------------------------------------------------------------
# 6. chạy
# ----------------------------------------------------------------------------------------------------------------------
def label_text(st: Story, C: dict) -> str:
    P = C.get("pill") or {}
    return P.get("practice_text", "Ti Ti Audio · Bài tập") if st.practice else P.get("text", "Ti Ti Audio · Số {n}").format(n=st.index)


def autofix_layout(cfg: Config, hook: str, spec: dict, C: dict, chk: dict, T: dict) -> tuple[dict, dict, list[str]]:
    """Một vòng sửa theo phép kiểm trượt (câu móc giữ nguyên):
    - "chỉ đọc chữ đỏ" trượt → thử từng tập con nhỏ hơn của các cụm đỏ (đã kéo phủ định), giữ tập đầu tiên qua phép thử;
      không tập nào qua → chỉ tô cụm có từ khóa thể loại / cụm đầu.
    - đọc 168×94 trượt → dàn chặt (thu FULL, nhãn, khoảng cách, lề theo `autofix` trong config) để chữ câu móc to hơn."""
    from itertools import combinations
    tests, fixed = chk.get("tests") or {}, []
    spec2, C2 = dict(spec), dict(C)
    hl = list(spec.get("highlights") or [])
    if tests.get("chi_doc_chu_do", {}).get("ok") is False and len(hl) > 1:
        K = T.get("check") or {}
        for n in range(len(hl) - 1, 0, -1):
            for sub in combinations(hl, n):
                j = resilience_optional(lambda: red_only(cfg, hook, list(sub), K))
                if j and j.get("ok"):
                    spec2["highlights"] = list(sub)
                    fixed.append(f"chỉ tô đỏ {' · '.join(sub)}")
                    break
            if spec2.get("highlights") != hl:
                break
    if any(name.startswith("doc_") and t.get("ok") is False for name, t in tests.items()):
        A = (C.get("autofix") or {})
        s = float(A.get("ui_scale", 0.8))
        C2["badge"] = {**(C.get("badge") or {}), "size": int((C.get("badge") or {}).get("size", 58) * s)}
        C2["pill"] = {**(C.get("pill") or {}), "size": int((C.get("pill") or {}).get("size", 34) * s)}
        C2["block_gap"] = int(int(C.get("block_gap", 18)) * float(A.get("gap_scale", 0.5)))
        C2["margin"] = max(16, int(C.get("margin", 44)) - int(A.get("margin_cut", 12)))
        C2["line_gap"] = 0.0
        fixed.append("dàn chặt để chữ to hơn")
    return spec2, C2, fixed


def resilience_optional(fn):
    from . import resilience
    return resilience.optional("thumb: phép thử chữ đỏ", fn)


def make(cfg: Config, st: Story, *, use_comfy: bool = True, use_llm: bool = True, only: str = "AB") -> list:
    """Sau seo.plan (câu móc đã đóng băng): A linh vật (mặc định) + B minh họa. Không tự đổi câu móc; kiểm trượt → lỗi để sửa."""
    st.require("thumb")
    from PIL import Image
    T = settings(cfg)
    C = T["card"]
    from .seo import frozen
    title = frozen(st).get("title") or ""
    hook = hook_of(title)
    if not hook:
        raise TitiError("Chưa có tiêu đề đóng băng (chạy titi hook rồi titi seo trước)")
    for f in (C["font"], C["ui_font"]):
        miss = font_missing(_wf(f), hook + " FULL " + label_text(st, C))
        if miss:
            raise TitiError(f"Font {f} thiếu glyph tiếng Việt: {''.join(miss)}")
    spec = card_spec(cfg, st, hook, T, use_llm=use_llm)
    up = st.p("upload")
    up.mkdir(exist_ok=True)
    b = st.bible() if st.p("bible.json").exists() else {}
    alive = False
    if use_comfy and "B" in only:
        from .comfy import comfy_alive
        alive = comfy_alive(cfg)
        if not alive:
            log("  ⚠ ComfyUI không chạy — bỏ phương án B (chạy start_comfy.bat rồi titi thumb lại)")
    G = T["gen"]
    x_img = int(1280 * float(C.get("paper_frac", 0.6))) - int(C.get("tear_amp", 14)) - 30
    out, report = [], []
    for k, v in enumerate("AB", 1):
        if v not in only:
            continue
        seed = int(sha1(st.id, "thumb", v)[:8], 16) % 2**31
        panel_src, prompt, model, secs = None, "", "", 0.0
        if v == "A":
            m = _wf(C.get("mascot_dir", "assets/brand/mascot")) / f"{spec['mascot']}.png"
            if not m.exists():
                log(f"  ⚠ chưa có linh vật {m.name} (chạy python -m titi.brand.mascot) — bỏ phương án A")
                continue
            panel = panel_mascot(m, 1280 - x_img, 720, C.get("mascot_bg") or ["#FBD9D3", "#F4A9A0"])
            model = f"mascot:{spec['mascot']}"
        else:
            if not alive or not spec.get("scene_en"):
                if alive:
                    log("  ⚠ phương án B: thiếu mô tả cảnh (LLM lỗi) — bỏ")
                continue
            prompt = scene_prompt(b, spec, T)
            size = tuple(G.get("scene_size") or (768, 960))
            panel_src = up / f"thumb_{v}_{sha1(prompt, seed, size)[:10]}.png"
            if not panel_src.exists():
                t0 = time.time()
                try:
                    model = generate(cfg, prompt, panel_src, seed, size)
                except TitiError as e:
                    log(f"  ⚠ phương án B: {e}")
                    continue
                secs = time.time() - t0
            else:
                model = "cache"
            panel = Image.open(panel_src).convert("RGB")
        png = up / ("thumbnail.png" if v == "A" else "thumbnail_B.png")   # mặc định chỉ A → upload/thumbnail.png
        meta = compose(panel, hook, spec, label_text(st, C), C, png, seed)
        chk = check(cfg, png, hook, meta, T, title_hook=hook_of(title), panel=panel_src, use_llm=use_llm)
        if not chk["pass"] and use_llm:   # kiểm trượt → sửa MỘT vòng rồi kiểm lại (không đổi câu móc)
            spec2, C2, fixed = autofix_layout(cfg, hook, spec, C, chk, T)
            if fixed:
                log(f"  thumbnail_{k}: tự sửa — {'; '.join(fixed)}")
                meta = compose(panel, hook, spec2, label_text(st, C2), C2, png, seed)
                chk = {**check(cfg, png, hook, meta, T, title_hook=hook_of(title), panel=panel_src, use_llm=use_llm),
                       "first_try": {k2: chk[k2] for k2 in ("tests", "errors")}, "fixed": fixed}
        for w in chk["errors"] + chk["warnings"]:
            log(f"  ⚠ thumbnail_{k} ({VARIANTS[v]}): {w}")
        out.append(png)
        report.append({"file": png.name, "variant": v, "kind": VARIANTS[v], "hook": hook, "model": model, "gen_s": round(secs, 1),
                       "prompt": prompt, "panel": panel_src.name if panel_src else model,
                       "mascot_reason": spec.get("mascot_reason") if v == "A" else None, "layout": meta, "check": chk})
        log(f"  {'✔' if chk['pass'] else '✘'} {png.name} ({VARIANTS[v]}, {meta['size']} px, {len(meta['lines'])} dòng)"
            + "".join(f" · đọc {s} {r['ratio']:.0%}" for s, r in chk["read"].items()))
    keep = [r for r in read_json(up / "thumbnails.json", default=[]) or [] if r.get("variant") in set("AB") - set(only)]
    report = sorted(keep + report, key=lambda r: r["file"])   # --only: giữ kết quả phương án không dựng lại
    write_json(up / "thumbnails.json", report)
    for f in up.glob("thumbnail_[0-9]*.png"):   # tên cũ thumbnail_1/2/3 (+ ảnh xem trước) — dọn để không duyệt nhầm ảnh cũ
        f.unlink()
    st.mark("thumb", count=len(report))
    return out
