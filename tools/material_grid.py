"""Lưới thử CHẤT LIỆU ẢNH: cùng SHOT, cùng seed, đổi model × chất liệu — để chủ kênh chọn trước khi đổi workflow mặc định.

    python tools/material_grid.py [--out samples/material_grid] [--seed 20261129] [--zsize 1536x864] [--reuse] [--no-review]
                                  [--models zimage,realvis,lightning] [--styles B] [--ipa-style B] [--no-ipa]

- 3 SHOT cố định: (1) Lan cận mặt khóc ở phòng khách biệt thự; (2) mẹ chồng Hồng trung cảnh lạnh lùng ở bàn tiệc;
  (3) cảnh toàn biệt thự Thảo Điền ban đêm, không người. Appearance lấy từ bible truyện thử (Việt hóa trang phục hiện đại).
- Ma trận: SHOT × (Z-Image Turbo GGUF, RealVisXL V5 Lightning, SDXL-Lightning 8 bước — mốc) × chất liệu, CÙNG SEED.
  Chủ kênh đã chốt chất liệu B (chân thật = characters.yaml → style_prompt, chất liệu duy nhất của titi.shots); A chỉ còn là
  chuỗi so sánh trong file này (FALLBACK_STYLES) — chuỗi chất liệu luôn được truyền TƯỜNG MINH vào titi.shots.
- Hàng giữ mặt: chân dung gốc Lan (RealVisXL) → RealVisXL + IP-Adapter ở 2 SHOT có Lan, cạnh Z-Image cùng 2 SHOT (không IP-Adapter).
- Prompt: titi.shots.shot_prompt / cast_prompt / negative_prompt với style=<chuỗi chất liệu> (ghi `prompt_source` trong grid.json). Chấm từng ô bằng titi.shot_review.review_image nếu có.
- Xuất: <out>/cells/*.png (ảnh gốc từng ô), <out>/grid.png (có nhãn), <out>/grid.json (prompt, giây/ảnh, VRAM đỉnh, chấm).
  --reuse: ô đã có ảnh với cùng prompt + seed + workflow thì không sinh lại.
"""
from __future__ import annotations

import argparse
import json
import statistics
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from titi import config as C  # noqa: E402
from titi import shots as SH  # noqa: E402
from titi.assets import comfy_free, comfy_run, comfy_upload, fill_workflow, gen_size  # noqa: E402
from titi.shots import VramPeak  # noqa: E402
from titi.util import ROOT, gpu_lock, log, read_json, sha1, write_json  # noqa: E402

BIBLE = ROOT / ".cache" / "e2e" / "dummy" / "stories" / "001-chiec-phong-bi-trong-mam-co-gio" / "bible.json"
FONT = "C\\:/Windows/Fonts/arial.ttf"
SIZE = (1920, 1088)

MODELS = {
    "zimage": {"name": "Z-Image Turbo Q5 GGUF", "wf": "config/comfy_workflow_zimage.json", "cfg": 1.0},
    "realvis": {"name": "RealVisXL V5 Lightning", "wf": "config/comfy_workflow_realvis.json", "cfg": 1.5},
    "lightning": {"name": "SDXL-Lightning 8 (mốc)", "wf": "config/comfy_workflow_lightning.json", "cfg": 1.5},
}
WF_IPA = "config/comfy_workflow_realvis_ipa.json"

# Chuỗi chất liệu để so sánh. "B" luôn lấy từ characters.yaml → style_prompt (chất liệu đã chốt) trong styles().
FALLBACK_STYLES = {
    "A": ("điện ảnh bán thực", "cinematic film still, Korean drama key visual, realistic lighting, detailed skin and fabric texture, "
          "natural expression, shallow depth of field, 35mm, color graded, polished 3D-rendered realism"),
    "B": ("chân thật", "photorealistic, candid film still, natural skin texture, realistic lighting"),
}
FALLBACK_NEG = ("text, letters, words, writing, caption, subtitles, chinese characters, kanji, hanzi, calligraphy, couplets, "
                "hanging scroll, banner, sign, signage, signature, watermark, logo, chinese lantern, red lantern, hanfu, qipao, kimono, "
                "ghost, ghostly, horror, zombie, demon, creepy, pale grey skin, blood, wound, scar, "
                "painting, sketch, brush strokes, drawing, cartoon, anime, illustration, flat colors, "
                "duplicate person, twins, deformed face, deformed hands, extra fingers, blurry")
