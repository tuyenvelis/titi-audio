"""Sinh ảnh theo [SHOT] của chính truyện (chạy sau DUYỆT 1): `titi shots <id>`.

- Chất liệu DUY NHẤT: điện ảnh chân thật (characters.yaml → style_prompt). Negative chung: config/vn_guard.yaml.
- Hai model theo LOẠI SHOT: có_người (cột nhân vật khác "-", hoặc mô tả có người theo vn_guard.yaml → person_words) →
  Z-Image Turbo (`shots.people_model`); không_người (cảnh toàn, đồ vật, ngoại cảnh) → RealVisXL V5 Lightning (`shots.scenery_model`).
  Sinh theo LÔ: hết lô Z-Image (kể cả chân dung gốc) rồi mới tới lô RealVisXL — mỗi model nạp một lần, /free sau mỗi lô;
  sinh lại do tự duyệt nằm trong lô của model đó.
- Mỗi SHOT → prompt tiếng Anh = chất liệu + góc máy + mô tả SHOT (LLM dịch, một lần cả truyện) + appearance nhân vật có mặt
  (tuổi bằng chữ + mô tả cụ thể, nét mặt cố định, trang phục cố định theo cảnh) + người Việt + mỏ neo Việt Nam + scene.look.
  Nhân vật dưới `young_below` tuổi: negative thêm `young_negative` (elderly, white hair, deep wrinkles).
- Giữ mặt: Z-Image KHÔNG có IP-Adapter → chữ mô tả cố định + seed gốc cố định theo nhân vật chính của SHOT. IP-Adapter
  (plus-face, weight `shots.ip_weight` ~0,5) CHỈ khi SHOT có người rơi vào RealVisXL (dự phòng / cấu hình khác).
- Tự duyệt (shots.self_review, titi/shot_review.py): lỗi + tuổi nhân vật chính lệch bible > `age_tolerance` → blocker; rồi
  "cùng một người?" 0–10 so với SHOT đạt đầu tiên của từng nhân vật (`identity_min`). Không đạt → seed khác tối đa
  review_retries lần → cờ DUYỆT 2 (visual/shots/review.json).
- Cache theo nội dung prompt + negative + workflow: sửa một SHOT chỉ sinh lại SHOT đó. GPU 6 GB: khóa GPU dùng chung.
"""
from __future__ import annotations

import json
import re
import threading
import time
from pathlib import Path

from .config import Config
from .project import Story
from .script import ANGLES, parse, parse_shot  # noqa: F401  (ANGLES dùng ở nơi khác qua shots)
from .util import ROOT, TitiError, gpu_lock, log, read_json, read_text, sha1, write_json

ANGLE_EN = {"cận": "close-up shot", "trung": "medium shot", "toàn": "wide establishing shot", "": "cinematic shot"}
PEOPLE, NO_PEOPLE = "có_người", "không_người"

_MODELS_DEFAULT = {
    "zimage": {"workflow": "config/comfy_workflow_zimage.json", "cfg": 1.0, "base_pixels": 1536 * 864, "mult": 16},
    "realvis": {"workflow": "config/comfy_workflow_realvis.json", "workflow_ipa": "config/comfy_workflow_realvis_ipa.json",
                "cfg": 1.5, "base_pixels": 1024 * 1024, "mult": 64},
}


def settings(cfg: Config) -> dict:
    d = {"people_model": "zimage", "scenery_model": "realvis",
         "fallback_workflow": cfg.pipeline["comfy"]["workflow"], "ipadapter": True, "ip_weight": 0.5,
         "size": [1920, 1088], "size_vertical": [1088, 1920], "cast_size": 1024,
         "cfg": 1.5,   # chỉ cho SDXL base dự phòng
         "self_review": False, "review_retries": 2, "age_tolerance": 8, "identity_check": True, "identity_min": 6,
         "young_negative": "elderly, white hair, deep wrinkles", "young_below": 65}
    user = dict(cfg.pipeline.get("shots") or {})
    models = {k: dict(v) for k, v in _MODELS_DEFAULT.items()}
    for k, v in (user.pop("models", None) or {}).items():
        models[k] = {**models.get(k, {}), **(v or {})}
    d.update(user)
    d["models"] = models
    d["negative"] = negative_prompt(cfg, d.get("negative_extra") or "")
    return d


# ---------------- Việt hóa: chất liệu, negative, mỏ neo (config/vn_guard.yaml, config/scenes.yaml) ----------------
_GUARD: dict | None = None


def guard() -> dict:
    """config/vn_guard.yaml (đọc một lần): từ cấm/cảnh báo cho lint, negative chung, thay cụm rủi ro, câu chèn người Việt."""
    global _GUARD
    if _GUARD is None:
        from .util import read_yaml
        _GUARD = read_yaml(ROOT / "config" / "vn_guard.yaml")
    return _GUARD


def style_text(cfg: Config, style: str | None = None) -> str:
    """Chất liệu: một chuỗi duy nhất (characters.yaml → style_prompt). `style` truyền vào (chuỗi) thì dùng nguyên chuỗi đó."""
    return style if style else str(cfg.characters.get("style_prompt", ""))


_PAINTED = re.compile(r"paint|illustrat|brush|watercolou?r|anime|cartoon|sketch|drawing|concept art", re.I)


def is_painted(style: str) -> bool:
    return bool(_PAINTED.search(style or ""))


