"""Thumbnail 1280×720 (docs/THUMB.md) — 3 phương án KHÁC NHAU HẲN, mỗi cái một ảnh riêng.

1. Concept: MỘT lần gọi LLM (prompts/thumb.md) từ bible + tiêu đề → 3 concept (khoảnh khắc, nhân vật + cảm xúc, bên đặt người,
   vật chứng, bối cảnh Việt, ánh sáng, chữ 2–5 từ không lặp tiêu đề, từ nhấn, bảng màu). Cache `upload/thumb_concepts.json`.
   LLM lỗi / --no-llm → concept dựng từ `seo_draft.json` (thumbnail_scene + thumbnail_text_options) như cũ.
2. Ảnh nền: prompt có khung cố định (config/thumb.yaml → prompt) ép bố cục: người dồn một bên, mặt to, bên kia tối/trống/mờ,
   không chữ. Z-Image Turbo Q5 (CFG 1 → mọi ràng buộc ở prompt dương) → lỗi thì RealVisXL. Xong thì /free.
3. Dàn trang bằng Pillow: chỉnh màu + vignette + dải tối phía chữ, chữ Be Vietnam Pro viền đen + bóng, cụm nhấn trên hộp màu,
   nhãn nhỏ "TI TI AUDIO · SỐ N". Dò mặt (YuNet nếu có model, không thì dò da) → mặt nằm phía chữ thì lật ảnh; chữ không đè mặt.
4. Kiểm đọc được tự động ở 320×180 và 168×94 (cỡ chữ, tương phản, phần mặt bị che) → `upload/thumbnails.json` + cảnh báo.
KHÔNG tự duyệt ảnh bằng LLM: chủ kênh chọn 1 trong 3 ở DUYỆT 2.
"""
from __future__ import annotations

import json
import re
import time
from pathlib import Path

from .config import Config
from .project import Story
from .util import ROOT, TitiError, gpu_lock, log, nfc, read_json, read_yaml, sha1, write_json
from .vnguard import age_hint, guard, negative_prompt, scrub_en, style_text, vn_anchors, vn_text

# ----------------------------------------------------------------------------------------------------------------------
# cấu hình
# ----------------------------------------------------------------------------------------------------------------------
COMPOSITION = ("dramatic thumbnail composition, strong facial emotion, main subject on the left third, "
               "empty dark negative space on the right side")
_GEN = {"workflow": "config/comfy_workflow_zimage.json", "cfg": 1.0, "base_pixels": 1536 * 864, "mult": 16,
        "fallback_workflow": "config/comfy_workflow_realvis.json", "fallback_cfg": 1.5, "fallback_base_pixels": 1024 * 1024,
        "fallback_mult": 64, "negative_extra": ""}
_LEGACY = ("workflow", "cfg", "base_pixels", "mult", "fallback_workflow", "fallback_cfg", "fallback_base_pixels", "fallback_mult",
           "negative_extra")
_FILE: dict | None = None


def _file() -> dict:
    global _FILE
    if _FILE is None:
        p = ROOT / "config" / "thumb.yaml"
        _FILE = read_yaml(p) if p.exists() else {}
    return _FILE


def settings(cfg: Config) -> dict:
    """config/thumb.yaml (thắng) ← khối `thumb:` cũ trong pipeline.yaml. Khóa sinh ảnh có cả ở gốc (cho `titi doctor`) và ở `gen`."""
    F = json.loads(json.dumps(_file()))
    old = cfg.pipeline.get("thumb") or {}
    gen = {**_GEN, **{k: old[k] for k in _LEGACY if k in old}, **(F.get("gen") or {})}
    T = {**F, "gen": gen, **gen}
    T["size"] = list(F.get("size") or [1280, 720])
    return T


def _wf(p: str) -> Path:
    q = Path(p)
    return q if q.is_absolute() else ROOT / q


# ----------------------------------------------------------------------------------------------------------------------
# 1. concept
# ----------------------------------------------------------------------------------------------------------------------
def split_lines(text: str, max_lines: int = 3, highlight: str = "") -> list[str]:
    """Chia chữ thumbnail thành 1–3 dòng cân nhau (dòng dài nhất ngắn nhất); cụm nhấn không bị cắt ngang và đứng riêng một dòng
    khi được (để in trên hộp màu)."""
    w = nfc(text).split()
    if len(w) <= 2 and len(" ".join(w)) <= 9:
        return [" ".join(w)]
    hl = nfc(highlight).split()
    hs = next((i for i in range(len(w) - len(hl) + 1) if hl and w[i:i + len(hl)] == hl), -1)
    best = None
    for n in range(2, min(max_lines, len(w)) + 1):
        for cuts in _cuts(len(w), n):
            bounds = list(zip((0, *cuts), (*cuts, len(w))))
            if hs >= 0 and not any(a <= hs and hs + len(hl) <= b for a, b in bounds):
                continue                                         # cắt ngang cụm nhấn
            lines = [" ".join(w[a:b]) for a, b in bounds]
            alone = hs >= 0 and any(a == hs and b == hs + len(hl) for a, b in bounds)
            score = (max(len(x) for x in lines) + (0 if alone or hs < 0 else 3), n)
            if best is None or score < best[0]:
                best = (score, lines)
    return best[1] if best else [" ".join(w)]


