"""Tự tìm âm CC0 cho thư viện SFX/ENV, đưa vào hàng chờ duyệt (assets/sfx/_inbox/<mã>/), người nghe rồi chọn.

    titi sfx fetch <mã|all> [-n 8]   tìm theo keywords trong config/sfx_manifest.yaml qua soundfetch
                                     (Openverse + Freesound + Internet Archive cho ENV), CHỈ CC0, lọc độ dài, tải về _inbox
    titi sfx review <mã>             ghép ứng viên thành 1 file nghe thử, giọng VieNeu đọc số thứ tự trước mỗi ứng viên
    titi sfx accept <mã> 1,3,5       nhập ứng viên đã chọn qua sfxlib.import_files (ghi nguồn + giấy phép vào sources.json)

_inbox/<mã>/manifest.json: [{n, file, status: new|accepted|rejected, provider, provider_id, title, url, download_url,
license, license_url, creator, duration, keyword, gen?}]. `titi sfx gen` (Stable Audio Open) cũng đổ vào đây.
"""
from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

import numpy as np

from . import audio as A
from .config import Config
from .sfxlib import code_dir, import_files
from .util import TitiError, env_value, log, read_json, write_json

CC0_RX = re.compile(r"(^|[^a-z])cc0([^a-z]|$)|publicdomain/zero|creative ?commons ?0|creative commons zero", re.I)


# ---------------- cấu hình / đường dẫn ----------------
def settings(cfg: Config) -> dict:
    d = {"env_min_s": 30, "fx_max_s": 6, "fx_min_s": 0.2, "max_file_mb": 200, "per_keyword": 6, "providers_env": ["openverse", "freesound", "archive"],
         "providers_fx": ["openverse", "freesound"], "rate_delay_s": 0.6, "review_clip_env_s": 12, "review_clip_fx_s": 6}
    d.update(cfg.pipeline.get("sfx_fetch") or {})
    return d


def inbox(cfg: Config, code: str) -> Path:
    if code not in cfg.sfx["codes"]:
        raise TitiError(f"Mã âm '{code}' không có trong sfx_manifest.yaml")
    return cfg.sfx_root / "_inbox" / code


def load_manifest(cfg: Config, code: str) -> list[dict]:
    return read_json(inbox(cfg, code) / "manifest.json", default=[]) or []


def save_manifest(cfg: Config, code: str, items: list[dict]) -> None:
    write_json(inbox(cfg, code) / "manifest.json", items)


# ---------------- chuẩn hóa + lọc (thuần, có test) ----------------
def candidate(ref, keyword: str = "") -> dict:
    """SoundRef của soundfetch → bản ghi phẳng: giấy phép, tác giả, độ dài (None nếu nguồn không cho biết)."""
    md = dict(getattr(ref, "metadata", None) or {})
    lic = str(md.get("license") or "")
    lic_url = str(md.get("license_url") or md.get("licenseurl") or (lic if lic.startswith("http") else ""))
    if ref.provider == "openverse" and lic and not lic.startswith("http"):
        lic = f"cc {md.get('license_version') or ''}".strip() if lic.lower() != "cc0" else "cc0"
    dur = None
    if md.get("duration_ms") is not None:
        dur = float(md["duration_ms"]) / 1000
    elif md.get("duration") is not None:
        try:
            dur = float(md["duration"])
        except (TypeError, ValueError):
            dur = None
    size = md.get("filesize")   # item_size của Internet Archive là cả bộ sưu tập, không phải file → không dùng
    return {"provider": ref.provider, "provider_id": str(ref.provider_id), "title": md.get("title") or ref.name,
            "url": ref.url or md.get("foreign_landing_url") or "", "download_url": ref.download_url or "",
            "license": lic or ("cc0" if CC0_RX.search(lic_url) else ""), "license_url": lic_url,
            "creator": md.get("creator") or md.get("username") or md.get("uploader") or "",
            "duration": round(dur, 2) if dur is not None else None, "size_mb": round(float(size) / 1e6, 1) if size else None,
            "format": ref.file_format or "", "keyword": keyword}


def is_cc0(c: dict) -> bool:
    return bool(CC0_RX.search(f"{c.get('license', '')} {c.get('license_url', '')}"))


def duration_ok(kind: str, dur: float | None, S: dict) -> bool:
    """None = chưa biết (Internet Archive) → để đo sau khi tải."""
    if dur is None:
        return True
    return dur >= S["env_min_s"] if kind == "env" else S["fx_min_s"] <= dur <= S["fx_max_s"]


