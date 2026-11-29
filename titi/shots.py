"""Sinh ảnh theo [SHOT] của chính truyện (chạy sau DUYỆT 1): `titi shots <id>`.

- Chân dung gốc mỗi nhân vật chính (seed cố định theo truyện) → visual/shots/cast/<key>.png: thẻ nhân vật + tham chiếu khuôn mặt.
- Mỗi SHOT → prompt tiếng Anh = chất liệu (style_preset) + góc máy + mô tả SHOT (LLM dịch, một lần cả truyện) + appearance
  nhân vật có mặt + người Việt + mỏ neo Việt Nam (scenes.yaml → vn_anchors) + scene.look. Negative chung: config/vn_guard.yaml.
  Khung 16:9; SHOT nằm trong đoạn SHORT có thêm bản 9:16.
- Tự duyệt ảnh (shots.self_review, titi/shot_review.py): không đạt → seed khác tối đa review_retries lần → cờ DUYỆT 2 (review.json).
- Biến thể tuổi trong bible (variant_of) có chân dung gốc riêng; IP-Adapter dùng đúng mặt của key gắn trong SHOT.
- IP-Adapter (khuôn mặt) cho SHOT có nhân vật, lấy chân dung gốc của nhân vật đầu tiên; trang phục/vóc dáng vẫn theo appearance.
  Lỗi/thiếu node → sinh lại không IP-Adapter; Lightning lỗi → SDXL base (comfy.workflow).
- Cache theo nội dung prompt + workflow: sửa một SHOT chỉ sinh lại SHOT đó. GPU 6 GB: khóa GPU dùng chung với bước giọng, /free khi xong.
"""
from __future__ import annotations

import json
import re
import threading
import time
from pathlib import Path

from .config import Config
from .project import Story
from .script import ANGLES, parse, parse_shot
from .util import ROOT, TitiError, gpu_lock, log, read_json, read_text, sha1, write_json

ANGLE_EN = {"cận": "close-up shot", "trung": "medium shot", "toàn": "wide establishing shot", "": "cinematic shot"}


def settings(cfg: Config) -> dict:
    d = {"workflow": "config/comfy_workflow_lightning.json", "workflow_ipa": "config/comfy_workflow_lightning_ipa.json",
         "fallback_workflow": cfg.pipeline["comfy"]["workflow"], "ipadapter": True, "ip_weight": 0.7,
         "size": [1920, 1088], "size_vertical": [1088, 1920], "cast_size": 1024,
         # CFG > 1 thì negative mới có tác dụng (CFG 1 = bỏ qua negative); Lightning 8 bước chịu được tới ~2
         "cfg": 1.5,
         "self_review": False, "review_retries": 2}
    d.update(cfg.pipeline.get("shots") or {})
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


def style_presets(cfg: Config) -> dict[str, str]:
    """Chất liệu ảnh: characters.yaml → style_presets (A, B, …) + "current" = style_prompt hiện tại."""
    p = {"current": cfg.characters.get("style_prompt", "")}
    p.update({str(k): str(v) for k, v in (cfg.characters.get("style_presets") or {}).items()})
    return p


def style_key(cfg: Config) -> str:
    return str((cfg.pipeline.get("shots") or {}).get("style_preset") or cfg.characters.get("style_preset") or "current")


def style_text(cfg: Config, style: str | None = None) -> str:
    """style None → preset đang chọn; style là khóa preset ("A") → chuỗi preset; còn lại coi là chuỗi chất liệu."""
    p = style_presets(cfg)
    if style is None:
        style = style_key(cfg)
    return p.get(style, style) if style in p else style


_PAINTED = re.compile(r"paint|illustrat|brush|watercolou?r|anime|cartoon|sketch|drawing|concept art", re.I)


def is_painted(style: str) -> bool:
    return bool(_PAINTED.search(style or ""))


def negative_prompt(cfg: Config, extra: str = "", style: str | None = None) -> str:
    """Negative chung (vn_guard.yaml → negative: chữ + Trung/Nhật/cổ trang + chống "ma quỷ"/biến dạng) + phần theo chất liệu:
    tranh vẽ → chặn ảnh chụp; điện ảnh/chân thật (A, B) → chặn nét vẽ. `style` như style_text (None = preset đang chọn)."""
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


def shot_seed(st, s: dict) -> int:
    return int(sha1(st.id, "shot", s.get("desc", ""), s.get("props", ""))[:8], 16) % 2**31


def _wf(path: str) -> Path:
    p = Path(path)
    return p if p.is_absolute() else ROOT / p


