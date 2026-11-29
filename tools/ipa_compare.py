"""So sánh cùng một nhân vật ở 4 SHOT: có và không có IP-Adapter (cùng prompt, cùng seed, Lightning 8 bước).

    python tools/ipa_compare.py <thư mục truyện> [--char Lan] [--out samples/ipa_compare] [--reuse]

Sinh lại cả hai bản (có / không IP-Adapter) vào thư mục --out để đo riêng thời gian và VRAM đỉnh từng chế độ (--reuse: dùng ảnh
"có IP-Adapter" sẵn có trong visual/shots/), ghép thành 1 ảnh 2 hàng có nhãn (cột đầu = chân dung gốc), ghi số liệu vào
ipa_compare_<nhân vật>.json. Không đụng shots.json của truyện.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from titi import config as C  # noqa: E402
from titi.assets import comfy_free, comfy_upload  # noqa: E402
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
    ap.add_argument("--reuse", action="store_true", help="dùng ảnh có IP-Adapter sẵn có của truyện thay vì sinh lại")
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
    S = settings(cfg)
    portrait = d / "cast" / cast[key]
    stats = {}
    with gpu_lock(cfg, "ipa_compare"):
        for mode in ("ipa", "no_ipa"):
            if mode == "ipa" and a.reuse:
                continue
            times = []
            with VramPeak() as vram:
                ref = comfy_upload(cfg, portrait) if mode == "ipa" else None
                for r in picks:
                    f = out / f"{key}_shot{r['n']:02d}_{mode}.png"
                    # ảnh của SHOT có người khác đứng đầu vẫn lấy chân dung của nhân vật đang so sánh làm tham chiếu
                    t = time.time()
                    st_ = {}
                    generate(cfg, r["prompt"], f, *S["size"], int(r["seed"]), ref, {**S, "ipadapter": mode == "ipa"}, st_)
                    times.append(round(time.time() - t, 1))
                    log(f"  {mode}: SHOT {r['n']} ({times[-1]:.0f}s, {st_.get('last_mode')})")
                comfy_free(cfg)
            stats[mode] = {"n": len(times), "avg_s": round(sum(times) / len(times), 1), "times_s": times, "vram_peak_mb": vram.peak}
    W, H = 480, 272
    tiles_top, tiles_bot = [], []
    por = label(portrait, out / "tmp" / "portrait.png", f"chân dung gốc {key}", H, H)
    blank = out / "tmp" / "blank.png"
    ffmpeg("-f", "lavfi", "-i", f"color=c=black:s={H}x{H}", "-frames:v", "1", str(blank))
    for r in picks:
        fa = d / r["file_h"] if a.reuse else out / f"{key}_shot{r['n']:02d}_ipa.png"
        tiles_top.append(label(fa, out / "tmp" / f"a{r['n']}.png", f"CÓ IP-Adapter · SHOT {r['n']} {r['angle']}", W, H))
        tiles_bot.append(label(out / f"{key}_shot{r['n']:02d}_no_ipa.png", out / "tmp" / f"b{r['n']}.png", f"KHÔNG IP-Adapter · SHOT {r['n']}", W, H))
    ins = [por] + tiles_top + [blank] + tiles_bot
    n = len(picks) + 1
    args = []
    for f in ins:
        args += ["-i", str(f)]
    fc = f"{''.join(f'[{i}]' for i in range(n))}hstack={n}[t];{''.join(f'[{i}]' for i in range(n, 2 * n))}hstack={n}[b];[t][b]vstack"
    grid = out / f"ipa_compare_{key}.png"
    ffmpeg(*args, "-filter_complex", fc, "-frames:v", "1", str(grid))
    rep = {"char": key, "shots": [r["n"] for r in picks], "cfg": S.get("cfg"), "ip_weight": S["ip_weight"], **stats}
    (out / f"ipa_compare_{key}.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
    log(f"✔ {grid} · " + " · ".join(f"{m}: ~{v['avg_s']}s/ảnh, VRAM đỉnh {v['vram_peak_mb']} MB" for m, v in stats.items()))


if __name__ == "__main__":
    main()