def _cuts(n: int, k: int):
    if k == 1:
        yield ()
        return
    for i in range(1, n - k + 2):
        for rest in _cuts(n - i, k - 1):
            yield (i, *(i + r for r in rest))


def clean_title(title: str) -> str:
    return re.split(r"\s+\|\s+", nfc(title or ""))[0].strip()


def title_overlap(title: str, hook: str) -> set[str]:
    from .seo import words
    return words(hook) & words(clean_title(title))


def story_brief(b: dict, beats_max: int = 26) -> dict:
    """Phần bible gửi cho LLM concept: tiền đề, móc, nhân vật (tuổi/ngoại hình), các nhịp (rút gọn)."""
    beats = b.get("beats") or []
    if len(beats) > beats_max:
        step = len(beats) / beats_max
        beats = [beats[int(i * step)] for i in range(beats_max)]
    return {"logline": b.get("logline", ""), "five_lines": b.get("five_lines", ""), "hook": b.get("hook", {}),
            "motif_tags": b.get("motif_tags", []),
            "characters": [{k: c.get(k) for k in ("key", "name", "age", "role", "appearance")} for c in b.get("characters", [])
                           if isinstance(c, dict)],
            "beats": [{"n": x.get("n"), "scene": x.get("scene"), "event": x.get("event"), "function": x.get("function")} for x in beats]}


def validate_concepts(data: dict, T: dict, title: str, b: dict) -> list[dict]:
    """Kiểm JSON concept của LLM; sai → AssertionError (complete_json gọi lại kèm lỗi)."""
    C = T.get("concept") or {}
    lo, hi = C.get("hook_words", [2, 5])
    cs = data.get("concepts") if isinstance(data, dict) else None
    assert isinstance(cs, list) and len(cs) >= int(C.get("count", 3)), "cần đúng 3 concept trong khóa concepts"
    keys = {c.get("key") for c in b.get("characters", []) if isinstance(c, dict)}
    hooks = set()
    for i, c in enumerate(cs[: int(C.get("count", 3))], 1):
        hook = nfc(str(c.get("hook") or "")).strip().upper()
        n = len(hook.split())
        assert lo <= n <= hi, f"concept {i}: hook {hook!r} phải {lo}–{hi} từ"
        assert len(hook) <= int(C.get("hook_max_chars", 22)), f"concept {i}: hook {hook!r} dài quá {C.get('hook_max_chars', 22)} ký tự"
        ov = title_overlap(title, hook)
        assert len(ov) <= int(C.get("title_overlap_max", 1)), f"concept {i}: hook trùng tiêu đề ({', '.join(sorted(ov))})"
        assert hook not in hooks, f"concept {i}: hook trùng concept khác"
        hooks.add(hook)
        assert c.get("subject_side") in ("left", "right"), f"concept {i}: subject_side phải left|right"
        ch = c.get("characters") or []
        assert 1 <= len(ch) <= 2, f"concept {i}: cần 1–2 nhân vật"
        for x in ch:
            assert x.get("key") in keys, f"concept {i}: nhân vật {x.get('key')!r} không có trong bible"
        hl = nfc(str(c.get("highlight") or "")).upper().strip()
        assert hl and f" {hl} " in f" {re.sub(r'[?!.,]', ' ', hook)} ", f"concept {i}: highlight {hl!r} phải là các từ liền nhau trong hook"
        assert int(C.get("highlight_min_chars", 3)) <= len(hl) <= int(C.get("highlight_max_chars", 10)),             f"concept {i}: highlight {hl!r} phải {C.get('highlight_min_chars', 3)}–{C.get('highlight_max_chars', 10)} ký tự"
        bad = set(hook.replace("?", " ").replace("!", " ").replace(",", " ").split()) & {w.upper() for w in C.get("hook_banned_words") or []}
        assert not bad, f"concept {i}: hook có từ dễ hiểu nhầm khi in hoa ({', '.join(sorted(bad))}) — viết cách khác"
    return cs[: int(C.get("count", 3))]


def llm_concepts(cfg: Config, st: Story, title: str, T: dict) -> list[dict]:
    from .llm import complete_json
    b = st.bible()
    tpl = (ROOT / "prompts" / f"{(T.get('concept') or {}).get('prompt', 'thumb')}.md").read_text(encoding="utf-8")
    prompt = (tpl.replace("{{CHANNEL}}", cfg.channel["name"]).replace("{{TITLE}}", clean_title(title))
              .replace("{{STORY_JSON}}", json.dumps(story_brief(b, int((T.get("concept") or {}).get("beats_max", 26))),
                                                     ensure_ascii=False, indent=1)))
    data = complete_json(cfg, prompt, validate=lambda d: validate_concepts(d, T, title, b))
    return [{**c, "hook": nfc(c["hook"]).strip().upper(), "highlight": nfc(c["highlight"]).strip().upper(), "source": "llm"}
            for c in validate_concepts(data, T, title, b)]