def negative_prompt(cfg: Config, extra: str = "", style: str | None = None) -> str:
    """Negative chung (vn_guard.yaml → negative: chữ + Trung/Nhật/cổ trang + chống "ma quỷ"/biến dạng) + phần theo chất liệu:
    chân thật → chặn nét vẽ (`realistic`); chất liệu tranh vẽ (nếu truyền `style` kiểu painting) → chặn ảnh chụp (`painted`)."""
    N = guard().get("negative") or {}
    parts = [*N.get("text", []), *N.get("china", []), *N.get("horror", [])]
    parts += N.get("painted", []) if is_painted(style_text(cfg, style)) else N.get("realistic", [])
    if extra:
        parts.append(extra.strip().strip(","))
    seen, out = set(), []
    for x in parts:
        if x and x.lower() not in seen:
            seen.add(x.lower())
            out.append(x)
    return ", ".join(out)


def _age(c: dict) -> int:
    try:
        return int(c.get("age") or 0)
    except (TypeError, ValueError):
        return 0


def shot_negative(S: dict, people: list[dict]) -> str:
    """Negative của một SHOT: chung + `young_negative` khi MỌI nhân vật có tuổi đều dưới `young_below` (không làm hỏng người già
    đứng chung khung)."""
    ages = [_age(c) for c in people if _age(c) > 0]
    young = S.get("young_negative") or ""
    if young and ages and max(ages) < int(S.get("young_below", 65)):
        return f"{S['negative']}, {young}"
    return S["negative"]


# Bối cảnh Việt: mô tả LLM hay chỉ ghi "ao dai" → SDXL vẽ thành kimono; ghi rõ dáng áo.
VN_TERMS = {
    "ao dai": "Vietnamese ao dai (long fitted tunic with high stand-up collar and side slits over loose trousers)",
}


def _wb(term: str) -> str:
    return rf"(?<!\w){re.escape(term)}(?!\w)"


def scrub_en(text: str) -> str:
    """Thay cụm tiếng Anh rủi ro (lantern, pagoda…) bằng chi tiết Việt hiện đại; bàn thờ → bàn thờ Việt có ảnh thờ, không chữ."""
    G = guard()
    for k, v in sorted((G.get("replace_en") or {}).items(), key=lambda kv: -len(kv[0])):
        text = re.sub(_wb(k), v, text, flags=re.I)
    alt = G.get("altar_en", "")
    if alt and re.search(r"\baltar\b", text, re.I) and not re.search(r"photo|portrait", text, re.I):
        text = re.sub(r"(?:(?:vietnamese|ancestral|family|wooden|small|the|an?) )*altar\b", alt, text, count=1, flags=re.I)
    return text


def vn_anchors(cfg: Config, scene: str | None, seed: int, text: str = "", n: int = 2) -> list[str]:
    """2 chi tiết Việt Nam hiện đại của mã cảnh (scenes.yaml → vn_anchors) + 1 chi tiết chủ đề (vn_topics: mâm cơm, Tết, cưới,
    bàn thờ) nếu mô tả nhắc tới. Chọn xác định theo seed của SHOT. Mỏ neo lấy đúng loại trong nhà / ngoài trời (is_exterior);
    bàn thờ chỉ ở cảnh giỗ/tang hoặc khi mô tả nhắc bàn thờ/giỗ."""
    import random
    rnd = random.Random(seed)
    sc = (cfg.scenes.get("scenes") or {}).get(scene or "", {}) or {}
    va = sc.get("vn_anchors") or []
    if isinstance(va, dict):
        kind = "exterior" if is_exterior(cfg, scene, text) else "interior"
        pool = list(va.get(kind) or va.get("interior" if kind == "exterior" else "exterior") or [])
    else:
        pool = list(va)
    low = (text or "").lower()
    topic = []
    for t in (cfg.scenes.get("vn_topics") or {}).values():
        if any(re.search(_wb(w.lower()), low) for w in t.get("when", [])):
            topic.append(rnd.choice(list(t.get("anchors") or [""])))
    out = rnd.sample(pool, min(n, len(pool))) + topic[:1]
    return [a for a in dict.fromkeys(out) if a]


def is_exterior(cfg: Config, scene: str | None, text: str = "") -> bool:
    """Khung hình ngoài trời? Từ trong mô tả SHOT/bản dịch (scenes.yaml → exterior_words / interior_words) thắng cờ outdoor của cảnh."""
    low = (text or "").lower()
    ext = sum(1 for w in cfg.scenes.get("exterior_words") or [] if re.search(_wb(w.lower()), low))
    inn = sum(1 for w in cfg.scenes.get("interior_words") or [] if re.search(_wb(w.lower()), low))
    if ext != inn:
        return ext > inn
    return bool(((cfg.scenes.get("scenes") or {}).get(scene or "", {}) or {}).get("outdoor"))


# ---------------- loại SHOT, seed ----------------
_NO_PEOPLE_RE = re.compile(r"(?<!\w)(?:không|vắng|chẳng|chưa)\s+(?:có\s+)?(?:một\s+)?(?:bóng\s+)?người(?!\w)", re.I)


def has_people(s: dict) -> bool:
    """Có người trong khung? Cột nhân vật khác rỗng, hoặc mô tả có danh từ chỉ người (vn_guard.yaml → person_words;
    "không người", "vắng người" được bỏ qua)."""
    if s.get("chars"):
        return True
    low = _NO_PEOPLE_RE.sub(" ", str(s.get("desc", ""))).lower()
    return any(re.search(_wb(w.lower()), low) for w in guard().get("person_words") or [])