def filter_candidates(cands: list[dict], kind: str, S: dict, seen: set[str]) -> tuple[list[dict], dict]:
    """Giữ CC0 + đúng độ dài + không quá nặng + chưa có (theo url). Trả (giữ lại, đếm lý do loại)."""
    keep, why = [], {"not_cc0": 0, "duration": 0, "too_big": 0, "dup": 0}
    for c in cands:
        key = c.get("url") or c.get("download_url")
        if not key or key in seen:
            why["dup"] += 1
            continue
        if not is_cc0(c):
            why["not_cc0"] += 1
            continue
        if not duration_ok(kind, c.get("duration"), S):
            why["duration"] += 1
            continue
        if c.get("size_mb") and c["size_mb"] > S["max_file_mb"]:
            why["too_big"] += 1
            continue
        seen.add(key)
        keep.append(c)
    return keep, why


def seen_urls(cfg: Config, code: str) -> set[str]:
    """URL đã có trong hàng chờ hoặc đã nhập vào thư viện → không tải lại."""
    s = {x.get("url") or x.get("download_url") for x in load_manifest(cfg, code)}
    for v in (read_json(code_dir(cfg, code) / "sources.json", default={}) or {}).values():
        if v.get("url"):
            s.add(v["url"])
    return {x for x in s if x}


# ---------------- fetch ----------------
def _providers(cfg: Config) -> dict:
    from soundfetch.providers.freesound.provider import FreesoundProvider
    key = env_value("FREESOUND_API_KEY")
    return {"freesound": FreesoundProvider(api_key=key)} if key else {}


def fetch(cfg: Config, code: str, n: int = 8) -> list[dict]:
    try:
        import soundfetch
    except ImportError:
        raise TitiError("Chưa cài soundfetch (xem docs/SFX.md)") from None
    S = settings(cfg)
    meta = cfg.sfx["codes"][code] if code in cfg.sfx["codes"] else None
    if not meta:
        raise TitiError(f"Mã âm '{code}' không có trong sfx_manifest.yaml")
    kind = meta["kind"]
    d = inbox(cfg, code)
    d.mkdir(parents=True, exist_ok=True)
    provs = _providers(cfg)
    names = [p for p in S["providers_env" if kind == "env" else "providers_fx"] if p != "freesound" or "freesound" in provs]
    if "freesound" not in provs:
        log("  (không có FREESOUND_API_KEY trong .env → bỏ Freesound)")
    seen = seen_urls(cfg, code)
    pool: list[dict] = []
    stats: dict = {}
    for kw in meta.get("keywords", []):
        for prov in names:
            kw_args: dict = {"license": "cc0", "max_results": int(S["per_keyword"])}
            if prov == "freesound":
                kw_args["duration"] = f"[{S['env_min_s']} TO *]" if kind == "env" else f"[{S['fx_min_s']} TO {S['fx_max_s']}]"
            try:
                refs = soundfetch.search(kw, provider=prov, providers=provs or None, **kw_args)
            except Exception as e:  # noqa: BLE001
                log(f"  ⚠ {prov} '{kw}': {str(e)[:120]}")
                continue
            pairs = [(candidate(r, kw), r) for r in refs]
            ref_of = {id(c): r for c, r in pairs}
            keep, why = filter_candidates([c for c, _ in pairs], kind, S, seen)
            for k, v in why.items():
                stats[k] = stats.get(k, 0) + v
            pool += [(c, ref_of[id(c)]) for c in keep]
            log(f"  {prov:<9} '{kw}': {len(refs)} kết quả → giữ {len(keep)}")
    pool = _interleave(pool)
    items = load_manifest(cfg, code)
    nxt = max([x["n"] for x in items], default=0) + 1
    got = 0
    tmp = d / "_dl"
    for c, ref in pool:
        if got >= n:
            break
        try:
            res = soundfetch.download([ref], dest_dir=tmp, providers=provs or None, rate_delay=float(S["rate_delay_s"]))[0]
        except Exception as e:  # noqa: BLE001
            log(f"  ⚠ tải lỗi {c['title'][:40]}: {str(e)[:100]}")
            continue
        if res.status not in ("downloaded", "skipped") or not Path(res.local_path).exists():
            log(f"  ⚠ tải lỗi {c['title'][:40]}: {res.error}")
            continue
        src = Path(res.local_path)
        dur = probe_duration(src)
        if not dur or not duration_ok(kind, dur, S):
            log(f"  ✘ loại {c['title'][:40]} ({dur or 0:.1f}s)")
            src.unlink(missing_ok=True)
            continue
        f = d / f"cand_{nxt:02d}{src.suffix.lower()}"
        shutil.move(str(src), f)
        items.append({"n": nxt, "file": f.name, "status": "new", **c, "duration": round(dur, 2)})
        log(f"  + {nxt:>2}. {c['provider']:<9} {dur:6.1f}s  {c['title'][:60]}")
        nxt += 1
        got += 1
        save_manifest(cfg, code, items)
    shutil.rmtree(tmp, ignore_errors=True)
    log(f"✔ {code}: thêm {got} ứng viên vào {d} (loại: {stats}) → `titi sfx review {code}`")
    return items