def legacy_concepts(draft: dict) -> list[dict]:
    """Không có LLM: 3 chữ của R3 trên cùng thumbnail_scene, đổi bên + bảng màu."""
    texts = (draft.get("thumbnail_text_options") or [])[:3]
    if not texts:
        raise TitiError("seo_draft.json chưa có thumbnail_text_options")
    pals = ["gold", "red", "teal"]
    out = []
    for k, t in enumerate(texts):
        hook = nfc(t).strip().upper()
        out.append({"angle": "r3", "scene_text": draft.get("thumbnail_scene", ""), "hook": hook, "highlight": hook.split()[-1],
                    "subject_side": "left" if k != 1 else "right", "palette": pals[k % 3], "characters": [], "source": "r3"})
    return out


def concepts(cfg: Config, st: Story, draft: dict, T: dict, *, use_llm: bool = True, title: str | None = None) -> list[dict]:
    """3 concept (cache theo tiêu đề + truyện). seo.plan gọi hàm này với tiêu đề đã chọn để ĐÓNG BĂNG chữ thumbnail;
    titi thumb gọi lại cùng tiêu đề → dùng cache, không gọi LLM lần hai."""
    path = st.p("upload", "thumb_concepts.json")
    path.parent.mkdir(exist_ok=True)
    if title is None:
        from .seo import frozen
        title = frozen(st).get("title") or ((draft.get("title_options") or [{}])[0] or {}).get("title", "")
    tpl = ROOT / "prompts" / f"{(T.get('concept') or {}).get('prompt', 'thumb')}.md"
    key = sha1(title, json.dumps(story_brief(st.bible()), ensure_ascii=False), T.get("concept"),
               tpl.read_text(encoding="utf-8") if tpl.exists() else "")[:12]
    old = read_json(path, default={})
    if old.get("key") == key and old.get("concepts"):
        return old["concepts"]
    cs = None
    if use_llm:
        try:
            cs = llm_concepts(cfg, st, title, T)
        except TitiError as e:
            log(f"  ⚠ concept thumbnail bằng LLM lỗi: {str(e)[:160]} — dùng chữ của R3")
    if cs is None:
        cs = legacy_concepts(draft)
    else:
        write_json(path, {"key": key, "title": title, "concepts": cs})
    return cs


# ----------------------------------------------------------------------------------------------------------------------
# 2. prompt ảnh + sinh
# ----------------------------------------------------------------------------------------------------------------------
def _strip(text: str, T: dict) -> str:
    for pat, rep in (T.get("replace_en") or {}).items():
        text = re.sub(rf"(?<!\w){pat}", rep, text, flags=re.I)
    for w in sorted(T.get("strip_en") or [], key=len, reverse=True):
        text = re.sub(rf"(?<!\w){re.escape(w)}(?!\w)", "", text, flags=re.I)
    return re.sub(r"\s+([,.;])", r"\1", re.sub(r"\s{2,}", " ", text)).strip(" ,;")


def _person(c: dict, ch: dict, T: dict) -> str:
    """Một người: tuổi bằng chữ (bible) + look/appearance + cảm xúc + dáng."""
    look = _strip(scrub_en(vn_text(str(c.get("look") or ch.get("appearance") or ""))), T)
    look = re.sub(r"(?<!\w)\d{1,2}(?:[- ]years?[- ]old)?(?!\w),?\s*", "", look, flags=re.I).strip(" ,")   # tuổi đã có bằng chữ
    age = age_hint(ch).split(",")[0] if ch else ""
    if age:
        look = re.sub(r"^(?:a |an )?(?:young |elderly |old )?", "", look, flags=re.I)
    parts = [f"{age}, {look}" if age else look, _strip(str(c.get("emotion") or ""), T), _strip(str(c.get("pose") or ""), T)]
    return ", ".join(p for p in parts if p)