def shot_kind(s: dict) -> str:
    return PEOPLE if has_people(s) else NO_PEOPLE


def shot_model(S: dict, s: dict) -> str:
    return S["people_model"] if shot_kind(s) == PEOPLE else S["scenery_model"]


def char_seed(st, key: str) -> int:
    """Seed gốc cố định của một nhân vật trong truyện (chân dung gốc + mọi SHOT mà nhân vật này đứng đầu cột nhân vật)."""
    return int(sha1(st.id, key)[:8], 16) % 2**31


def shot_seed(st, s: dict) -> int:
    """SHOT có nhân vật → seed gốc của nhân vật đầu tiên (giữ mặt trên Z-Image); không người → theo nội dung SHOT."""
    if s.get("chars"):
        return char_seed(st, s["chars"][0])
    return int(sha1(st.id, "shot", s.get("desc", ""), s.get("props", ""))[:8], 16) % 2**31


def retry_seed(seed0: int, k: int) -> int:
    return seed0 if k == 0 else (seed0 + 7919 * k) % 2**31


def _wf(path: str) -> Path:
    p = Path(path)
    return p if p.is_absolute() else ROOT / p


# ---------------- đọc kịch bản ----------------
def collect(cfg: Config, st: Story) -> list[dict]:
    """Danh sách SHOT theo thứ tự: n, beat, cảnh, nhân vật (key), góc, mô tả, đồ vật, có nằm trong SHORT không, loại (có/không người)."""
    b = st.bible()
    chars = b.get("characters", [])
    sc = parse(read_text(st.p("script.txt")))
    out, beat, scene, short_open = [], None, None, set()
    for e in sc.events:
        if e.kind == "BEAT":
            beat = e.value
        elif e.kind == "SCENE":
            scene = e.value
        elif e.kind == "SHORT_START":
            short_open.add(e.value)
        elif e.kind == "SHORT_END":
            short_open.discard(e.value)
        elif e.kind == "SHOT":
            sh = parse_shot(e.value)
            keys = sh["chars"] if sh["structured"] else detect_chars(sh["desc"], chars)
            s = {"n": len(out), "lineno": e.lineno, "beat": beat, "scene": scene, "angle": sh["angle"], "chars": keys,
                 "desc": sh["desc"], "props": sh["props"], "in_short": bool(short_open)}
            s["kind"] = shot_kind(s)
            out.append(s)
    return out


def detect_chars(text: str, chars: list[dict]) -> list[str]:
    """SHOT dạng thuần: nhân vật nào được nhắc (key hoặc tên gọi cuối của tên đầy đủ) trong mô tả."""
    t = " " + text.lower() + " "
    found = []
    for c in chars:
        names = {c["key"].replace("_", " ").lower(), str(c.get("name", "")).split()[-1].lower() if c.get("name") else ""}
        if any(n and re.search(rf"(?<!\w){re.escape(n)}(?!\w)", t) for n in names):
            found.append(c["key"])
    return found


# ---------------- prompt ----------------
def translate(cfg: Config, st: Story, shots: list[dict]) -> dict[str, str]:
    """Mô tả SHOT (tiếng Việt) → mô tả hình tiếng Anh, một lần gọi LLM cho mọi SHOT chưa dịch. Cache trong visual/shots/en.json."""
    path = st.p("visual", "shots", "en.json")
    cache = read_json(path, default={}) or {}
    todo = [s for s in shots if sha1(s["desc"], s["props"]) not in cache]
    if todo:
        from . import llm
        items = [{"id": sha1(s["desc"], s["props"]), "desc": s["desc"], "props": s["props"]} for s in todo]
        prompt = (ROOT / "prompts" / "shot_prompts.md").read_text(encoding="utf-8").replace("{{ITEMS_JSON}}", json.dumps(items, ensure_ascii=False))
        try:
            res = llm.complete_json(cfg, prompt, validate=lambda d: [x["id"] and x["en"] for x in d])
            cache.update({x["id"]: x["en"].strip() for x in res if isinstance(x, dict) and x.get("id")})
        except TitiError as e:
            log(f"  ⚠ không dịch được mô tả SHOT ({str(e)[:120]}) — dùng nguyên văn")
        write_json(path, cache)
    return {sha1(s["desc"], s["props"]): cache.get(sha1(s["desc"], s["props"]), s["desc"]) for s in shots}


def _vn(text: str) -> str:
    text = re.sub(r"áo dài", "ao dai", text or "", flags=re.I)
    for k, v in VN_TERMS.items():
        if v not in text:
            text = re.sub(rf"\b{re.escape(k)}\b", v, text, flags=re.I)
    return text


def _female(c: dict) -> bool:
    v = str(c.get("voice", "")).upper()
    if v.startswith(("NỮ", "NU")):
        return True
    if v.startswith("NAM"):
        return False
    return bool(re.search(r"\b(woman|girl|mother|grandmother|lady)\b", str(c.get("appearance", "")), re.I))


_ONES = ("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen "
         "eighteen nineteen").split()
_TENS = {2: "twenty", 3: "thirty", 4: "forty", 5: "fifty", 6: "sixty", 7: "seventy", 8: "eighty", 9: "ninety"}


def num_en(n: int) -> str:
    """56 → "fifty-six" (0–99; ngoài khoảng thì để số)."""
    if 0 <= n < 20:
        return _ONES[n]
    if 20 <= n < 100:
        t, o = divmod(n, 10)
        return _TENS[t] + (f"-{_ONES[o]}" if o else "")
    return str(n)