def _interleave(pool: list) -> list:
    """Xen kẽ theo nguồn để n ứng viên không đến cùng một nơi."""
    by: dict[str, list] = {}
    for x in pool:
        by.setdefault(x[0]["provider"], []).append(x)
    out = []
    while any(by.values()):
        for k in list(by):
            if by[k]:
                out.append(by[k].pop(0))
    return out


def probe_duration(p: Path) -> float:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)], capture_output=True, text=True)
    try:
        return float(r.stdout.strip())
    except ValueError:
        return 0.0


# ---------------- review / accept ----------------
def parse_selection(sel: str, valid: set[int]) -> list[int]:
    """'1,3,5' / '1-4,7' → [1,3,5]; số không có trong hàng chờ → lỗi."""
    out: list[int] = []
    for part in re.split(r"[,\s]+", sel.strip()):
        if not part:
            continue
        m = re.fullmatch(r"(\d+)-(\d+)", part)
        nums = range(int(m.group(1)), int(m.group(2)) + 1) if m else [int(part)] if part.isdigit() else None
        if nums is None:
            raise TitiError(f"Không hiểu '{part}' (dùng dạng 1,3,5 hoặc 2-4)")
        out += [x for x in nums if x not in out]
    bad = [x for x in out if x not in valid]
    if bad:
        raise TitiError(f"Không có ứng viên số {bad} (đang có: {sorted(valid)})")
    return out


def review(cfg: Config, code: str) -> Path:
    """Một file nghe thử: "Số 1" (giọng dẫn VieNeu) → ứng viên 1 (cắt ≤ review_clip_*) → "Số 2" → …"""
    from .textnorm import read_int
    from .tts import VoiceMap, _post, make_engine
    S = settings(cfg)
    items = [x for x in load_manifest(cfg, code) if x.get("status") == "new" and (inbox(cfg, code) / x["file"]).exists()]
    if not items:
        raise TitiError(f"Hàng chờ {code} trống — chạy `titi sfx fetch {code}` trước")
    kind = cfg.sfx["codes"][code]["kind"]
    clip = float(S["review_clip_env_s" if kind == "env" else "review_clip_fx_s"])
    cache = cfg.path("cache") / "sfx_review"
    eng = make_engine(cfg)
    v = VoiceMap(cfg, {}, []).narrator()
    eng.register(v)
    parts = []
    for x in items:
        num = cache / f"so_{x['n']}_{cfg.pipeline['tts']['engine']}.wav"
        if not num.exists():
            _post(cfg, eng.infer_batch([f"Số {read_int(x['n'])}."], v)[0], eng.sample_rate, v, num)
        a = A.load(inbox(cfg, code) / x["file"])[: int(clip * A.SR)]
        a = A.fade(a, 0.02, min(0.5, len(a) / A.SR / 4)) * (A.gain(-20) / max(A.rms_active(a), 1e-6))
        parts += [A.load(num), np.zeros(int(0.35 * A.SR), np.float32), np.clip(a, -0.95, 0.95).astype(np.float32),
                  np.zeros(int(0.9 * A.SR), np.float32)]
    out = inbox(cfg, code) / "review.wav"
    A.save_wav(out, np.concatenate(parts))
    for x in items:
        log(f"  {x['n']:>2}. {x['duration']:6.1f}s  {x['provider']:<9} {x.get('license', ''):<5} {x['title'][:60]}")
    log(f"✔ nghe {out}  → chọn: `titi sfx accept {code} 1,3,5`")
    return out


def accept(cfg: Config, code: str, sel: str) -> int:
    items = load_manifest(cfg, code)
    new = {x["n"]: x for x in items if x.get("status") == "new"}
    pick = parse_selection(sel, set(new))
    d = inbox(cfg, code)
    srcs = [d / new[k]["file"] for k in pick]
    metas = [{k: new[n].get(k) for k in ("provider", "provider_id", "title", "url", "license", "license_url", "creator", "keyword", "gen")}
             for n in pick]
    notes = [f"{m['provider']} {m.get('license') or ''} — {m.get('title') or ''} — {m.get('url') or ''}" for m in metas]
    k = import_files(cfg, code, srcs, notes, metas=metas)
    for n in pick:
        new[n]["status"] = "accepted"
        (d / new[n]["file"]).unlink(missing_ok=True)
    save_manifest(cfg, code, items)
    log(f"✔ nhập {k} file vào {code}")
    return k


