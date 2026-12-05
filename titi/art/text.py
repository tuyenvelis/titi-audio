"""Lớp chữ của renderer: thẻ tên (tên + vai, không chân dung), thẻ mốc thời gian, chữ "Ti Ti Audio" trôi chống reup (+ "Số N");
riêng Shorts: phụ đề chữ lớn theo lời đọc + câu móc 2 giây đầu (video dài vẫn không phụ đề).

Chữ dựng sẵn một lần thành sprite RGBA rồi trộn alpha mỗi khung. Quỹ đạo chữ trôi dùng titi/watermark.py (trajectory,
position, fit_nums) — né vùng thẻ theo thời gian. overlay_boxes(ov, t) trả các khung chữ nhật đang hiện để qa kiểm né nhau
mà không cần trình duyệt. Mọi toạ độ trong overlay là toạ độ GỐC (1920×1080 hoặc 1080×1920); khi vẽ nhân hệ số f.
"""
from __future__ import annotations

import math
import re
from functools import lru_cache

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from .. import watermark as WM
from .conf import FONTS, watermark_settings

FADE = 0.35


@lru_cache(maxsize=64)
def font(name: str, px: int, weight: int | None = None) -> ImageFont.FreeTypeFont:
    f = ImageFont.truetype(str(FONTS / name), max(6, int(px)))
    if weight is not None:
        try:
            f.set_variation_by_axes([weight])
        except Exception:  # noqa: BLE001 — font tĩnh
            pass
    return f


def _text_size(fnt, s: str) -> tuple[int, int, int]:
    x0, y0, x1, y1 = fnt.getbbox(s)
    return x1 - x0, y1 - y0, y0


def _rrect_sprite(w: int, h: int, r: int, fill, pad: int, shadow: bool = True) -> np.ndarray:
    im = Image.new("RGBA", (w + 2 * pad, h + 2 * pad), (0, 0, 0, 0))
    out = np.zeros((h + 2 * pad, w + 2 * pad, 4), np.float32)
    if shadow:
        sh = Image.new("L", im.size, 0)
        ImageDraw.Draw(sh).rounded_rectangle((pad + 3, pad + 6, pad + w + 3, pad + h + 6), r, fill=110)
        s = cv2.GaussianBlur(np.asarray(sh, np.float32) / 255, (0, 0), max(1, pad / 3))
        out[..., 3] = s
    ImageDraw.Draw(im).rounded_rectangle((pad, pad, pad + w, pad + h), r, fill=tuple(fill) + (255,))
    a = np.asarray(im, np.float32)
    aa = a[..., 3:] / 255
    out[..., :3] = a[..., :3]
    out[..., 3:] = aa + out[..., 3:] * (1 - aa)
    return out


def _put_text(spr: np.ndarray, x: float, y: float, s: str, fnt, rgb) -> None:
    h, w = spr.shape[:2]
    im = Image.new("L", (w, h), 0)
    ImageDraw.Draw(im).text((x, y), s, font=fnt, fill=255)
    a = np.asarray(im, np.float32)[..., None] / 255
    spr[..., :3] = spr[..., :3] * (1 - a) + np.asarray(rgb, np.float32) * a
    spr[..., 3:] = np.maximum(spr[..., 3:], a)


def card_sprite(name: str, role: str, f: float, A: dict, max_w: float = 460) -> np.ndarray:
    T = A["text"]
    pad = int(14 * f)
    npx = 50
    while True:
        fn = font(T["name_font"], int(npx * f), T.get("name_weight"))
        nw, nh, _ = _text_size(fn, name)
        if nw <= (max_w - 64) * f or npx <= 26:
            break
        npx -= 2
    fr = font(T["role_font"], int(26 * f))
    rw, rh, _ = _text_size(fr, role or " ")
    while role and rw > (max_w - 64) * f:
        role = role[:-2] + "…"
        rw, rh, _ = _text_size(fr, role)
    w = int(max(nw, rw) + 64 * f)
    h = int(nh + (rh + 14 * f if role else 0) + 46 * f)
    spr = _rrect_sprite(w, h, int(10 * f), (241, 232, 213), pad)
    ac = T["accent"]
    spr[pad + int(12 * f):pad + h - int(12 * f), pad + int(14 * f):pad + int(19 * f), :3] = ac
    spr[pad + int(12 * f):pad + h - int(12 * f), pad + int(14 * f):pad + int(19 * f), 3] = 1
    _put_text(spr, pad + 32 * f, pad + 20 * f - fn.getbbox(name)[1], name, fn, (48, 40, 36))
    if role:
        _put_text(spr, pad + 32 * f, pad + 20 * f + nh + 14 * f - fr.getbbox(role)[1], role, fr, (110, 96, 86))
    return spr