# tóc đã được bible tả màu → không chèn "black hair with few grey strands" (tránh mâu thuẫn tóc vàng/nâu/bạc)
_HAIR_COLOR = re.compile(r"\b(grey|gray|white|silver|blond|blonde|brown|dyed|red|auburn|salt-and-pepper|bleached)\b[^,;]*\bhair|"
                         r"\bhair\b[^,;]*\b(grey|gray|white|silver|blond|blonde|brown|dyed)\b", re.I)


def age_hint(c: dict) -> str:
    """Tuổi bằng chữ + mô tả cụ thể (model bỏ qua con số "56" trong appearance và hay vẽ già/trẻ đi).
    Vd 56 tuổi: "fifty-six year old woman, black hair with few grey strands, smooth skin, light smile lines"."""
    age = _age(c)
    if age <= 0:
        return ""
    fem = _female(c)
    w = "woman" if fem else "man"
    num = num_en(age)
    if age <= 12:
        return f"{num} year old Vietnamese {'girl' if fem else 'boy'}, small child body, childlike round face"
    if age <= 17:
        return f"{num} year old Vietnamese teenage {'girl' if fem else 'boy'}, youthful teenage face"
    hair_ok = not _HAIR_COLOR.search(str(c.get("appearance", "")))
    if age < 30:
        return f"{num} year old young {w}, youthful smooth skin"
    if age < 45:
        return f"{num} year old {w}, smooth skin, youthful adult face"
    if age < 55:
        return f"{num} year old {w}, " + ("black hair with a few grey strands, " if hair_ok else "") + "smooth skin, faint smile lines"
    if age < 65:
        return f"{num} year old {w}, " + ("black hair with few grey strands, " if hair_ok else "") + "smooth skin, light smile lines"
    if age < 75:
        return f"{num} year old {w}, grey hair, some wrinkles"
    if age < 80:
        return f"elderly {num} year old {w}, grey white hair, wrinkled face"
    return f"elderly {num} year old {w}, white hair, wrinkled face"


# cụm làm già trong appearance của bible — bỏ với nhân vật dưới 65 tuổi (mâu thuẫn "smooth skin")
_OLDER = re.compile(r"\b(deep|deeply|heavy|heavily)\b[^,;]*wrinkl|^\s*wrinkles?\s*$|^\s*wrinkled(\s+\w+)?\s*$|\bwhite hair\b|"
                    r"\belderly\b|\bsun-weathered\b|\bweathered\b", re.I)


def _strip_older(text: str, age: int) -> str:
    if not age or age >= 65:
        return text
    return ", ".join(x.strip() for x in text.split(",") if x.strip() and not _OLDER.search(x.strip()))


def face_traits(cfg: Config | None, c: dict) -> str:
    """Nét mặt cố định: bible "face" nếu có; không thì chọn xác định theo key gốc (biến thể tuổi dùng chung) từ
    characters.yaml → face_traits."""
    if c.get("face"):
        return str(c["face"])
    T = (cfg.characters.get("face_traits") if cfg else None) or {}
    base = str(c.get("variant_of") or c.get("key") or "")
    if not T or not base:
        return ""
    out = []
    for group, opts in T.items():
        opts = list(opts or [])
        if opts:
            out.append(opts[int(sha1(base, group)[:8], 16) % len(opts)])
    return ", ".join(out)


def appearance(c: dict, scene: str | None = None, cfg: Config | None = None) -> str:
    """Tuổi bằng chữ + nét mặt cố định + appearance của bible (trang phục, kiểu tóc, phụ kiện CỐ ĐỊNH). Bible có
    "outfits": {mã cảnh: appearance đầy đủ} thì cảnh đó dùng bản riêng (đổi trang phục theo cảnh, vẫn cố định trong cảnh)."""
    app = ((c.get("outfits") or {}).get(scene or "") if isinstance(c.get("outfits"), dict) else None) or c.get("appearance") or c.get("role", "")
    app = _strip_older(scrub_en(_vn(str(app))), _age(c))
    return ", ".join(x for x in (age_hint(c), face_traits(cfg, c), app) if x)


def char_index(b: dict) -> dict[str, dict]:
    """key → nhân vật. Biến thể tuổi ({"key": "Vy_10tuoi", "variant_of": "Vy", "age": 10, "appearance": …}) kế thừa các trường
    còn thiếu (tên, giọng, giới) từ nhân vật gốc; appearance/tuổi là của riêng biến thể."""
    chars = {c["key"]: c for c in b.get("characters", []) if isinstance(c, dict) and c.get("key")}
    out = {}
    for k, c in chars.items():
        base = chars.get(str(c.get("variant_of") or ""), {})
        out[k] = {**{x: y for x, y in base.items() if x not in ("outfits", "face")}, **c} if base else c
    return out