def reject_rest(cfg: Config, code: str) -> int:
    """Bỏ các ứng viên chưa chọn (xóa file, giữ dòng manifest để không tải lại)."""
    items = load_manifest(cfg, code)
    n = 0
    for x in items:
        if x.get("status") == "new":
            (inbox(cfg, code) / x["file"]).unlink(missing_ok=True)
            x["status"] = "rejected"
            n += 1
    save_manifest(cfg, code, items)
    return n


# ---------------- gen: Stable Audio Open qua ComfyUI ----------------
def gen_prompt(cfg: Config, code: str) -> tuple[str, str, float]:
    """Prompt tiếng Anh từ keywords (+ desc) của manifest → (prompt, negative, giây). Stable Audio Open chỉ hiểu tiếng Anh."""
    G = gen_settings(cfg)
    meta = cfg.sfx["codes"][code]
    kws = [k.strip() for k in meta.get("keywords", []) if k.strip()]
    if not kws:
        raise TitiError(f"Mã {code} không có keywords tiếng Anh trong sfx_manifest.yaml")
    kind = meta["kind"]
    style = G["env_style"] if kind == "env" else G["fx_style"]
    prompt = f"{kws[0]}, {', '.join(kws[1:3])}, {style}".replace(", ,", ",").strip(", ")
    secs = float(meta.get("gen_seconds") or (G["env_seconds"] if kind == "env" else G["fx_seconds"]))
    return prompt, G["negative"], min(secs, 47.0)


def gen_settings(cfg: Config) -> dict:
    d = {"workflow": "config/comfy_audio_workflow.json", "env_seconds": 45, "fx_seconds": 4,
         "env_style": "ambient field recording, continuous background ambience, realistic, stereo, high quality",
         "fx_style": "single isolated sound effect, close mic, clean, realistic, high quality",
         "negative": "music, melody, speech, voice, singing, low quality, distortion, noise, clipping"}
    d.update(cfg.pipeline.get("sfx_gen") or {})
    return d


def gen(cfg: Config, code: str, n: int = 4, seed: int | None = None) -> list[dict]:
    """Sinh n biến thể bằng Stable Audio Open (ComfyUI) vào _inbox/<mã>/ để duyệt như ứng viên tải về."""
    import random
    from .comfy import comfy_free
    from .util import ROOT
    G = gen_settings(cfg)
    wf_path = Path(G["workflow"])
    wf_path = wf_path if wf_path.is_absolute() else ROOT / wf_path
    from .sfxgen import prompt_for
    prompt, neg, secs = prompt_for(cfg, code)   # gen_prompt riêng của mã (manifest) nếu có
    d = inbox(cfg, code)
    d.mkdir(parents=True, exist_ok=True)
    items = load_manifest(cfg, code)
    nxt = max([x["n"] for x in items], default=0) + 1
    rng = random.Random(seed)
    log(f"Sinh {n} biến thể {code} ({secs:.0f}s): {prompt}")
    from .util import gpu_lock
    with gpu_lock(cfg, "sfx gen"):   # GPU 6 GB: một việc nặng mỗi lúc (giọng / ảnh / âm)
        _gen_loop(cfg, code, n, rng, wf_path, prompt, neg, secs, d, items, nxt)
    comfy_free(cfg)
    log(f"✔ {code}: {n} bản sinh trong {d} → `titi sfx review {code}`")
    return items


def _gen_loop(cfg: Config, code: str, n: int, rng, wf_path: Path, prompt: str, neg: str, secs: float, d: Path,
              items: list[dict], nxt: int) -> None:
    import time
    from .comfy import comfy_run, fill_workflow
    for i in range(n):
        s = rng.randrange(2**31)
        t = time.time()
        wf = fill_workflow(wf_path, {"PROMPT": prompt, "NEG": neg, "SEED": s, "SECONDS": secs})
        raw = comfy_run(cfg, wf, d / f"_gen_{nxt:02d}.flac", ("audio",))
        f = d / f"cand_{nxt:02d}.flac"
        raw.replace(f)
        dur = probe_duration(f)
        items.append({"n": nxt, "file": f.name, "status": "new", "provider": "stable_audio_open", "provider_id": f"seed{s}",
                      "title": prompt[:80], "url": "", "download_url": "", "license": "output (Stability AI Community License)",
                      "license_url": "https://stability.ai/community-license-agreement", "creator": "Stable Audio Open 1.0 (máy)",
                      "duration": round(dur, 2), "keyword": prompt, "gen": {"seed": s, "seconds": secs, "negative": neg}})
        save_manifest(cfg, code, items)
        log(f"  + {nxt:>2}. {dur:5.1f}s  seed {s}  ({time.time() - t:.0f} s)")
        nxt += 1
