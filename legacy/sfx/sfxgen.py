"""Lấp thư viện SFX còn thiếu bằng Stable Audio Open 1.0 (ComfyUI trên máy) — docs/SFX.md. Không âm nền (ENV).

    python -m titi.sfxgen status                 # mã FX (whitelist) còn thiếu biến thể
    python -m titi.sfxgen fill [--codes a,b] [--dry]

- Chỉ sinh cho mã FX trong config/sfx_whitelist.yaml. Mã bị cấm (boom/sting…) không sinh.
- Giữ khóa GPU (`gpu_lock`, GPU 6 GB: một việc nặng mỗi lúc) suốt lượt sinh, xong bảo ComfyUI nhả VRAM.
- Mỗi bản sinh qua kiểm máy (`qc`): không im, không méo/cắt đỉnh. Đạt thì nhập thẳng vào thư viện qua `sfxlib.import_files`
  và ghi nguồn vào sources.json cạnh file: provider, seed, prompt, giấy phép, `reviewed: false`.
- Ngưỡng ở pipeline.yaml → sfx_gen (không viết cứng).
"""
from __future__ import annotations

import argparse
import random
import time
from pathlib import Path

import numpy as np

from . import audio as A
from . import sfxlib
from .config import Config
from .util import ROOT, TitiError, gpu_lock, log

GEN_DEFAULTS = {
    "fx_target": 4,                 # số biến thể FX cần có (whitelist)
    "max_tries_per_variant": 3,     # bản sinh trượt kiểm máy → sinh lại tối đa chừng này lần
    "qc_min_rms_db": -50.0,         # im quá → loại
    "qc_clip_ratio": 0.001,         # tỉ lệ mẫu sát 0 dBFS → loại (méo)
}


def settings(cfg: Config) -> dict:
    from .sfxfetch import gen_settings
    return {**GEN_DEFAULTS, **gen_settings(cfg)}


def targets(cfg: Config) -> dict[str, int]:
    """Mã cần sinh → số biến thể đích: chỉ mã FX trong whitelist (không âm nền)."""
    G = settings(cfg)
    wl = sfxlib.whitelist(cfg)
    return {c: int(cfg.sfx["codes"][c].get("variants", G["fx_target"])) for c in wl if c in cfg.sfx["codes"]}


def missing(cfg: Config) -> list[dict]:
    rows = []
    for code, need in targets(cfg).items():
        have = len(sfxlib.files(cfg, code))
        if have < need:
            rows.append({"code": code, "kind": cfg.sfx["codes"][code]["kind"], "have": have, "need": need})
    return rows


def prompt_for(cfg: Config, code: str) -> tuple[str, str, float]:
    from .sfxfetch import gen_prompt
    G = settings(cfg)
    meta = cfg.sfx["codes"][code]
    prompt, neg, secs = gen_prompt(cfg, code)
    if meta.get("gen_prompt"):
        prompt = f"{meta['gen_prompt']}, {G['fx_style']}"
    if meta.get("gen_negative"):
        neg = f"{neg}, {meta['gen_negative']}"
    return prompt, neg, secs


def qc(x: np.ndarray, G: dict) -> str:
    """'' = đạt; không thì lý do loại."""
    m = x if x.ndim == 1 else x.mean(axis=1)
    if len(m) < int(0.2 * A.SR):
        return "quá ngắn"
    if A.db(A.rms_active(m, -60)) < float(G["qc_min_rms_db"]):
        return "gần như im lặng"
    if float((np.abs(x) > 0.985).mean()) > float(G["qc_clip_ratio"]):
        return "cắt đỉnh/méo"
    return ""


def fill(cfg: Config, codes: list[str] | None = None, *, seed: int | None = None, dry: bool = False) -> list[dict]:
    """Sinh + nhập cho đủ số biến thể đích. Trả danh sách file đã nhập (mã, file, seed, prompt)."""
    from .comfy import comfy_alive, comfy_free, comfy_run, fill_workflow
    G = settings(cfg)
    rows = [r for r in missing(cfg) if not codes or r["code"] in codes]
    if not rows:
        log("✔ thư viện đủ biến thể — không cần sinh")
        return []
    for r in rows:
        log(f"  thiếu {r['code']:<18} {r['kind']}  có {r['have']}/{r['need']}")
    if dry:
        return []
    if not comfy_alive(cfg):
        raise TitiError(f"ComfyUI không chạy ở {cfg.pipeline['comfy']['url']} — chạy start_comfy.bat")
    wf_path = Path(G["workflow"])
    wf_path = wf_path if wf_path.is_absolute() else ROOT / wf_path
    rng = random.Random(seed)
    tmp = cfg.path("cache") / "sfxgen"
    tmp.mkdir(parents=True, exist_ok=True)
    done: list[dict] = []
    with gpu_lock(cfg, "sfx gen"):
        try:
            for r in rows:
                code = r["code"]
                prompt, neg, secs = prompt_for(cfg, code)
                log(f"Sinh {r['need'] - r['have']} biến thể {code} ({secs:.0f}s): {prompt}")
                for _ in range(r["need"] - r["have"]):
                    for attempt in range(int(G["max_tries_per_variant"])):
                        s = rng.randrange(2**31)
                        t0 = time.time()
                        wf = fill_workflow(wf_path, {"PROMPT": prompt, "NEG": neg, "SEED": s, "SECONDS": secs})
                        raw = comfy_run(cfg, wf, tmp / f"{code}_{s}.flac", ("audio",))
                        why = qc(A.load(raw, A.SR, 1), G)
                        if why:
                            log(f"    ✘ seed {s}: {why} — sinh lại")
                            raw.unlink(missing_ok=True)
                            continue
                        meta = {"provider": "stable_audio_open", "provider_id": f"seed{s}", "license":
                                "output Stable Audio Open 1.0 (Stability AI Community License)",
                                "license_url": "https://stability.ai/community-license-agreement",
                                "creator": "Stable Audio Open 1.0 (sinh trên máy, ComfyUI)", "prompt": prompt, "negative": neg,
                                "seed": s, "seconds": secs, "reviewed": False}
                        sfxlib.import_files(cfg, code, [raw], "Stable Audio Open 1.0 (sinh trên máy)", metas=[meta])
                        raw.unlink(missing_ok=True)
                        done.append({"code": code, "seed": s, "prompt": prompt, "s": round(time.time() - t0, 1)})
                        break
                    else:
                        log(f"    ⚠ {code}: {G['max_tries_per_variant']} lần sinh đều trượt kiểm máy — bỏ biến thể này")
        finally:
            comfy_free(cfg)
    log(f"✔ sinh + nhập {len(done)} file")
    return done


def main(argv: list[str] | None = None) -> None:
    from .config import load
    ap = argparse.ArgumentParser(prog="python -m titi.sfxgen")
    ap.add_argument("action", choices=["status", "fill"])
    ap.add_argument("--codes", default="", help="chỉ các mã này (phẩy ngăn cách)")
    ap.add_argument("--seed", type=int)
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args(argv)
    cfg = load()
    codes = [c.strip() for c in a.codes.split(",") if c.strip()]
    if a.action == "status":
        rows = missing(cfg)
        for r in rows:
            print(f"{r['code']:<20} {r['kind']}  {r['have']}/{r['need']}")
        print(f"Thiếu {len(rows)} mã")
        return
    fill(cfg, codes, seed=a.seed, dry=a.dry)


if __name__ == "__main__":
    main()