def tcard_sprite(text: str, f: float, A: dict) -> np.ndarray:
    T = A["text"]
    pad = int(14 * f)
    fn = font(T["tcard_font"], int(46 * f), 500)
    tw, th, _ = _text_size(fn, text)
    w, h = int(tw + 60 * f), int(th + 40 * f)
    spr = _rrect_sprite(w, h, int(8 * f), (241, 232, 213), pad)
    _put_text(spr, pad + 30 * f, pad + 20 * f - fn.getbbox(text)[1], text, fn, (60, 50, 44))
    return spr


# ------------------------------------------------------------------ Shorts: phụ đề + câu móc
SUB_BOX = (60.0, 960.0, 1130.0, 1440.0)     # vùng phụ đề Short (toạ độ gốc 1080×1920): trong vùng an toàn, tránh cột nút bên phải
HOOK_BOX = (60.0, 960.0, 700.0, 1060.0)     # câu móc 2 giây đầu


def _wrap(fnt, s: str, max_w: float) -> list[str]:
    out, cur = [], ""
    for w in s.split():
        t = f"{cur} {w}".strip()
        if cur and _text_size(fnt, t)[0] > max_w:
            out.append(cur)
            cur = w
        else:
            cur = t
    return out + ([cur] if cur else [])


def big_text_sprite(text: str, f: float, A: dict, *, px: int = 66, max_w: float = 880, max_lines: int = 3,
                    rgb=(255, 255, 255)) -> np.ndarray:
    """Chữ lớn căn giữa, viền tối dày (đọc được trên giấy kem lẫn bàn tối). Tự thu nhỏ cho vừa max_lines dòng."""
    T = A["text"]
    name = T.get("sub_font") or T["name_font"]
    while True:
        fn = font(name, int(px * f), T.get("name_weight") if name == T["name_font"] else None)
        lines = _wrap(fn, text, max_w * f)
        if len(lines) <= max_lines or px <= 40:
            break
        px -= 4
    sw = max(2, int(px * f * 0.09))
    lh = int(px * f * 1.22)
    w = int(max(_text_size(fn, l)[0] for l in lines) + 4 * sw + 8)
    h = int(lh * len(lines) + 4 * sw + 8)
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for k, l in enumerate(lines):
        lw = _text_size(fn, l)[0]
        d.text(((w - lw) / 2, 2 * sw + k * lh), l, font=fn, fill=tuple(rgb) + (255,), stroke_width=sw, stroke_fill=(20, 16, 14, 235))
    a = np.asarray(im, np.float32)
    out = np.zeros((h, w, 4), np.float32)
    out[..., :3] = a[..., :3]
    out[..., 3] = a[..., 3] / 255
    return out


def _centered(box: tuple, spr_hw: tuple[int, int]) -> tuple[float, float, float, float]:
    x0, x1, y0, y1 = box
    h, w = spr_hw
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    return (cx - w / 2, cx + w / 2, cy - h / 2, cy + h / 2)


# ------------------------------------------------------------------ nhãn in trên sổ
def story_name(title: str, limit: int = 45) -> str:
    """Tên truyện trên nhãn = phần hook của tiêu đề (trước "|"), cắt ≤ limit ký tự (theo từ, thêm "…")."""
    t = " ".join((title or "").split("|")[0].split())
    if len(t) <= limit:
        return t
    cut = t[:limit - 1].rsplit(" ", 1)[0] if " " in t[:limit - 1] else t[:limit - 1]
    return cut.rstrip(" ,.;:–-") + "…"