def shot_prompt(cfg: Config, st: Story, s: dict, en: str, style: str | None = None) -> str:
    """chất liệu + góc máy + mô tả SHOT (tiếng Anh) + appearance (tuổi bằng chữ, nét mặt, trang phục) + người Việt + mỏ neo
    Việt Nam + look. Không ghi "no text" vào prompt dương (gợi chữ); chặn chữ bằng negative."""
    b = st.bible()
    G = guard()
    look = {x.get("code"): x.get("look", "") for x in b.get("scenes", [])}.get(s.get("scene")) \
        or (cfg.scenes.get("scenes") or {}).get(s.get("scene") or "", {}).get("prompt", "")
    chars = char_index(b)
    people = [appearance(chars[k], s.get("scene"), cfg) for k in s.get("chars") or [] if k in chars]
    parts = [style_text(cfg, style), ANGLE_EN.get(s.get("angle", ""), ANGLE_EN[""]), scrub_en(_vn(en))]
    if people:
        parts.append(("solo, one person: " if len(people) == 1 else f"{len(people)} people: ") + "; ".join(people))
        parts.append(G.get("people_en", ""))
    elif not has_people(s):
        parts.append("no people")
    seed = int(s["seed"]) if s.get("seed") is not None else shot_seed(st, s)
    anchors = vn_anchors(cfg, s.get("scene"), seed, " ".join([s.get("desc", ""), s.get("props", ""), en]))
    if re.search(r"\baltar\b", f"{en} {look}", re.I):   # bàn thờ đã có trong mô tả/look → không nhắc lần hai
        anchors = [a for a in anchors if "altar" not in a.lower()]
    parts += [_vn(a) for a in anchors]
    parts += [scrub_en(_vn(look)), G.get("context_en", "")]
    return ", ".join(p.strip().rstrip(",.") for p in parts if p and p.strip())


def cast_prompt(cfg: Config, c: dict, style: str | None = None) -> str:
    # bán thân tự nhiên, nghiêng 3/4: chân dung thẻ nhìn thẳng nền trơn làm IP-Adapter kéo cả tư thế nhìn thẳng vào SHOT
    return (f"{style_text(cfg, style)}, solo, single person, natural half-body portrait of {appearance(c, None, cfg)}, "
            f"{guard().get('people_en', '')}, three-quarter view, neutral but relaxed expression, "
            "clean healthy skin, soft natural light, simple softly blurred indoor background")


# ---------------- GPU ----------------
class VramPeak:
    """Đo VRAM cao nhất (nvidia-smi, 0,5 s/lần) trong khi sinh ảnh."""

    def __init__(self):
        self.peak, self._stop = 0, threading.Event()
        self._t = threading.Thread(target=self._run, daemon=True)

    def _run(self):
        import subprocess
        while not self._stop.is_set():
            try:
                r = subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=5)
                self.peak = max(self.peak, int(r.stdout.strip().splitlines()[0]))
            except Exception:  # noqa: BLE001
                pass
            self._stop.wait(0.5)

    def __enter__(self):
        self._t.start()
        return self

    def __exit__(self, *a):
        self._stop.set()
        self._t.join(timeout=2)


def _gen(cfg: Config, wf: Path, values: dict, out: Path) -> Path:
    from .assets import comfy_run, fill_workflow
    return comfy_run(cfg, fill_workflow(wf, values), out, ("images",))


def plan(S: dict, model: str, with_ref: bool) -> list[tuple[str, str]]:
    """Thứ tự thử (tên, workflow): model chính (+IP-Adapter nếu model có workflow_ipa và có ảnh tham chiếu) → model còn lại
    → SDXL base. IP-Adapter không bao giờ đi với Z-Image (không có workflow_ipa)."""
    out = []
    for m in [model] + [x for x in S["models"] if x != model]:
        M = S["models"][m]
        if M.get("workflow_ipa") and with_ref and S.get("ipadapter"):
            out.append((f"{m}+ipa", M["workflow_ipa"]))
        out.append((m, M["workflow"]))
    out.append(("sdxl_base", S["fallback_workflow"]))
    return out


def wf_sig(S: dict, model: str, with_ref: bool) -> str:
    name, wf = plan(S, model, with_ref)[0]
    p = _wf(wf)
    return name + (p.read_text(encoding="utf-8") if p.exists() else "")


def generate(cfg: Config, prompt: str, out: Path, w: int, h: int, seed: int, ref, S: dict, stats: dict,
             model: str | None = None, neg: str | None = None) -> Path:
    """Sinh một ảnh theo plan(): lỗi thì sang bước sau. `ref`: tên ảnh đã upload hoặc hàm trả tên (gọi khi cần IP-Adapter).
    Ghi thời gian theo cách đã dùng vào stats["times"], cách cuối vào stats["last_mode"]."""
    from .assets import gen_size
    model = model or S["scenery_model"]
    neg = S["negative"] if neg is None else neg
    last = None
    for name, wf in plan(S, model, ref is not None):
        if name.endswith("+ipa") and stats.get("ipa_broken"):
            continue
        m = name.split("+")[0]
        M = S["models"].get(m) or {"cfg": S.get("cfg", 1.5), "base_pixels": int(cfg.pipeline["comfy"].get("base_pixels", 1024 * 1024)), "mult": 64}
        gw, gh = gen_size(w, h, int(M.get("base_pixels", 1024 * 1024)), int(M.get("mult", 64)))
        v = {"PROMPT": prompt, "NEG": neg, "SEED": seed, "W": w, "H": h, "GW": gw, "GH": gh, "CFG": float(M.get("cfg", 1.0))}
        if name.endswith("+ipa"):
            r = ref() if callable(ref) else ref
            if not r:
                continue
            v.update({"REF": r, "IPW": float(S["ip_weight"])})
        t = time.time()
        try:
            _gen(cfg, _wf(wf), v, out)
            stats.setdefault("times", {}).setdefault(name, []).append(round(time.time() - t, 1))
            stats["last_mode"] = name
            return out
        except TitiError as e:
            last = e
            log(f"  ⚠ {name} lỗi: {str(e)[:160]}")
            if name.endswith("+ipa"):
                stats["ipa_broken"] = str(e)[:300]   # không thử lại IP-Adapter cho các SHOT sau
    raise TitiError(f"Không sinh được ảnh: {last}")