def concept_prompt(cfg: Config, b: dict, c: dict, T: dict) -> str:
    """Prompt ảnh từ concept theo khung config/thumb.yaml → prompt (ép bố cục, không chữ)."""
    if c.get("scene_text"):                                   # concept cũ (R3): một đoạn mô tả
        return thumb_prompt(cfg, b, c["scene_text"], int(sha1(c["hook"])[:6], 16), side=c.get("subject_side", "left"))
    P = T.get("prompt") or {}
    chars = {x.get("key"): x for x in b.get("characters", []) if isinstance(x, dict)}
    people = [_person(x, chars.get(x.get("key"), {}), T) for x in c.get("characters") or []]
    who = f"A {people[0]}" if len(people) == 1 else f"Two people close together, facing each other: ({people[0]}) and ({people[1]})"
    side = c.get("subject_side", "right")
    n = "one" if len(people) == 1 else "two"
    setting = re.sub(r"(?<!\w)(?:with no|without|no)\s+(?:[a-z]+\s+){0,2}?(?:people|crowd|guests|one|person)(?!\w)", "",
                     scrub_en(vn_text(str(c.get("setting") or "a dim room"))), flags=re.I)
    setting = _strip(setting, {"strip_en": T.get("setting_strip") or []})
    setting = _strip(setting, T).strip(" ,") or "a dim room"
    f = {"shot": (P.get("shots") or {}).get(n, "close-up"), "people": who, "side": side.upper(),
         "other": ("left" if side == "right" else "right").upper(), "frac": (P.get("frac") or {}).get(n, "half"),
         "setting": setting, "light": _strip(str(c.get("light") or "dramatic side light"), T)}
    prop = _strip(scrub_en(str(c.get("prop") or "")), T)
    done = [P.get(k, "").format(**f) for k in ("head", "subject")] + [prop] +            [P.get(k, "").format(**f) for k in ("negative_space", "context", "finish", "no_text")]
    done = [x.strip().rstrip(".") for x in done if x and x.strip()]
    return ". ".join(x[0].upper() + x[1:] for x in done) + "."


def thumb_prompt(cfg: Config, b: dict, scene_text: str, seed: int, side: str = "left") -> str:
    """Prompt kiểu cũ từ một đoạn mô tả tiếng Anh (thumbnail_scene của R3) — dùng khi không có concept LLM."""
    G = guard()
    scene = peak_scene(b)
    people = [", ".join(x for x in (age_hint(c), scrub_en(vn_text(str(c.get("appearance") or "")))) if x) for c in mentioned(b, scene_text)]
    parts = [style_text(cfg), scrub_en(vn_text(scene_text))]
    if people:
        parts.append("; ".join(people))
    parts.append(G.get("people_en", ""))
    parts += [vn_text(a) for a in vn_anchors(cfg, scene, seed, scene_text)]
    comp = COMPOSITION if side == "left" else COMPOSITION.replace("left third", "right third").replace("right side", "left side")
    parts += [G.get("context_en", ""), comp, "no text, no letters, no printed paper"]
    return ", ".join(p.strip().rstrip(",.") for p in parts if p and p.strip())


def mentioned(b: dict, text: str, limit: int = 2) -> list[dict]:
    """Nhân vật bible được nhắc trong mô tả (key, key bỏ "_", tên gọi cuối); tối đa `limit`."""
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


def generate(cfg: Config, prompt: str, out: Path, seed: int) -> str:
    """Z-Image trước; lỗi → RealVisXL. Trả tên model đã dùng. Luôn /free sau cùng."""
    from .comfy import comfy_free, comfy_run, fill_workflow, gen_size
    T = settings(cfg)
    G = T["gen"]
    w, h = T["size"]
    neg = negative_prompt(cfg, G.get("negative_extra") or "")
    plans = [("zimage", G["workflow"], G["cfg"], G["base_pixels"], G["mult"])]
    if G.get("fallback_workflow"):
        plans.append(("realvis", G["fallback_workflow"], G["fallback_cfg"], G["fallback_base_pixels"], G["fallback_mult"]))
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


def plain_base(out: Path, size: tuple[int, int], side: str) -> Path:
    """Không có ComfyUI: nền tối có ánh sáng loang phía nhân vật (để chữ vẫn đọc được)."""
    import numpy as np
    from PIL import Image
    w, h = size
    x = np.linspace(0, 1, w)[None, :]
    y = np.linspace(0, 1, h)[:, None]
    cx = 0.72 if side == "right" else 0.28
    g = np.exp(-(((x - cx) * 1.6) ** 2 + ((y - 0.45) * 1.4) ** 2))
    rgb = np.stack([28 + 70 * g, 21 + 40 * g, 23 + 30 * g], -1).astype("uint8")
    Image.fromarray(rgb).save(out)
    return out


# ----------------------------------------------------------------------------------------------------------------------
# 3. dò mặt + dàn trang
# ----------------------------------------------------------------------------------------------------------------------
def detect_faces(img, T: dict) -> tuple[list[tuple[int, int, int, int]], str]:
    """Hộp mặt (x, y, w, h) trên ảnh PIL. YuNet (cv2.FaceDetectorYN) nếu có model; không thì dò vùng da (CPU, thô)."""
    import cv2
    import numpy as np
    C = T.get("check") or {}
    arr = np.asarray(img.convert("RGB"))
    model = ROOT / str(C.get("face_model") or "")
    if C.get("face_model") and model.exists() and hasattr(cv2, "FaceDetectorYN"):
        h, w = arr.shape[:2]
        det = cv2.FaceDetectorYN.create(str(model), "", (w, h), float(C.get("face_score", 0.6)))
        _, faces = det.detect(cv2.cvtColor(arr, cv2.COLOR_RGB2BGR))
        return [tuple(int(v) for v in f[:4]) for f in (faces if faces is not None else [])], "yunet"
    return skin_boxes(arr), "skin"