STYLE_VI = {"A": "điện ảnh bán thực", "B": "chân thật"}

# Bible truyện thử, Việt hóa: trang phục hiện đại, bối cảnh Việt Nam hiện đại (biệt thự Thảo Điền)
CHARS = {
    "Lan": {"key": "Lan", "name": "Nguyễn Ngọc Lan", "age": 27, "role": "con dâu", "voice": "NỮ_trẻ"},
    "Hồng": {"key": "Hồng", "name": "Trần Thị Hồng", "age": 56, "role": "mẹ chồng", "voice": "NỮ_trung_niên"},
}
APPEARANCE_MODERN = {
    "Lan": "slender Vietnamese woman, 27, long black hair tied in a low ponytail, modern cream silk blouse and dark tailored trousers, "
           "small silver earrings, gentle tired eyes",
    "Hồng": "stern elegant Vietnamese woman, 56, short permed black hair with grey streaks, modern burgundy silk blouse under a tailored "
            "black blazer, jade bangle and pearl necklace, thin pressed lips",
}
SCENES = [
    {"code": "villa_living", "look": "living room of a modern luxury villa in Thao Dien, Ho Chi Minh City, cream marble floor, beige "
     "leather sofa, floor-to-ceiling glass windows onto a tropical garden, warm evening lamp light"},
    {"code": "villa_feast", "look": "dining room of a modern luxury villa in Thao Dien, Ho Chi Minh City, long dark wood dining table "
     "set with Vietnamese family dishes and rice bowls, warm pendant lights, relatives blurred in the background, evening"},
    {"code": "villa_night", "look": "exterior of a modern white three-storey luxury villa in Thao Dien, Ho Chi Minh City at night, "
     "gated driveway, areca palms and tropical plants, warm light from tall windows, wet street reflections after rain"},
]
SHOTS = [
    {"id": "s1", "n": 1, "scene": "villa_living", "chars": ["Lan"], "angle": "cận", "props": "",
     "desc": "Lan ngồi trên sofa phòng khách biệt thự, khóc, nước mắt lăn trên má",
     "en": "young woman crying quietly on the living room sofa, tears rolling down her cheeks, face in close-up"},
    {"id": "s2", "n": 2, "scene": "villa_feast", "chars": ["Hồng"], "angle": "trung", "props": "",
     "desc": "Mẹ chồng Hồng ngồi đầu bàn tiệc, nhìn lạnh lùng, khoanh tay",
     "en": "older woman sitting at the head of the dining table, arms folded, looking at someone with a cold disdainful stare"},
    {"id": "s3", "n": 3, "scene": "villa_night", "chars": [], "angle": "toàn", "props": "",
     "desc": "Cảnh toàn biệt thự Thảo Điền ban đêm, không người",
     "en": "establishing view of the villa at night, quiet and empty"},
    {"id": "s4", "n": 4, "scene": "villa_feast", "chars": ["Lan"], "angle": "trung", "props": "khay đồ ăn",
     "desc": "Lan đứng cạnh bàn tiệc, bưng khay đồ ăn, ánh mắt tổn thương",
     "en": "young woman standing beside the dining table holding a serving tray, hurt lonely expression"},
]
GRID_SHOTS = ["s1", "s2", "s3"]
IPA_SHOTS = ["s1", "s4"]


def bible() -> dict:
    b = read_json(BIBLE, {}) or {}
    src = {c["key"]: c for c in b.get("characters", [])}
    chars = []
    for k, base in CHARS.items():
        c = {**src.get(k, {}), **base}
        c["appearance"] = APPEARANCE_MODERN[k]
        chars.append(c)
    return {**b, "characters": chars, "scenes": SCENES}


