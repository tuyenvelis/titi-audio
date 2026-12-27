"""Nạp cấu hình từ config/*.yaml (một lần mỗi tiến trình)."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

from .util import ROOT, TitiError, nfc, read_yaml


@dataclass
class Config:
    channel: dict
    pipeline: dict
    voices: dict
    scenes: dict
    lexicon: dict
    banned: list[str] = field(default_factory=list)

    # ---- đường dẫn ----
    def path(self, key: str) -> Path:
        p = self.pipeline["paths"][key]
        p = Path(os.path.expandvars(os.path.expanduser(p)))
        return p if p.is_absolute() else ROOT / p

    @property
    def stories(self) -> Path:
        return self.path("stories")

    # ---- tra cứu ----
    @property
    def scene_codes(self) -> list[str]:
        return list(self.scenes["scenes"].keys())

    @property
    def emotions(self) -> list[str]:
        return list(self.voices["emotions"])

    def get(self, dotted: str, default: Any = None) -> Any:
        cur: Any = self.pipeline
        for k in dotted.split("."):
            if not isinstance(cur, dict) or k not in cur:
                return default
            cur = cur[k]
        return cur


@lru_cache(maxsize=1)
def load() -> Config:
    c = ROOT / "config"
    if not (c / "pipeline.yaml").exists():
        raise TitiError("Thiếu config/pipeline.yaml")
    local = c / "pipeline.local.yaml"  # ghi đè theo máy (không commit)
    pipeline = read_yaml(c / "pipeline.yaml")
    if local.exists():
        _merge(pipeline, read_yaml(local))
    hf = (pipeline.get("paths") or {}).get("hf_home")
    if hf:  # model Whisper (HF) tải về trong repo thay vì ~/.cache (ổ C:)
        hp = Path(os.path.expandvars(os.path.expanduser(hf)))
        os.environ.setdefault("HF_HOME", str(hp if hp.is_absolute() else ROOT / hp))
        os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
    tmp = (pipeline.get("paths") or {}).get("tmp")
    if tmp:  # chủ kênh 27/12/2026: mọi thứ của quy trình nằm trong titi-audio — tạm của titi + tiến trình con ở .cache/tmp
        tp = Path(os.path.expandvars(os.path.expanduser(tmp)))
        tp = tp if tp.is_absolute() else ROOT / tp
        tp.mkdir(parents=True, exist_ok=True)
        os.environ["TEMP"] = os.environ["TMP"] = os.environ["TMPDIR"] = str(tp)
        import tempfile
        tempfile.tempdir = str(tp)
    banned = [nfc(x.strip()) for x in (c / "banned_phrases.txt").read_text(encoding="utf-8").splitlines() if x.strip() and not x.startswith("#")]
    return Config(
        channel=read_yaml(c / "channel.yaml"),
        pipeline=pipeline,
        voices=read_yaml(c / "voices.yaml"),
        scenes=read_yaml(c / "scenes.yaml"),
        lexicon=read_yaml(c / "lexicon.yaml"),
        banned=banned,
    )


def _merge(a: dict, b: dict) -> None:
    for k, v in b.items():
        if isinstance(v, dict) and isinstance(a.get(k), dict):
            _merge(a[k], v)
        else:
            a[k] = v
