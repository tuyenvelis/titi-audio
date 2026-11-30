"""Xem nhanh bộ ghép trang.

  python -m titi.art.compose.preview grid  [--subjects a,b] [--n 40] [--seed S] [--lineart] [--out f.jpg]
  python -m titi.art.compose.preview stats [--subjects a,b] [--seeds 20] [--jobs 12]

grid: lưới trang đã tô (dùng build_page + plan + finished_page_rgb như `titi art gallery`) → .cache/art_preview/compose_grid.jpg
stats: mỗi chủ thể × seeds × (vuông, 4:5): số vùng, vùng mảnh hơn u, lỗi.
"""
from __future__ import annotations

import argparse
import random
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import cv2
import numpy as np

from ...util import ROOT

OUT = ROOT / ".cache" / "art_preview"


def _names(arg):
    from . import SUBJECTS
    if not arg:
        return list(SUBJECTS)
    out = []
    for a in arg.split(","):
        a = a.strip()
        if a in SUBJECTS:
            out.append(a)
        else:
            out += [n for n in SUBJECTS if n.startswith(a)]
    return out


def _tile(name, seed, asp, pal, th, lineart):
    from ..conf import settings
    from ..families import build_page
    from .. import plan as PL
    from ..render import finished_page_rgb, lineart_rgb
    from .composer import min_width
    from .quality import thin_regions
    A = settings()
    pg = build_page(name, seed, asp, A, pal)
    pl = PL.build_plan(pg, A)
    s = th / pg.H
    img = finished_page_rgb(pg, pl, s, A, seed)
    if lineart:
        img = np.hstack([lineart_rgb(pg, s, A, seed), np.full((img.shape[0], 8, 3), 70, np.float32), img])
    thin = thin_regions(pg, min_width(pg.H, A))
    p = pg.params
    lab = f"{name} v{p.get('v')} {p.get('border')}/{p.get('bg')}/{p.get('scatter')} {pg.N}r" + (f" THIN{len(thin)}" if thin else "")
    return img.astype(np.uint8), lab


def grid(a) -> Path:
    from PIL import Image, ImageDraw
    from ..conf import settings
    from ..text import font
    A = settings()
    names = _names(a.subjects)
    base = int(a.seed) if a.seed is not None else int(time.time()) % 100000
    rng = random.Random(base)
    pals = list(A["palettes"])
    jobs = []
    for i in range(int(a.n)):
        name = names[i % len(names)]
        jobs.append((name, rng.randrange(1, 2_000_000_000), "4:5" if (i // len(names)) % 2 == (i % 2) else "square",
                     pals[(base + i * 5) % len(pals)], int(a.th), bool(a.lineart)))
    with ProcessPoolExecutor(max_workers=int(a.jobs)) as ex:
        tiles = list(ex.map(_tile_star, jobs))
    fl = font("BeVietnamPro-SemiBold.ttf", 15)
    cols = int(a.cols) if a.cols else (3 if a.lineart else 6)
    th = int(a.th)
    tw = max(t[0].shape[1] for t in tiles) + 16
    rows = []
    for r in range(0, len(tiles), cols):
        row = []
        for img, lab in tiles[r:r + cols]:
            tile = np.full((th + 30, tw, 3), 52, np.uint8)
            tile[26:26 + img.shape[0], 8:8 + img.shape[1]] = img
            im = Image.fromarray(tile)
            ImageDraw.Draw(im).text((8, 5), lab, font=fl, fill=(255, 120, 120) if "THIN" in lab else (235, 225, 205))
            row.append(np.asarray(im))
        while len(row) < cols:
            row.append(np.full_like(row[0], 40))
        rows.append(np.hstack(row))
    g = np.vstack(rows)
    out = Path(a.out) if a.out else OUT / "compose_grid.jpg"
    out.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(out), cv2.cvtColor(g, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 88])
    print(f"✔ {out} ({g.shape[1]}×{g.shape[0]})", flush=True)
    return out


def _tile_star(j):
    return _tile(*j)


def _stat(job):
    name, seed, asp = job
    from ..conf import settings
    from ..families import build_page
    from .composer import min_width
    from .quality import thin_regions
    A = settings()
    t = time.time()
    try:
        pg = build_page(name, seed, asp, A, None)
    except Exception as e:  # noqa: BLE001
        return name, seed, asp, -1, 0, f"{type(e).__name__}: {e}", 0.0
    thin = thin_regions(pg, min_width(pg.H, A))
    return name, seed, asp, pg.N, len(thin), "", time.time() - t


def stats(a) -> dict:
    names = _names(a.subjects)
    jobs = [(n, 1000 + 7 * k, asp) for n in names for k in range(int(a.seeds)) for asp in ("square", "4:5")]
    res: dict = {}
    with ProcessPoolExecutor(max_workers=int(a.jobs)) as ex:
        for name, seed, asp, N, thin, err, dt in ex.map(_stat, jobs, chunksize=4):
            res.setdefault(name, []).append((seed, asp, N, thin, err, dt))
    from ..conf import settings
    A = settings()
    lo, hi = A["pages"]["min_regions"], A["pages"]["max_regions"]
    bad_total = 0
    for name, rows in res.items():
        Ns = [r[2] for r in rows]
        bad = [r for r in rows if r[2] < lo or r[2] > hi or r[3] or r[4]]
        bad_total += len(bad)
        print(f"{name:16s} vùng {min(Ns):4d}–{max(Ns):4d} (tb {np.mean(Ns):5.1f})  {np.mean([r[5] for r in rows]):.2f}s/trang"
              + (f"  LỖI {len(bad)}: " + "; ".join(f"{s}/{asp}:{N}r thin{t} {e}" for s, asp, N, t, e, _ in bad[:4]) if bad else ""), flush=True)
    print(f"tổng: {sum(len(v) for v in res.values())} trang, {bad_total} lỗi")
    return res


def main(argv=None):
    p = argparse.ArgumentParser(prog="python -m titi.art.compose.preview")
    sp = p.add_subparsers(dest="cmd", required=True)
    g = sp.add_parser("grid")
    g.add_argument("--subjects", default=None)
    g.add_argument("--n", type=int, default=42)
    g.add_argument("--seed", type=int, default=None)
    g.add_argument("--th", type=int, default=300)
    g.add_argument("--cols", type=int, default=None)
    g.add_argument("--lineart", action="store_true")
    g.add_argument("--jobs", type=int, default=12)
    g.add_argument("--out", default=None)
    s = sp.add_parser("stats")
    s.add_argument("--subjects", default=None)
    s.add_argument("--seeds", type=int, default=20)
    s.add_argument("--jobs", type=int, default=14)
    a = p.parse_args(argv)
    (grid if a.cmd == "grid" else stats)(a)


if __name__ == "__main__":
    main()
