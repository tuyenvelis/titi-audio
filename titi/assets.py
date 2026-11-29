"""Thư viện hình minh họa và sinh ảnh qua ComfyUI (chạy trên máy).

assets/visual/bg/<mã cảnh>/*.png          nền 16:9 (khuyên ≥ 2400×1350 để camera lia không vỡ)
assets/visual/char/<nguyên mẫu>/<cảm xúc>_NN.png   chân dung vuông
assets/visual/usage_log.json               chống lặp giữa các truyện (như SFX)

ComfyUI: lưu workflow ở dạng "API format" vào config/comfy_workflow.json, thay chữ trong node prompt bằng %PROMPT%,
%NEG%, và các giá trị seed/kích thước bằng "%SEED%", "%W%", "%H%" (để trong ngoặc kép, code tự đổi sang số).
Model nào cũng được (SDXL, Flux…): workflow quyết định, code không phụ thuộc.
"""
from __future__ import annotations

import json
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path

from .config import Config
from .util import ROOT, TitiError, log, read_json, seeded, write_json

IMG = {".png", ".jpg", ".jpeg", ".webp"}


def bg_files(cfg: Config, scene: str) -> list[Path]:
    d = cfg.visual_root / "bg" / scene
    return sorted(p for p in d.glob("*") if p.suffix.lower() in IMG) if d.exists() else []


def char_files(cfg: Config, archetype: str, emotion: str | None = None) -> list[Path]:
    d = cfg.visual_root / "char" / archetype
    if not d.exists():
        return []
    fs = sorted(p for p in d.glob("*") if p.suffix.lower() in IMG)
    if emotion:
        sel = [p for p in fs if p.stem.startswith(emotion)]
        return sel or [p for p in fs if p.stem.startswith("bình_thường")] or fs
    return fs


def status(cfg: Config) -> dict:
    bg = {s: len(bg_files(cfg, s)) for s in cfg.scene_codes}
    ch = {a: {e: len([p for p in char_files(cfg, a) if p.stem.startswith(e)]) for e in cfg.characters["emotions_for_portraits"]} for a in cfg.archetypes}
    return {"bg": bg, "char": ch}


class Picker:
    def __init__(self, cfg: Config, story_id: str):
        self.cfg, self.story = cfg, story_id
        self.path = cfg.visual_root / "usage_log.json"
        self.usage = read_json(self.path, default={"stories": {}})
        self.rng = seeded("visual", story_id)
        self.used: dict[str, list[str]] = {}

    def pick(self, key: str, fs: list[Path]) -> Path:
        if not fs:
            raise TitiError(f"Thiếu ảnh cho '{key}' — chạy `titi assets status` / `titi assets gen`")
        used = self.used.setdefault(key, [])
        prev = [v.get(key, []) for k, v in sorted(self.usage["stories"].items()) if k != self.story][-1:] or [[]]
        pool = [f for f in fs if f.name not in used and f.name not in prev[0][:1]] or [f for f in fs if f.name not in used] or fs
        f = self.rng.choice(pool)
        used.append(f.name)
        return f

    def save(self) -> None:
        self.usage["stories"][self.story] = self.used
        write_json(self.path, self.usage)


