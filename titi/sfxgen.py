"""Lấp thư viện âm còn thiếu bằng Stable Audio Open 1.0 (ComfyUI trên máy) — docs/AUDIO.md.

    python -m titi.sfxgen status                 # mã ENV/FX (whitelist) còn thiếu biến thể
    python -m titi.sfxgen fill [--env] [--fx] [--codes a,b] [--dry]
    python -m titi.sfxgen audit [--remove]       # file nền vọt năng lượng (cùng thước đo kiểm chuyển cảnh)

- Chỉ sinh cho: mọi mã ENV (manifest) + mã FX trong config/sfx_whitelist.yaml. Mã bị cấm (boom/sting…) không sinh.
- Giữ khóa GPU (`gpu_lock`, GPU 6 GB: một việc nặng mỗi lúc) suốt lượt sinh, xong bảo ComfyUI nhả VRAM.
- Mỗi bản sinh qua kiểm máy (`qc`): không im, không méo/cắt đỉnh, ENV không chênh to-nhỏ quá mức. Đạt thì nhập thẳng vào
  thư viện qua `sfxlib.import_files` (ENV thành vòng lặp liền mạch) và ghi nguồn vào sources.json cạnh file:
  provider, seed, prompt, giấy phép, `reviewed: false` (chưa có người nghe — nghe lại bằng `titi sfx review`).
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
    "fx_target": 4,                 # số biến thể FX cần có (whitelist); ENV: sfx_manifest.variants_env
    "max_tries_per_variant": 3,     # bản sinh trượt kiểm máy → sinh lại tối đa chừng này lần
    "qc_min_rms_db": -50.0,         # im quá → loại
    "qc_clip_ratio": 0.001,         # tỉ lệ mẫu sát 0 dBFS → loại (méo)
    "qc_env_max_swing_db": 14.0,    # ENV: cửa sổ 400 ms to nhất − trung vị > ngưỡng → loại (có tiếng động lớn giữa nền)
    "env_negative_extra": "speech, talking, announcement, music, melody, beeping, alarm, sirens, horn, loud impact, thunder",
}


def settings(cfg: Config) -> dict:
    from .sfxfetch import gen_settings
    return {**GEN_DEFAULTS, **gen_settings(cfg)}


def targets(cfg: Config) -> dict[str, int]:
    """Mã cần sinh → số biến thể đích. ENV: mọi mã env; FX: chỉ mã whitelist."""
    G = settings(cfg)
    n_env = int(cfg.sfx.get("variants_env", 2))
    out = {c: n_env for c, m in cfg.sfx["codes"].items() if m["kind"] == "env"}
    wl = sfxlib.whitelist(cfg)
    out.update({c: int(cfg.sfx["codes"][c].get("variants", G["fx_target"])) for c in wl if c in cfg.sfx["codes"]})
    return out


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
        style = G["env_style"] if meta["kind"] == "env" else G["fx_style"]
        prompt = f"{meta['gen_prompt']}, {style}"
    if meta["kind"] == "env":
        neg = f"{neg}, {G['env_negative_extra']}"
    if meta.get("gen_negative"):
        neg = f"{neg}, {meta['gen_negative']}"
    return prompt, neg, secs


def env_jump(x: np.ndarray, M: dict) -> float:
    """Mức vọt năng lượng lớn nhất của file nền SAU khi xử lý như lúc trộn (lọc, vòng lặp, giữ mức) — cùng thước đo với
    kiểm chuyển cảnh (mix.transition_*). Nền tốt phải dưới mix.transition_max_jump_db ở mọi chỗ."""
    from .mix import energy_jumps, even_out
    from .sfxlib import make_loop
    y = make_loop(x if x.ndim == 2 else np.stack([x, x], axis=1), float(M["env_loop_crossfade_s"]))
    y = even_out(y, -47.0, float(M["env_max_swell_db"]), float(M["env_max_dip_db"]), float(M["env_max_boost_db"]))
    y = np.concatenate([y, y[: A.SR * 2]]).mean(axis=1)            # tính cả chỗ nối vòng
    return energy_jumps(y, A.SR, float(M["transition_window_s"]), 0.05, float(M["transition_span_s"]))


def audit_env(cfg: Config, remove: bool = False) -> list[dict]:
    """Kiểm mọi file ENV trong thư viện bằng env_jump; remove=True xóa file Stable Audio Open trượt (file nguồn khác chỉ báo)."""
    from .mix import settings as mix_settings
    from .util import read_json, write_json
    M = mix_settings(cfg)
    bad = []
    for code, meta in cfg.sfx["codes"].items():
        if meta["kind"] != "env":
            continue
        for f in sfxlib.files(cfg, code):
            x = A.load(f, A.SR, 2, af=f"highpass=f={M['env_highpass_hz']}:poles=2,lowpass=f={M['env_lowpass_hz']}:poles=2")
            j = env_jump(x, M)
            if j <= float(M["transition_max_jump_db"]):
                continue
            src = read_json(f.parent / "sources.json", default={})
            gen = (src.get(f.name) or {}).get("provider") == "stable_audio_open"
            bad.append({"code": code, "file": f.name, "jump_db": round(j, 1), "generated": gen})
            if remove and gen:
                f.unlink()
                src.pop(f.name, None)
                write_json(f.parent / "sources.json", src)
    return bad


def qc(x: np.ndarray, kind: str, G: dict, M: dict | None = None) -> str:
    """'' = đạt; không thì lý do loại."""
    from .mix import window_rms_db
    m = x if x.ndim == 1 else x.mean(axis=1)
    if len(m) < int(0.2 * A.SR):
        return "quá ngắn"
    if A.db(A.rms_active(m, -60)) < float(G["qc_min_rms_db"]):
        return "gần như im lặng"
    if float((np.abs(x) > 0.985).mean()) > float(G["qc_clip_ratio"]):
        return "cắt đỉnh/méo"
    if kind == "env":
        w = window_rms_db(m, 0.4, 0.1)
        if len(w) and float(w.max() - np.median(w)) > float(G["qc_env_max_swing_db"]):
            return f"nền chênh {w.max() - np.median(w):.1f} dB (có tiếng động lớn giữa nền)"
        if M is not None:
            j = env_jump(x, M)
            if j > float(M["transition_max_jump_db"]):
                return f"nền vọt {j:.1f} dB trong {M['transition_span_s']}s (> mix.transition_max_jump_db) — nghe như có gì bật ra"
    return ""


def fill(cfg: Config, codes: list[str] | None = None, *, kinds: tuple[str, ...] = ("env", "fx"), seed: int | None = None,
         dry: bool = False) -> list[dict]:
    """Sinh + nhập cho đủ số biến thể đích. Trả danh sách file đã nhập (mã, file, seed, prompt)."""
    from .comfy import comfy_alive, comfy_free, comfy_run, fill_workflow
    from .mix import settings as mix_settings
    G = settings(cfg)
    rows = [r for r in missing(cfg) if r["kind"] in kinds and (not codes or r["code"] in codes)]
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
                code, kind = r["code"], r["kind"]
                prompt, neg, secs = prompt_for(cfg, code)
                log(f"Sinh {r['need'] - r['have']} biến thể {code} ({secs:.0f}s): {prompt}")
                for _ in range(r["need"] - r["have"]):
                    for attempt in range(int(G["max_tries_per_variant"])):
                        s = rng.randrange(2**31)
                        t0 = time.time()
                        wf = fill_workflow(wf_path, {"PROMPT": prompt, "NEG": neg, "SEED": s, "SECONDS": secs})
                        raw = comfy_run(cfg, wf, tmp / f"{code}_{s}.flac", ("audio",))
                        x = A.load(raw, A.SR, 2 if kind == "env" else 1)
                        why = qc(x, kind, G, mix_settings(cfg))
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
    ap.add_argument("action", choices=["status", "fill", "audit"])
    ap.add_argument("--remove", action="store_true", help="audit: xóa file nền Stable Audio Open trượt kiểm (rồi fill lại)")
    ap.add_argument("--codes", default="", help="chỉ các mã này (phẩy ngăn cách)")
    ap.add_argument("--env", action="store_true", help="chỉ ENV")
    ap.add_argument("--fx", action="store_true", help="chỉ FX")
    ap.add_argument("--seed", type=int)
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args(argv)
    cfg = load()
    kinds = ("env",) if a.env and not a.fx else ("fx",) if a.fx and not a.env else ("env", "fx")
    codes = [c.strip() for c in a.codes.split(",") if c.strip()]
    if a.action == "audit":
        rows = audit_env(cfg, remove=a.remove)
        for r in rows:
            print(f"{r['code']:<20} {r['file']:<28} vọt {r['jump_db']} dB" + ("  (sinh máy" + (", đã xóa)" if a.remove else ")") if r["generated"] else "  (nguồn khác — thay tay)"))
        print(f"{len(rows)} file nền trượt kiểm")
        return
    if a.action == "status":
        rows = missing(cfg)
        for r in rows:
            print(f"{r['code']:<20} {r['kind']}  {r['have']}/{r['need']}")
        print(f"Thiếu {len(rows)} mã")
        return
    fill(cfg, codes, kinds=kinds, seed=a.seed, dry=a.dry)


if __name__ == "__main__":
    main()