def batch_order(S: dict, shots: list[dict]) -> list[str]:
    """Lô theo model: people_model trước (gồm chân dung gốc), rồi scenery_model, rồi model khác nếu cấu hình lạ."""
    used = [S["people_model"], S["scenery_model"]] + [s["model"] for s in shots]
    return list(dict.fromkeys(m for m in used if m))


def _label(cidx: dict, k: str) -> str:
    c = cidx.get(k, {})
    return f"{c.get('name') or k} ({'nữ' if _female(c) else 'nam'}, {c.get('age', '?')} tuổi)"


# ---------------- chạy ----------------
def run(cfg: Config, st: Story, *, only: list[int] | None = None, ipadapter: bool | None = None) -> dict:
    from .assets import comfy_alive, comfy_free, comfy_upload
    st.require("shots")
    S = settings(cfg)
    if ipadapter is not None:
        S["ipadapter"] = ipadapter
    if not comfy_alive(cfg):
        raise TitiError("ComfyUI không chạy — bật start_comfy.bat rồi chạy lại `titi shots`")
    shots = collect(cfg, st)
    if not shots:
        raise TitiError("Kịch bản chưa có [SHOT: …] nào (xem prompts/r2_write.md)")
    for s in shots:
        s["model"] = shot_model(S, s)
    d = st.p("visual", "shots")
    (d / "cast").mkdir(parents=True, exist_ok=True)
    b = st.bible()
    used = {k for s in shots for k in s["chars"]}
    cidx = char_index(b)
    cast = [cidx[k] for k in cidx if k in used]   # gồm cả biến thể tuổi (chân dung gốc riêng)
    en = translate(cfg, st, shots)
    review_on = bool(S.get("self_review"))
    ident_on = review_on and bool(S.get("identity_check"))
    tries = int(S.get("review_retries", 2)) if review_on else 0
    stats: dict = {}
    t0 = time.time()
    made = 0
    rv_path = d / "review.json"
    rv_data = read_json(rv_path, default={}) or {}
    rv_files: dict = rv_data.get("files") or {}
    rv_ident: dict = rv_data.get("identity") or {}
    rv_rows: list = []
    rows: dict[int, dict] = {}
    portraits: dict[str, Path] = {}
    refs: dict[str, str] = {}
    id_refs: dict[str, dict] = {}      # key → {"file", "n", "solo"}: SHOT đạt đầu tiên (ưu tiên SHOT một mình) để so mặt
    per_model: dict[str, dict] = {}

    def save_rv():
        write_json(rv_path, {**rv_data, "files": rv_files, "identity": rv_ident})

    def make_cast(model: str):
        nonlocal made
        for c in cast:   # chân dung gốc: seed gốc của nhân vật, cùng model với SHOT có người
            p = cast_prompt(cfg, c)
            seed = char_seed(st, c["key"])
            neg = shot_negative(S, [c])
            f = d / "cast" / f"{c['key']}_{sha1(p, seed, neg, wf_sig(S, model, False))[:10]}.png"
            if not f.exists():
                generate(cfg, p, f, S["cast_size"], S["cast_size"], seed, None, S, stats, model=model, neg=neg)
                made += 1
                log(f"  + chân dung {c['key']} ({stats.get('last_mode')})")
            portraits[c["key"]] = f

    def identity(s: dict, f: Path) -> dict | None:
        pairs = [{"key": k, "label": _label(cidx, k), "ref": id_refs[k]["file"],
                  "look": appearance(cidx[k], s.get("scene"), None)[:160]}
                 for k in s["chars"] if k in id_refs and id_refs[k]["file"] != f.name][:3]
        if not pairs:
            return None
        ck = f.name + "|" + ",".join(f"{p['key']}={p['ref']}" for p in pairs)
        r = rv_ident.get(ck)
        if r is None:
            from .shot_review import same_person
            r = same_person(cfg, f, pairs)
            rv_ident[ck] = r
            save_rv()
        lo = [v for v in (r.get("scores") or {}).values() if v is not None]
        r = {**r, "ok": not lo or min(lo) >= int(S.get("identity_min", 6)), "min": min(lo) if lo else None}
        return r

    def process(s: dict):
        nonlocal made
        seed0 = shot_seed(st, s)
        prompt = shot_prompt(cfg, st, {**s, "seed": seed0}, en[sha1(s["desc"], s["props"])])
        neg = shot_negative(S, [cidx[k] for k in s["chars"] if k in cidx])
        key0 = s["chars"][0] if s["chars"] and s["chars"][0] in cidx else None
        model = s["model"]
        use_ref = bool(key0 and S["ipadapter"] and S["models"].get(model, {}).get("workflow_ipa"))
        row = {**s, "prompt": prompt, "negative": neg, "seed": seed0, "ref": key0 if use_ref else None}
        want = only is None or s["n"] in only

        def ref():
            if key0 not in portraits:
                return None
            if key0 not in refs:
                refs[key0] = comfy_upload(cfg, portraits[key0])
            return refs[key0]

        sig = wf_sig(S, model, use_ref)

        def fname(tag: str, w: int, h: int, seed: int) -> Path:
            return d / f"shot_{s['n']:03d}_{tag}_{sha1(prompt, neg, w, h, seed, key0 if use_ref else None, S['ip_weight'] if use_ref else 0, sig)[:10]}.png"

        def make(tag: str, w: int, h: int, seed: int) -> Path:
            nonlocal made
            f = fname(tag, w, h, seed)
            if want and not f.exists():
                log(f"  SHOT {s['n']} ({tag}, {model}) {s['angle'] or '-'} {', '.join(s['chars']) or '-'}: {s['desc'][:60]}")
                generate(cfg, prompt, f, w, h, seed, ref if use_ref else None, S, stats, model=model, neg=neg)
                row.setdefault("mode", {})[tag] = stats.get("last_mode")
                made += 1
            return f

        # 16:9 — tự duyệt: lỗi/tuổi lệch → seed khác; đạt thì so mặt với SHOT tham chiếu của nhân vật; vẫn không đạt → cờ DUYỆT 2
        attempts, files = [], {}
        main = (_label(cidx, key0), _age(cidx[key0])) if key0 else None
        for k in range(tries + 1):
            seed = retry_seed(seed0, k)
            f = make("h", *S["size"], seed)
            files[seed] = f
            if not review_on or not f.exists():
                attempts.append({"file": f.name, "seed": seed, "ok": None})
                break
            rv = rv_files.get(f.name)
            if rv is None:
                from .shot_review import review_image
                people = [_label(cidx, x) for x in s["chars"] if x in cidx]
                rv = review_image(cfg, f, s["desc"] + (f" (đồ vật: {s['props']})" if s["props"] else ""), s["chars"],
                                  people=people, main=main, age_tolerance=int(S.get("age_tolerance", 8)))
                rv_files[f.name] = rv
                save_rv()
            att = {"file": f.name, "seed": seed, **{x: rv.get(x) for x in ("ok", "issues", "error", "main_age_est")}}
            if rv.get("ok") and not rv.get("error") and ident_on:
                idr = identity(s, f)
                if idr is not None:
                    att["identity"] = {"scores": idr.get("scores"), "min": idr.get("min"), "reasons": idr.get("reasons"),
                                       "error": idr.get("error")}
                    if not idr["ok"]:
                        att["ok"] = False
                        att["issues"] = list(att.get("issues") or []) + [f"không giống cùng một người (điểm {idr.get('min')}/10)"]
            attempts.append(att)
            if rv.get("error") or att.get("ok"):
                break
        final = attempts[-1]
        if review_on and attempts and not final.get("ok") and not final.get("error"):
            # không lần nào đạt hết: lấy lần qua tự duyệt có điểm mặt cao nhất, không có thì lần cuối
            passed = [a for a in attempts if (rv_files.get(a["file"]) or {}).get("ok")]
            if passed:
                final = max(passed, key=lambda a: (a.get("identity") or {}).get("min") or 0)
        seed = final["seed"]
        f = files[seed]
        if review_on and f.exists():
            flag = not final.get("ok") or bool(final.get("error"))
            rv_rows.append({"n": s["n"], "lineno": s["lineno"], "desc": s["desc"], "chars": s["chars"], "kind": s["kind"],
                            "model": model, "file": f.name, "ok": not flag, "flag": flag, "attempts": attempts,
                            "chosen": attempts.index(final)})
            row["review"] = {"ok": not flag, "attempts": len(attempts), "issues": final.get("issues") or [],
                             "error": final.get("error"), "identity": final.get("identity"), "main_age_est": final.get("main_age_est")}
            if flag:
                row["flag"] = True
            else:
                for k in s["chars"]:
                    solo = len(s["chars"]) == 1
                    if k not in id_refs or (solo and not id_refs[k]["solo"]):
                        id_refs[k] = {"file": f.name, "n": s["n"], "solo": solo}
        row["seed_used"] = seed
        row["file_h"] = f.name
        if s["in_short"]:   # 9:16 dùng seed đã chọn của bản ngang, cùng lô model
            row["file_v"] = make("v", *S["size_vertical"], seed).name
        rows[s["n"]] = row

    vram_all = 0
    with gpu_lock(cfg, "shots"):
        order = batch_order(S, shots)
        for m in order:
            batch = [s for s in shots if s["model"] == m]
            do_cast = m == S["people_model"] or (m == order[0] and S["people_model"] not in order)
            if not batch and not (do_cast and cast):
                continue
            n0, tb, times0 = made, time.time(), {k: len(v) for k, v in stats.get("times", {}).items()}
            log(f"  — lô {m}: {len(batch)} SHOT" + (f" + {len(cast)} chân dung gốc" if do_cast and cast else ""))
            with VramPeak() as vram:
                if do_cast:
                    make_cast(m)
                for s in batch:
                    process(s)
                comfy_free(cfg)   # nhả model trước lô sau
            gen_s = sum(sum(v[times0.get(k, 0):]) for k, v in stats.get("times", {}).items())
            per_model[m] = {"shots": len(batch), "generated": made - n0, "gen_s": round(gen_s, 1),
                            "wall_s": round(time.time() - tb, 1), "vram_peak_mb": vram.peak}
            vram_all = max(vram_all, vram.peak)
        if not portraits and cast:   # không lô nào sinh chân dung (cấu hình lạ) → vẫn cần thẻ nhân vật
            make_cast(S["people_model"])
            comfy_free(cfg)
    out_rows = [rows[s["n"]] for s in shots]
    if rv_rows:
        rv_rows.sort(key=lambda r: r["n"])
        flagged = [r for r in rv_rows if r["flag"]]
        calls = sum(len(r["attempts"]) for r in rv_rows)
        failed = sum(1 for r in rv_rows for a in r["attempts"] if not a.get("ok"))
        id_calls = sum(1 for r in rv_rows for a in r["attempts"] if a.get("identity"))
        summary = {"reviewed": len(rv_rows), "pass": len(rv_rows) - len(flagged), "flagged": len(flagged), "calls": calls,
                   "identity_calls": id_calls, "rejected_attempts": failed,
                   "reject_rate": round(failed / calls, 3) if calls else 0,
                   "regenerated_shots": sum(1 for r in rv_rows if len(r["attempts"]) > 1),
                   "regen_rate": round(sum(1 for r in rv_rows if len(r["attempts"]) > 1) / len(rv_rows), 3),
                   "identity_refs": {k: v["file"] for k, v in id_refs.items()}}
        write_json(rv_path, {"summary": summary,
                             "flagged": [{"n": r["n"], "lineno": r["lineno"], "file": r["file"], "desc": r["desc"], "chars": r["chars"],
                                          "issues": r["attempts"][r["chosen"]].get("issues") or [r["attempts"][r["chosen"]].get("error")]}
                                         for r in flagged],
                             "shots": rv_rows, "files": rv_files, "identity": rv_ident})
        log(f"  tự duyệt ảnh: {summary['pass']}/{len(rv_rows)} đạt · {len(flagged)} gắn cờ DUYỆT 2 · sinh lại {summary['regenerated_shots']} SHOT"
            f" → visual/shots/review.json")
    gpu_s = round(time.time() - t0, 1)
    times = {k: {"n": len(v), "avg_s": round(sum(v) / len(v), 1), "sum_s": round(sum(v), 1)} for k, v in stats.get("times", {}).items()}
    kinds = {PEOPLE: sum(1 for s in shots if s["kind"] == PEOPLE), NO_PEOPLE: sum(1 for s in shots if s["kind"] == NO_PEOPLE)}
    res = {"shots": len(shots), "kinds": kinds, "vertical": sum(1 for s in shots if s["in_short"]),
           "cast": {k: str(v.name) for k, v in portraits.items()}, "generated": made, "gpu_s": gpu_s, "vram_peak_mb": vram_all,
           "per_mode": times, "per_model": per_model, "ipa_broken": stats.get("ipa_broken")}
    write_json(d / "shots.json", {"summary": res, "shots": out_rows})
    log(f"✔ shots · {len(shots)} SHOT ({kinds[PEOPLE]} có người, {res['vertical']} có bản 9:16) · sinh {made} ảnh trong {gpu_s}s · "
        f"VRAM đỉnh {vram_all} MB · " + " · ".join(f"{m}: {v['generated']} ảnh {v['gen_s']}s" for m, v in per_model.items()))
    st.mark("shots", **{k: res[k] for k in ("shots", "generated", "gpu_s", "vram_peak_mb")})
    return res


