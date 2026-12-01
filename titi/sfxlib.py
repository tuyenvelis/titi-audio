"""Thư viện âm thanh: assets/sfx/fx/<mã>/*.wav theo config/sfx_manifest.yaml (KHÔNG âm nền ENV ở mọi ngữ cảnh).

- `status`: mã nào thiếu biến thể, kèm từ khóa để đi tìm.
- `import_files`: chuẩn hóa file mới (lọc trầm, cắt lặng, độ dài, mức âm) vào đúng mã.
- `import_legacy`: lấy lại tiếng dùng được từ thư viện edit-bds (sfx/catalog.json) theo trường `legacy`.
- `Picker`: chọn biến thể xoay vòng TẤT ĐỊNH theo truyện (thứ tự trộn theo mã truyện + mã âm), không lặp một file quá
  `rules.sfx_max_repeat_per_story` lần/truyện.
"""
from __future__ import annotations

import json
import shutil
from functools import lru_cache
from pathlib import Path

import numpy as np

from . import audio as A
from .config import Config
from .util import ROOT, TitiError, ffmpeg, log, read_json, read_yaml, seeded, write_json

# Mức trung bình mục tiêu (dB, đo trên phần có tiếng) và độ dài tối đa theo nhóm. Mức tương đối so với giọng
# được chỉnh tiếp lúc trộn (pipeline.yaml mix.*), ở đây chỉ đưa các file cùng nhóm về cùng mặt bằng.
CLASS = {
    "impact": {"rms": -18, "max": 3.0},
    "accent": {"rms": -20, "max": 4.0},
    "transition": {"rms": -22, "max": 6.0},
    "ui": {"rms": -22, "max": 2.0},
}
EXTS = {".wav", ".mp3", ".flac", ".ogg", ".aif", ".aiff", ".m4a"}


WHITELIST = ROOT / "config" / "sfx_whitelist.yaml"


@lru_cache(maxsize=4)
def _whitelist_file(path: str) -> dict:
    return read_yaml(Path(path)) if Path(path).exists() else {}


def whitelist(cfg: Config | None = None) -> dict[str, dict]:
    """SFX được phép trộn: {mã: {desc, max_s, gain_db}} từ config/sfx_whitelist.yaml (docs/SFX.md).
    cfg.sfx["whitelist"] (nếu có) ghi đè đường dẫn file — dùng cho test."""
    p = (cfg.sfx.get("whitelist_file") if cfg is not None else None) or WHITELIST
    raw = _whitelist_file(str(p)).get("allowed") or {}
    return {str(k): dict(v or {}) for k, v in raw.items()}


def banned(cfg: Config | None = None) -> dict[str, str]:
    """SFX bị bỏ kèm lý do (lint dùng để báo)."""
    p = (cfg.sfx.get("whitelist_file") if cfg is not None else None) or WHITELIST
    return {str(k): str(v) for k, v in (_whitelist_file(str(p)).get("banned") or {}).items()}


def code_dir(cfg: Config, code: str) -> Path:
    meta = cfg.sfx["codes"].get(code)
    if not meta:
        raise TitiError(f"Mã âm '{code}' không có trong sfx_manifest.yaml")
    return cfg.sfx_root / meta["kind"] / code


def files(cfg: Config, code: str) -> list[Path]:
    d = code_dir(cfg, code)
    return sorted(p for p in d.glob("*.wav")) if d.exists() else []


def status(cfg: Config) -> list[dict]:
    need = int(cfg.sfx.get("variants_default", 4))
    rows = []
    for code, meta in cfg.sfx["codes"].items():
        n = len(files(cfg, code))
        rows.append({"code": code, "kind": meta["kind"], "have": n, "need": meta.get("variants", need),
                     "desc": meta.get("desc", ""), "keywords": meta.get("keywords", [])})
    return rows


def _normalize(src: Path, dst: Path, klass: str) -> dict:
    c = CLASS[klass]
    ch = 1
    tmp = dst.with_suffix(".tmp.wav")
    ffmpeg("-i", str(src), "-af", "highpass=f=40", "-ac", str(ch), "-ar", str(A.SR), "-c:a", "pcm_f32le", str(tmp))
    x = A.load(tmp, A.SR, ch)
    tmp.unlink(missing_ok=True)
    x = A.trim(x, -50, 0.01)
    if len(x) == 0:
        raise TitiError(f"{src.name}: toàn khoảng lặng")
    if c["max"] and len(x) > c["max"] * A.SR:
        x = A.fade(x[: int(c["max"] * A.SR)], 0, 0.25)
    g = A.gain(c["rms"]) / max(A.rms_active(x, -60), 1e-6)
    x = x * g
    peak = float(np.abs(x).max())
    if peak > 0.89:  # chặn đỉnh -1 dBFS
        x = x * (0.89 / peak)
    A.save_wav(dst, A.fade(x, 0.005, 0.02))
    return {"duration": round(len(x) / A.SR, 3)}


