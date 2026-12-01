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
    allowed = sfxlib.whitelist(cfg)       # không âm nền (ENV); chỉ SFX trong config/sfx_whitelist.yaml
    codes = {e.value for e in sc.events if e.kind == "SFX" and e.value in allowed}
    miss = sorted(c for c in codes if c in cfg.sfx["codes"] and not sfxlib.files(cfg, c))
    if miss:
        warns.append(f"Thư viện âm chưa có {len(miss)} mã SFX kịch bản dùng (sẽ bỏ khi trộn): {', '.join(miss)} — `titi sfx fetch <mã>`")
    # ENV (docs/AUDIO.md): mỗi cảnh một nền; [ENV:mã] chỉ được khi rules.env_allowed; mã cảnh chưa có âm → nền dự phòng / không nền
    from .mix import scene_env_codes, settings
    M = settings(cfg)
    if any(e.kind == "ENV" for e in sc.events) and R.get("env_allowed", False) is not True:
        errs.append("Kịch bản có [ENV:…] nhưng rules.env_allowed tắt — bật lại hoặc xóa tag")
    if M.get("env_enabled") and R.get("env_allowed", False):
        n_sc = sum(1 for e in sc.events if e.kind == "SCENE")
        rows = scene_env_codes(cfg, read_text(st.p("script.txt")), n_sc)
        lack = sorted({r["want"] for r in rows if r["code"] != r["want"] and r["want"]})
        if lack:
            fb = sorted({r["code"] for r in rows if r["code"] and r["code"] != r["want"]})
            warns.append(f"Thư viện chưa có nền ENV cho {len(lack)} mã: {', '.join(lack)} — "
                         + (f"dùng nền dự phòng {', '.join(fb)}" if fb else "các cảnh đó không có nền")
                         + " (`python -m titi.sfxgen fill --env`)")
    return errs, warns