# ---------------- thumbnail ----------------
def emotion_score(S: dict, desc: str) -> int:
    low = (desc or "").lower()
    return sum(1 for w in S.get("thumb_emotion_words") or [] if re.search(_wb(str(w).lower()), low))


def pick_climax(S: dict, rows: list[dict], peak) -> dict | None:
    """SHOT có người ở beat cao trào (không có thì beat kề, rồi cả truyện) có cảm xúc mạnh nhất (đếm từ trong
    shots.thumb_emotion_words); hòa thì ưu tiên cận/trung, ít người hơn, không bị cờ."""
    if not rows:
        return None
    ppl = [r for r in rows if r.get("chars") or r.get("kind") == PEOPLE]

    def near(r, k):
        try:
            return abs(int(r.get("beat")) - int(peak)) <= k
        except (TypeError, ValueError):
            return str(r.get("beat")) == str(peak) if k == 0 else False
    cand = [r for r in ppl if near(r, 0)] or [r for r in ppl if near(r, 1)] or ppl or rows
    return max(cand, key=lambda r: (emotion_score(S, r.get("desc", "")), r.get("angle") in ("cận", "trung"), not r.get("flag"),
                                    -len(r.get("chars") or []), -int(r.get("n", 0))))


def climax_image(cfg: Config, st: Story, out: Path) -> Path | None:
    """Ảnh thumbnail: SHOT có người ở beat cao trào (hook.peak_moment_beat) cảm xúc mạnh nhất, sinh lại bằng people_model
    (Z-Image) khung 1344×768, nhân vật lệch trái, chừa khoảng tối bên phải cho chữ. Không có SHOT/ComfyUI → None."""
    from .assets import comfy_alive, comfy_free
    data = read_json(st.p("visual", "shots", "shots.json"), default={}) or {}
    rows = data.get("shots") or []
    if not rows or not comfy_alive(cfg):
        return None
    S = settings(cfg)
    r = pick_climax(S, rows, (st.bible().get("hook") or {}).get("peak_moment_beat", ""))
    model = S["people_model"] if (r.get("chars") or r.get("kind") == PEOPLE) else S["scenery_model"]
    prompt = r["prompt"] + ", dramatic thumbnail composition, strong facial emotion, main subject on the left third, empty dark negative space on the right side"
    if out.exists():
        return out
    with gpu_lock(cfg, "thumb"):
        generate(cfg, prompt, out, 1344, 768, int(r.get("seed_used", r["seed"])), None, S, {}, model=model,
                 neg=r.get("negative") or S["negative"])
        comfy_free(cfg)
    log(f"  thumbnail từ SHOT {r['n']} (beat {r.get('beat')}, {model}): {r['desc'][:60]}")
    return out