def skin_boxes(arr) -> list[tuple[int, int, int, int]]:
    """Vùng da cỡ mặt (YCrCb + HSV) ở 320×180 → hộp. Thô (đèn vàng/gỗ có thể lọt) — chỉ để biết người nằm bên nào và chữ có đè
    mặt không; có model YuNet thì dùng YuNet."""
    import cv2
    import numpy as np
    h, w = arr.shape[:2]
    s = 320 / w
    small = cv2.resize(arr, (320, max(1, int(h * s))), interpolation=cv2.INTER_AREA)
    ycc = cv2.cvtColor(small, cv2.COLOR_RGB2YCrCb)
    hsv = cv2.cvtColor(small, cv2.COLOR_RGB2HSV)
    m = ((ycc[..., 0] > 60) & (ycc[..., 0] < 235) & (ycc[..., 1] >= 138) & (ycc[..., 1] <= 172) & (ycc[..., 2] >= 85)
         & (ycc[..., 2] <= 125) & (hsv[..., 1] >= 40) & (hsv[..., 1] <= 170) & ((hsv[..., 0] <= 20) | (hsv[..., 0] >= 170)))
    m = m.astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    n, _, stats, _ = cv2.connectedComponentsWithStats(m)
    out = []
    H, W = m.shape
    for i in range(1, n):
        x, y, bw, bh, area = stats[i]
        if not (0.008 * m.size <= area <= 0.3 * m.size) or area / float(bw * bh) < 0.4:
            continue
        if not 0.7 <= bh / float(bw) <= 2.8 or (y == 0 and bw > bh):     # dải ngang sát mép trên = đèn/trần
            continue
        if y + bh / 2 > 0.62 * H:                                        # tay/cổ/ngực ở nửa dưới — không phải mặt
            continue
        out.append((int(x / s), int(y / s), int(bw / s), int(bh / s)))
    return out


def _overlap(a, b) -> int:
    x = max(0, min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0]))
    y = max(0, min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1]))
    return x * y


def choose_side(faces, width: int, subject_side: str) -> tuple[str, bool]:
    """(bên đặt chữ, có lật ảnh không). Chữ ở phía đối diện nhân vật; mặt (theo diện tích) nằm phía chữ → lật ảnh."""
    text_side = "left" if subject_side == "right" else "right"
    if not faces:
        return text_side, False
    left = sum(w * h for x, y, w, h in faces if x + w / 2 < width / 2)
    right = sum(w * h for x, y, w, h in faces if x + w / 2 >= width / 2)
    on_text = left if text_side == "left" else right
    other = right if text_side == "left" else left
    return text_side, on_text > other * 2 and on_text > 0.03 * width * width * 9 / 16


def _hex(c: str) -> tuple[int, int, int]:
    c = c.lstrip("#")
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))


def grade(img, text_side: str, L: dict, tint: str):
    """Tương phản/bão hòa + vignette + dải tối phía chữ (pha màu bảng)."""
    import numpy as np
    from PIL import Image, ImageEnhance
    img = ImageEnhance.Contrast(img).enhance(float(L.get("contrast", 1.1)))
    img = ImageEnhance.Color(img).enhance(float(L.get("saturation", 1.08)))
    a = np.asarray(img).astype(np.float32)
    h, w = a.shape[:2]
    x = np.linspace(0, 1, w)[None, :]
    y = np.linspace(-1, 1, h)[:, None]
    d = x if text_side == "left" else 1 - x                       # 0 ở mép chữ
    reach = float(L.get("shade_reach", 0.62))
    shade = float(L.get("shade", 0.8)) * np.clip(1 - d / reach, 0, 1) ** 1.3
    vig = float(L.get("vignette", 0.35)) * np.clip(((x - 0.5) * 2) ** 2 * 0.6 + y ** 2 * 0.5, 0, 1)
    k = np.clip(1 - shade - vig, 0, 1)[..., None] * np.ones((1, 1, 3))
    t = np.array(_hex(tint), np.float32)[None, None, :]
    a = a * k + t * (1 - k) * 0.9
    return Image.fromarray(np.clip(a, 0, 255).astype("uint8"))


def _font(path: str, size: int):
    from PIL import ImageFont
    return ImageFont.truetype(str(ROOT / path), size)


def _line_spans(lines: list[str], highlight: str) -> list[bool]:
    """Dòng nào in trên hộp nhấn: dòng chứa nhiều từ của highlight nhất (một dòng)."""
    hl = nfc(highlight).strip()
    if not hl or len(lines) == 1 and lines[0] != hl:
        return [len(lines) > 1 and i == len(lines) - 1 for i in range(len(lines))]
    hw = set(hl.split())
    scores = [len(hw & set(x.split())) for x in lines]
    best = max(range(len(lines)), key=lambda i: (hl in lines[i], scores[i], -abs(len(lines[i]) - len(hl))))
    return [i == best for i in range(len(lines))]


