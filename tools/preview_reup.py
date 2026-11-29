"""Duyệt lớp chống reup: render thử 60 s video ngang + 1 đoạn Shorts của một truyện, xuất contact sheet 12 khung và 1 GIF.

    python tools/preview_reup.py <thư mục truyện> [--seconds 60] [--out samples/reup]

Dùng timeline/ảnh SHOT sẵn có của truyện (đã chạy tới bước audio + shots). Không ghi đè final.mp4 hay shorts/ của truyện.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from titi import config as C  # noqa: E402
from titi.project import Story  # noqa: E402
from titi.util import ROOT, ffmpeg, log, read_json, write_json  # noqa: E402
from titi.visual import mux, plan, render_specs  # noqa: E402

FONT = "C\\:/Windows/Fonts/arial.ttf"


def frames(video: Path, times: list[float], out: Path, w: int, h: int, tag: str) -> list[Path]:
    fs = []
    for k, t in enumerate(times):
        f = out / f"{tag}_{k:02d}.png"
        ffmpeg("-ss", f"{t:.2f}", "-i", str(video), "-frames:v", "1", "-vf",
               f"scale={w}:{h},drawbox=x=0:y=0:w=150:h=34:color=black@0.6:t=fill,"
               f"drawtext=fontfile='{FONT}':text='{tag} {t:.1f}s':x=8:y=7:fontsize=20:fontcolor=white", str(f))
        fs.append(f)
    return fs


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("story")
    ap.add_argument("--seconds", type=float, default=60)
    ap.add_argument("--out", default=str(ROOT / "samples" / "reup"))
    a = ap.parse_args()
    cfg = C.load()
    st = Story(cfg, a.story)
    tl = read_json(st.p("timeline.json"))
    out = Path(a.out)
    (out / "f").mkdir(parents=True, exist_ok=True)
    L = min(a.seconds, tl["duration"])
    specs = plan(cfg, st, tl, fmt="ngang", window=(0.0, L), tag="preview")
    write_json(out / "preview_ngang.scenes.json", specs)
    v = render_specs(cfg, specs, out / "preview_ngang.video.mp4")
    v = mux(v, st.p("audio", "mix.wav"), out / "preview_ngang.mp4", dur=L)
    shorts = tl.get("shorts") or {}
    k0 = sorted(shorts)[0] if shorts else None
    sv = None
    if k0:
        sa, sb = shorts[k0]["start"], shorts[k0]["end"]
        sspecs = plan(cfg, st, tl, fmt="doc", window=(sa, sb), tag=f"short{k0}")
        write_json(out / "preview_short.scenes.json", sspecs)
        sv = render_specs(cfg, sspecs, out / "preview_short.video.mp4")
        sv = mux(sv, st.p("audio", "mix.wav"), out / "preview_short.mp4", start=sa, dur=sb - sa)
    # contact sheet 12 khung: 8 ngang + 4 dọc (hoặc 12 ngang nếu không có Shorts)
    nh = 8 if sv else 12
    th = [round(L * (i + 0.5) / nh, 2) for i in range(nh)]
    fh = frames(v, th, out / "f", 480, 270, "ngang")
    rows = []
    for r in range(0, nh, 4):
        rows.append(fh[r:r + 4])
    args, fc, idx = [], [], 0
    for row in rows:
        for f in row:
            args += ["-i", str(f)]
        fc.append("".join(f"[{idx + i}]" for i in range(len(row))) + f"hstack={len(row)}[r{len(fc)}]")
        idx += len(row)
    if sv:
        sd = shorts[k0]["end"] - shorts[k0]["start"]
        fv = frames(sv, [round(sd * (i + 0.5) / 4, 2) for i in range(4)], out / "f", 270, 480, "short")
        for f in fv:
            args += ["-i", str(f)]
        fc.append("".join(f"[{idx + i}]" for i in range(4)) + "hstack=4[sv]")
        stack_h = "".join(f"[r{i}]" for i in range(len(rows))) + f"vstack={len(rows)}[left]" if len(rows) > 1 else "[r0]copy[left]"
        fc.append(stack_h)
        fc.append("[sv]scale=1920:-1,crop=1920:810:0:0[svw]")
        fc.append("[left][svw]vstack")
    else:
        fc.append("".join(f"[r{i}]" for i in range(len(rows))) + f"vstack={len(rows)}")
    sheet = out / "contact_sheet.png"
    ffmpeg(*args, "-filter_complex", ";".join(fc), "-frames:v", "1", str(sheet))
    gif = out / "watermark.gif"
    ffmpeg("-ss", "2", "-t", "8", "-i", str(v), "-vf", "fps=10,scale=640:-1:flags=lanczos,split[a][b];[a]palettegen[p];[b][p]paletteuse", str(gif))
    log(f"✔ {sheet}\n✔ {gif}\n✔ {out / 'preview_ngang.mp4'}" + (f"\n✔ {out / 'preview_short.mp4'}" if sv else ""))


if __name__ == "__main__":
    main()
