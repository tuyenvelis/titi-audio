"""So sánh cùng một nhân vật ở 4 SHOT: có và không có IP-Adapter (cùng prompt, cùng seed, Lightning 8 bước).

    python tools/ipa_compare.py <thư mục truyện> [--char Lan] [--out samples/ipa_compare]

Dùng ảnh "có IP-Adapter" sẵn có trong visual/shots/ (titi shots), sinh thêm bản không IP-Adapter, ghép thành 1 ảnh 2 hàng có nhãn
(cột đầu = chân dung gốc). Không đụng shots.json của truyện.
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from titi import config as C  # noqa: E402
from titi.assets import comfy_free  # noqa: E402
from titi.project import Story  # noqa: E402
from titi.shots import VramPeak, generate, settings  # noqa: E402
from titi.util import ROOT, ffmpeg, gpu_lock, log, read_json  # noqa: E402

FONT = "C\\:/Windows/Fonts/arial.ttf"


def label(src: Path, dst: Path, text: str, w: int, h: int) -> Path:
    t = text.replace(":", "\\:").replace("'", "")
    ffmpeg("-i", str(src), "-vf", f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},"
           f"drawbox=x=0:y=ih-44:w=iw:h=44:color=black@0.65:t=fill,"
           f"drawtext=fontfile='{FONT}':text='{t}':x=12:y=h-34:fontsize=22:fontcolor=white", str(dst))
    return dst


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("story")
    ap.add_argument("--char")
    ap.add_argument("--out", default=str(ROOT / "samples" / "ipa_compare"))
    a = ap.parse_args()
    cfg = C.load()
    st = Story(cfg, a.story)
    d = st.p("visual", "shots")
    data = read_json(d / "shots.json")
    rows = data["shots"]
    cast = data["summary"]["cast"]
    key = a.char or max(cast, key=lambda k: sum(1 for r in rows if k in r["chars"]))
    picks = [r for r in rows if key in r["chars"] and r.get("file_h")][:4]
    if len(picks) < 2:
        raise SystemExit(f"Nhân vật {key} chỉ có {len(picks)} SHOT")
    out = Path(a.out)
    (out / "tmp").mkdir(parents=True, exist_ok=True)
    S = {**settings(cfg), "ipadapter": False}
    times = []
    with gpu_lock(cfg, "ipa_compare"), VramPeak() as vram:
        for r in picks:
            f = out / f"shot{r['n']:02d}_no_ipa.png"
            if not f.exists():
                t = time.time()
                generate(cfg, r["prompt"], f, *S["size"], int(r["seed"]), None, S, {})
                times.append(time.time() - t)
                log(f"  không IP-Adapter: SHOT {r['n']} ({times[-1]:.0f}s)")
        comfy_free(cfg)
    W, H = 480, 272
    tiles_top, tiles_bot = [], []
    por = label(d / "cast" / cast[key], out / "tmp" / "portrait.png", f"chân dung gốc {key}", H, H)
    blank = out / "tmp" / "blank.png"
    ffmpeg("-f", "lavfi", "-i", f"color=c=black:s={H}x{H}", "-frames:v", "1", str(blank))
    for r in picks:
        tiles_top.append(label(d / r["file_h"], out / "tmp" / f"a{r['n']}.png", f"CÓ IP-Adapter · SHOT {r['n']} {r['angle']}", W, H))
        tiles_bot.append(label(out / f"shot{r['n']:02d}_no_ipa.png", out / "tmp" / f"b{r['n']}.png", f"KHÔNG IP-Adapter · SHOT {r['n']}", W, H))
    ins = [por] + tiles_top + [blank] + tiles_bot
    n = len(picks) + 1
    args = []
    for f in ins:
        args += ["-i", str(f)]
    fc = f"{''.join(f'[{i}]' for i in range(n))}hstack={n}[t];{''.join(f'[{i}]' for i in range(n, 2 * n))}hstack={n}[b];[t][b]vstack"
    grid = out / f"ipa_compare_{key}.png"
    ffmpeg(*args, "-filter_complex", fc, "-frames:v", "1", str(grid))
    log(f"✔ {grid} · không IP-Adapter ~{sum(times) / max(1, len(times)):.0f}s/ảnh · VRAM đỉnh {vram.peak} MB")


if __name__ == "__main__":
    main()