def layout_text(lines: list[str], boxed: list[bool], size: int, L: dict) -> dict:
    """Đo khối chữ ở cỡ `size`: bề rộng/cao từng dòng, tổng."""
    f = _font(L["font"], size)
    pad_x, pad_y = (L.get("box_pad") or [0.22, 0.08])
    asc, desc = f.getmetrics()
    rows = []
    for l, bx in zip(lines, boxed):
        x0, y0, x1, y1 = f.getbbox(l, stroke_width=0)
        w = x1 - x0 + (2 * pad_x * size if bx else 2 * L.get("stroke", 0.075) * size)
        h = asc + desc * 0.45 + (2 * pad_y * size if bx else 0)
        rows.append({"text": l, "boxed": bx, "w": w, "h": h, "bbox": (x0, y0, x1, y1)})
    gap = float(L.get("line_gap", 0.06)) * size
    return {"rows": rows, "w": max(r["w"] for r in rows), "h": sum(r["h"] for r in rows) + gap * (len(rows) - 1), "gap": gap,
            "size": size, "asc": asc}


def row_rects(m: dict, side: str, y: float, W: int, M: int) -> list[tuple[int, int, int, int]]:
    out = []
    for r in m["rows"]:
        out.append((int(M if side == "left" else W - M - r["w"]), int(y), int(r["w"]), int(r["h"])))
        y += r["h"] + m["gap"]
    return out


def face_cover(rects, faces) -> float:
    area = sum(w * h for x, y, w, h in faces)
    return sum(_overlap(r, f) for r in rects for f in faces) / area if area else 0.0


def place_text(lines, boxed, faces, side: str, T: dict) -> tuple[int, float]:
    """Cỡ chữ lớn nhất vừa vùng chữ + vị trí dọc sao cho chữ che mặt ≤ check.max_face_overlap. Không được thì chọn chỗ che ít nhất."""
    L, C = T.get("layout") or {}, T.get("check") or {}
    W, H = T["size"]
    M = int(L.get("margin", 48))
    area_w = W * float(L.get("text_width", 0.52)) - M
    area_h = H * float(L.get("text_height", 0.78))
    lim = float(C.get("max_face_overlap", 0.02))
    hi, lo = int(L.get("size_max", 168)), int(L.get("size_min", 96))
    best = None
    for s in range(hi, int(lo * 0.8) - 1, -4):                    # dưới size_min: vẫn đặt được nhưng kiểm đọc sẽ cảnh báo
        if s < lo and best is not None:
            break
        m = layout_text(lines, boxed, s, L)
        if m["w"] > area_w or m["h"] > area_h:
            continue
        top, bottom = M * 1.9, H - M * 0.8 - m["h"]
        y0 = min(bottom, max(top, (H - m["h"]) / 2 + H * 0.04))
        for dy in (0, -50, 50, -100, 100, -150, 150, -220, 220):
            y = min(bottom, max(top, y0 + dy))
            cov = face_cover(row_rects(m, side, y, W, M), faces)
            if cov <= lim:
                return s, y
            if best is None or cov < best[0] - 1e-9:
                best = (cov, s, y)
    if best:
        return best[1], best[2]
    m = layout_text(lines, boxed, lo, L)
    return lo, (H - m["h"]) / 2


