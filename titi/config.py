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
    characters: dict
    sfx: dict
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

    @property
    def sfx_root(self) -> Path:
        return self.path("sfx")

    @property
    def visual_root(self) -> Path:
        return self.path("visual")

    # ---- tra cứu ----
    @property
    def env_codes(self) -> list[str]:
        return [k for k, v in self.sfx["codes"].items() if v["kind"] == "env"]

    @property
    def fx_codes(self) -> list[str]:
        return [k for k, v in self.sfx["codes"].items() if v["kind"] == "fx"]

    @property
    def scene_codes(self) -> list[str]:
        return list(self.scenes["scenes"].keys())

    @property
    def emotions(self) -> list[str]:
        return list(self.voices["emotions"])

    @property
    def voice_slots(self) -> list[str]:
        return list(self.voices["slots"].keys())

    @property
    def archetypes(self) -> list[str]:
        return list(self.characters["archetypes"].keys())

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
    if hf:  # model VieNeu/Whisper tải về trong repo thay vì ~/.cache (ổ C:)
        hp = Path(os.path.expandvars(os.path.expanduser(hf)))
        os.environ.setdefault("HF_HOME", str(hp if hp.is_absolute() else ROOT / hp))
        os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
    banned = [nfc(x.strip()) for x in (c / "banned_phrases.txt").read_text(encoding="utf-8").splitlines() if x.strip() and not x.startswith("#")]
    return Config(
        channel=read_yaml(c / "channel.yaml"),
        pipeline=pipeline,
        voices=read_yaml(c / "voices.yaml"),
        scenes=read_yaml(c / "scenes.yaml"),
        characters=read_yaml(c / "characters.yaml"),
        sfx=read_yaml(c / "sfx_manifest.yaml"),
        lexicon=read_yaml(c / "lexicon.yaml"),
        banned=banned,
    )


def _merge(a: dict, b: dict) -> None:
    for k, v in b.items():
        if isinstance(v, dict) and isinstance(a.get(k), dict):
            _merge(a[k], v)
        else:
            a[k] = v
