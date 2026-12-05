"""Lệnh `titi art …` (đăng ký qua register(subparsers)) và `python -m titi.art …` chạy độc lập.

  art gallery [--n 16] [--seed S] [--out file.jpg]           lưới 12–20 trang ngẫu nhiên (3–4 mỗi họ): nét + bản tô xong
  art preview [--family X] [--seed N] [--dur 20] [--out f]   một trang + video tua nhanh 20 s (bàn, sổ, bút, thẻ tên, chữ trôi)
"""
from __future__ import annotations

import argparse
import random
import time
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw

from ..util import ROOT

OUT = ROOT / ".cache" / "art_preview"


def _log(s: str) -> None:
    print(s, flush=True)


def cmd_gallery(cfg, a) -> Path:
    from . import plan as PL
    from .conf import settings
    from .families import build_page
    from .render import finished_page_rgb, lineart_rgb
    from .text import font
    A = settings()
    from .registry import enabled
    fams = enabled(A)
    n = max(12, min(60, int(a.n)))
    base = int(a.seed) if a.seed is not None else int(time.time()) % 100000
    rng = random.Random(base)
    pals = list(A["palettes"])
    items = []
    for i in range(n):
        fam = fams[i % len(fams)]
        seed = rng.randrange(1, 2_000_000_000)
        asp = rng.choice(["square", "4:5", "3:4", "5:4"])
        pal = pals[(base + i * 5) % len(pals)]
        t = time.time()
        pg = build_page(fam, seed, asp, A, pal)
        pl = PL.build_plan(pg, A)
        th = 380
        s = th / pg.H
        la = lineart_rgb(pg, s, A, seed)
        co = finished_page_rgb(pg, pl, s, A, seed)
        items.append((fam, seed, asp, pal, pg.N, np.hstack([la, np.full((th, 10, 3), 70, np.float32), co])))
        _log(f"  {fam:13s} seed {seed:<10d} {asp:6s} {pal:10s} {pg.N:3d} vùng  {time.time() - t:.1f}s")
    items.sort(key=lambda x: fams.index(x[0]))
    per_row = 4 if n <= 20 else 5
    rows = []
    fl = font("BeVietnamPro-SemiBold.ttf", 20)
    for r in range(0, len(items), per_row):
        tiles = []
        for fam, seed, asp, pal, N, img in items[r:r + per_row]:
            h, w = img.shape[:2]
            tile = np.full((h + 44, w + 30, 3), (58, 46, 38), np.float32)
            tile[34:34 + h, 15:15 + w] = img
            im = Image.fromarray(tile.astype(np.uint8))
            ImageDraw.Draw(im).text((16, 6), f"{fam} · seed {seed} · {asp} · {pal} · {N} vùng", font=fl, fill=(235, 225, 205))
            tiles.append(np.asarray(im))
        hmax = max(t.shape[0] for t in tiles)
        tiles = [np.pad(t, ((0, hmax - t.shape[0]), (0, 0), (0, 0)), constant_values=40) for t in tiles]
        rows.append(np.hstack(tiles))
    wmax = max(r.shape[1] for r in rows)
    rows = [np.pad(r, ((0, 0), (0, wmax - r.shape[1]), (0, 0)), constant_values=40) for r in rows]
    grid = np.vstack(rows).astype(np.uint8)
    out = Path(a.out) if a.out else OUT / "gallery.jpg"
    out.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(out), cv2.cvtColor(grid, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 90])
    _log(f"✔ {out}  ({grid.shape[1]}×{grid.shape[0]}, {out.stat().st_size / 1e6:.1f} MB)")
    return out