# ---------------- ComfyUI ----------------
def _req(url: str, data: dict | None = None, timeout: int = 60):
    req = urllib.request.Request(url, data=json.dumps(data).encode() if data is not None else None, headers={"content-type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def comfy_alive(cfg: Config) -> bool:
    try:
        _req(cfg.pipeline["comfy"]["url"].rstrip("/") + "/system_stats", timeout=3)
        return True
    except Exception:  # noqa: BLE001
        return False


def comfy_upload(cfg: Config, path: Path) -> str:
    """Tải ảnh lên thư mục input của ComfyUI (POST /upload/image) → tên dùng cho node LoadImage."""
    import uuid
    boundary = uuid.uuid4().hex
    data = Path(path).read_bytes()
    crlf = "\r\n"
    head = "".join([
        f"--{boundary}{crlf}Content-Disposition: form-data; name=\"overwrite\"{crlf}{crlf}true{crlf}",
        f"--{boundary}{crlf}Content-Disposition: form-data; name=\"subfolder\"{crlf}{crlf}titi{crlf}",
        f"--{boundary}{crlf}Content-Disposition: form-data; name=\"image\"; filename=\"{Path(path).name}\"{crlf}",
        f"Content-Type: image/png{crlf}{crlf}",
    ])
    body = head.encode() + data + f"{crlf}--{boundary}--{crlf}".encode()
    req = urllib.request.Request(cfg.pipeline["comfy"]["url"].rstrip("/") + "/upload/image", data=body,
                                 headers={"content-type": f"multipart/form-data; boundary={boundary}"})
    with urllib.request.urlopen(req, timeout=60) as r:
        d = json.loads(r.read())
    return f"{d['subfolder']}/{d['name']}" if d.get("subfolder") else d["name"]


def comfy_free(cfg: Config) -> bool:
    """Bảo ComfyUI (nếu đang chạy) nhả model khỏi VRAM — trước khi nạp VieNeu/Whisper trên GPU nhỏ. Không chạy thì bỏ qua."""
    try:
        _req(cfg.pipeline["comfy"]["url"].rstrip("/") + "/free", {"unload_models": True, "free_memory": True}, timeout=3)
        return True
    except Exception:  # noqa: BLE001
        return False


def gen_size(w: int, h: int, base_pixels: int = 1024 * 1024, mult: int = 64) -> tuple[int, int]:
    """Kích thước sinh gốc (%GW%×%GH%): cùng tỉ lệ với w×h, ~base_pixels điểm ảnh (SDXL ~1 MP), bội số 64, không vượt w×h.
    Workflow sinh ở cỡ này rồi phóng lên w×h (hires fix) — tránh bố cục lặp khi sinh thẳng 2 MP."""
    s = min(1.0, (base_pixels / (w * h)) ** 0.5)
    return max(mult, round(w * s / mult) * mult), max(mult, round(h * s / mult) * mult)


def fill_workflow(path: Path, values: dict) -> dict:
    """Workflow API-format + chỗ thay: chuỗi %KEY% (trong văn bản) và "%KEY%" (cả ngoặc kép → số)."""
    if not path.exists():
        raise TitiError(f"Chưa có workflow ComfyUI ở {path}")
    txt = path.read_text(encoding="utf-8")
    for k, v in values.items():
        if isinstance(v, str):
            txt = txt.replace(f"%{k}%", json.dumps(v)[1:-1])
        else:
            txt = txt.replace(f'"%{k}%"', json.dumps(v))
    left = sorted(set(re.findall(r"%([A-Z]{1,12})%", txt)))
    if left:
        raise TitiError(f"Workflow {path.name} còn chỗ chưa thay: {', '.join(left)}")
    return json.loads(txt)


def comfy_run(cfg: Config, wf: dict, out: Path, kinds: tuple[str, ...] = ("images",)) -> Path:
    """Gửi workflow, chờ xong, tải file đầu ra đầu tiên thuộc `kinds` (images | audio) về `out`. Xong thì nhả VRAM nếu cấu hình."""
    C = cfg.pipeline["comfy"]
    base = C["url"].rstrip("/")
    try:
        pid = json.loads(_req(f"{base}/prompt", {"prompt": wf}))["prompt_id"]
    except Exception as e:  # noqa: BLE001
        raise TitiError(f"Không gửi được tới ComfyUI {base} (chạy start_comfy.bat?): {e}") from None
    t0 = time.time()
    while time.time() - t0 < C.get("timeout_s", 600):
        hist = json.loads(_req(f"{base}/history/{pid}"))
        if pid in hist:
            status = hist[pid].get("status") or {}
            for node in hist[pid]["outputs"].values():
                for kind in kinds:
                    for im in node.get(kind, []):
                        q = urllib.parse.urlencode({"filename": im["filename"], "subfolder": im.get("subfolder", ""), "type": im.get("type", "output")})
                        out.parent.mkdir(parents=True, exist_ok=True)
                        out.write_bytes(_req(f"{base}/view?{q}", timeout=300))
                        return out
            msg = next((m[1].get("exception_message", "") for m in status.get("messages", []) if m and m[0] == "execution_error"), "")
            raise TitiError(f"ComfyUI chạy xong nhưng không có đầu ra {kinds}" + (f": {msg[:300]}" if msg else ""))
        time.sleep(1.5)
    raise TitiError("ComfyUI quá thời gian chờ")


def comfy_generate(cfg: Config, prompt: str, out: Path, w: int, h: int, seed: int) -> Path:
    C = cfg.pipeline["comfy"]
    wf_path = Path(C["workflow"])
    wf_path = wf_path if wf_path.is_absolute() else ROOT / wf_path
    if not wf_path.exists():
        raise TitiError(f"Chưa có workflow ComfyUI ở {wf_path} (xem docs/VISUAL.md)")
    gw, gh = gen_size(w, h, int(C.get("base_pixels", 1024 * 1024)))
    from .shots import negative_prompt   # negative chung (config/vn_guard.yaml): chữ, Trung/Nhật/cổ trang, chống "ma quỷ"
    wf = fill_workflow(wf_path, {"PROMPT": prompt, "NEG": negative_prompt(cfg), "SEED": seed,
                                 "W": w, "H": h, "GW": gw, "GH": gh})
    return comfy_run(cfg, wf, out, ("images",))


EMO_EN = {"bình_thường": "neutral calm expression", "giận": "angry furious expression", "khóc": "crying with tears",
          "lạnh_lùng": "cold disdainful expression", "sợ": "frightened expression", "vui": "gentle smile",
          "mỉa_mai": "sarcastic smirk", "thì_thầm": "secretive whispering look"}


def _style(cfg: Config, extra: str) -> str:
    """Phong cách đứng ĐẦU prompt (SDXL coi trọng từ đầu câu) — chất liệu duy nhất (shots.style_text = characters.yaml → style_prompt);
    cuối prompt luôn có bối cảnh Việt Nam hiện đại (config/vn_guard.yaml)."""
    from .shots import _vn, guard, scrub_en, style_text
    return f"{style_text(cfg)}, {scrub_en(_vn(extra))}, {guard().get('context_en', '')}"


def bg_prompt(cfg: Config, scene: str) -> str:
    sc = cfg.scenes["scenes"].get(scene)
    if not sc:
        raise TitiError(f"Mã cảnh '{scene}' không có trong scenes.yaml")
    from .shots import vn_anchors
    anchors = ", ".join(vn_anchors(cfg, scene, 0, "", n=3))
    return _style(cfg, f"{sc['prompt']}, {anchors}, wide establishing shot, no people in foreground")


def portrait_prompt(cfg: Config, archetype: str, emotion: str) -> str:
    a = cfg.characters["archetypes"].get(archetype)
    if not a:
        raise TitiError(f"Nguyên mẫu '{archetype}' không có trong characters.yaml")
    from .shots import guard
    return _style(cfg, f"portrait of {a['prompt']}, {guard().get('people_en', '')}, {EMO_EN.get(emotion, emotion)}, "
                       "head and shoulders, plain dark background")


def thumb_prompt(cfg: Config, scene_text: str) -> str:
    from .shots import guard
    return _style(cfg, f"{scene_text}, {guard().get('people_en', '')}, dramatic composition, strong facial emotion")


def gen_backgrounds(cfg: Config, scene: str, n: int) -> list[Path]:
    p = bg_prompt(cfg, scene)
    d = cfg.visual_root / "bg" / scene
    k0 = len(bg_files(cfg, scene))
    out = []
    for k in range(n):
        f = comfy_generate(cfg, p, d / f"{scene}_{k0 + k + 1:02d}.png", 1920, 1088, seed=int(time.time() * 1000) % 2**31 + k)
        log(f"  + {f.relative_to(cfg.visual_root)}")
        out.append(f)
    comfy_free(cfg)   # nhả VRAM cho bước giọng (GPU 6 GB)
    return out


def gen_portraits(cfg: Config, archetype: str, n: int, emotions: list[str] | None = None) -> list[Path]:
    portrait_prompt(cfg, archetype, "bình_thường")  # kiểm tra nguyên mẫu trước khi gọi ComfyUI
    out = []
    for emo in emotions or cfg.characters["emotions_for_portraits"]:
        k0 = len([p for p in char_files(cfg, archetype) if p.stem.startswith(emo)])
        for k in range(n):
            p = portrait_prompt(cfg, archetype, emo)
            f = comfy_generate(cfg, p, cfg.visual_root / "char" / archetype / f"{emo}_{k0 + k + 1:02d}.png", 1024, 1024,
                               seed=int(time.time() * 1000) % 2**31 + k)
            log(f"  + {f.relative_to(cfg.visual_root)}")
            out.append(f)
    comfy_free(cfg)   # nhả VRAM cho bước giọng (GPU 6 GB)
    return out