# ---------------- đọc kịch bản ----------------
def collect(cfg: Config, st: Story) -> list[dict]:
    """Danh sách SHOT theo thứ tự: n, beat, cảnh, nhân vật (key), góc, mô tả, đồ vật, có nằm trong SHORT không."""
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
            out.append({"n": len(out), "lineno": e.lineno, "beat": beat, "scene": scene, "angle": sh["angle"], "chars": keys,
                        "desc": sh["desc"], "props": sh["props"], "in_short": bool(short_open)})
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


def age_hint(c: dict) -> str:
    """Tuổi rõ bằng hình cho người lớn tuổi: SDXL bỏ qua con số "56" trong appearance và vẽ trẻ đi."""
    try:
        age = int(c.get("age") or 0)
    except (TypeError, ValueError):
        return ""
    w = "woman" if _female(c) else "man"
    if 0 < age <= 12:
        k = "girl" if _female(c) else "boy"
        return f"Vietnamese {k} child about {age} years old, small child body, childlike round face"
    if 0 < age <= 17:
        k = "girl" if _female(c) else "boy"
        return f"Vietnamese teenage {k} about {age} years old, youthful teenage face"
    # vừa đủ để model không vẽ trẻ đi, không quá tay (Z-Image vẽ bà 56 tuổi thành 65–70 với "deeply wrinkled")
    pro = "her" if w == "woman" else "his"
    dec = {4: "forties", 5: "fifties", 6: "sixties", 7: "seventies"}.get(age // 10, "")
    part = "early" if age % 10 <= 3 else ("mid" if age % 10 <= 6 else "late")
    if age >= 80:
        return f"elderly {w} in {pro} eighties, white hair, wrinkled face"
    if age >= 70:
        return f"elderly {w} in {pro} {part} {dec}, grey white hair, wrinkled face"
    if age >= 60:
        return f"{w} in {pro} {part} {dec}, greying hair, some wrinkles"
    if age >= 45:
        return f"{w} in {pro} {part} {dec}, a few grey strands, faint smile lines"
    return ""


def appearance(c: dict) -> str:
    return ", ".join(x for x in (age_hint(c), scrub_en(_vn(c.get("appearance") or c.get("role", "")))) if x)


def char_index(b: dict) -> dict[str, dict]:
    """key → nhân vật. Biến thể tuổi ({"key": "Vy_10tuoi", "variant_of": "Vy", "age": 10, "appearance": …}) kế thừa các trường
    còn thiếu (tên, giọng, giới) từ nhân vật gốc; appearance/tuổi là của riêng biến thể."""
    chars = {c["key"]: c for c in b.get("characters", []) if isinstance(c, dict) and c.get("key")}
    out = {}
    for k, c in chars.items():
        base = chars.get(str(c.get("variant_of") or ""), {})
        out[k] = {**base, **c} if base else c
    return out


def shot_prompt(cfg: Config, st: Story, s: dict, en: str, style: str | None = None) -> str:
    """style + góc máy + mô tả SHOT (tiếng Anh) + appearance (+ tuổi bằng hình) + người Việt + mỏ neo Việt Nam + look.
    Không ghi "no text" vào prompt dương: chữ "text/letters" trong prompt dương lại gợi chữ; chặn chữ bằng negative (CFG > 1)."""
    b = st.bible()
    G = guard()
    look = {x.get("code"): x.get("look", "") for x in b.get("scenes", [])}.get(s.get("scene")) \
        or (cfg.scenes.get("scenes") or {}).get(s.get("scene") or "", {}).get("prompt", "")
    chars = char_index(b)
    people = [appearance(chars[k]) for k in s.get("chars") or [] if k in chars]
    parts = [style_text(cfg, style), ANGLE_EN.get(s.get("angle", ""), ANGLE_EN[""]), scrub_en(_vn(en))]
    if people:
        parts.append(("solo, one person: " if len(people) == 1 else f"{len(people)} people: ") + "; ".join(people))
        parts.append(G.get("people_en", ""))
    else:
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
    return (f"{style_text(cfg, style)}, solo, single person, natural half-body portrait of {appearance(c)}, "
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


def generate(cfg: Config, prompt: str, out: Path, w: int, h: int, seed: int, ref: str | None, S: dict, stats: dict) -> Path:
    """Sinh một ảnh: Lightning (+ IP-Adapter nếu có ref) → không IP-Adapter → SDXL base. Ghi lại cách đã dùng vào stats."""
    from .assets import gen_size
    gw, gh = gen_size(w, h, int(cfg.pipeline["comfy"].get("base_pixels", 1024 * 1024)))
    v = {"PROMPT": prompt, "NEG": S["negative"], "SEED": seed, "W": w, "H": h, "GW": gw, "GH": gh, "CFG": float(S.get("cfg", 1.0))}
    tries = []
    if ref and S.get("ipadapter") and not stats.get("ipa_broken"):
        tries.append(("lightning+ipa", _wf(S["workflow_ipa"]), {**v, "REF": ref, "IPW": float(S["ip_weight"])}))
    tries += [("lightning", _wf(S["workflow"]), v), ("sdxl_base", _wf(S["fallback_workflow"]), v)]
    last = None
    for name, wf, vals in tries:
        t = time.time()
        try:
            _gen(cfg, wf, vals, out)
            stats.setdefault("times", {}).setdefault(name, []).append(round(time.time() - t, 1))
            stats["last_mode"] = name
            return out
        except TitiError as e:
            last = e
            log(f"  ⚠ {name} lỗi: {str(e)[:160]}")
            if name == "lightning+ipa":
                stats["ipa_broken"] = str(e)[:300]   # không thử lại IP-Adapter cho các SHOT sau
    raise TitiError(f"Không sinh được ảnh: {last}")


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
    d = st.p("visual", "shots")
    (d / "cast").mkdir(parents=True, exist_ok=True)
    b = st.bible()
    used = {k for s in shots for k in s["chars"]}
    cidx = char_index(b)
    cast = [cidx[k] for k in cidx if k in used]   # gồm cả biến thể tuổi (chân dung gốc riêng, IP-Adapter dùng đúng mặt)
    en = translate(cfg, st, shots)
    stats: dict = {}
    t0 = time.time()
    made = 0
    rv_path = d / "review.json"
    rv_data = read_json(rv_path, default={}) or {}
    rv_files: dict = rv_data.get("files") or {}
    rv_rows: list = []
    with gpu_lock(cfg, "shots"), VramPeak() as vram:
        portraits: dict[str, Path] = {}
        for c in cast:   # chân dung gốc, seed cố định theo truyện + nhân vật
            p = cast_prompt(cfg, c)
            seed = int(sha1(st.id, c["key"])[:8], 16) % 2**31
            f = d / "cast" / f"{c['key']}_{sha1(p, seed, S['cfg'], S['negative'])[:10]}.png"
            if not f.exists():
                generate(cfg, p, f, S["cast_size"], S["cast_size"], seed, None, {**S, "ipadapter": False}, stats)
                made += 1
                log(f"  + chân dung {c['key']}")
            portraits[c["key"]] = f
        refs: dict[str, str] = {}
        rows = []
        for s in shots:
            seed0 = shot_seed(st, s)
            prompt = shot_prompt(cfg, st, {**s, "seed": seed0}, en[sha1(s["desc"], s["props"])])
            key0 = s["chars"][0] if s["chars"] and s["chars"][0] in portraits else None
            row = {**s, "prompt": prompt, "seed": seed0, "ref": key0}
            want = only is None or s["n"] in only

            def fname(tag: str, w: int, h: int, seed: int) -> Path:
                wf_sig = (Path(_wf(S["workflow_ipa"] if key0 and S["ipadapter"] else S["workflow"])).read_text(encoding="utf-8")
                          if _wf(S["workflow"]).exists() else "")
                return d / f"shot_{s['n']:03d}_{tag}_{sha1(prompt, w, h, seed, key0, S['ipadapter'], S['ip_weight'], S['cfg'], S['negative'], wf_sig)[:10]}.png"

            def make(tag: str, w: int, h: int, seed: int) -> Path:
                nonlocal made
                f = fname(tag, w, h, seed)
                if want and not f.exists():
                    ref = None
                    if key0 and S["ipadapter"]:
                        if key0 not in refs:
                            refs[key0] = comfy_upload(cfg, portraits[key0])
                        ref = refs[key0]
                    log(f"  SHOT {s['n']} ({tag}) {s['angle'] or '-'} {', '.join(s['chars']) or '-'}: {s['desc'][:60]}")
                    generate(cfg, prompt, f, w, h, seed, ref, S, stats)
                    row.setdefault("mode", {})[tag] = stats.get("last_mode")
                    made += 1
                return f

            # 16:9 — tự duyệt (shots.self_review): không đạt → seed khác, tối đa review_retries lần; vẫn không đạt → cờ DUYỆT 2
            tries = int(S.get("review_retries", 2)) if S.get("self_review") else 0
            seed, f, attempts = seed0, None, []
            for k in range(tries + 1):
                seed = seed0 if k == 0 else (seed0 + 7919 * k) % 2**31
                f = make("h", *S["size"], seed)
                if not S.get("self_review") or not f.exists():
                    break
                rv = rv_files.get(f.name)
                if rv is None:
                    from .shot_review import review_image
                    people = [f"{k} ({'nữ' if _female(cidx[k]) else 'nam'}, {cidx[k].get('age', '?')} tuổi)"
                              for k in s["chars"] if k in cidx]
                    rv = review_image(cfg, f, s["desc"] + (f" (đồ vật: {s['props']})" if s["props"] else ""), s["chars"],
                                      people=people)
                    rv_files[f.name] = rv
                    write_json(rv_path, {**rv_data, "files": rv_files})
                attempts.append({"file": f.name, "seed": seed, **{x: rv.get(x) for x in ("ok", "issues", "error")}})
                if rv.get("ok") or rv.get("error"):
                    break
            if attempts:
                last = attempts[-1]
                flag = not last.get("ok") or bool(last.get("error"))
                rv_rows.append({"n": s["n"], "lineno": s["lineno"], "desc": s["desc"], "chars": s["chars"], "file": f.name,
                                "ok": bool(last.get("ok")) and not last.get("error"), "flag": flag, "attempts": attempts})
                row["review"] = {"ok": not flag, "attempts": len(attempts), "issues": last.get("issues") or [],
                                 "error": last.get("error")}
                if flag:
                    row["flag"] = True
            row["seed_used"] = seed
            row["file_h"] = f.name
            if s["in_short"]:   # 9:16 dùng seed đã đạt của bản ngang
                row["file_v"] = make("v", *S["size_vertical"], seed).name
            rows.append(row)
        comfy_free(cfg)
    if rv_rows:
        flagged = [r for r in rv_rows if r["flag"]]
        write_json(rv_path, {"summary": {"reviewed": len(rv_rows), "pass": len(rv_rows) - len(flagged), "flagged": len(flagged),
                                         "calls": sum(len(r["attempts"]) for r in rv_rows)},
                             "flagged": [{"n": r["n"], "lineno": r["lineno"], "file": r["file"], "desc": r["desc"],
                                          "issues": r["attempts"][-1].get("issues") or [r["attempts"][-1].get("error")]} for r in flagged],
                             "shots": rv_rows, "files": rv_files})
        log(f"  tự duyệt ảnh: {len(rv_rows) - len(flagged)}/{len(rv_rows)} đạt · {len(flagged)} gắn cờ DUYỆT 2 → visual/shots/review.json")
    gpu_s = round(time.time() - t0, 1)
    times = {k: {"n": len(v), "avg_s": round(sum(v) / len(v), 1)} for k, v in stats.get("times", {}).items()}
    res = {"shots": len(shots), "vertical": sum(1 for s in shots if s["in_short"]), "cast": {k: str(v.name) for k, v in portraits.items()},
           "generated": made, "gpu_s": gpu_s, "vram_peak_mb": vram.peak, "per_mode": times, "ipa_broken": stats.get("ipa_broken")}
    write_json(d / "shots.json", {"summary": res, "shots": rows})
    log(f"✔ shots · {len(shots)} SHOT ({res['vertical']} có bản 9:16) · sinh {made} ảnh trong {gpu_s}s · VRAM đỉnh {vram.peak} MB")
    st.mark("shots", **{k: res[k] for k in ("shots", "generated", "gpu_s", "vram_peak_mb")})
    return res


def climax_image(cfg: Config, st: Story, out: Path) -> Path | None:
    """Ảnh thumbnail từ SHOT cao trào của chính truyện (beat hook.peak_moment_beat): khung rộng 1344×768, nhân vật lệch trái,
    chừa khoảng tối bên phải cho chữ. Không có SHOT/ComfyUI → None (thumb.py dùng dự phòng)."""
    from .assets import comfy_alive, comfy_free, comfy_upload
    data = read_json(st.p("visual", "shots", "shots.json"), default={}) or {}
    rows = data.get("shots") or []
    if not rows or not comfy_alive(cfg):
        return None
    peak = str((st.bible().get("hook") or {}).get("peak_moment_beat", ""))
    cand = [r for r in rows if str(r.get("beat")) == peak] or rows
    r = max(cand, key=lambda x: (len(x.get("chars") or []), x.get("angle") != "toàn"))
    S = settings(cfg)
    prompt = r["prompt"] + ", dramatic thumbnail composition, main subject on the left third, empty dark negative space on the right side"
    if out.exists():
        return out
    ref = None
    cast = (data.get("summary") or {}).get("cast") or {}
    if r.get("ref") and S["ipadapter"] and r["ref"] in cast:
        ref = comfy_upload(cfg, st.p("visual", "shots", "cast", cast[r["ref"]]))
    with gpu_lock(cfg, "thumb"):
        generate(cfg, prompt, out, 1344, 768, int(r.get("seed_used", r["seed"])) + 1, ref, S, {})
        comfy_free(cfg)
    log(f"  thumbnail từ SHOT {r['n']} (beat {r.get('beat')}): {r['desc'][:60]}")
    return out
