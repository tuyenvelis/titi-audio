"""Thumbnail 1280×720 — MẪU CỐ ĐỊNH CỦA KÊNH (docs/THUMB.md, config/thumb.yaml).

Trái ~60%: tờ giấy kẻ ô sáng, mép phải xé, in CÂU MÓC của tiêu đề (IN HOA, 3–6 dòng ngắt theo cụm từ, dòng dài gần bằng nhau, tự co
cỡ chữ), 1–3 cụm từ khóa tô đỏ/xanh lá; huy hiệu "FULL" góc trên; nhãn viên thuốc "Ti Ti Audio · Số N" + logo nhỏ dưới khối chữ.
Phải ~40%: linh vật Ti Ti (assets/brand/mascot/<biểu cảm>.png, vẽ bằng code titi/brand/mascot.py).
Mẫu B minh họa (ComfyUI) đã cất ở legacy/titi_thumb_b/ — chỉ dùng lại khi chủ kênh yêu cầu thử A/B.
Chữ thumbnail = câu móc của tiêu đề đã đóng băng ở seo.plan ("CÂU MÓC | Ti Ti Audio Số N").
Một lượt LLM (prompts/thumb.md) phân tích câu móc: cụm từ, từ khóa tô màu, biểu cảm linh vật.
Kiểm tự động: font đủ glyph tiếng Việt (fontTools), chữ không đè hình (dàn trang), claude -p đọc bản 320×180 và 168×94 phải đúng
toàn bộ chữ câu móc, "chỉ đọc chữ đỏ" không ngược nghĩa. Trượt → co câu móc (bỏ vế sau dấu phẩy) rồi dựng lại; vẫn trượt → cảnh báo.
"""
from __future__ import annotations

import json
import random
import re
from functools import lru_cache
from pathlib import Path

from .config import Config
from .project import Story
from .util import ROOT, TitiError, log, nfc, read_json, read_yaml, sha1, write_json

_FILE: dict | None = None


def _file() -> dict:
    global _FILE
    if _FILE is None:
        p = ROOT / "config" / "thumb.yaml"
        _FILE = read_yaml(p) if p.exists() else {}
    return _FILE


def settings(cfg: Config) -> dict:
    """config/thumb.yaml."""
    T = json.loads(json.dumps(_file()))
    T["size"] = list(T.get("size") or [1280, 720])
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
    return {"phrases": ph, "highlights": hl, "accent": "red", "mascot": mas, "mascot_reason": str(d.get("mascot_reason") or "").strip()}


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
            "mascot": (T.get("spec") or {}).get("mascot_default", "nghi"), "mascot_reason": "mặc định (LLM lỗi)", "source": "fallback"}


def card_spec(cfg: Config, st: Story, hook: str, T: dict, *, use_llm: bool = True, cache: Path | None = None) -> dict:
    """Một lượt LLM (cache theo băm câu móc + facts + prompt; mỗi gói A/B một file cache)."""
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
    cache = cache or st.p("upload", "thumb_spec.json")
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
    cache.parent.mkdir(parents=True, exist_ok=True)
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


def _partitions(widths: list[float], k: int, space: float, wc: list[int] | None = None, min_words: int = 1,
                clause: list[bool] | None = None) -> list[int] | None:
    """Chia dãy cụm thành k dòng liên tiếp (mỗi dòng ≥ min_words chữ), cực tiểu dòng dài nhất rồi lệch nhỏ nhất. `clause[j]` = cắt
    trước cụm j là ranh giới mệnh đề → có `clause` thì ưu tiên nhiều điểm cắt ở ranh giới mệnh đề trước. Trả điểm cắt / None."""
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
            return (0, w, -w, ())
        res = None
        for j in range(i + 1, n - k + 2):
            if cw[j] - cw[i] < min_words:
                continue
            sub = best(j, k - 1)
            if sub is None:
                continue
            w = lw(i, j)
            cand = (sub[0] - (1 if clause and clause[j] else 0), max(w, sub[1]), max(-w, sub[2]), (j,) + sub[3])
            if res is None or cand[:3] < res[:3]:
                res = cand
        return res
    r = best(0, k)
    return None if r is None else list(r[3])


def fit_try(units: list[str], font_path, box_w: int, box_h: int, C: dict, *, sizes: tuple[int, int], lines: tuple[int, int],
            min_words: int) -> dict | None:
    """Cỡ chữ lớn nhất trong `sizes` (lớn → nhỏ) mà câu vừa khối với số dòng trong `lines`, chỉ ngắt ở ranh giới `units`
    (cụm nghĩa, hoặc từng chữ ở nấc cuối); cùng cỡ thì chọn cách ngắt đều nhất, ưu tiên xuống dòng ở ranh giới mệnh đề (sau dấu
    câu) — chấp nhận co chữ tới `clause_shrink` (75%) cỡ lớn nhất để có. Không vừa → None."""
    hi_s, lo_s = sizes
    lo, hi = lines
    wc = [len(u.split()) for u in units]
    cl = [j > 0 and units[j - 1].rstrip()[-1:] in ",.!?:;…" for j in range(len(units) + 1)]
    want = min(sum(cl), max(0, hi - 1))          # số chỗ xuống dòng ở ranh giới mệnh đề có thể có
    found = None
    for size in range(int(hi_s), int(lo_s) - 1, -2):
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
            for cuts in {tuple(c) for c in (_partitions(ws, k, sp, wc, min_words), _partitions(ws, k, sp, wc, min_words, cl)) if c}:
                idx = [0, *cuts, len(units)]
                ls = [" ".join(units[x:y]) for x, y in zip(idx, idx[1:])]
                lw = [f.getlength(x) for x in ls]
                if max(lw) > box_w:
                    continue
                imb = (max(lw) - min(lw)) / max(lw)
                clause = sum(1 for x in ls[:-1] if x.rstrip()[-1:] in ",.!?:;…")     # ưu tiên xuống dòng ở ranh giới mệnh đề
                score = (imb > float(C.get("balance_tol", 0.30)), -clause, imb)
                if best is None or score < best[0]:
                    best = (score, {"size": size, "lines": ls, "widths": [round(x) for x in lw], "line_h": lh, "gap": gap, "top": top,
                                    "imbalance": round(imb, 3), "single_word_lines_allowed": min_words == 1})
        if best:
            if found is None:
                found = best
            elif -best[0][1] > -found[0][1] and not best[0][0]:
                return best[1]                       # nhỏ chữ chút để xuống dòng đúng ranh giới mệnh đề
            if -found[0][1] >= want or size <= found[1]["size"] * float(C.get("clause_shrink", 0.75)):
                return found[1]
    return found[1] if found else None