def splits2(s: str, units: list[str] | None = None) -> list[list[str]]:
    """Các cách xuống 2 dòng THEO LUẬT NGẮT DÒNG CỦA THUMBNAIL (docs/THUMB.md §2): chỉ ngắt ở ranh giới cụm nghĩa (`units` = cụm
    câu móc thumbnail đã cắt, cùng số chữ với `s`; không có thì từng chữ), không ngắt giữa cặp ngoặc kép, không dòng một chữ.
    Thứ tự ưu tiên: ngắt ở ranh giới mệnh đề (cụm kết thúc bằng , : ; . ! ?) trước, rồi hai dòng cân nhất."""
    w = s.split()
    if units and sum(len(u.split()) for u in units) == len(w):
        cuts, n = [], 0
        for u in units[:-1]:
            n += len(u.split())
            cuts.append(n)
    else:
        cuts = list(range(1, len(w)))
    q = lambda t: sum(t.count(c) for c in "'\"“”‘’") % 2
    cuts = [i for i in cuts if 2 <= i <= len(w) - 2 and not q(" ".join(w[:i]))]
    if not cuts:
        return [[s]]
    clause = lambda i: bool(re.search(r"[,:;.!?…]['\"”’]?$", w[i - 1]))
    cuts.sort(key=lambda i: (not clause(i), abs(len(" ".join(w[:i])) - len(" ".join(w[i:])))))
    return [[" ".join(w[:i]), " ".join(w[i:])] for i in cuts]


