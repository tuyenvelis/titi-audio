"""Thumbnail 1280×720: 3 phương án chữ trên MỘT ảnh nền sinh từ `thumbnail_scene` (R3, tiếng Anh) của chính truyện.

Ảnh nền: Z-Image Turbo Q5 (`thumb.workflow`, CFG 1) — lỗi (thiếu model/ComfyUI-GGUF…) thì dự phòng RealVisXL (`thumb.fallback_workflow`,
CFG ~1,5, negative có tác dụng). Prompt = chất liệu + thumbnail_scene + tuổi/ngoại hình ngắn của nhân vật được nhắc (bible) + người
Việt + 2 mỏ neo Việt Nam của cảnh cao trào (scenes.yaml → vn_anchors) + bố cục chừa chỗ chữ; negative chung config/vn_guard.yaml.
Xong thì /free (nhả VRAM). ComfyUI không chạy / --no-comfy → nền tối trơn. KHÔNG tự duyệt ảnh bằng LLM: chủ kênh chọn ở DUYỆT 2.
Chữ 3–6 từ chia 2–3 dòng, chữ cuối màu nhấn; phương án 2 chữ bên trái dùng ảnh lật ngang. Render bằng HyperFrames (thumb.html).
"""
from __future__ import annotations

import re
from pathlib import Path

from .config import Config
from .project import Story
from .util import ROOT, TitiError, ffmpeg, gpu_lock, log, read_json, sha1
from .visual import _render_one
from .vnguard import age_hint, guard, negative_prompt, scrub_en, style_text, vn_anchors, vn_text

COMPOSITION = ("dramatic thumbnail composition, strong facial emotion, main subject on the left third, "
               "empty dark negative space on the right side")
_DEFAULT = {"workflow": "config/comfy_workflow_zimage.json", "cfg": 1.0, "base_pixels": 1536 * 864, "mult": 16,
            "fallback_workflow": "config/comfy_workflow_realvis.json", "fallback_cfg": 1.5, "fallback_base_pixels": 1024 * 1024,
            "fallback_mult": 64, "size": [1344, 768], "negative_extra": ""}


def settings(cfg: Config) -> dict:
    return {**_DEFAULT, **(cfg.pipeline.get("thumb") or {})}


def split_lines(text: str) -> list[str]:
    w = text.split()
    if len(w) <= 3:
        return [" ".join(w)]
    if len(w) <= 5:
        k = (len(w) + 1) // 2
        return [" ".join(w[:k]), " ".join(w[k:])]
    return [" ".join(w[:2]), " ".join(w[2:4]), " ".join(w[4:])]


def mentioned(b: dict, text: str, limit: int = 2) -> list[dict]:
    """Nhân vật bible được nhắc trong thumbnail_scene (key, key bỏ "_", tên gọi cuối); tối đa `limit`."""
    low = (text or "").lower()
    out = []
    for c in b.get("characters", []) or []:
        if not isinstance(c, dict) or not c.get("key"):
            continue
        names = {c["key"].lower(), c["key"].replace("_", " ").lower(), str(c.get("name") or "").split()[-1:][0].lower() if c.get("name") else ""}
        if any(n and re.search(rf"(?<!\w){re.escape(n)}(?!\w)", low) for n in names):
            out.append(c)
    return out[:limit]


def peak_scene(b: dict) -> str | None:
    beats = b.get("beats") or []
    pk = (b.get("hook") or {}).get("peak_moment_beat")
    return next((x.get("scene") for x in beats if x.get("n") == pk), beats[0].get("scene") if beats else None)


def thumb_prompt(cfg: Config, b: dict, scene_text: str, seed: int) -> str:
    G = guard()
    scene = peak_scene(b)
    people = [", ".join(x for x in (age_hint(c), scrub_en(vn_text(str(c.get("appearance") or "")))) if x) for c in mentioned(b, scene_text)]
    parts = [style_text(cfg), scrub_en(vn_text(scene_text))]
    if people:
        parts.append("; ".join(people))
    parts.append(G.get("people_en", ""))
    parts += [vn_text(a) for a in vn_anchors(cfg, scene, seed, scene_text)]
    parts += [G.get("context_en", ""), COMPOSITION]
    return ", ".join(p.strip().rstrip(",.") for p in parts if p and p.strip())