@lru_cache(maxsize=8)
def read_floor(font_path: str, read_px: float, read_w: int, W: int = 1280) -> int:
    """Sàn cỡ chữ: cỡ nhỏ nhất mà khi thumbnail thu về `read_w` px bề ngang, chữ hoa có dấu (ỄỖẤ HĐQ) còn cao ≥ `read_px` px —
    đo bằng cách RENDER rồi thu nhỏ (không ước lượng theo tỉ lệ font)."""
    import numpy as np
    from PIL import Image, ImageDraw
    for size in range(30, 261, 2):
        f = _font(font_path, size)
        im = Image.new("L", (int(f.getlength("ỄỖẤ HĐQ") + 20), int(size * 2)), 0)
        ImageDraw.Draw(im).text((10, size // 2), "ỄỖẤ HĐQ", font=f, fill=255)
        sm = im.resize((max(1, round(im.width * read_w / W)), max(1, round(im.height * read_w / W))), Image.LANCZOS)
        rows = np.where(np.asarray(sm).max(axis=1) > 96)[0]
        if len(rows) and rows[-1] - rows[0] + 1 >= read_px:
            return size
    return 260


def keep_highlights(units: list[str], highlights) -> list[str]:
    """Gộp các đơn vị ngắt dòng mà một cụm tô đỏ vắt qua → không bao giờ xuống dòng giữa cụm đỏ (p005: "CHĂM VỢ / THỰC VẬT,")."""
    words = " ".join(units).split()
    bare = [re.sub(r"[^\w]", "", w) for w in words]
    cuts, n = set(), 0
    for u in units[:-1]:
        n += len(u.split())
        cuts.add(n)
    for h in highlights or []:
        hb = _words(h)
        for i in range(len(bare) - len(hb) + 1):
            if hb and bare[i:i + len(hb)] == hb:
                cuts -= set(range(i + 1, i + len(hb)))
    idx = [0, *sorted(cuts), len(words)]
    return [" ".join(words[a:b]) for a, b in zip(idx, idx[1:])]


def plan_layout(phrases: list[str], C: dict, box_for, highlights=()) -> dict:
    """Bố cục tự co giãn cho vừa TRỌN câu móc (chủ kênh 02/12/2026: không cắt, không rút gọn, không bao giờ lỗi). Thứ tự:
    a) xếp lại dòng (card.fit_lines: 2 → 4), ngắt theo cụm nghĩa, ở bề ngang giấy chuẩn và cỡ ≥ cỡ đo từ thumbnail thắng;
    b) nới khối chữ: tờ giấy rộng dần tới card.paper_frac_max (~65% khung là chữ), hình bên phải thu nhỏ / dời theo;
    c) giảm cỡ chữ từng bước tới sàn đọc được ở 320×180 (read_floor);
    nấc cuối: thêm dòng (card.fit_lines_max), rồi ngắt giữa cụm, rồi dưới sàn đọc — ghi cờ để báo cáo, vẫn ra ảnh.
    box_for(frac) → (rộng, cao) khối chữ. Trả lay + frac + stage."""
    words = " ".join(phrases).split()
    phrases = [u for ph in phrases for u in re.split(r"(?<=[,.!?:;…])\s+", ph) if u]   # một cụm không vắt qua dấu câu
    phrases = keep_highlights(phrases, highlights)                                      # …nhưng không xuống dòng giữa cụm đỏ
    words = keep_highlights(words, highlights)
    base = float(C.get("paper_frac", 0.6))
    fmax = max(base, float(C.get("paper_frac_max", 0.72)))
    step = float(C.get("paper_frac_step", 0.03))
    fracs, fr = [base], base
    while fr < fmax - 1e-6:
        fr = round(min(fmax, fr + step), 3)
        fracs.append(fr)
    big, bench = int(C.get("size_max", 260)), int(C.get("size_min", 60))
    floor = read_floor(str(C["font"]), float(C.get("read_px", 14)), int(C.get("read_width", 320)))
    bench = max(bench, floor)
    L = tuple(int(x) for x in C.get("fit_lines") or [2, 4])
    Lmax = int(C.get("fit_lines_max", 6))
    tries = [("a_xep_dong", [fracs[0]], (big, bench), L, phrases, 2),
             ("b_noi_khoi", fracs[1:], (big, bench), L, phrases, 2),
             ("c_giam_co", [fracs[-1]], (bench - 2, floor), L, phrases, 2),
             ("d_them_dong", [fracs[-1]], (bench, floor), (L[0], Lmax), phrases, 2),
             ("d_ngat_chu", [fracs[-1]], (bench, floor), (L[0], Lmax), words, 1),
             ("d_duoi_san", [fracs[-1]], (floor - 2, 20), (L[0], Lmax + 4), words, 1)]
    for stage, fs, sizes, lines, units, mw in tries:
        for f_ in fs:
            bw, bh = box_for(f_)
            lay = fit_try(list(units), C["font"], bw, bh, C, sizes=sizes, lines=lines, min_words=mw)
            if lay:
                return {**lay, "frac": f_, "stage": stage, "read_floor": floor, "below_read_floor": lay["size"] < floor}
    raise TitiError("Không dựng được khối chữ thumbnail kể cả ở cỡ 20 px")   # không xảy ra với câu ≤ 100 ký tự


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


def paper(W: int, H: int, color: str, grid: str | None, step: int, seed: int, grain_k: float = 1.0):
    """Giấy sáng, thớ giấy theo grain_k (0 = trơn) + kẻ ô nếu có grid (RGB)."""
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter
    rng = np.random.default_rng(seed)
    base = np.array(_hex(color), dtype=np.float32)[None, None, :] * np.ones((H, W, 1), np.float32)
    grain = rng.normal(0, 1, (H // 4 + 1, W // 4 + 1)).astype(np.float32)
    grain = np.array(Image.fromarray(((grain * 25) + 128).clip(0, 255).astype("uint8")).resize((W, H), Image.BICUBIC).filter(
        ImageFilter.GaussianBlur(1.2)), np.float32) - 128
    img = Image.fromarray((base + grain_k * (grain[..., None] * 0.18 + rng.normal(0, 2.2, (H, W, 1)))).clip(0, 255).astype("uint8"))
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


def _badge_img(text: str, f, fill: str, ink: str, angle: float):
    """Huy hiệu chữ trắng trên nền màu bo góc, xoay nhẹ (FULL / TẬP k)."""
    from PIL import Image, ImageDraw
    t, b = _metrics(f)
    w, h = int(f.getlength(text) + 40), int(b - t + 22)
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)
    dr.rounded_rectangle((0, 0, w - 1, h - 1), radius=10, fill=_hex(fill))
    dr.text((20, 11 - t), text, font=f, fill=_hex(ink))
    return im.rotate(angle, expand=True, resample=Image.BICUBIC)


def _pill(d, canvas, label: str, C: dict, cx: int, y: int) -> int:
    """Nhãn viên thuốc "Ti Ti Audio · Số N" + logo, căn giữa quanh cx, mép trên y. Trả chiều cao."""
    P = C.get("pill") or {}
    pf = _font(C["ui_font"], int(P.get("size", 34)))
    pt, pb = _metrics(pf)
    ph = int(pb - pt + 20)
    logo = _logo(C, ph + 14)
    pw = int(pf.getlength(label) + 44)
    gx = cx - (pw + ((logo.width + 12) if logo else 0)) // 2
    if logo:
        canvas.paste(logo, (gx, y + (ph - logo.height) // 2), logo)
        gx += logo.width + 12
    d.rounded_rectangle((gx, y, gx + pw, y + ph), radius=ph // 2, fill=_hex(P.get("fill", "#141B34")))
    d.text((gx + 22, y + 10 - pt), label, font=pf, fill=_hex(P.get("ink", "#FFFFFF")))
    return max(ph, logo.height if logo else 0)


def _draw_hook(d, hook: str, spec: dict, lay: dict, box: tuple, C: dict) -> list[tuple]:
    """Vẽ câu móc theo bố cục `lay` trong khối `box`, căn giữa từng dòng, tô cụm từ khóa. Trả khung từng dòng."""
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
    return rects


def compose(panel, hook: str, spec: dict, label: str, C: dict, out: Path, seed: int = 0, episode: int | None = None) -> dict:
    """Ghép: giấy trái (chữ) + hình phải. Trả meta (vùng chữ, vùng hình, cỡ chữ, dòng)."""
    from PIL import Image, ImageDraw, ImageFilter
    W, H = 1280, 720
    amp = int(C.get("tear_amp", 14))
    M = int(C.get("margin", 44))
    B = C.get("badge") or {}
    bf = _font(C["ui_font"], int(B.get("size", 58)))
    bt, bb = _metrics(bf)
    E = {**B, **(C.get("episode_badge") or {})}
    ef = _font(C["ui_font"], int(E.get("size", 58)))
    et, eb = _metrics(ef)
    badge_h = max(bb - bt + 22, (eb - et + 22) if episode else 0)
    badge_bottom_est = M - 14 + int(badge_h * 1.12) + 4      # huy hiệu xoay −4° cao thêm chút
    P = C.get("pill") or {}
    pf = _font(C["ui_font"], int(P.get("size", 34)))
    pt, pb = _metrics(pf)
    ph = int(pb - pt + 20)
    logo = _logo(C, ph + 14)
    lh_pill = max(ph, logo.height if logo else 0)
    gap = int(C.get("block_gap", 18))
    lay = plan_layout(spec["phrases"], C, lambda fr: (int(W * fr) - amp - 2 * M, (H - M - lh_pill - gap) - (badge_bottom_est + gap)),
                      spec.get("highlights"))
    x0 = int(W * lay["frac"])
    canvas = Image.new("RGB", (W, H), (0, 0, 0))
    px = x0 - amp - 30
    canvas.paste(panel(W - px, H) if callable(panel) else _cover(panel, W - px, H), (px, 0))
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
    canvas.paste(paper(W, H, C.get("paper", "#F6EFDF"), C.get("grid"), int(C.get("grid_step", 34)), seed, float(C.get("grain", 1))), (0, 0), mask)
    d = ImageDraw.Draw(canvas)
    # huy hiệu FULL
    badge = _badge_img(B.get("text", "FULL"), bf, B.get("fill", "#D7192A"), B.get("ink", "#FFFFFF"), float(B.get("angle", -4)))
    canvas.paste(badge, (M - 6, M - 14), badge)
    badge_bottom = M - 14 + badge.height
    ep_text = None
    if episode:                                      # nguồn chia nhiều tập: huy hiệu "TẬP k" cạnh FULL
        ep_text = str(E.get("text", "TẬP {k}")).format(k=episode)
        eimg = _badge_img(ep_text, ef, E.get("fill", "#141B34"), E.get("ink", "#FFFFFF"), float(E.get("angle", -4)))
        canvas.paste(eimg, (M - 6 + badge.width + int(E.get("gap", 14)), M - 14), eimg)
        badge_bottom = max(badge_bottom, M - 14 + eimg.height)
    text_right = x0 - amp - M
    # khối chữ: sát dưới FULL (bố cục đã tính ở plan_layout); nhãn viên thuốc + logo nằm ngay dưới khối chữ
    box = (M, max(badge_bottom, badge_bottom_est) + gap, text_right, H - M - lh_pill - gap)
    total_h = len(lay["lines"]) * lay["line_h"] + (len(lay["lines"]) - 1) * lay["gap"]
    _pill(d, canvas, label, C, M + (text_right - M) // 2, box[1] + total_h + gap + (lh_pill - ph) // 2)
    rects = _draw_hook(d, hook, spec, lay, box, C)
    canvas.save(out)
    return {"text_box": box, "rows": rects, "image_x": x0 - amp, "size": lay["size"], "lines": lay["lines"], "imbalance": lay["imbalance"],
            "paper_frac": lay["frac"], "fit_stage": lay["stage"], "read_floor": lay["read_floor"],
            "below_read_floor": lay["below_read_floor"],

            "highlights": spec.get("highlights"), "accent": spec.get("accent"), "badge": B.get("text", "FULL"), "pill": label,
            "episode_badge": ep_text,
            "badge_bottom": badge_bottom, "text_top": box[1]}


# ----------------------------------------------------------------------------------------------------------------------
# 4. kiểm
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


def _base(w: str) -> str:
    """Chữ bỏ dấu thanh / dấu phụ (Đ → D): 'TỈNH' → 'TINH'."""
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", w.replace("Đ", "D")) if not unicodedata.combining(c))


def read_score(hook: str, read: str) -> dict:
    """So chữ đọc được với câu móc (chủ kênh 05/12/2026): `ratio` = đúng cả dấu; `base` = đúng mặt chữ (bỏ dấu, LCS);
    `tone_errors` = số từ đúng mặt chữ nhưng sai dấu (TỈNH đọc thành TÌNH)."""
    a, b = _words(hook), _words(read)
    if not a:
        return {"ratio": 1.0, "base": 1.0, "tone_errors": 0}
    A, B = [_base(x) for x in a], [_base(x) for x in b]
    dp = [[0] * (len(B) + 1) for _ in range(len(A) + 1)]
    for i in range(len(A)):
        for j in range(len(B)):
            dp[i + 1][j + 1] = dp[i][j] + 1 if A[i] == B[j] else max(dp[i][j + 1], dp[i + 1][j])
    i, j, tone = len(A), len(B), 0
    while i and j:
        if A[i - 1] == B[j - 1]:
            tone += a[i - 1] != b[j - 1]
            i, j = i - 1, j - 1
        elif dp[i - 1][j] >= dp[i][j - 1]:
            i -= 1
        else:
            j -= 1
    return {"ratio": round(read_ratio(hook, read), 3), "base": round(dp[-1][-1] / len(A), 3), "tone_errors": tone}


def read_ok(score: dict, rule: dict, read_min: float) -> bool:
    """Đạt: đúng mặt chữ ≥ read_min VÀ số từ sai dấu ≤ rule.tone_errors_max (mặc định 0 = phải đúng cả dấu)."""
    return score["base"] >= read_min and score["tone_errors"] <= int(rule.get("tone_errors_max", 0))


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


RED_PROMPT = """Câu móc của một truyện audio: «{hook}».
Trên thumbnail chỉ các cụm sau được tô ĐỎ: {red}. Người lướt điện thoại thường chỉ kịp đọc chữ đỏ.
Ghép riêng các cụm đỏ theo thứ tự thành một câu: «{joined}».
Chữ đỏ chỉ là ĐIỂM NHẤN: thiếu chi tiết, thiếu bối cảnh, không nêu hết ý câu móc là BÌNH THƯỜNG → ok.
Chỉ trượt (ok = false) khi câu ghép KHẲNG ĐỊNH điều SAI so với câu móc — đổi chủ thể (ai làm gì ai), ngược nghĩa, gán hành động
cho nhầm người — hoặc hoàn toàn vô nghĩa. Trả JSON: {{"ok": true|false, "why": "một câu"}}"""


def red_only(cfg: Config, hook: str, highlights: list[str], K: dict) -> dict:
    """Phép thử "chỉ đọc chữ đỏ" — model chấm riêng (không phải lượt đã chọn cụm). Trượt thì chấm lại, tối đa `read_tries` lần
    (chủ kênh 05/12/2026: judge dao động như người đọc — cùng cụm đỏ lúc đạt lúc trượt)."""
    from .adapt.common import _complete
    from .llm import extract_json
    order = sorted(highlights, key=lambda h: _bare(hook).find(_bare(h)))
    j = {}
    for _ in range(max(1, int(K.get("read_tries", 1)))):
        txt = _complete(cfg, RED_PROMPT.format(hook=hook, red=" · ".join(order), joined=" ".join(order)), "", K.get("judge_model", "sonnet"))
        j = extract_json(txt) or {}
        if j.get("ok"):
            break
    return j


def check(cfg: Config, png: Path, hook: str, meta: dict, T: dict, *, use_llm: bool = True) -> dict:
    """Mọi phép kiểm của một thumbnail → {tests: {tên: {ok, ...}}, errors, warnings, pass}."""
    C = T.get("card") or {}
    K = T.get("check") or {}
    res = {"warnings": [], "errors": [], "read": {}, "tests": {}}
    warn_only = set(K.get("warn_only") or [])      # phép kiểm model nhiễu: trượt chỉ cảnh báo (chủ kênh 05/12/2026)

    def test(name: str, ok: bool, msg: str = "", **kw):
        res["tests"][name] = {"ok": bool(ok), **({"msg": msg} if msg and not ok else {}), **({"warn_only": True} if name in warn_only else {}), **kw}
        if not ok:
            (res["warnings"] if name in warn_only else res["errors"]).append(f"{name}: {msg}")
    miss = font_missing(_wf(C["font"]), hook)
    test("font_glyph", not miss, f"thiếu glyph {''.join(miss)}")
    test("chu_khong_de_hinh", all(r[2] <= meta["image_x"] for r in meta["rows"]), "chữ đè lên hình")
    test("full_va_nhan", bool(meta.get("badge")) and bool(meta.get("pill")), "thiếu huy hiệu FULL hoặc nhãn kênh",
         badge=meta.get("badge"), pill=meta.get("pill"))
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
            rule = (K.get("read_rules") or {}).get(sz) or {}
            rmin = float(K.get("read_min", 1.0))
            try:
                best, tries = None, []                 # đọc tối đa read_tries lần (lần sau chỉ khi lần trước trượt), lấy lần tốt nhất
                for _ in range(max(1, int(K.get("read_tries", 1)))):
                    txt = see(cfg, READ_PROMPT, [p], model=K.get("model", "sonnet")).strip()
                    s = {**read_score(hook, txt), "text": txt}
                    s["ok"] = read_ok(s, rule, rmin)
                    tries.append(s)
                    if best is None or (s["ok"], s["base"], -s["tone_errors"]) > (best["ok"], best["base"], -best["tone_errors"]):
                        best = s
                    if best["ok"]:
                        break
                res["read"][sz] = {k: best[k] for k in ("text", "ratio", "base", "tone_errors")} | {"tries": len(tries)}
                test(f"doc_{sz}", best["ok"],
                     f"đọc đúng mặt chữ {best['base']:.0%}, sai dấu {best['tone_errors']} từ (cho phép {int(rule.get('tone_errors_max', 0))})",
                     ratio=best["ratio"], base=best["base"], tone_errors=best["tone_errors"], text=best["text"], tries=len(tries))
            except TitiError as e:
                res["warnings"].append(f"không kiểm đọc được {sz}: {str(e)[:100]}")
        try:
            j = red_only(cfg, hook, meta.get("highlights") or [], K)
            test("chi_doc_chu_do", bool(j.get("ok")), str(j.get("why") or ""), why=j.get("why"))
        except Exception as e:  # noqa: BLE001
            res["warnings"].append(f"không chấm được phép thử chữ đỏ: {str(e)[:100]}")
    res["pass"] = not res["errors"]
    return res


# ----------------------------------------------------------------------------------------------------------------------
# 5. chạy
# ----------------------------------------------------------------------------------------------------------------------
def label_text(st: Story, C: dict) -> str:
    P = C.get("pill") or {}
    return P.get("text", "Ti Ti Audio · Số {n}").format(n=0 if st.practice else st.index)   # bài tập: số giả, không chữ "Bài tập"


def autofix_layout(cfg: Config, hook: str, spec: dict, C: dict, chk: dict, T: dict) -> tuple[dict, dict, list[str]]:
    """Một vòng sửa theo phép kiểm trượt (câu móc giữ nguyên):
    - "chỉ đọc chữ đỏ" trượt → thử từng tập con nhỏ hơn của các cụm đỏ (đã kéo phủ định), giữ tập đầu tiên qua phép thử.
    (Đọc 168×94 trượt → make() bỏ vế ưu tiên thấp nhất, không thu chữ.)"""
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
    if tests.get("chi_doc_chu_do", {}).get("ok") is False and spec2.get("highlights") == hl:
        # bớt cụm không cứu được (cụm đỏ thiếu chủ thể — p001 "GIẢ LÀM ANH TRAI · TÁT THẲNG MẶT NÀNG") → model chọn lại cụm theo
        # đúng lý do trượt, code kiểm nguyên văn + phủ định, chấm lại (chủ kênh 05/12/2026 "làm như bản thương mại")
        K = T.get("check") or {}
        why = str(tests["chi_doc_chu_do"].get("why") or tests["chi_doc_chu_do"].get("msg") or "")
        new = resilience_optional(lambda: red_repick(cfg, hook, hl, why, T))
        if new and new != hl:
            j = resilience_optional(lambda: red_only(cfg, hook, new, K))
            if j and j.get("ok"):
                spec2["highlights"] = new
                fixed.append(f"chọn lại cụm đỏ {' · '.join(new)}")
    return spec2, C2, fixed


RED_PICK = """Câu móc thumbnail: «{hook}».
Các cụm tô ĐỎ hiện tại «{red}» bị chấm trượt phép thử "chỉ đọc chữ đỏ" vì: {why}
Chọn lại 1–{n} cụm, mỗi cụm là các chữ LIỀN NHAU lấy NGUYÊN VĂN từ câu móc, sao cho chỉ đọc các cụm đỏ (theo thứ tự) vẫn ĐÚNG
nghĩa câu móc: đúng chủ thể (ai làm gì ai), không ngược nghĩa, không vô nghĩa. Ưu tiên cụm có cả chủ thể lẫn hành động. Không tô
chữ chức năng. Trả JSON: {{"highlights": ["..."]}}"""


def red_repick(cfg: Config, hook: str, highlights: list[str], why: str, T: dict) -> list[str]:
    """Một lượt model chọn lại cụm đỏ khi phép thử chữ đỏ trượt; giữ cụm nguyên văn trong câu móc, kéo phủ định / mức độ."""
    from .adapt.common import _complete
    from .llm import extract_json
    S, K = T.get("spec") or {}, T.get("check") or {}
    n = int(S.get("max_highlights", 2))
    txt = _complete(cfg, RED_PICK.format(hook=hook, red=" · ".join(highlights), why=why, n=n), "", K.get("judge_model", "sonnet"))
    hl = [nfc(str(h)).strip().upper() for h in (extract_json(txt) or {}).get("highlights") or [] if str(h).strip()]
    hl = [extend_modifiers(hook, h, T) for h in hl if _bare(h) and f" {_bare(h)} " in f" {_bare(hook)} "][:n]
    return [] if highlight_problems(hook, hl, T) else hl


def resilience_optional(fn):
    from . import resilience
    return resilience.optional("thumb: phép thử chữ đỏ", fn)


def _card(cfg: Config, st: Story, hook: str, T: dict, C: dict, panel_fn, png: Path, seed: int, ep: int | None,
          use_llm: bool, spec_cache: Path, mascot: str | None = None) -> tuple[dict, dict, dict, dict]:
    """Một thumbnail: chữ = câu móc của tiêu đề gói (không đổi chữ); panel_fn(spec) → (ảnh, thông tin hình). Kiểm; chữ đỏ trượt → sửa
    MỘT vòng (bớt cụm đỏ)."""
    hook = nfc(hook).upper()
    for f in (C["font"], C["ui_font"]):
        miss = font_missing(_wf(f), hook + " FULL TẬP " + label_text(st, C))
        if miss:
            raise TitiError(f"Font {f} thiếu glyph tiếng Việt: {''.join(miss)}")
    spec = card_spec(cfg, st, hook, T, use_llm=use_llm, cache=spec_cache)
    if mascot:
        spec = {**spec, "mascot": mascot}
    panel, info = panel_fn(spec)
    meta = compose(panel, hook, spec, label_text(st, C), C, png, seed, episode=ep)
    chk = check(cfg, png, hook, meta, T, use_llm=use_llm)
    red_bad = (chk.get("tests") or {}).get("chi_doc_chu_do", {}).get("ok") is False   # chỉ-cảnh-báo vẫn tự bớt cụm đỏ (05/12/2026)
    if (not chk["pass"] or red_bad) and use_llm:
        spec2, C2, fixed = autofix_layout(cfg, hook, spec, C, chk, T)
        if fixed:
            log(f"  thumbnail: tự sửa — {'; '.join(fixed)}")
            meta = compose(panel, hook, spec2, label_text(st, C2), C2, png, seed, episode=ep)
            chk = {**check(cfg, png, hook, meta, T, use_llm=use_llm), "first_try": {k: chk[k] for k in ("tests", "errors")}, "fixed": fixed}
    return spec, meta, chk, info


def make(cfg: Config, st: Story, *, use_llm: bool = True) -> list:
    """Sau seo.plan: 3 GÓI A/B (chủ kênh 02/12/2026) → upload/ab/goi_1..3/{title.txt, thumbnail.png}; gói 1 (xếp hạng cao nhất)
    cũng là upload/thumbnail.png mặc định. Mỗi thumbnail có chữ = câu móc của CHÍNH tiêu đề gói đó; hình khác nhau:
    gói 1 linh vật · gói 2 tranh minh họa mẫu B (Z-Image, titi/thumb_b.py) · gói 3 linh vật biểu cảm / màu khác. Nhiều tập: huy
    hiệu "TẬP k". Kiểm trượt → cảnh báo (không đổi chữ)."""
    import shutil
    st.require("thumb")
    T = settings(cfg)
    C = T["card"]
    from .seo import frozen
    P = frozen(st)
    packs = P.get("ab") or [{"n": 1, "hook": hook_of(P.get("title") or ""), "title": P.get("title") or ""}]
    if not packs[0].get("hook"):
        raise TitiError("Chưa có tiêu đề đóng băng (chạy titi hook rồi titi seo trước)")
    ep = int(st.episode.get("n") or 0) if int(st.episode.get("total") or 1) > 1 else None
    up = st.p("upload")
    ab = up / "ab"
    ab.mkdir(parents=True, exist_ok=True)
    keep = {f"goi_{int(pk['n'])}" for pk in packs}
    for old in ab.glob("goi_*"):             # gói của tiêu đề cũ (lần trước nhiều gói hơn) — xóa để không đăng nhầm
        if old.is_dir() and old.name not in keep:
            shutil.rmtree(old)
    mdir = _wf(C.get("mascot_dir", "assets/brand/mascot"))
    S = T.get("spec") or {}
    report, outs, used = [], [], []
    prev = {int(r["pack"]): r for r in read_json(up / "thumbnails.json", default=[]) or [] if isinstance(r, dict) and r.get("pack")}

    def mascot_panel(colors):
        def fn(spec):
            m = mdir / f"{spec['mascot']}.png"
            if not m.exists():
                raise TitiError(f"Chưa có linh vật {m.name} (chạy python -m titi.brand.mascot)")
            return (lambda w, h: panel_mascot(m, w, h, colors)), {"model": f"mascot:{spec['mascot']}"}   # vẽ theo bề ngang thật
        return fn
    for pk in packs:
        n = int(pk["n"])
        d = ab / f"goi_{n}"
        d.mkdir(parents=True, exist_ok=True)
        (d / "title.txt").write_text(pk["title"] + "\n", encoding="utf-8")
        png = d / "thumbnail.png"
        old = prev.get(n)
        ok_before = bool((old or {}).get("check", {}).get("pass")) and not (old or {}).get("check", {}).get("warnings")
        if old and ok_before and png.exists() and old.get("hook") == nfc(pk["hook"]).upper() and int(old.get("episode") or 0) == int(ep or 0):
            old = {**old, "title": pk["title"], "reused": True}           # chữ không đổi + lần trước đạt sạch → giữ ảnh cũ
            used.append(str(old.get("model", "")).split(":", 1)[1]) if str(old.get("model", "")).startswith("mascot:") else None
            log(f"  = gói {n}: chữ không đổi — giữ thumbnail cũ")
            report.append(old)
            outs.append(png)
            continue
        seed = int(sha1(st.id, "thumb", "ab", n)[:8], 16) % 2**31
        mascot, warn = None, []
        colors = C.get("mascot_bg") or ["#FBD9D3", "#F4A9A0"]
        panel_fn = mascot_panel(colors)
        if n == 2:
            from .thumb_b import scene_panel

            def panel_fn(spec, _hook=pk["hook"], _seed=seed):
                try:
                    return scene_panel(cfg, st, nfc(_hook).upper(), _seed, use_llm=use_llm)
                except TitiError as e:
                    warn.append(f"mẫu B (tranh minh họa) chưa dựng được: {str(e)[:160]} — dùng linh vật dự phòng")
                    log(f"  ⚠ gói 2: {warn[-1]}")
                    alt = next((m for m in C.get("alt_mascots") or S.get("mascots") or [] if m not in used), None)
                    return mascot_panel(C.get("mascot_bg_alt") or colors)({**spec, "mascot": alt or spec["mascot"]})
        elif n >= 3:
            mascot = next((m for m in C.get("alt_mascots") or S.get("mascots") or [] if m not in used), None)
            panel_fn = mascot_panel(C.get("mascot_bg_alt") or colors)
        spec, meta, chk, info = _card(cfg, st, pk["hook"], T, C, panel_fn, png, seed, ep, use_llm, d / "spec.json", mascot)
        if meta.get("below_read_floor"):
            chk["warnings"].append(f"chữ {meta['size']} px dưới sàn đọc {meta['read_floor']} px (câu quá dài cho khối chữ)")
        used.append(spec["mascot"]) if str(info.get("model", "")).startswith("mascot") else None
        chk["warnings"] = warn + chk["warnings"]
        for w in chk["errors"] + chk["warnings"]:
            log(f"  ⚠ gói {n}: {w}")
        log(f"  {'✔' if chk['pass'] else '✘'} gói {n} ({info.get('model')}, {meta['size']} px, {len(meta['lines'])} dòng)"
            + "".join(f" · đọc {s_} {r['ratio']:.0%}" for s_, r in chk["read"].items()))
        report.append({"pack": n, "file": f"ab/goi_{n}/thumbnail.png", "title": pk["title"], "hook": nfc(pk["hook"]).upper(),
                       "episode": ep or 0,
                       "kind": "tranh minh họa" if not str(info.get("model", "")).startswith("mascot") else "linh vật",
                       "model": info.get("model"), "image": {k: v for k, v in info.items() if k != "model"},
                       "mascot_reason": spec.get("mascot_reason"), "layout": meta, "check": chk})
        outs.append(png)
    first = ab / f"goi_{packs[0]['n']}" / "thumbnail.png"
    if first.exists():
        shutil.copyfile(first, up / "thumbnail.png")        # mặc định = gói xếp hạng cao nhất
    write_json(up / "thumbnails.json", report)
    for f in [*up.glob("thumbnail_[0-9]*.png"), *up.glob("thumbnail_B*.png"), *up.glob("thumb_B_*.png"), up / "thumb_spec.json"]:
        if f.exists():
            f.unlink()
    st.mark("thumb", count=len(outs))
    return [up / "thumbnail.png"] + outs


# ----------------------------------------------------------------------------------------------------------------------
# 5. bìa Short 9:16 (chủ kênh 03/12/2026): cùng mẫu thumbnail video dài, chữ = tiêu đề của chính Short đó
# ----------------------------------------------------------------------------------------------------------------------
def compose_cover(panel, hook: str, spec: dict, label: str, C: dict, out: Path, seed: int = 0) -> dict:
    """Bìa dọc: giấy kẻ ô phía trên (câu móc in hoa căn giữa, nhãn viên thuốc), mép dưới xé; linh vật phía dưới. KHÔNG huy hiệu
    "PHẦN k" — mỗi Short là một video độc lập (chủ kênh 03/12/2026). C = card + short_cover (config/thumb.yaml)."""
    from PIL import Image, ImageDraw, ImageFilter
    W, H = (int(x) for x in C.get("size") or (1080, 1920))
    amp = int(C.get("tear_amp", 14))
    M = int(C.get("margin", 64))
    P = C.get("pill") or {}
    pt, pb = _metrics(_font(C["ui_font"], int(P.get("size", 34))))
    ph = int(pb - pt + 20)
    logo = _logo(C, ph + 14)
    lh_pill = max(ph, logo.height if logo else 0)
    gap = int(C.get("block_gap", 18))
    # lưới Shorts trang kênh / kệ Shorts cắt khung 9:16 còn ~2:3 (mất ~150 px mỗi đầu ở 1080×1920) → chữ + nhãn không lên trên safe_top
    # (chủ kênh 06/12/2026: "Về đâu cũng bị xua đuổi" mất dòng đầu)
    top = max(M, int(C.get("safe_top", 0)))
    lay = plan_layout(spec["phrases"], C, lambda fr: (W - 2 * M, int(H * fr) - amp - M - top - lh_pill - gap), spec.get("highlights"))
    y0 = int(H * lay["frac"])
    canvas = Image.new("RGB", (W, H), (0, 0, 0))
    py0 = y0 - amp - 30
    canvas.paste(panel(W, H - py0), (0, py0))
    pts = [(y, x) for x, y in _tear(W, y0, amp, seed)]        # mép xé nằm ngang
    poly = [(0, 0), (W, 0)] + pts[::-1]
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).polygon(poly, fill=255)
    shadow = Image.new("L", (W, H), 0)
    ImageDraw.Draw(shadow).polygon([(x + 3, y + 7) for x, y in poly], fill=140)
    canvas.paste((20, 14, 10), (0, 0), shadow.filter(ImageFilter.GaussianBlur(9)))
    canvas.paste(paper(W, H, C.get("paper", "#F6EFDF"), C.get("grid"), int(C.get("grid_step", 34)), seed, float(C.get("grain", 1))), (0, 0), mask)
    d = ImageDraw.Draw(canvas)
    total_h = len(lay["lines"]) * lay["line_h"] + (len(lay["lines"]) - 1) * lay["gap"]
    bottom = y0 - amp - M
    ytop = top + max(0, (bottom - top) - (total_h + gap + lh_pill)) // 2      # khối chữ + nhãn căn giữa phần giấy
    rects = _draw_hook(d, hook, spec, lay, (M, ytop, W - M, ytop + total_h), C)
    _pill(d, canvas, label, C, W // 2, ytop + total_h + gap + (lh_pill - ph) // 2)
    out.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out)
    return {"size": lay["size"], "lines": lay["lines"], "rows": rects, "paper_frac": lay["frac"], "fit_stage": lay["stage"],
            "read_floor": lay["read_floor"], "below_read_floor": lay["below_read_floor"], "highlights": spec.get("highlights"),
            "pill": label, "mascot": spec.get("mascot")}


def short_cover(cfg: Config, st: Story, k: int, title: str, out: Path, *, use_llm: bool = True) -> dict:
    """Bìa Short k: chữ = tiêu đề của chính Short (in hoa như thumbnail), phân tích cụm / chữ đỏ / biểu cảm linh vật bằng đúng
    lượt LLM của thumbnail (prompts/thumb.md, cache cạnh ảnh); nhãn "Ti Ti Audio · Số N"; không nhãn "PHẦN k"."""
    T = settings(cfg)
    V = dict(T.get("short_cover") or {})
    C = {**T["card"], **V, "pill": {**(T["card"].get("pill") or {}), **(V.get("pill") or {})}}
    hook = nfc(title).upper()
    for f in (C["font"], C["ui_font"]):
        miss = font_missing(_wf(f), hook + " " + label_text(st, C))
        if miss:
            raise TitiError(f"Font {f} thiếu glyph tiếng Việt: {''.join(miss)}")
    spec = card_spec(cfg, st, hook, T, use_llm=use_llm, cache=out.with_suffix(".spec.json"))
    m = _wf(C.get("mascot_dir", "assets/brand/mascot")) / f"{spec['mascot']}.png"
    if not m.exists():
        raise TitiError(f"Chưa có linh vật {m.name} (chạy python -m titi.brand.mascot)")
    colors = C.get("mascot_bg") or ["#FBD9D3", "#F4A9A0"]
    seed = int(sha1(st.id, "short_cover", k)[:8], 16) % 2**31
    return compose_cover(lambda w, h: panel_mascot(m, w, h, colors), hook, spec, label_text(st, C), C, out, seed)