def label_ink(w: int, h: int, f: float, A: dict, num_text: str = "", title: str = "", seed: int = 0, full: bool = False,
              units: list[str] | None = None) -> np.ndarray:
    """Dải nhãn in trên giấy (w×h px đầu ra) → hệ số nhân RGB (mực nâu sẫm, nhân lên giấy, nghiêng ≤ 0,5°).
    Dòng 1: "Ti Ti Audio" (trái, chữ cao ≥ 40 px ở 1080p) + "Số N" (phải, kiểu con dấu). Dòng 2: tên truyện, tự thu nhỏ, không xuống dòng.
    full (Shorts): tên truyện hiện TRỌN, không cắt "…" — một dòng nếu co tới `label.full_min_px` còn vừa, không thì xuống 2 dòng
    (thu nhỏ dòng "Ti Ti Audio" để nhường chỗ)."""
    T = A["text"]
    L = A.get("label", {})
    ink = np.asarray(L.get("ink_rgb", [66, 44, 32]), np.float32)
    stamp = np.asarray(L.get("stamp_rgb", [128, 50, 38]), np.float32)
    S = 2  # vẽ 2× rồi thu nhỏ cho mịn
    W2, H2 = int(w * S), int(h * S)
    a_ink = Image.new("L", (W2, H2), 0)
    a_st = Image.new("L", (W2, H2), 0)
    d = ImageDraw.Draw(a_ink)
    ds = ImageDraw.Draw(a_st)
    k = f * S
    tfont = T.get("label_title_font", "PlayfairDisplay-Italic-VF.ttf")
    full_w = W2 - int(8 * k)
    # Con dấu "Số N" vẽ TRƯỚC để biết khung của nó: dòng tên nào có mực (kể cả dấu thanh) nằm ngang khung dấu thì chỉ được
    # rộng tới mép trái khung, không được chạy đè lên (lỗi cũ: tên dài một dòng đè lên khung "Bài tập").
    right, st_bottom = W2 - int(4 * k), None
    y1 = int(8 * k)
    if num_text:
        fs = font(T.get("label_num_font", "PlayfairDisplay-VF.ttf"), int(L.get("num_px", 46) * k), 800)
        nw, nh, ny = _text_size(fs, num_text)
        pad = int(12 * k)
        bx1, by0 = right, y1 - int(2 * k)
        bx0, by1 = bx1 - nw - 2 * pad, by0 + nh + 2 * pad
        ds.rounded_rectangle((bx0, by0, bx1, by1), int(8 * k), outline=255, width=max(2, int(3.2 * k)))
        ds.rounded_rectangle((bx0 + int(6 * k), by0 + int(6 * k), bx1 - int(6 * k), by1 - int(6 * k)), int(5 * k), outline=255,
                             width=max(1, int(1.4 * k)))
        ds.text((bx0 + pad, by0 + pad - ny), num_text, font=fs, fill=255)
        right, st_bottom = bx0 - int(16 * k), by1 + int(6 * k)

    def room(top: int) -> int:
        """Bề rộng được dùng cho một dòng tên có mực bắt đầu ở `top` (px 2×)."""
        return full_w if st_bottom is None or top >= st_bottom else right - int(4 * k)

    def fit(lines: list[str], y2: int, lh: int, px: int, min_px: int, avail_h: int):
        """Thu nhỏ cỡ chữ tới khi mọi dòng nằm trong room() của dòng đó và vừa chiều cao. → (font, sizes, lh, vừa?)"""
        while True:
            fn = font(tfont, px, 500)
            sz = [_text_size(fn, l) for l in lines]
            step = max(int(px * lh), sz[0][1] + int(4 * k)) if len(lines) > 1 else 0   # dấu dòng dưới không chạm chân dòng trên
            ok = all(s_[0] <= room(y2 + j * step) for j, s_ in enumerate(sz)) and sz[-1][1] + step * (len(lines) - 1) <= avail_h
            if ok or px <= min_px:
                return fn, sz, step, ok
            px -= max(1, int(k))

    name = " ".join((title or "").split("|")[0].split()) if full else story_name(title, int(L.get("title_max_chars", 45)))
    brand_px = L.get("brand_px", 60)
    lines, y2 = [name], 0
    if name:
        bh = _text_size(font(T.get("label_brand_font", "BeVietnamPro-Bold.ttf"), int(brand_px * k)), "Ti Ti Audio")[1]
        y2 = y1 + max(bh, int(42 * k)) + int(16 * k)
        min_px = int(L.get("full_min_px", 26) * k) if full else int(14 * k)
        fn, sz, step, ok = fit(lines, y2, 1.12, int(L.get("title_px", 34) * k), min_px, H2 - y2 - int(6 * k))
        if full and not ok:                     # tên dài: xuống 2 dòng, dòng "Ti Ti Audio" nhỏ lại để nhường chỗ
            brand_px = L.get("brand_px_two_lines", 44)
            bh = _text_size(font(T.get("label_brand_font", "BeVietnamPro-Bold.ttf"), int(brand_px * k)), "Ti Ti Audio")[1]
            y2 = y1 + bh + int(10 * k)
            # cách ngắt đúng luật thumbnail đầu tiên còn vừa ở cỡ ≥ label.full_min_px (không bỏ ranh giới mệnh đề để được chữ to hơn)
            min2 = int(L.get("full_min_px", 26) * k * float(L.get("two_line_min_ratio", 0.8)))
            tries = [(c, fit(c, y2, 1.12, int(L.get("title_px", 34) * k), min2, H2 - y2 - int(4 * k))) for c in splits2(name, units)]
            lines, (fn, sz, step, ok) = next(((c, r) for c, r in tries if r[3]), max(tries, key=lambda t: t[1][0].size))
    brand = font(T.get("label_brand_font", "BeVietnamPro-Bold.ttf"), int(brand_px * k))
    bw, bh, by = _text_size(brand, "Ti Ti Audio")
    d.text((int(4 * k), y1 - by), "Ti Ti Audio", font=brand, fill=255)
    if name:
        for j, (l, s_) in enumerate(zip(lines, sz)):
            d.text((int(4 * k), y2 + j * step - s_[2]), l, font=fn, fill=255)
        uy = y2 - int((6 if len(lines) > 1 else 9) * k)
        d.line((int(4 * k), uy, min(W2 - int(4 * k), int(4 * k) + bw), uy), fill=110, width=max(1, int(1.2 * k)))
    ai = np.asarray(a_ink, np.float32) / 255
    ast = np.asarray(a_st, np.float32) / 255
    rng = np.random.default_rng(seed + 5)
    grain = cv2.GaussianBlur(rng.random((H2, W2)).astype(np.float32), (0, 0), 1.2 * k)
    ast *= np.clip(0.55 + 0.9 * grain, 0, 1)            # con dấu: mực không đều
    ai *= 0.92 + 0.08 * grain
    tilt = float(L.get("tilt_deg", 0.35))
    M = cv2.getRotationMatrix2D((W2 / 2, H2 / 2), tilt, 1.0)
    ai = cv2.warpAffine(ai, M, (W2, H2), flags=cv2.INTER_LINEAR)
    ast = cv2.warpAffine(ast, M, (W2, H2), flags=cv2.INTER_LINEAR)
    ai = cv2.resize(ai, (w, h), interpolation=cv2.INTER_AREA)[..., None]
    ast = cv2.resize(ast, (w, h), interpolation=cv2.INTER_AREA)[..., None] * 0.85
    mult = (1 - ai * (1 - ink / 255)) * (1 - ast * (1 - stamp / 255))
    return mult.astype(np.float32)


# ------------------------------------------------------------------ overlay (toạ độ gốc)
ANCHORS = {"ngang": {"card": (52, 952), "tcard": (52, 96)}, "doc": {"card": (40, 40), "tcard": (40, 40)}}