def compose(base: Path, c: dict, T: dict, out: Path, *, index: int | None = None) -> dict:
    """Ảnh nền + concept → thumbnail PNG 1280×720; trả số đo (bên chữ, lật, hộp chữ, mặt, cỡ chữ)."""
    from PIL import Image, ImageDraw, ImageFilter, ImageOps
    L = T.get("layout") or {}
    W, H = T["size"]
    pal = (T.get("palettes") or {}).get(c.get("palette") or "gold") or {"main": "#FFFFFF", "box": "#FFC800", "box_text": "#111111", "tint": "#000000"}
    img = ImageOps.fit(Image.open(base).convert("RGB"), (W, H), Image.LANCZOS)
    faces, method = detect_faces(img, T)
    side, flip = choose_side(faces, W, c.get("subject_side", "right"))
    if flip:
        img = ImageOps.mirror(img)
        faces = [(W - x - w, y, w, h) for x, y, w, h in faces]
    img = grade(img, side, L, pal.get("tint", "#000000"))

    lines = split_lines(c["hook"], int(L.get("max_lines", 3)), c.get("highlight", ""))
    boxed = _line_spans(lines, c.get("highlight", ""))
    M = int(L.get("margin", 48))
    size, y = place_text(lines, boxed, faces, side, T)
    m = layout_text(lines, boxed, size, L)
    f = _font(L["font"], size)
    block = (int(M if side == "left" else W - M - m["w"]), int(y), int(m["w"]), int(m["h"]))

    shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    stroke = max(2, int(float(L.get("stroke", 0.075)) * size))
    bold = max(0, int(float(L.get("embolden", 0.012)) * size))
    dx, dy, blur, alpha = (L.get("shadow") or [0, 10, 18, 200])
    pad_x, pad_y = (L.get("box_pad") or [0.22, 0.08])
    rows_out = []
    for r in m["rows"]:
        rx = M if side == "left" else W - M - r["w"]
        bx0, by0, bx1, by1 = r["bbox"]
        if r["boxed"]:
            rect = [rx, y, rx + r["w"], y + r["h"]]
            sd.rectangle([rect[0] + dx, rect[1] + dy, rect[2] + dx, rect[3] + dy], fill=(0, 0, 0, alpha))
            d.rectangle(rect, fill=_hex(pal["box"]) + (255,))
            tx = rx + pad_x * size - bx0
            ty = y + pad_y * size
            d.text((tx, ty), r["text"], font=f, fill=_hex(pal["box_text"]) + (255,), stroke_width=bold, stroke_fill=_hex(pal["box_text"]) + (255,))
        else:
            tx = rx + stroke - bx0
            sd.text((tx + dx, y + dy), r["text"], font=f, fill=(0, 0, 0, alpha), stroke_width=stroke + bold, stroke_fill=(0, 0, 0, alpha))
            d.text((tx, y), r["text"], font=f, fill=(0, 0, 0, 255), stroke_width=stroke + bold, stroke_fill=(0, 0, 0, 255))
            d.text((tx, y), r["text"], font=f, fill=_hex(pal["main"]) + (255,), stroke_width=bold, stroke_fill=_hex(pal["main"]) + (255,))
        rows_out.append({"text": r["text"], "boxed": r["boxed"], "rect": [int(rx), int(y), int(r["w"]), int(r["h"])],
                         "cap_px": f.getbbox("H")[3] - f.getbbox("H")[1]})
        y += r["h"] + m["gap"]
    shadow = shadow.filter(ImageFilter.GaussianBlur(int(blur)))
    img = Image.alpha_composite(Image.alpha_composite(img.convert("RGBA"), shadow), layer)

    tag = str(L.get("tag") or "")
    if tag and index is not None:
        ts = int(L.get("tag_size", 30))
        tf = _font(L.get("tag_font") or L["font"], ts)
        text = tag.format(n=index)
        tb = tf.getbbox(text)
        tw, th = tb[2] - tb[0] + ts, tb[3] - tb[1] + ts * 0.6
        tx = M if side == "left" else W - M - tw
        td = ImageDraw.Draw(img)
        td.rounded_rectangle([tx, M * 0.6, tx + tw, M * 0.6 + th], radius=int(ts * 0.3), fill=(0, 0, 0, 170))
        td.text((tx + ts / 2 - tb[0], M * 0.6 + ts * 0.3 - tb[1]), text, font=tf, fill=_hex(pal["box"]) + (255,))
    img = img.convert("RGB")
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out, optimize=True)
    return {"side": side, "flipped": flip, "faces": [list(x) for x in faces], "face_method": method, "font_px": size, "rows": rows_out,
            "text_block": list(block)}


# ----------------------------------------------------------------------------------------------------------------------
# 4. kiểm đọc được
# ----------------------------------------------------------------------------------------------------------------------
def _lum(rgb) -> float:
    import numpy as np
    c = np.asarray(rgb, dtype=np.float64) / 255.0
    c = np.where(c <= 0.03928, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    return float(0.2126 * c[..., 0].mean() + 0.7152 * c[..., 1].mean() + 0.0722 * c[..., 2].mean()) if c.ndim > 1 else \
        float(0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2])


