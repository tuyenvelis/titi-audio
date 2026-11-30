"""Kiểm tra trước khi `titi run` chạy các bước dài (voice → qa): thiếu gì thì báo ngay từ đầu, không chết giữa chừng."""
from __future__ import annotations

import shutil

from .config import Config
from .project import Story
from .script import parse
from .util import read_text


def check(cfg: Config, st: Story) -> tuple[list[str], list[str]]:
    """Trả (lỗi chặn, cảnh báo)."""
    from . import sfxlib
    from .comfy import comfy_alive, comfy_free
    errs: list[str] = []
    warns: list[str] = []
    R = cfg.pipeline.get("rules", {})
    free_gb = shutil.disk_usage(cfg.stories if cfg.stories.exists() else cfg.path("cache").parent).free / 1e9
    need = float(R.get("min_free_gb", 10))
    if free_gb < need:
        errs.append(f"Ổ đĩa chỉ còn {free_gb:.1f} GB (cần ≥ {need:.0f} GB) — dọn .cache/scenes hoặc stories cũ")
    if cfg.pipeline["tts"]["engine"] != "dummy" and comfy_free(cfg):
        warns.append("ComfyUI đang chạy — đã bảo nhả VRAM trước bước giọng")
    elif not st.done("thumb") and not comfy_alive(cfg):
        warns.append("ComfyUI không chạy — thumbnail sẽ dùng nền trơn (chạy start_comfy.bat rồi `titi thumb` lại nếu cần)")
    sc = parse(read_text(st.p("script.txt")))
    codes = {e.value for e in sc.events if e.kind in ("SFX", "ENV")}
    scenes = {e.value for e in sc.events if e.kind == "SCENE"}
    codes |= {cfg.scenes["scenes"][s]["env"] for s in scenes if s in cfg.scenes["scenes"]}
    miss = sorted(c for c in codes if c in cfg.sfx["codes"] and not sfxlib.files(cfg, c))
    if miss:
        errs.append(f"Thư viện âm thiếu {len(miss)} mã kịch bản dùng: {', '.join(miss)} — `titi sfx fetch <mã>` / `titi sfx gen <mã>`")
    return errs, warns