def build_overlay(fmt: str, duration: float, A: dict, *, seed: str, cards=(), time_cards=(), num_text: str = "", bounds=None,
                  W: dict | None = None, subs=(), hook: str = "", hook_s: float = 2.0, desk: int | None = None) -> dict:
    """cards = [{at, name, role}], time_cards = [{at, text}] (giây tuyệt đối). bounds = [(a, b)] khung trang — "Số N" nằm gọn
    trong một khung (không vắt qua lúc lật trang). Shorts: subs = [{at, end, text}] phụ đề chữ lớn (vùng SUB_BOX), hook = câu
    móc chữ lớn `hook_s` giây đầu (vùng HOOK_BOX); chữ trôi né cả hai. desk = cùng số truyền cho render (khổ sổ → vị trí nhãn)."""
    W = W or watermark_settings()
    T = A["text"]
    out_cards, out_t, busy = [], [], []
    ax, ay = ANCHORS[fmt]["card"]
    cs = sorted(cards, key=lambda c: c["at"])
    for i, c in enumerate(cs):
        hold = float(c.get("hold", T["card_hold_s"]))
        if i + 1 < len(cs):
            hold = max(1.6, min(hold, cs[i + 1]["at"] - c["at"] - 0.5))
        spr = card_sprite(c["name"], c.get("role", ""), 1.0, A)
        h, w = spr.shape[:2]
        x0, y1 = ax, ay
        y0 = y1 - h if fmt == "ngang" else ay
        if fmt != "ngang":
            y1 = y0 + h
        box = (x0, x0 + w, y0, y1 + 16)
        out_cards.append({"at": float(c["at"]), "hold": hold, "name": c["name"], "role": c.get("role", ""), "box": box})
        busy.append({"start": c["at"] - 0.3, "end": c["at"] + hold + 0.6, "box": box})
    tx, ty = ANCHORS[fmt]["tcard"]
    for c in time_cards:
        hold = float(c.get("hold", T["tcard_hold_s"]))
        spr = tcard_sprite(c["text"], 1.0, A)
        h, w = spr.shape[:2]
        box = (tx, tx + w, ty, ty + h + 16)
        out_t.append({"at": float(c["at"]), "hold": hold, "text": c["text"], "box": box})
        busy.append({"start": c["at"] - 0.3, "end": c["at"] + hold + 0.7, "box": box})
    out_subs = []
    for s in subs:
        spr = big_text_sprite(s["text"], 1.0, A)
        out_subs.append({"at": float(s["at"]), "end": float(s["end"]), "text": s["text"], "box": _centered(SUB_BOX, spr.shape[:2])})
    if out_subs:
        busy.append({"start": -1.0, "end": duration + 1.0, "box": SUB_BOX})
    out_hook = None
    if hook:
        spr = big_text_sprite(hook, 1.0, A, px=92, max_lines=3, rgb=(255, 236, 160))
        out_hook = {"at": 0.0, "hold": float(hook_s), "text": hook, "box": _centered(HOOK_BOX, spr.shape[:2])}
        busy.append({"start": -1.0, "end": float(hook_s) + 0.6, "box": HOOK_BOX})
    lb = label_box(fmt, desk, A)
    busy.append({"start": -1.0, "end": duration + 1.0, "box": lb})   # nhãn in trên sổ ("Ti Ti Audio" · "Số N" · tên truyện) luôn hiện
    wm = None
    if W.get("enabled", True):
        wm = WM.trajectory(W, fmt, duration, busy, seed=seed)
        wm["nums"] = WM.fit_nums(wm["nums"], list(bounds or [(0.0, duration)])) if num_text else []
    return {"fmt": fmt, "duration": duration, "cards": out_cards, "tcards": out_t, "subs": out_subs, "hook": out_hook,
            "wm": wm, "num_text": num_text, "label_box": list(lb),
            "W": {k: W[k] for k in ("text", "font_px", "blend", "size", "opacity")}}


def label_box(fmt: str, desk: int | None = None, A: dict | None = None) -> tuple:
    """Dải nhãn in trên sổ (toạ độ gốc 1920×1080 | 1080×1920): (x0, x1, y0, y1) — theo định dạng + khổ sổ của video
    (scene.book_spec(desk)); desk None = khổ cổ điển."""
    from . import scene as SC
    base = SC.PAPER["doc" if fmt == "doc" else "ngang"]["base"]
    book = SC.book_spec(desk, A) if desk is not None and A is not None else None
    x, y, w, h = SC.layout(fmt, base, 1000, 1000, book).label
    return (float(x), float(x + w), float(y), float(y + h))