def cmd_preview(cfg, a) -> Path:
    from .conf import settings
    from .registry import names
    from .render import probe_duration, render_pages
    from .text import build_overlay
    A = settings()
    seed = int(a.seed) if a.seed is not None else random.randrange(1, 2_000_000_000)
    rng = random.Random(seed)
    FAMILIES = names()
    fam = a.family or rng.choice(FAMILIES)
    if fam not in FAMILIES:
        raise SystemExit(f"bố cục lạ '{fam}' — chọn: {', '.join(FAMILIES)}")
    pal = a.palette or rng.choice(list(A["palettes"]))
    asp = a.aspect or rng.choice(["square", "4:5", "3:4", "5:4"])
    dur = float(a.dur)
    page = {"family": fam, "seed": seed, "aspect": asp, "palette": pal}
    out = Path(a.out) if a.out else OUT / f"preview_{fam}_{seed}.mp4"
    out.parent.mkdir(parents=True, exist_ok=True)
    pages = int(a.pages)
    wins = []
    for k in range(pages):
        pg = dict(page) if k == 0 else {"family": FAMILIES[(FAMILIES.index(fam) + k) % len(FAMILIES)], "seed": seed + k,
                                        "aspect": rng.choice(["square", "4:5", "3:4", "5:4"]), "palette": rng.choice([p for p in A["palettes"] if p != pal])}
        wins.append({"a": dur * k / pages, "b": dur * (k + 1) / pages, "page": pg})
    ov = build_overlay("ngang", dur, A, seed=f"preview|{seed}", cards=[{"at": 1.5, "name": "Trần Minh Thư", "role": "con gái út nhà họ Trần"}],
                       time_cards=[{"at": dur * 0.5, "text": "Năm năm sau"}], num_text="Số 12", bounds=[(w["a"], w["b"]) for w in wins], desk=seed)
    _log(f"Preview: {fam} · seed {seed} · {asp} · {pal} · {dur:.0f}s · {pages} trang …")
    st = render_pages(wins, out, fmt="ngang", size=(int(a.width), int(a.width) * 9 // 16), fps=int(a.fps) if a.fps else None, overlay=ov,
                      desk=seed, seed=seed, parallel=a.parallel, A=A,
                      label={"num": "Số 12", "title": a.title})
    for p in st["parts"]:
        _log(f"  khung {Path(p['out']).name}: {p['frames']} khung hình, {p['seconds']}s → {p['fps']} fps/tiến trình, {p['regions']} vùng")
    _log(f"✔ {out}  ({probe_duration(out):.2f}s video, {out.stat().st_size / 1e6:.1f} MB, tổng {st['wall_s']}s → {st['fps']} fps)")
    return out


def _add_args(s_gal, s_pre) -> None:
    s_gal.add_argument("--n", type=int, default=16, help="số trang (12–60)")
    s_gal.add_argument("--seed", type=int, default=None)
    s_gal.add_argument("--out", default=None)
    s_gal.set_defaults(fn=cmd_gallery)
    s_pre.add_argument("--family", default=None, help="mandala | florals | stained_glass | landscape | pattern")
    s_pre.add_argument("--seed", type=int, default=None)
    s_pre.add_argument("--palette", default=None)
    s_pre.add_argument("--aspect", default=None, choices=["square", "4:5", "3:4", "5:4"])
    s_pre.add_argument("--dur", type=float, default=20.0)
    s_pre.add_argument("--pages", type=int, default=1, help="số trang (≥ 2 để xem lật trang)")
    s_pre.add_argument("--width", type=int, default=1920)
    s_pre.add_argument("--fps", type=int, default=None)
    s_pre.add_argument("--parallel", type=int, default=None)
    s_pre.add_argument("--title", default="Đêm tân hôn, chồng tôi để lại một tờ giấy | Ti Ti Audio 12", help="tiêu đề mẫu cho nhãn sổ")
    s_pre.add_argument("--out", default=None)
    s_pre.set_defaults(fn=cmd_preview)


def register(subparsers) -> None:
    """Gắn `art gallery | preview` vào parser của titi (titi/cli.py gọi hàm này)."""
    p = subparsers.add_parser("art", help="trang tô màu: gallery (lưới mẫu) | preview (video tua nhanh 20 s)")
    sp = p.add_subparsers(dest="art_cmd", required=True)
    _add_args(sp.add_parser("gallery", help="lưới 12–20 trang ngẫu nhiên: nét + bản tô xong"),
              sp.add_parser("preview", help="một trang + video tua nhanh (bàn, sổ, bút, thẻ tên, chữ trôi)"))


def main(argv=None) -> None:
    p = argparse.ArgumentParser(prog="python -m titi.art", description="Trang tô màu (titi/art)")
    sp = p.add_subparsers(dest="art_cmd", required=True)
    _add_args(sp.add_parser("gallery"), sp.add_parser("preview"))
    a = p.parse_args(argv)
    a.fn(None, a)
