"""Sinh ảnh theo [SHOT] của chính truyện (chạy sau DUYỆT 1): `titi shots <id>`.

- Chân dung gốc mỗi nhân vật chính (seed cố định theo truyện) → visual/shots/cast/<key>.png: thẻ nhân vật + tham chiếu khuôn mặt.
- Mỗi SHOT → prompt tiếng Anh = style chung + góc máy + mô tả SHOT (LLM dịch, một lần cả truyện) + appearance nhân vật có mặt
  + scene.look + đồ vật. Khung 16:9; SHOT nằm trong đoạn SHORT có thêm bản 9:16.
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
         "negative": NEGATIVE}
    d.update(cfg.pipeline.get("shots") or {})
    return d


NEGATIVE = ("text, letters, words, writing, caption, chinese characters, kanji, hanzi, calligraphy, couplets, hanging scroll, "
            "banner, sign, signage, signature, artist signature, watermark, logo, "
            "kimono, japanese, chinese lantern, red lantern, hanfu, qipao, "
            "scar, scratch, wound, cut, blood, bruise, rash, blemish, skin spots, freckles, red marks on face, dirty skin, "
            "pale skin, grey skin, ghostly, horror, zombie, gloomy, gritty, grainy, rough messy brush strokes, "
            "duplicate person, twins, clone, "
            "photo, photograph, photorealistic, 3d render, deformed hands, extra fingers, blurry")

# Bối cảnh Việt: mô tả LLM hay chỉ ghi "ao dai" → SDXL vẽ thành kimono; ghi rõ dáng áo.
VN_TERMS = {
    "ao dai": "Vietnamese ao dai (long fitted tunic with high mandarin collar and side slits over loose trousers)",
}
VN_CONTEXT = "set in modern-day Vietnam, Vietnamese people and Vietnamese interior"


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
    if age >= 65:
        return f"elderly {w} about {age} years old, deeply wrinkled aged face, grey white hair"
    if age >= 45:
        return f"middle-aged {w} about {age} years old, mature aged face with visible wrinkles and crow's feet, greying hair"
    return ""


def appearance(c: dict) -> str:
    return ", ".join(x for x in (age_hint(c), _vn(c.get("appearance") or c.get("role", ""))) if x)


def shot_prompt(cfg: Config, st: Story, s: dict, en: str) -> str:
    """Không ghi "no text" vào prompt dương: chữ "text/letters" trong prompt dương lại gợi chữ; chặn chữ bằng negative (CFG > 1)."""
    b = st.bible()
    style = cfg.characters["style_prompt"]
    look = {x.get("code"): x.get("look", "") for x in b.get("scenes", [])}.get(s["scene"]) \
        or cfg.scenes["scenes"].get(s["scene"] or "", {}).get("prompt", "")
    chars = {c["key"]: c for c in b.get("characters", [])}
    people = [appearance(chars[k]) for k in s["chars"] if k in chars]
    parts = [style, ANGLE_EN.get(s["angle"], ANGLE_EN[""]), en]
    if people:
        parts.append(("solo, one person: " if len(people) == 1 else f"{len(people)} people: ") + "; ".join(people))
    else:
        parts.append("no people")
    parts += [_vn(look), VN_CONTEXT]
    return ", ".join(p.strip().rstrip(",.") for p in parts if p and p.strip())


def cast_prompt(cfg: Config, c: dict) -> str:
    return (f"{cfg.characters['style_prompt']}, solo, single person, head and shoulders portrait of {appearance(c)}, gentle calm expression, "
            "clean smooth warm healthy skin, bright lively eyes, looking at viewer, soft warm light, plain warm beige background")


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
    cast = [c for c in b.get("characters", []) if c["key"] in used]
    en = translate(cfg, st, shots)
    stats: dict = {}
    t0 = time.time()
    made = 0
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
            prompt = shot_prompt(cfg, st, s, en[sha1(s["desc"], s["props"])])
            seed = int(sha1(st.id, "shot", s["desc"], s["props"])[:8], 16) % 2**31
            key0 = s["chars"][0] if s["chars"] and s["chars"][0] in portraits else None
            row = {**s, "prompt": prompt, "seed": seed, "ref": key0}
            for tag, (w, h) in (("h", S["size"]), ("v", S["size_vertical"])):
                if tag == "v" and not s["in_short"]:
                    continue
                wf_sig = (Path(_wf(S["workflow_ipa"] if key0 and S["ipadapter"] else S["workflow"])).read_text(encoding="utf-8")
                          if _wf(S["workflow"]).exists() else "")
                f = d / f"shot_{s['n']:03d}_{tag}_{sha1(prompt, w, h, seed, key0, S['ipadapter'], S['ip_weight'], S['cfg'], S['negative'], wf_sig)[:10]}.png"
                if (only is None or s["n"] in only) and not f.exists():
                    ref = None
                    if key0 and S["ipadapter"]:
                        if key0 not in refs:
                            refs[key0] = comfy_upload(cfg, portraits[key0])
                        ref = refs[key0]
                    log(f"  SHOT {s['n']} ({tag}) {s['angle'] or '-'} {', '.join(s['chars']) or '-'}: {s['desc'][:60]}")
                    generate(cfg, prompt, f, w, h, seed, ref, S, stats)
                    row.setdefault("mode", {})[tag] = stats.get("last_mode")
                    made += 1
                row["file_" + tag] = f.name
            rows.append(row)
        comfy_free(cfg)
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
        generate(cfg, prompt, out, 1344, 768, int(r["seed"]) + 1, ref, S, {})
        comfy_free(cfg)
    log(f"  thumbnail từ SHOT {r['n']} (beat {r.get('beat')}): {r['desc'][:60]}")
    return out