def _vis(at: float, hold: float, t: float) -> float:
    if t < at or t > at + hold:
        return 0.0
    return min(1.0, (t - at) / FADE, (at + hold - t) / FADE)


def overlay_boxes(ov: dict, t: float) -> list[dict]:
    """Các khung đang hiện tại giây t (toạ độ gốc): [{kind, box: (x0, x1, y0, y1)}] — để qa kiểm chữ trôi né thẻ."""
    out = [{"kind": "card", "box": c["box"]} for c in ov["cards"] if _vis(c["at"], c["hold"], t) > 0]
    out += [{"kind": "tcard", "box": c["box"]} for c in ov["tcards"] if _vis(c["at"], c["hold"], t) > 0]
    out += [{"kind": "sub", "box": s["box"]} for s in ov.get("subs") or [] if s["at"] <= t < s["end"]]
    hk = ov.get("hook")
    if hk and _vis(hk["at"], hk["hold"], t) > 0:
        out.append({"kind": "hook", "box": hk["box"]})
    if ov.get("label_box"):
        out.append({"kind": "label", "box": tuple(ov["label_box"])})
    if ov.get("wm"):
        p = WM.position(ov["wm"]["points"], t)
        sw, sh = ov["W"]["size"][ov["fmt"]]
        sc = p.get("sc", 1.0)
        out.append({"kind": "wm", "box": (p["x"] - sw * sc / 2, p["x"] + sw * sc / 2, p["y"] - sh * sc / 2, p["y"] + sh * sc / 2)})
    return out