def import_files(cfg: Config, code: str, srcs: list[Path], source_note: str | list[str] = "", *,
                 metas: list[dict] | None = None) -> int:
    """Chuẩn hóa + nhập file vào thư viện. source_note: một chuỗi chung hoặc danh sách theo từng file;
    metas: thông tin nguồn từng file (provider, url, license, license_url, creator…) ghi vào sources.json."""
    meta = cfg.sfx["codes"].get(code) or {}
    if not meta:
        raise TitiError(f"Mã '{code}' không có trong manifest")
    d = code_dir(cfg, code)
    d.mkdir(parents=True, exist_ok=True)
    cat = read_json(d / "sources.json", default={})
    slot = len(files(cfg, code))   # số thứ tự tên file kế tiếp (bỏ qua tên đã có)
    k = 0                          # số file đã nhập
    for i, s in enumerate(srcs):
        s = Path(s)
        if s.suffix.lower() not in EXTS:
            continue
        slot += 1
        while (d / f"{code}_{slot:02d}.wav").exists():
            slot += 1
        name = f"{code}_{slot:02d}.wav"
        info = _normalize(s, d / name, meta.get("class", "accent"))
        note = source_note[i] if isinstance(source_note, list) else source_note
        extra = {k2: v for k2, v in ((metas or [])[i] if metas and i < len(metas) else {}).items() if v not in (None, "")}
        cat[name] = {"from": s.name, "source": note, **extra, **info}
        k += 1
        log(f"  + {code}/{name} ← {s.name} ({info['duration']}s)")
    write_json(d / "sources.json", cat)
    return k


def import_legacy(cfg: Config, legacy_dir: Path) -> int:
    """legacy_dir = thư mục sfx/ của repo edit-bds (có catalog.json)."""
    cat = read_json(Path(legacy_dir) / "catalog.json")
    by_base: dict[str, list[str]] = {}
    for key, e in cat.items():
        by_base.setdefault(e.get("base", key), []).append(e["file"])
    total = 0
    for code, meta in cfg.sfx["codes"].items():
        srcs = [Path(legacy_dir) / f for b in meta.get("legacy", []) for f in sorted(by_base.get(b, []))]
        have = {v.get("from") for v in read_json(code_dir(cfg, code) / "sources.json", default={}).values()}
        srcs = [s for s in srcs if s.name not in have and s.exists()]
        if srcs:
            total += import_files(cfg, code, srcs, "edit-bds (gói Motion Design SFX, thương mại — giữ private)")
    log(f"✔ nhập {total} file từ thư viện cũ")
    return total


def max_repeat(cfg: Config) -> int:
    """Một file FX được dùng tối đa chừng này lần mỗi truyện (rules.sfx_max_repeat_per_story; 0 = không giới hạn)."""
    return int((cfg.pipeline.get("rules") or {}).get("sfx_max_repeat_per_story", 0) or 0)


class Picker:
    """Chọn biến thể xoay vòng TẤT ĐỊNH theo truyện.

    - Thứ tự mỗi mã = trộn danh sách file theo (mã truyện, mã âm): chạy lại cùng truyện → cùng lựa chọn.
    - Lần thứ k dùng mã → file thứ k mod n: dùng hết mọi biến thể mới lặp, không bao giờ lặp liền file vừa dùng (n ≥ 2).
    - Một file không quá `rules.sfx_max_repeat_per_story` lần/truyện → vượt thì `pick` trả None (mix bỏ SFX, ghi lý do).
    - Lần đầu của mã: né file mà truyện LIỀN TRƯỚC (mã truyện nhỏ hơn gần nhất trong usage_log) dùng đầu tiên.
    """

    def __init__(self, cfg: Config, story_id: str):
        self.cfg, self.story = cfg, story_id
        self.log_path = cfg.sfx_root / "usage_log.json"
        self.usage = read_json(self.log_path, default={"stories": {}})
        self.used: dict[str, list[str]] = {}
        self.cap = max_repeat(cfg)
        self._orders: dict[str, list[Path]] = {}

    def _previous_story(self) -> dict:
        keys = [k for k in self.usage.get("stories", {}) if k < self.story]
        return self.usage["stories"][sorted(keys)[-1]] if keys else {}

    def order(self, code: str) -> list[Path]:
        if code not in self._orders:
            fs = files(self.cfg, code)
            if not fs:
                raise TitiError(f"Thư viện chưa có âm cho mã '{code}' — chạy `titi sfx status` để xem cần tìm gì")
            fs = list(fs)
            seeded("sfx", self.story, code).shuffle(fs)
            prev_first = self._previous_story().get("first", {}).get(code)
            if len(fs) > 1 and fs[0].name == prev_first:
                fs = fs[1:] + fs[:1]
            self._orders[code] = fs
        return self._orders[code]

    def pick(self, code: str) -> Path | None:
        fs = self.order(code)
        used = self.used.setdefault(code, [])
        f = fs[len(used) % len(fs)]
        if self.cap and used.count(f.name) >= self.cap:
            return None
        used.append(f.name)
        return f

    def save(self) -> None:
        stories = self.usage.setdefault("stories", {})
        rec = stories.setdefault(self.story, {})
        rec["first"] = {c: v[0] for c, v in self.used.items() if v}
        rec["all"] = self.used
        write_json(self.log_path, self.usage)
