"""Thumbnail 1280×720: 3 phương án = ảnh từ SHOT có người, cảm xúc mạnh nhất ở beat cao trào của chính truyện, sinh bằng
Z-Image (shots.climax_image; khung rộng, chừa chỗ chữ; phương án chữ trái dùng ảnh lật ngang), dự phòng: ComfyUI theo thumbnail_scene, rồi nền thư viện + chân dung nhân vật
+ chữ 3–6 từ chia 2–3 dòng, chữ cuối màu nhấn. Chữ không trùng tiêu đề (seo.check_thumb_text). Render bằng HyperFrames."""
from __future__ import annotations

import time

from . import assets as AS
from .config import Config
from .project import Story
from .util import TitiError, ffmpeg, log, read_json, sha1
from .visual import _render_one


def split_lines(text: str) -> list[str]:
    w = text.split()
    if len(w) <= 3:
        return [" ".join(w)]
    if len(w) <= 5:
        k = (len(w) + 1) // 2
        return [" ".join(w[:k]), " ".join(w[k:])]
    return [" ".join(w[:2]), " ".join(w[2:4]), " ".join(w[4:])]


def make(cfg: Config, st: Story, *, use_comfy: bool = True) -> list:
    st.require("thumb")
    draft = read_json(st.p("seo_draft.json"), default={})
    texts = (draft.get("thumbnail_text_options") or [])[:3]
    if not texts:
        raise TitiError("seo_draft.json chưa có thumbnail_text_options")
    b = st.bible()
    up = st.p("upload")
    up.mkdir(exist_ok=True)

    base = None
    if use_comfy:
        from .shots import climax_image
        try:
            base = climax_image(cfg, st, up / "thumb_base.png")
        except TitiError as e:
            log(f"  ⚠ không sinh được ảnh từ SHOT cao trào ({e})")
    if base is None and use_comfy and draft.get("thumbnail_scene"):
        try:
            p = AS.thumb_prompt(cfg, draft["thumbnail_scene"])
            base = AS.comfy_generate(cfg, p, up / "thumb_base.png", 1344, 768, seed=int(time.time()) % 2**31)
            AS.comfy_free(cfg)
        except TitiError as e:
            log(f"  ⚠ không sinh được ảnh thumbnail bằng ComfyUI ({e}); dùng nền thư viện + chân dung")
    people = []
    if base is None:
        hook_beat = b.get("hook", {}).get("peak_moment_beat")
        scene = next((x["scene"] for x in b["beats"] if x["n"] == hook_beat), b["beats"][0]["scene"])
        fs = AS.bg_files(cfg, scene)
        if not fs:
            raise TitiError(f"Thiếu ảnh nền cho cảnh '{scene}' để làm thumbnail")
        base = fs[0]
        for c in b["characters"][:2]:
            emo = "giận" if c is b["characters"][1] else "khóc"
            cf = AS.char_files(cfg, c.get("archetype", ""), emo)
            if cf:
                people.append({"img": str(cf[0])})

    mirrored = None
    if base is not None and not people:   # chữ bên trái → lật ảnh để nhân vật sang phải
        mirrored = up / "thumb_base_flip.png"
        ffmpeg("-i", str(base), "-vf", "hflip", str(mirrored))
    out = []
    cache = cfg.path("cache") / "thumbs"
    cache.mkdir(parents=True, exist_ok=True)
    for k, t in enumerate(texts, 1):
        spec = {"format": "thumb", "template": "thumb.html", "duration": 0.5, "accent": cfg.pipeline["visual"]["accent"],
                "vars": {"image": str(mirrored if (k == 2 and mirrored) else base), "people": people, "lines": split_lines(t), "textSide": "right" if k != 2 else "left",
                         "badge": f"TI TI AUDIO SỐ {st.index}" if k == 3 else ""}}
        mp4 = _render_one(cfg, spec, cache)
        png = up / f"thumbnail_{k}.png"
        ffmpeg("-i", str(mp4), "-frames:v", "1", str(png))
        out.append(png)
        log(f"  ✔ {png.name}: {t}")
    st.mark("thumb", count=len(out))
    return out
