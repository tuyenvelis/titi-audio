"""ComfyUI chạy trên máy: gửi workflow API-format, chờ, tải đầu ra; nhả VRAM.

Dùng cho thumbnail mẫu B minh họa (gói A/B số 2: Z-Image Q5, dự phòng RealVisXL). Sinh âm (SFX) đã bỏ — legacy/sfx/.
Workflow là file JSON "API format" có chỗ thay: chuỗi %PROMPT% %NEG% trong văn bản và "%SEED%" "%W%" "%H%" "%GW%" "%GH%"
"%CFG%" (cả ngoặc kép → số).
"""
from __future__ import annotations

import json
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path

from .config import Config
from .util import ROOT, TitiError, log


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


def comfy_ensure(cfg: Config) -> None:
    """ComfyUI chưa chạy → tự bật bằng `comfy.start` (start_comfy.bat), chờ tới `comfy.start_wait_s`, in tiến độ.
    Không lên được → TitiError (bước thumbnail báo rõ, không lặng lẽ lùi về linh vật vì chưa bật máy)."""
    if comfy_alive(cfg):
        return
    import subprocess
    C = cfg.pipeline["comfy"]
    bat = Path(C.get("start") or "start_comfy.bat")
    bat = bat if bat.is_absolute() else ROOT / bat
    if not bat.exists():
        raise TitiError(f"ComfyUI không chạy ở {C['url']} và không thấy {bat} để bật")
    log(f"  ComfyUI chưa chạy → bật {bat.name}")
    subprocess.Popen(["cmd", "/c", str(bat)], cwd=str(ROOT), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    wait, t0 = float(C.get("start_wait_s", 300)), time.time()
    while time.time() - t0 < wait:
        time.sleep(5)
        if comfy_alive(cfg):
            log(f"  ✔ ComfyUI lên sau {time.time() - t0:.0f} s")
            return
        if int(time.time() - t0) % 30 < 5:
            log(f"  … chờ ComfyUI khởi động {time.time() - t0:.0f}/{wait:.0f} s")
    raise TitiError(f"Đã bật {bat.name} nhưng ComfyUI chưa lên sau {wait:.0f} s ({C['url']})")


def comfy_free(cfg: Config) -> bool:
    """Bảo ComfyUI (nếu đang chạy) nhả model khỏi VRAM — trước khi nạp VieNeu/Whisper trên GPU nhỏ. Không chạy thì bỏ qua."""
    try:
        _req(cfg.pipeline["comfy"]["url"].rstrip("/") + "/free", {"unload_models": True, "free_memory": True}, timeout=3)
        return True
    except Exception:  # noqa: BLE001
        return False


def gen_size(w: int, h: int, base_pixels: int = 1024 * 1024, mult: int = 64) -> tuple[int, int]:
    """Kích thước sinh gốc (%GW%×%GH%): cùng tỉ lệ với w×h, ~base_pixels điểm ảnh, bội số `mult`, không vượt w×h."""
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
    """Gửi workflow, chờ xong, tải file đầu ra đầu tiên thuộc `kinds` (images | audio) về `out`."""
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
