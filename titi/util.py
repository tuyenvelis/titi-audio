"""Tiện ích dùng chung: đọc/ghi JSON-YAML, gọi ffmpeg, băm nội dung, định dạng thời gian."""
from __future__ import annotations

import hashlib
import json
import os
import random
import subprocess
import sys
import unicodedata
from pathlib import Path
from typing import Any, Iterable

ROOT = Path(__file__).resolve().parent.parent
IS_WIN = sys.platform == "win32"


class TitiError(RuntimeError):
    """Lỗi có thông điệp dành cho người vận hành (không cần traceback)."""


def nfc(s: str) -> str:
    """Tiếng Việt có 2 cách mã hóa dấu (dựng sẵn / tổ hợp). Luôn đưa về NFC trước khi so sánh."""
    return unicodedata.normalize("NFC", s)


def read_json(p: Path, default: Any = None) -> Any:
    p = Path(p)
    if not p.exists():
        if default is not None:
            return default
        raise TitiError(f"Không thấy file: {p}")
    return json.loads(p.read_text(encoding="utf-8"))


def write_json(p: Path, data: Any) -> None:
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, p)


def read_yaml(p: Path) -> Any:
    import yaml  # pyyaml

    return yaml.safe_load(Path(p).read_text(encoding="utf-8")) or {}


def read_text(p: Path) -> str:
    return nfc(Path(p).read_text(encoding="utf-8"))


def write_text(p: Path, s: str) -> None:
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(s, encoding="utf-8", newline="\n")


def sha1(*parts: Any) -> str:
    h = hashlib.sha1()
    for x in parts:
        h.update((x if isinstance(x, str) else json.dumps(x, sort_keys=True, ensure_ascii=False)).encode("utf-8"))
        h.update(b"\x00")
    return h.hexdigest()[:16]


def seeded(*parts: Any) -> random.Random:
    return random.Random(int(sha1(*parts), 16))


def run(cmd: list[str], *, cwd: Path | None = None, capture: bool = False, env: dict | None = None, check: bool = True) -> subprocess.CompletedProcess:
    """Chạy lệnh ngoài. Trên Windows, npx/npm là .cmd nên cần shell=True."""
    shell = IS_WIN and cmd and Path(cmd[0]).name in ("npx", "npm", "node_modules/.bin/hyperframes")
    e = {**os.environ, **(env or {})}
    r = subprocess.run(cmd, cwd=cwd, capture_output=capture, text=True, encoding="utf-8", errors="replace", env=e, shell=shell)
    if check and r.returncode != 0:
        tail = (r.stderr or r.stdout or "")[-2000:] if capture else ""
        raise TitiError(f"Lệnh lỗi ({r.returncode}): {' '.join(map(str, cmd))[:300]}\n{tail}")
    return r


def ffprobe_duration(p: Path) -> float:
    r = run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)], capture=True)
    return float(r.stdout.strip())


def ffmpeg(*args: str, capture: bool = False) -> subprocess.CompletedProcess:
    return run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *args], capture=capture)