class StubStory:
    """Đủ dùng cho shots.shot_prompt: bible() + đường dẫn tạm (không đụng truyện thật)."""

    def __init__(self, b: dict, root: Path):
        self._b, self.root, self.id = b, root, "material_grid"

    def bible(self) -> dict:
        return self._b

    def p(self, *parts: str) -> Path:
        return self.root.joinpath(*parts)


# ---------------- prompt ----------------
def has_api() -> bool:
    return all(hasattr(SH, f) for f in ("style_text", "negative_prompt", "shot_prompt", "cast_prompt"))


def styles(cfg) -> dict[str, str]:
    out = {k: v[1] for k, v in FALLBACK_STYLES.items()}
    if has_api():
        out["B"] = SH.style_text(cfg)          # chất liệu đã chốt
    return out


def negative(cfg, style_key: str) -> str:
    return SH.negative_prompt(cfg, style=styles(cfg)[style_key]) if has_api() else FALLBACK_NEG


def fallback_shot_prompt(b: dict, s: dict, style: str) -> str:
    chars = {c["key"]: c for c in b["characters"]}
    look = {x["code"]: x["look"] for x in b["scenes"]}[s["scene"]]
    people = [SH.appearance(chars[k]) for k in s["chars"]]
    parts = [style, SH.ANGLE_EN.get(s["angle"], "cinematic shot"), s["en"]]
    parts.append(("solo, one person: " + "; ".join(people)) if people else "no people")
    parts += [look, "set in modern-day Vietnam, Vietnamese people"]
    return ", ".join(p for p in parts if p)


def shot_prompt(cfg, st: StubStory, s: dict, style_key: str, style: str) -> str:
    if has_api():
        return SH.shot_prompt(cfg, st, s, s["en"], style=style)
    return fallback_shot_prompt(st.bible(), s, style)


def cast_prompt(cfg, c: dict, style_key: str, style: str) -> str:
    if has_api():
        return SH.cast_prompt(cfg, c, style=style)
    return (f"{style}, solo, single person, head and shoulders portrait of {SH.appearance(c)}, calm neutral expression, "
            "looking at viewer, soft window light, plain neutral background")


# ---------------- sinh ----------------
def gen(cfg, wf: str, vals: dict, out: Path) -> tuple[float, int]:
    with VramPeak() as vram:
        t = time.time()
        comfy_run(cfg, fill_workflow(ROOT / wf, vals), out, ("images",))
        dt = round(time.time() - t, 1)
    return dt, vram.peak


def cell(state: dict, key: str, wf: str, vals: dict, out: Path, reuse: bool, cfg, meta: dict) -> dict:
    h = sha1(json.dumps(vals, sort_keys=True, ensure_ascii=False), (ROOT / wf).read_text(encoding="utf-8"))
    old = state.get(key)
    if reuse and old and old.get("hash") == h and out.exists():
        log(f"  = {key} (dùng lại)")
        return old
    log(f"  → {key} …")
    try:
        dt, peak = gen(cfg, wf, vals, out)
        rec = {**meta, "hash": h, "file": str(out.relative_to(ROOT)).replace("\\", "/"), "seconds": dt, "vram_peak_mb": peak,
               "prompt": vals["PROMPT"], "workflow": wf}
        log(f"    {dt:.0f}s, VRAM đỉnh {peak} MB")
    except Exception as e:  # noqa: BLE001
        rec = {**meta, "hash": h, "error": str(e)[:400], "prompt": vals["PROMPT"], "workflow": wf}
        log(f"    ✗ {str(e)[:200]}")
    state[key] = rec
    return rec


