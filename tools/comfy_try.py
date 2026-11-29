"""Sinh thử 1 nền + 1 chân dung bằng ComfyUI với đúng prompt/phong cách của pipeline, để duyệt `characters.style_prompt`.

    python tools/comfy_try.py [--scene villa_living] [--archetype con_dau_que] [--emotion bình_thường] [--seed 1234] [--out samples/comfy_try]

Ảnh ra thư mục --out (không đụng thư viện assets/). Đổi style_prompt trong config/characters.yaml rồi chạy lại để so.
"""
from __future__ import annotations

import argparse
import time
from pathlib import Path

from titi import config as C
from titi.assets import bg_prompt, comfy_generate, portrait_prompt
from titi.util import ROOT, log


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene", default="villa_living")
    ap.add_argument("--archetype", default="con_dau_que")
    ap.add_argument("--emotion", default="bình_thường")
    ap.add_argument("--seed", type=int, default=20261129)
    ap.add_argument("--out", default=str(ROOT / "samples" / "comfy_try"))
    ap.add_argument("--tag", default="", help="hậu tố tên file để so nhiều phong cách")
    a = ap.parse_args()
    cfg = C.load()
    out = Path(a.out)
    jobs = [
        (f"bg_{a.scene}{a.tag}.png", bg_prompt(cfg, a.scene), 1920, 1088),
        (f"char_{a.archetype}{a.tag}.png", portrait_prompt(cfg, a.archetype, a.emotion), 1024, 1024),
    ]
    for name, prompt, w, h in jobs:
        t = time.time()
        f = comfy_generate(cfg, prompt, out / name, w, h, a.seed)
        log(f"✔ {f} · {w}×{h} · {time.time() - t:.0f} s")


if __name__ == "__main__":
    main()