def mmss(sec: float) -> str:
    sec = max(0, int(round(sec)))
    h, m, s = sec // 3600, (sec % 3600) // 60, sec % 60
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def srt_time(sec: float) -> str:
    ms = int(round(sec * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def chunks(xs: list, n: int) -> Iterable[list]:
    for i in range(0, len(xs), n):
        yield xs[i : i + n]


def env_value(name: str) -> str:
    """Biến môi trường, hoặc dòng NAME=... trong .env ở gốc repo (đã gitignore). Không bao giờ in/ghi giá trị ra."""
    if not name:
        return ""
    if os.environ.get(name):
        return os.environ[name]
    envf = ROOT / ".env"
    if envf.exists():
        for line in envf.read_text(encoding="utf-8-sig").splitlines():
            k, _, v = line.partition("=")
            if k.strip() == name:
                return v.strip().strip('"').strip("'")
    return ""


_DLL_HANDLES: list = []


def cuda_dlls() -> None:
    """Windows: cho ctranslate2 (faster-whisper) tìm cublas/cudnn CUDA 12 có sẵn trong torch/lib,
    khỏi cài thêm gói nvidia-*. Gọi trước khi import faster_whisper. Không có torch thì bỏ qua."""
    if not IS_WIN or _DLL_HANDLES:
        return
    import importlib.util
    spec = importlib.util.find_spec("torch")
    if not spec or not spec.origin:
        return
    lib = Path(spec.origin).parent / "lib"
    if (lib / "cublas64_12.dll").exists():
        _DLL_HANDLES.append(os.add_dll_directory(str(lib)))
        os.environ["PATH"] = str(lib) + os.pathsep + os.environ.get("PATH", "")


def whisper_dir(name: str) -> Path:
    """Thư mục thường (không symlink) chứa model faster-whisper `name` trong HF_HOME."""
    home = Path(os.environ.get("HF_HOME") or (ROOT / ".cache" / "huggingface"))
    return home / "whisper" / name


def whisper_model(name: str) -> str:
    """Đường dẫn model faster-whisper, tải về thư mục thường nếu chưa có. Windows không bật Developer Mode thì
    cache kiểu symlink của huggingface_hub lỗi (WinError 1314), nên không dùng cache mặc định."""
    if Path(name).exists():
        return name
    out = whisper_dir(name)
    if (out / "model.bin").exists():
        return str(out)
    from faster_whisper.utils import download_model
    log(f"  tải model Whisper {name} → {out}")
    return download_model(name, output_dir=str(out))


def log(msg: str) -> None:
    print(msg, flush=True)


def pid_alive(pid: int) -> bool:
    """Tiến trình còn chạy? (Windows: OpenProcess/GetExitCodeProcess — không dùng os.kill(pid, 0) vì trên Windows nó gửi Ctrl+C.)"""
    if pid <= 0:
        return False
    if IS_WIN:
        import ctypes
        k = ctypes.windll.kernel32
        h = k.OpenProcess(0x1000, False, int(pid))   # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return False
        code = ctypes.c_ulong()
        ok = k.GetExitCodeProcess(h, ctypes.byref(code))
        k.CloseHandle(h)
        return bool(ok) and code.value == 259          # STILL_ACTIVE
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


from contextlib import contextmanager  # noqa: E402


@contextmanager
def gpu_lock(cfg, what: str, wait_s: float | None = None, poll_s: float = 5.0):
    """GPU 6 GB: một việc nặng mỗi lúc (giọng, sinh ảnh, sinh âm). Khóa file .cache/gpu.lock; khóa của tiến trình đã chết thì bỏ."""
    import time as _t
    path = cfg.path("cache") / "gpu.lock"
    path.parent.mkdir(parents=True, exist_ok=True)
    wait_s = float(cfg.pipeline.get("gpu_lock_wait_s", 7200)) if wait_s is None else wait_s
    t0, told = _t.time(), False
    while True:
        try:
            fd = os.open(str(path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump({"pid": os.getpid(), "what": what, "since": int(_t.time())}, f)
            break
        except FileExistsError:
            try:
                info = json.loads(path.read_text(encoding="utf-8") or "{}")
            except (OSError, ValueError):
                info = {}
            if not pid_alive(int(info.get("pid", 0))):
                path.unlink(missing_ok=True)
                continue
            if _t.time() - t0 > wait_s:
                raise TitiError(f"GPU đang bận ({info.get('what')}, pid {info.get('pid')}) quá {wait_s:.0f}s")
            if not told:
                log(f"  GPU đang bận ({info.get('what')}) — chờ xong rồi chạy {what} …")
                told = True
            _t.sleep(poll_s)
    try:
        wait_gpu_free(cfg, what, wait_s - (_t.time() - t0))
        yield
    finally:
        path.unlink(missing_ok=True)


def gpu_used_mib() -> int | None:
    """VRAM đang dùng (MiB, cả máy) theo nvidia-smi; không có nvidia-smi → None."""
    try:
        r = subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"], capture_output=True,
                           text=True, timeout=10)
        return int(r.stdout.strip().splitlines()[0]) if r.returncode == 0 else None
    except (OSError, ValueError, IndexError, subprocess.TimeoutExpired):
        return None


def gpu_python_apps() -> list[str]:
    """Tiến trình python đang giữ GPU (Windows không báo VRAM từng tiến trình — chỉ để báo tên trong log)."""
    try:
        r = subprocess.run(["nvidia-smi", "--query-compute-apps=pid,process_name", "--format=csv,noheader"], capture_output=True,
                           text=True, timeout=10)
        return [x.strip() for x in r.stdout.splitlines() if "python" in x.lower() and str(os.getpid()) not in x.split(",")[0]]
    except (OSError, subprocess.TimeoutExpired):
        return []


def wait_gpu_free(cfg, what: str, wait_s: float) -> None:
    """Một việc GPU một lúc (chủ kênh 05/12/2026): tiến trình NGOÀI titi (so sánh giọng, ComfyUI đang sinh ảnh…) chiếm VRAM quá
    `gpu_busy_mib` thì chờ, báo trong log mỗi phút. Trước khi đo bảo ComfyUI nhả model (đang rảnh thì nhả ngay)."""
    import time as _t
    lim = int(cfg.pipeline.get("gpu_busy_mib", 0) or 0)
    if not lim:
        return
    try:
        from .comfy import comfy_free
        comfy_free(cfg)
    except Exception:  # noqa: BLE001
        pass
    t0, last = _t.time(), -1e9
    while True:
        used = gpu_used_mib()
        if used is None or used <= lim:
            if _t.time() - t0 > 1:
                log(f"  ✔ GPU rảnh ({used} MiB) sau {_t.time() - t0:.0f} s — chạy {what}")
            return
        if _t.time() - t0 > wait_s:
            raise TitiError(f"GPU bị tiến trình khác chiếm {used} MiB (> {lim}) quá {wait_s:.0f} s — {', '.join(gpu_python_apps()) or 'không rõ'}")
        if _t.time() - last >= 60:
            log(f"  GPU đang bị chiếm {used} MiB (> {lim} MiB) bởi {', '.join(gpu_python_apps()) or 'tiến trình khác'} — {what} chờ "
                f"({_t.time() - t0:.0f} s)")
            last = _t.time()
        _t.sleep(10)