def contrast_ratio(a, b) -> float:
    la, lb = _lum(a), _lum(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def legibility(png: Path, meta: dict, T: dict) -> dict:
    """Đo ở các cỡ nhỏ (168×94…): chiều cao chữ hoa, tương phản chữ/viền-hộp, phần mặt bị chữ che. Trả {metrics, warnings}."""
    import numpy as np
    from PIL import Image
    C = T.get("check") or {}
    W, H = T["size"]
    im = Image.open(png).convert("RGB")
    res = {"sizes": {}, "warnings": []}
    for sw, sh in C.get("sizes") or [[168, 94]]:
        s = sw / W
        small = np.asarray(im.resize((sw, sh), Image.LANCZOS)).astype(np.float64)
        caps, cons = [], []
        for r in meta["rows"]:
            x, y, w, h = [int(round(v * s)) for v in r["rect"]]
            if w < 2 or h < 2:
                continue
            patch = small[max(0, y):y + h, max(0, x):x + w].reshape(-1, 3)
            if not len(patch):
                continue
            lum = np.array([_lum(p) for p in patch])
            lo, hi = np.percentile(lum, 10), np.percentile(lum, 90)       # nền/viền vs chữ (hoặc chữ tối trên hộp sáng)
            cons.append((hi + 0.05) / (lo + 0.05))
            caps.append(r["cap_px"] * s)
        res["sizes"][f"{sw}x{sh}"] = {"cap_px": round(min(caps), 1) if caps else 0, "contrast": round(min(cons), 2) if cons else 0}
    small = res["sizes"].get("168x94") or next(iter(res["sizes"].values()), {})
    if small.get("cap_px", 0) < float(C.get("min_cap_px_168", 9)):
        res["warnings"].append(f"chữ nhỏ ở 168×94 ({small.get('cap_px')} px < {C.get('min_cap_px_168', 9)})")
    if small.get("contrast", 0) < float(C.get("min_contrast", 4.5)):
        res["warnings"].append(f"tương phản chữ thấp ở 168×94 ({small.get('contrast')} < {C.get('min_contrast', 4.5)})")
    face_area = sum(w * h for x, y, w, h in meta["faces"]) or 1
    cov = sum(_overlap(r["rect"], f) for r in meta["rows"] for f in meta["faces"]) / face_area
    res["face_overlap"] = round(cov, 3)
    if meta["faces"] and cov > float(C.get("max_face_overlap", 0.02)):
        res["warnings"].append(f"chữ che {cov:.0%} vùng mặt/da ({meta['face_method']})")
    return res


def previews(png: Path, T: dict) -> list[Path]:
    """Bản thu nhỏ để xem như trên điện thoại (168×94, 320×180)."""
    from PIL import Image
    out = []
    im = Image.open(png)
    for sw, sh in (T.get("check") or {}).get("sizes") or [[168, 94]]:
        p = png.with_name(f"{png.stem}_{sw}x{sh}.png")
        im.resize((sw, sh), Image.LANCZOS).save(p)
        out.append(p)
    return out


# ----------------------------------------------------------------------------------------------------------------------
# chạy
# ----------------------------------------------------------------------------------------------------------------------
def make(cfg: Config, st: Story, *, use_comfy: bool = True, use_llm: bool = True) -> list:
    st.require("thumb")
    T = settings(cfg)
    draft = read_json(st.p("seo_draft.json"), default={})
    up = st.p("upload")
    up.mkdir(exist_ok=True)
    cs = concepts(cfg, st, draft, T, use_llm=use_llm)
    from .seo import frozen
    fixed = [t.get("text") for t in (frozen(st).get("thumb_texts") or []) if t.get("text")]
    for c, t in zip(cs, fixed):   # chữ đã đóng băng ở seo.plan thắng (người duyệt có thể đã sửa plan.json)
        hook = nfc(t).strip().upper()
        if hook != c["hook"]:
            c["hook"] = hook
            if f" {c.get('highlight', '')} " not in f" {hook} ":
                c["highlight"] = hook.split()[-1]
    b = st.bible()
    alive = False
    if use_comfy:
        from .comfy import comfy_alive
        alive = comfy_alive(cfg)
        if not alive:
            log("  ⚠ ComfyUI không chạy — thumbnail nền trơn (chạy start_comfy.bat rồi `titi thumb` lại)")
    out, report = [], []
    for k, c in enumerate(cs, 1):
        prompt = concept_prompt(cfg, b, c, T)
        seed = int(sha1(st.id, "thumb", k)[:8], 16) % 2**31
        base = up / f"thumb_base_{k}_{sha1(prompt, seed, T['gen'], T['size'])[:10]}.png"
        model, secs = "cache", 0.0
        if alive and not base.exists():
            t0 = time.time()
            try:
                model = generate(cfg, prompt, base, seed)
                secs = time.time() - t0
                log(f"  ảnh {k} ({model}, {secs:.0f}s): {c.get('moment') or c['hook']}")
            except TitiError as e:
                log(f"  ⚠ {e} — nền trơn")
        if not base.exists():
            base = plain_base(up / f"thumb_base_plain_{c.get('subject_side', 'right')}.png", tuple(T["size"]), c.get("subject_side", "right"))
            model = "plain"
        png = up / f"thumbnail_{k}.png"
        meta = compose(base, c, T, png, index=None if getattr(st, "practice", False) else st.index)   # bài tập: không nhãn "SỐ N"
        chk = legibility(png, meta, T)
        previews(png, T)
        for w in chk["warnings"]:
            log(f"  ⚠ thumbnail_{k}: {w}")
        out.append(png)
        report.append({"file": png.name, "hook": c["hook"], "angle": c.get("angle"), "moment": c.get("moment"), "why": c.get("why"),
                       "palette": c.get("palette"), "model": model, "gen_s": round(secs, 1), "prompt": prompt, "base": base.name,
                       "layout": meta, "check": chk})
        log(f"  ✔ {png.name}: {c['hook']}")
    write_json(up / "thumbnails.json", report)
    st.mark("thumb", count=len(out))
    return out
