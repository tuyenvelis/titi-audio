"""Thumbnail mẫu B minh họa — gói A/B số 2 (chủ kênh 02/12/2026; lấy lại từ legacy/titi_thumb_b/, bản gọn).

MỘT lượt model chọn cảnh (prompts/thumb_scene.md: scene_en + nhân vật) → prompt vẽ kiểu webtoon có neo Việt Nam hiện đại
(config/thumb_b.yaml) → Z-Image qua ComfyUI (lỗi → RealVisXL) → tranh dọc, thumb.compose cắt phủ vào nửa phải.
Cache theo băm prompt ở upload/ab/. ComfyUI không chạy → TitiError (thumb.make dùng linh vật dự phòng + cảnh báo).
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from .config import Config
from .project import Story
from .util import ROOT, TitiError, gpu_lock, log, read_json, read_yaml, sha1, write_json


def settings() -> dict:
    return read_yaml(ROOT / "config" / "thumb_b.yaml") or {}


def _strip(text: str, words: list[str]) -> str:
    for w in sorted(words, key=len, reverse=True):
        text = re.sub(rf"(?<!\w){re.escape(w)}(?!\w)", "", text, flags=re.I)
    return re.sub(r"\s+([,.;])", r"\1", re.sub(r"\s{2,}", " ", text)).strip(" ,;")


def _person(c: dict, B: dict) -> str:
    sex = "man" if c.get("gender") == "nam" else "woman"
    age = f"{int(c['age'])}-year-old " if str(c.get("age") or "").isdigit() else ""
    look = _strip(str(c.get("appearance") or ""), B.get("strip_en") or [])
    return ", ".join(x for x in (f"a {age}Vietnamese {sex}", look) if x)


def scene_spec(cfg: Config, st: Story, hook: str, *, use_llm: bool = True) -> dict:
    """Một lượt model (cache theo băm câu móc + truyện): {scene_en, people[]}."""
    facts = read_json(st.p("adapt", "content_facts.json"), default={}) or {}
    b = st.bible() if st.p("bible.json").exists() else {}
    chars = [c for c in b.get("characters", []) if isinstance(c, dict) and c.get("key")]
    people = "\n".join(f"{c['key']} · {c.get('gender')} · {c.get('age')} · {c.get('appearance', '')}" for c in chars[:10])
    brief = json.dumps({"logline": facts.get("logline"), "places": facts.get("places"), "relations": facts.get("relations")},
                       ensure_ascii=False)[:3000]
    tpl = (ROOT / "prompts" / "thumb_scene.md").read_text(encoding="utf-8")
    from .adapt.era import era_text, is_ancient
    loc = read_json(st.p("adapt", "localization.json"), default={}) or {}
    rule = ("Bối cảnh cổ trang Việt Nam chung chung (làng quê, phủ quan, cung điện kiểu Việt), trang phục cổ truyền Việt; không chi "
            "tiết Trung Quốc, không chi tiết hiện đại." if is_ancient(loc) else
            "Bối cảnh Việt Nam hiện đại (văn phòng, nhà phố, quán cà phê…), không chi tiết Trung Quốc / cổ trang.")
    prompt = (tpl.replace("{{HOOK}}", hook).replace("{{FACTS}}", brief).replace("{{PEOPLE}}", people)
              .replace("{{ERA}}", era_text(loc)).replace("{{ERA_RULE}}", rule))
    cache = st.p("upload", "ab", "scene_spec.json")
    key = sha1(prompt)[:12]
    old = read_json(cache, default={}) or {}
    if old.get("key") == key:
        return old
    if not use_llm:
        raise TitiError("mẫu B cần một lượt model chọn cảnh (đang tắt LLM)")
    from .llm import complete_json
    keys = {c["key"] for c in chars}

    def val(d):
        assert str(d.get("scene_en") or "").strip(), "thiếu scene_en"
    d = complete_json(cfg, prompt, validate=val)
    spec = {"key": key, "hook": hook, "scene_en": str(d["scene_en"]).strip(),
            "people": [k for k in d.get("people") or [] if k in keys][:2]}
    write_json(cache, spec)
    return spec


def build_prompt(st: Story, spec: dict, B: dict) -> str:
    b = st.bible() if st.p("bible.json").exists() else {}
    chars = {c.get("key"): c for c in b.get("characters", []) if isinstance(c, dict)}
    who = "; ".join(f"({_person(chars[k], B)})" for k in spec.get("people") or [] if k in chars) or B.get("people_en", "")
    scene = _strip(spec["scene_en"], B.get("strip_en") or []).rstrip(".")
    E = (B.get("ancient") or {}) if b.get("era") == "cổ_trang" else {}         # cổ trang: neo bối cảnh + trang phục cổ Việt
    setting = E.get("setting") or B.get("setting", "Present-day Vietnam, Vietnamese people, Vietnamese setting.")
    people_en = E.get("people_en") or B.get("people_en", "")
    if E and who == B.get("people_en", ""):
        who = people_en
    return B["scene"].format(scene=scene, people=who, setting=setting) + " " + people_en


def generate(cfg: Config, prompt: str, out: Path, seed: int, B: dict) -> str:
    """Z-Image trước; lỗi → RealVisXL. Trả tên model. Luôn /free sau cùng."""
    from .comfy import comfy_alive, comfy_free, comfy_run, fill_workflow, gen_size
    if not comfy_alive(cfg):
        raise TitiError("ComfyUI không chạy ở " + cfg.pipeline["comfy"]["url"] + " — chạy start_comfy.bat rồi `titi thumb` lại")
    w, h = B.get("size") or (768, 960)
    neg = ", ".join(B.get("negative") or [])
    plans = [("zimage", B["workflow"], B["cfg"], B["base_pixels"], B["mult"])]
    if B.get("fallback_workflow"):
        plans.append(("realvis", B["fallback_workflow"], B["fallback_cfg"], B["fallback_base_pixels"], B["fallback_mult"]))
    last = None
    try:
        with gpu_lock(cfg, "thumb"):
            for name, wf, c, bp, mult in plans:
                gw, gh = gen_size(w, h, int(bp), int(mult))
                p = Path(wf) if Path(wf).is_absolute() else ROOT / wf
                try:
                    comfy_run(cfg, fill_workflow(p, {"PROMPT": prompt, "NEG": neg, "SEED": seed, "W": w, "H": h,
                                                     "GW": gw, "GH": gh, "CFG": float(c)}), out, ("images",))
                    return name
                except TitiError as e:
                    last = e
                    log(f"  ⚠ mẫu B {name} lỗi: {str(e)[:160]}")
                    comfy_free(cfg)
    finally:
        comfy_free(cfg)
    raise TitiError(f"Không sinh được tranh mẫu B: {last}")


def scene_panel(cfg: Config, st: Story, hook: str, seed: int, *, use_llm: bool = True):
    """→ (ảnh PIL của tranh, thông tin {model, prompt, file}). Cache theo băm prompt + seed."""
    from PIL import Image
    B = settings()
    spec = scene_spec(cfg, st, hook, use_llm=use_llm)
    prompt = build_prompt(st, spec, B)
    f = st.p("upload", "ab", f"scene_{sha1(prompt, seed)[:10]}.png")
    model = "cache"
    if not f.exists():
        model = generate(cfg, prompt, f, seed, B)
    return Image.open(f).convert("RGB"), {"model": model, "prompt": prompt, "file": f.name, "scene_en": spec["scene_en"]}
