"""Đọc/ghi âm thanh qua ffmpeg (ống dẫn f32le) + numpy. Không cần soundfile/librosa."""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

import numpy as np

from .util import TitiError, ffmpeg, run

SR = 48000


def load(path: Path, sr: int = SR, channels: int = 1) -> np.ndarray:
    """Giải mã mọi định dạng → float32, shape (n,) nếu mono, (n, 2) nếu stereo."""
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-i", str(path), "-f", "f32le", "-acodec", "pcm_f32le", "-ac", str(channels), "-ar", str(sr), "-"]
    r = subprocess.run(cmd, capture_output=True)
    if r.returncode != 0:
        raise TitiError(f"Không đọc được âm thanh {path}: {r.stderr.decode('utf-8', 'replace')[-300:]}")
    a = np.frombuffer(r.stdout, dtype=np.float32)
    return a.reshape(-1, channels) if channels > 1 else a.copy()


def save_wav(path: Path, a: np.ndarray, sr: int = SR) -> None:
    """Ghi WAV 24-bit qua ffmpeg (nhận float32)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    ch = 1 if a.ndim == 1 else a.shape[1]
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "f32le", "-ar", str(sr), "-ac", str(ch), "-i", "-", "-c:a", "pcm_s24le", str(path)]
    r = subprocess.run(cmd, input=np.ascontiguousarray(a, dtype=np.float32).tobytes(), capture_output=True)
    if r.returncode != 0:
        raise TitiError(f"Không ghi được {path}: {r.stderr.decode('utf-8', 'replace')[-300:]}")


def db(x: float) -> float:
    return 20 * np.log10(max(x, 1e-9))


def gain(d: float) -> float:
    return float(10 ** (d / 20))


def rms_active(a: np.ndarray, floor_db: float = -45) -> float:
    """RMS chỉ tính trên các khung 20 ms có tiếng (bỏ khoảng lặng)."""
    m = a if a.ndim == 1 else a.mean(axis=1)
    n = 960
    k = len(m) // n
    if k == 0:
        return float(np.sqrt(np.mean(m**2) + 1e-12))
    fr = m[: k * n].reshape(k, n)
    r = np.sqrt((fr**2).mean(axis=1) + 1e-12)
    act = r[r > gain(floor_db)]
    return float(np.sqrt(np.mean(act**2))) if len(act) else float(r.mean())


def trim(a: np.ndarray, thresh_db: float = -45, pad_s: float = 0.03, sr: int = SR) -> np.ndarray:
    m = np.abs(a if a.ndim == 1 else a.mean(axis=1))
    idx = np.where(m > gain(thresh_db))[0]
    if not len(idx):
        return a[:0]
    pad = int(pad_s * sr)
    return a[max(0, idx[0] - pad) : min(len(a), idx[-1] + pad)]


def fade(a: np.ndarray, fin: float, fout: float, sr: int = SR) -> np.ndarray:
    a = a.copy()
    ni, no = min(len(a), int(fin * sr)), min(len(a), int(fout * sr))
    shape = (-1, 1) if a.ndim == 2 else (-1,)
    if ni:
        a[:ni] *= np.linspace(0, 1, ni, dtype=np.float32).reshape(shape)
    if no:
        a[-no:] *= np.linspace(1, 0, no, dtype=np.float32).reshape(shape)
    return a


def pitch_shift(src: Path, dst: Path, factor: float, sr: int = 24000) -> None:
    """Đổi cao độ giữ nguyên tốc độ (asetrate + atempo) — chạy trên mọi bản ffmpeg."""
    ffmpeg("-i", str(src), "-af", f"asetrate={int(sr * factor)},aresample={sr},atempo={1 / factor:.5f}", str(dst))


def pitch_tempo(src: Path, dst: Path, pitch: float = 1.0, speed: float = 1.0, sr: int = 24000) -> None:
    """Đổi cao độ (hệ số tần số) và tốc độ (giữ cao độ) trong một lần ffmpeg. speed 0.93 = chậm hơn 7%."""
    if not (0.5 <= speed / pitch <= 2.0):
        raise TitiError(f"tốc độ/cao độ ngoài khoảng atempo: speed={speed}, pitch={pitch}")
    chain = [f"asetrate={int(round(sr * pitch))}", f"aresample={sr}"] if abs(pitch - 1.0) > 1e-3 else []
    chain.append(f"atempo={speed / pitch:.5f}")
    ffmpeg("-i", str(src), "-af", ",".join(chain), str(dst))


def loudnorm(src: Path, dst: Path, lufs: float, tp: float, *, raw_f32: tuple[int, int] | None = None) -> dict:
    """Chuẩn hóa EBU R128 hai lượt. raw_f32=(sr, channels) khi src là file f32le thô."""
    inp = ["-f", "f32le", "-ar", str(raw_f32[0]), "-ac", str(raw_f32[1])] if raw_f32 else []
    r = run(["ffmpeg", "-hide_banner", "-nostats", *inp, "-i", str(src), "-af", f"loudnorm=I={lufs}:TP={tp}:LRA=11:print_format=json", "-f", "null", "-"], capture=True)
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", r.stderr, re.S)
    if not m:
        raise TitiError("loudnorm không trả số đo")
    meas = json.loads(m.group(0))
    af = (f"loudnorm=I={lufs}:TP={tp}:LRA=11:measured_I={meas['input_i']}:measured_TP={meas['input_tp']}:"
          f"measured_LRA={meas['input_lra']}:measured_thresh={meas['input_thresh']}:offset={meas['target_offset']}:linear=true")
    ffmpeg(*inp, "-i", str(src), "-af", af, "-ar", str(raw_f32[0] if raw_f32 else SR), "-c:a", "pcm_s24le", str(dst))
    return meas


def measure(path: Path) -> dict:
    """Độ lớn tích hợp (LUFS) và đỉnh thật (dBTP) của một file."""
    r = run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-af", "ebur128=peak=true", "-f", "null", "-"], capture=True)
    tail = r.stderr[r.stderr.rfind("Summary:"):]
    i = re.search(r"I:\s*(-?[\d.]+) LUFS", tail)
    p = re.search(r"Peak:\s*(-?[\d.]+) dBFS", tail)
    return {"lufs": float(i.group(1)) if i else None, "true_peak": float(p.group(1)) if p else None}


def silences(path: Path, noise_db: float = -50, min_s: float = 3.0) -> list[tuple[float, float]]:
    r = run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-af", f"silencedetect=noise={noise_db}dB:d={min_s}", "-f", "null", "-"], capture=True)
    starts = [float(x) for x in re.findall(r"silence_start: (-?[\d.]+)", r.stderr)]
    ends = [float(x) for x in re.findall(r"silence_end: (-?[\d.]+)", r.stderr)]
    return list(zip(starts, ends))