# ---------------- chấm ----------------
def review(cfg, rec: dict, desc_vi: str, chars: list[str] | None) -> None:
    try:
        from titi import shot_review
    except ImportError:
        return
    if not hasattr(shot_review, "review_image") or not rec.get("file"):
        return
    try:
        r = shot_review.review_image(cfg, ROOT / rec["file"], desc_vi, chars=chars)
    except Exception as e:  # noqa: BLE001
        rec["review"] = {"verdict": "?", "reason": f"lỗi chấm: {str(e)[:120]}"}
        return
    if isinstance(r, dict) and r.get("error"):
        log(f"  ⚠ bỏ chấm {rec['file']}: {str(r['error'])[:120]}")
        return
    if isinstance(r, dict):
        ok = r.get("ok", r.get("pass", r.get("passed")))
        verdict = r.get("verdict") or ("PASS" if ok else "FAIL" if ok is not None else "?")
        reason = "; ".join(map(str, r.get("issues") or [])) or r.get("reason") or r.get("notes") or ""
        rec["review"] = {"verdict": str(verdict).upper(), "reason": str(reason)[:160], "raw": r}
    elif isinstance(r, (tuple, list)) and r:
        rec["review"] = {"verdict": "PASS" if r[0] else "FAIL", "reason": str(r[1] if len(r) > 1 else "")[:160]}
    else:
        rec["review"] = {"verdict": "PASS" if r else "FAIL", "reason": ""}


# ---------------- ghép lưới ----------------
def label(tmp: Path, src: Path | None, name: str, lines: list[str], w: int, h: int, cap: int = 64) -> Path:
    """Ô = ảnh co vừa w×h (viền đen) + dải chữ cap px bên dưới. Chữ ghi qua textfile (không phải thoát ký tự)."""
    tmp.mkdir(parents=True, exist_ok=True)
    dst = tmp / f"{name}.png"
    fs = max(11, w // 40)
    vf = [f"scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h + cap}:(ow-iw)/2:(oh-{cap}-ih)/2:color=0x111111"]
    for i, t in enumerate(lines[:3]):
        (tmp / f"{name}_{i}.txt").write_text(t, encoding="utf-8")
        vf.append(f"drawtext=fontfile='{FONT}':textfile='{name}_{i}.txt':expansion=none:x=6:y={h + 5 + i * (fs + 4)}:fontsize={fs}:"
                  f"fontcolor={'white' if i == 0 else '0xdddddd'}")
    inp = ["-i", str(src)] if src and src.exists() else ["-f", "lavfi", "-i", f"color=c=0x333333:s={w}x{h}"]
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *inp, "-vf", ",".join(vf), "-frames:v", "1", dst.name],
                   cwd=tmp, check=True)
    return dst


def stack(tmp: Path, rows: list[list[Path]], out: Path) -> Path:
    """Ghép các ô (đã có nhãn) thành lưới: mỗi hàng nối ngang, các hàng nối dọc (Pillow — ffmpeg vấp khi ô khác định dạng điểm ảnh)."""
    from PIL import Image
    imgs = [[Image.open(f).convert("RGB") for f in row] for row in rows]
    W = max(sum(i.width for i in row) for row in imgs)
    H = sum(max(i.height for i in row) for row in imgs)
    g = Image.new("RGB", (W, H), (17, 17, 17))
    y = 0
    for row in imgs:
        x = 0
        for i in row:
            g.paste(i, (x, y))
            x += i.width
        y += max(i.height for i in row)
    g.save(out)
    return out


def fmt_mb(mb: int) -> str:
    return f"{mb / 1024:.1f} GB" if mb else "?"