def _wf(p: str) -> Path:
    q = Path(p)
    return q if q.is_absolute() else ROOT / q


def generate(cfg: Config, prompt: str, out: Path, seed: int) -> str:
    """Z-Image trước; lỗi → RealVisXL. Trả tên model đã dùng. Luôn /free sau cùng."""
    from .comfy import comfy_free, comfy_run, fill_workflow, gen_size
    T = settings(cfg)
    w, h = T["size"]
    neg = negative_prompt(cfg, T.get("negative_extra") or "")
    plans = [("zimage", T["workflow"], T["cfg"], T["base_pixels"], T["mult"])]
    if T.get("fallback_workflow"):
        plans.append(("realvis", T["fallback_workflow"], T["fallback_cfg"], T["fallback_base_pixels"], T["fallback_mult"]))
    last = None
    try:
        with gpu_lock(cfg, "thumb"):
            for name, wf, c, bp, mult in plans:
                gw, gh = gen_size(w, h, int(bp), int(mult))
                try:
                    comfy_run(cfg, fill_workflow(_wf(wf), {"PROMPT": prompt, "NEG": neg, "SEED": seed, "W": w, "H": h,
                                                           "GW": gw, "GH": gh, "CFG": float(c)}), out, ("images",))
                    return name
                except TitiError as e:
                    last = e
                    log(f"  ⚠ thumbnail {name} lỗi: {str(e)[:160]}")
                    comfy_free(cfg)
    finally:
        comfy_free(cfg)
    raise TitiError(f"Không sinh được ảnh thumbnail: {last}")


def base_image(cfg: Config, st: Story, draft: dict, up: Path, use_comfy: bool) -> Path:
    """Ảnh nền thumbnail (cache theo prompt): ComfyUI → nền tối trơn."""
    scene_text = str(draft.get("thumbnail_scene") or "").strip()
    if use_comfy and scene_text:
        from .comfy import comfy_alive
        if comfy_alive(cfg):
            seed = int(sha1(st.id, "thumb")[:8], 16) % 2**31
            prompt = thumb_prompt(cfg, st.bible(), scene_text, seed)
            out = up / f"thumb_base_{sha1(prompt, seed, settings(cfg))[:10]}.png"
            if out.exists():
                return out
            try:
                model = generate(cfg, prompt, out, seed)
                log(f"  ảnh thumbnail ({model}): {scene_text[:70]}")
                return out
            except TitiError as e:
                log(f"  ⚠ {e} — dùng nền trơn")
        else:
            log("  ⚠ ComfyUI không chạy — thumbnail nền trơn (chạy start_comfy.bat rồi `titi thumb` lại)")
    out = up / "thumb_base_plain.png"
    if not out.exists():
        ffmpeg("-f", "lavfi", "-i", "color=c=0x1c1517:s=1344x768", "-frames:v", "1", str(out))
    return out


def make(cfg: Config, st: Story, *, use_comfy: bool = True) -> list:
    st.require("thumb")
    draft = read_json(st.p("seo_draft.json"), default={})
    texts = (draft.get("thumbnail_text_options") or [])[:3]
    if not texts:
        raise TitiError("seo_draft.json chưa có thumbnail_text_options")
    up = st.p("upload")
    up.mkdir(exist_ok=True)
    base = base_image(cfg, st, draft, up, use_comfy)
    mirrored = up / "thumb_base_flip.png"   # chữ bên trái → lật ảnh để nhân vật sang phải
    ffmpeg("-i", str(base), "-vf", "hflip", str(mirrored))
    out = []
    cache = cfg.path("cache") / "thumbs"
    cache.mkdir(parents=True, exist_ok=True)
    for k, t in enumerate(texts, 1):
        spec = {"format": "thumb", "template": "thumb.html", "duration": 0.5, "accent": cfg.pipeline["visual"]["accent"],
                "vars": {"image": str(mirrored if k == 2 else base), "people": [], "lines": split_lines(t),
                         "textSide": "right" if k != 2 else "left", "badge": f"TI TI AUDIO SỐ {st.index}" if k == 3 else ""}}
        mp4 = _render_one(cfg, spec, cache)
        png = up / f"thumbnail_{k}.png"
        ffmpeg("-i", str(mp4), "-frames:v", "1", str(png))
        out.append(png)
        log(f"  ✔ {png.name}: {t}")
    st.mark("thumb", count=len(out))
    return out