class OverlayRenderer:
    """Vẽ overlay lên frame uint8 RGB ở hệ số f."""

    def __init__(self, ov: dict, f: float, A: dict):
        self.ov, self.f, self.A = ov, f, A
        self.cards = [(c, card_sprite(c["name"], c["role"], f, A)) for c in ov["cards"]]
        self.tcards = [(c, tcard_sprite(c["text"], f, A)) for c in ov["tcards"]]
        self.subs = [(s, big_text_sprite(s["text"], f, A)) for s in ov.get("subs") or []]
        hk = ov.get("hook")
        self.hook = (hk, big_text_sprite(hk["text"], f, A, px=92, max_lines=3, rgb=(255, 236, 160))) if hk else None
        self.wm = None
        if ov.get("wm"):
            T = A["text"]
            Wc = ov["W"]
            fpx = int(Wc["font_px"] * f)
            fm = font(T["wm_font"], fpx)
            fnum = font(T["wm_font"], int(fpx * 0.62))
            sw, sh = Wc["size"][ov["fmt"]]
            w, h = int(sw * f * 1.25), int(sh * f * 1.4)
            main = Image.new("L", (w, h), 0)
            tw, th, ty = _text_size(fm, Wc["text"])
            ImageDraw.Draw(main).text(((w - tw) / 2, h / 2 - th - 4 * f - ty), Wc["text"], font=fm, fill=255)
            num = Image.new("L", (w, h), 0)
            if ov.get("num_text"):
                nw, nh, ny = _text_size(fnum, ov["num_text"])
                ImageDraw.Draw(num).text(((w - nw) / 2, h / 2 + 8 * f - ny), ov["num_text"], font=fnum, fill=255)
            self.wm = (np.asarray(main, np.float32) / 255, np.asarray(num, np.float32) / 255)

    def draw(self, frame: np.ndarray, t: float) -> None:
        f = self.f
        for c, spr in self.cards:
            v = _vis(c["at"], c["hold"], t)
            if v > 0:
                x0, x1, y0, y1 = c["box"]
                dy = (1 - v) * 14
                _over(frame, x0 * f, (y0 + dy) * f, spr, v)
        for c, spr in self.tcards:
            v = _vis(c["at"], c["hold"], t)
            if v > 0:
                x0, x1, y0, y1 = c["box"]
                _over(frame, x0 * f, (y0 + (1 - v) * 14) * f, spr, v)
        if self.wm is not None:
            self._wm(frame, t)
        for s, spr in self.subs:                 # phụ đề trên cùng (trên chữ trôi): đổi câu ngay, không mờ dần
            if s["at"] <= t < s["end"]:
                _over(frame, s["box"][0] * f, s["box"][2] * f, spr, 1.0)
        if self.hook:
            hk, spr = self.hook
            v = _vis(hk["at"], hk["hold"], t) if t > 0.2 else (1.0 if t <= hk["hold"] else 0.0)
            if v > 0:
                _over(frame, hk["box"][0] * f, hk["box"][2] * f, spr, v)

    def _wm(self, frame, t):
        ov = self.ov
        p = WM.position(ov["wm"]["points"], t)
        main, num = self.wm
        k = max([_vis(n["at"], n["hold"], t) for n in ov["wm"]["nums"]] or [0.0])
        a = main + num * k if k > 0 else main
        h, w = a.shape
        M = cv2.getRotationMatrix2D((w / 2, h / 2), -p["rot"], p["sc"])
        a = cv2.warpAffine(a, M, (w, h), flags=cv2.INTER_LINEAR)
        x0, y0 = int(round(p["x"] * self.f - w / 2)), int(round(p["y"] * self.f - h / 2))
        H, Wf = frame.shape[:2]
        fx0, fy0, fx1, fy1 = max(0, x0), max(0, y0), min(Wf, x0 + w), min(H, y0 + h)
        if fx1 <= fx0 or fy1 <= fy0:
            return
        if ov["W"].get("blend", "soft-light") == "normal":
            # chữ trắng + quầng tối mềm: out = reg·(1 − s)·(1 − aa) + 255·aa — tính trên ảnh 1 kênh rồi nhân một lần (nhanh ~2×)
            sy, sx = slice(fy0 - y0, fy1 - y0), slice(fx0 - x0, fx1 - x0)
            aa = a[sy, sx] * np.float32(p["op"])
            sh = cv2.GaussianBlur(a, (0, 0), 2.2 * self.f)
            sh = np.roll(sh, (int(2 * self.f), int(2 * self.f)), axis=(0, 1))[sy, sx]
            wgt = (1 - np.minimum(sh * np.float32(1.6), 1) * np.float32(p["op"] * 0.9)) * (1 - aa)
            reg = frame[fy0:fy1, fx0:fx1].astype(np.float32)
            reg *= wgt[..., None]
            reg += (aa * np.float32(255))[..., None]
            frame[fy0:fy1, fx0:fx1] = np.minimum(reg, 255).astype(np.uint8)
            return
        aa = a[fy0 - y0:fy1 - y0, fx0 - x0:fx1 - x0][..., None] * p["op"]
        reg = frame[fy0:fy1, fx0:fx1].astype(np.float32) / 255
        if ov["W"].get("blend", "soft-light") == "normal":
            # chữ trắng + quầng tối mềm phía dưới → đọc được cả trên bàn tối lẫn giấy kem
            sh = cv2.GaussianBlur(a, (0, 0), 2.2 * self.f)
            sh = np.roll(sh, (int(2 * self.f), int(2 * self.f)), axis=(0, 1))[fy0 - y0:fy1 - y0, fx0 - x0:fx1 - x0][..., None]
            reg = reg * (1 - np.clip(sh * 1.6, 0, 1) * p["op"] * 0.9)
            res = np.ones_like(reg)
        else:   # soft-light với chữ trắng (W3C): a + (D(a) − a)
            D = np.where(reg <= 0.25, ((16 * reg - 12) * reg + 4) * reg, np.sqrt(reg))
            res = reg + (D - reg) * (1.0 if ov["W"].get("blend") == "soft-light" else 1.6)
        frame[fy0:fy1, fx0:fx1] = np.clip((reg * (1 - aa) + res * aa) * 255, 0, 255).astype(np.uint8)


def _over(frame, x, y, spr, v):
    H, W = frame.shape[:2]
    x, y = int(round(x)), int(round(y))
    h, w = spr.shape[:2]
    fx0, fy0, fx1, fy1 = max(0, x), max(0, y), min(W, x + w), min(H, y + h)
    if fx1 <= fx0 or fy1 <= fy0:
        return
    s = spr[fy0 - y:fy1 - y, fx0 - x:fx1 - x]
    a = s[..., 3:] * v
    reg = frame[fy0:fy1, fx0:fx1].astype(np.float32)
    rgb = np.where(s[..., 3:] > 0, s[..., :3], reg)
    frame[fy0:fy1, fx0:fx1] = np.clip(reg * (1 - a) + rgb * a, 0, 255).astype(np.uint8)