def review_line(rec: dict) -> str:
    r = rec.get("review")
    return f"{r['verdict']}: {r['reason']}"[:95] if r else ""


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "samples" / "material_grid"))
    ap.add_argument("--seed", type=int, default=20261129)
    ap.add_argument("--zsize", default="1536x864", help="cỡ sinh gốc Z-Image (bội 16) trước khi phóng lên 1920×1088")
    ap.add_argument("--models", default="zimage,realvis,lightning")
    ap.add_argument("--styles", default="B")
    ap.add_argument("--ipa-style", default="B")
    ap.add_argument("--no-ipa", action="store_true")
    ap.add_argument("--no-review", action="store_true")
    ap.add_argument("--reuse", action="store_true")
    a = ap.parse_args()
    cfg = C.load()
    out = Path(a.out)
    cells_dir, tmp = out / "cells", out / "tmp"
    cells_dir.mkdir(parents=True, exist_ok=True)
    state_path = out / "cells.json"
    state = read_json(state_path, {}) or {}
    b = bible()
    st = StubStory(b, out / "story")
    shots = {s["id"]: s for s in SHOTS}
    chars = {c["key"]: c for c in b["characters"]}
    sty = styles(cfg)
    negs = {sk: negative(cfg, sk) for sk in sty}
    src = "titi.shots (Việt hóa, chất liệu truyền tường minh)" if has_api() else "chuỗi tạm (titi.shots thiếu API prompt)"
    log(f"Prompt: {src}")
    models = [m for m in a.models.split(",") if m]
    style_keys = [s for s in a.styles.split(",") if s]
    zw, zh = (int(x) for x in a.zsize.lower().split("x"))
    S = SH.settings(cfg)
    W, H = SIZE

    def vals(model: str, prompt: str, sk: str, w: int = W, h: int = H) -> dict:
        gw, gh = (zw, zh) if model == "zimage" and (w, h) == SIZE else gen_size(w, h)
        if model == "zimage" and (w, h) != SIZE:
            gw, gh = (w // 16) * 16, (h // 16) * 16
        return {"PROMPT": prompt, "NEG": negs[sk], "SEED": a.seed, "W": w, "H": h, "GW": gw, "GH": gh, "CFG": MODELS[model]["cfg"]}

    with gpu_lock(cfg, "material_grid"):
        try:
            for m in models:
                for sk in style_keys:
                    for sid in GRID_SHOTS:
                        s = shots[sid]
                        p = shot_prompt(cfg, st, s, sk, sty[sk])
                        cell(state, f"{m}_{sk}_{sid}", MODELS[m]["wf"], vals(m, p, sk), cells_dir / f"{m}_{sk}_{sid}.png", a.reuse, cfg,
                             {"model": m, "style": sk, "shot": sid})
                        write_json(state_path, state)
                if not a.no_ipa and m == "zimage":
                    sid = "s4"
                    p = shot_prompt(cfg, st, shots[sid], a.ipa_style, sty[a.ipa_style])
                    cell(state, f"zimage_{a.ipa_style}_{sid}", MODELS[m]["wf"], vals(m, p, a.ipa_style), cells_dir / f"zimage_{a.ipa_style}_{sid}.png",
                         a.reuse, cfg, {"model": m, "style": a.ipa_style, "shot": sid})
                    write_json(state_path, state)
                comfy_free(cfg)
            if not a.no_ipa:
                sk = a.ipa_style
                pp = cast_prompt(cfg, chars["Lan"], sk, sty[sk])
                por = cells_dir / f"cast_Lan_realvis_{sk}.png"
                cell(state, f"cast_Lan_{sk}", MODELS["realvis"]["wf"], vals("realvis", pp, sk, 1024, 1024), por, a.reuse, cfg,
                     {"model": "realvis", "style": sk, "shot": "cast"})
                write_json(state_path, state)
                if por.exists():
                    ref = comfy_upload(cfg, por)
                    for sid in IPA_SHOTS:
                        p = shot_prompt(cfg, st, shots[sid], sk, sty[sk])
                        v = {**vals("realvis", p, sk), "REF": ref, "IPW": float(S.get("ip_weight", 0.7))}
                        cell(state, f"realvis_ipa_{sk}_{sid}", WF_IPA, v, cells_dir / f"realvis_ipa_{sk}_{sid}.png", a.reuse, cfg,
                             {"model": "realvis_ipa", "style": sk, "shot": sid, "ip_weight": v["IPW"]})
                        write_json(state_path, state)
        finally:
            comfy_free(cfg)

    if not a.no_review:
        for k, rec in state.items():
            if rec.get("file") and ("review" not in rec or (rec["review"].get("raw") or {}).get("error")):
                rec.pop("review", None)
                s = shots.get(rec["shot"])
                desc = s["desc"] if s else "Chân dung Lan, phụ nữ Việt Nam 27 tuổi, trang phục hiện đại"
                cs = [f"{chars[c]['name']} ({chars[c]['role']}, {chars[c]['age']} tuổi)" for c in (s["chars"] if s else ["Lan"])]
                review(cfg, rec, desc, cs or None)
        write_json(state_path, state)

    # số liệu theo model: trung vị giây/ảnh (ô đầu gồm cả nạp model), VRAM đỉnh lớn nhất
    per: dict[str, dict] = {}
    for rec in state.values():
        if rec.get("seconds") is not None and rec["shot"] != "cast":
            per.setdefault(rec["model"], {"t": [], "v": []})
            per[rec["model"]]["t"].append(rec["seconds"])
            per[rec["model"]]["v"].append(rec["vram_peak_mb"])
    summary = {m: {"n": len(d["t"]), "median_s": statistics.median(d["t"]), "min_s": min(d["t"]), "max_s": max(d["t"]),
                   "vram_peak_mb": max(d["v"])} for m, d in per.items()}

    names = {**{k: v["name"] for k, v in MODELS.items()}, "realvis_ipa": "RealVisXL + IP-Adapter"}
    shot_vi = {"s1": "SHOT1 Lan khóc (cận)", "s2": "SHOT2 Hồng bàn tiệc (trung)", "s3": "SHOT3 biệt thự đêm (toàn)",
               "s4": "SHOT4 Lan bàn tiệc (trung)", "cast": "chân dung gốc Lan"}

    def tile(key: str, w: int, h: int) -> Path:
        rec = state.get(key, {})
        f = ROOT / rec["file"] if rec.get("file") else None
        l1 = f"{names.get(rec.get('model'), key)} · {rec.get('style', '')} {STYLE_VI.get(rec.get('style'), '')} · {shot_vi.get(rec.get('shot'), '')}"
        l2 = (f"{rec['seconds']:.0f} s/ảnh · VRAM đỉnh {fmt_mb(rec['vram_peak_mb'])}" if rec.get("seconds") is not None
              else f"LỖI: {rec.get('error', 'chưa sinh')[:80]}")
        lines = [l1, l2] + ([review_line(rec)] if review_line(rec) else [])
        return label(tmp, f, f"{key}_{w}", lines, w, h)

    rows = []
    for m in models:
        for sk in style_keys:
            rows.append([tile(f"{m}_{sk}_{sid}", 640, 360) for sid in GRID_SHOTS])
    if not a.no_ipa:
        sk = a.ipa_style
        rows.append([tile(k, 384, 216) for k in (f"cast_Lan_{sk}", f"realvis_ipa_{sk}_s1", f"realvis_ipa_{sk}_s4",
                                                  f"zimage_{sk}_s1", f"zimage_{sk}_s4")])
    grid = stack(tmp, rows, out / "grid.png")
    write_json(out / "grid.json", {"seed": a.seed, "size": list(SIZE), "zimage_gen_size": [zw, zh], "prompt_source": src,
                                    "styles": sty, "negative": negs, "models": {k: {**v} for k, v in MODELS.items()},
                                    "workflow_ipa": WF_IPA, "summary": summary, "cells": state,
                                    "note": "median_s: trung vị giây/ảnh; ô đầu tiên của mỗi model gồm thời gian nạp model"})
    log(f"✔ {grid}")
    for m, d in summary.items():
        log(f"  {names.get(m, m)}: ~{d['median_s']}s/ảnh (min {d['min_s']}, max {d['max_s']}), VRAM đỉnh {d['vram_peak_mb']} MB")


if __name__ == "__main__":
    main()
