"""Đọc/ghi âm thanh qua ffmpeg (ống dẫn f32le) + numpy. Không cần soundfile/librosa."""
from __future__ import annotations

import json
import re
import subprocess
from functools import lru_cache
from pathlib import Path

import numpy as np

from .util import TitiError, ffmpeg, run

SR = 48000


def load(path: Path, sr: int = SR, channels: int = 1, af: str = "") -> np.ndarray:
    """Giải mã mọi định dạng → float32, shape (n,) nếu mono, (n, 2) nếu stereo. af: chuỗi bộ lọc ffmpeg áp lúc đọc."""
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-i", str(path), *(["-af", af] if af else []),
           "-f", "f32le", "-acodec", "pcm_f32le", "-ac", str(channels), "-ar", str(sr), "-"]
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


def level_line(a: np.ndarray, target_db: float, peak_db: float) -> tuple[np.ndarray, float]:
    """Một câu giọng → đúng mức chuẩn `target_db` (RMS trên khung có tiếng), đỉnh vượt `peak_db` thì hạ cả câu (không kẹp đỉnh).
    → (câu đã chuẩn, mức thật dB). Mọi câu ra cùng mức, KHÔNG theo cảm xúc (chủ kênh 03/12/2026 sau p004: câu thì thầm / sợ
    tụt nghe không rõ)."""
    r = rms_active(a)
    if r <= 1e-6:
        return a, db(r)
    y = a * (gain(target_db) / r)
    pk = float(np.abs(y).max(initial=0.0))
    if pk > gain(peak_db):
        y = y * (gain(peak_db) / pk)
    return y.astype(np.float32), round(db(rms_active(y)), 2)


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


@lru_cache(maxsize=None)
def has_filter(name: str) -> bool:
    """ffmpeg có bộ lọc `name` không (rubberband chỉ có trong bản build --enable-librubberband)."""
    try:
        r = subprocess.run(["ffmpeg", "-hide_banner", "-filters"], capture_output=True, text=True, encoding="utf-8", errors="replace")
    except OSError:
        return False
    return any(ln.split()[1:2] == [name] for ln in r.stdout.splitlines() if ln.strip())


# Rubber Band cho giọng nói (chỉ dùng khi phải đổi cao độ): giữ formant, cao độ chất lượng cao, khung ngắn — đo trên
# 18 câu TTS thật (đo thời VieNeu), khung ngắn méo khứ hồi ×1,1→÷1,1 thấp nhất (3,02 dB log-mel; mixed/soft 3,81; smooth 6,63).
RUBBERBAND_SPEECH = "formant=preserved:pitchq=quality:channels=together:window=short"


def stretch_chain(speed: float = 1.0, pitch: float = 1.0, method: str = "atempo") -> str:
    """Chuỗi bộ lọc đổi tốc độ (giữ cao độ) và cao độ (giữ formant). Rỗng nếu không cần đổi.

    method (cách đổi TỐC ĐỘ): atempo (WSOLA của ffmpeg — giọng nói rõ nhất, xem tts.stretch) | rubberband.
    Cao độ ≠ 1 luôn qua rubberband giữ formant; không có rubberband thì lỗi (cách cũ asetrate dịch luôn formant → méo).
    Không có rubberband trong ffmpeg → tốc độ tự rơi về atempo."""
    sp, pt = abs(speed - 1.0) > 1e-3, abs(pitch - 1.0) > 1e-3
    if not (sp or pt):
        return ""
    if (method == "rubberband" or pt) and has_filter("rubberband"):
        return f"rubberband=tempo={speed:.5f}:pitch={pitch:.5f}:{RUBBERBAND_SPEECH}"
    if pt:
        raise TitiError("Đổi cao độ cần ffmpeg có bộ lọc rubberband (giữ formant) — đặt pitch 1.0 hoặc cài ffmpeg bản full")
    if not 0.5 <= speed <= 2.0:
        raise TitiError(f"tốc độ ngoài khoảng atempo: {speed}")
    return f"atempo={speed:.5f}"


def pitch_tempo(src: Path, dst: Path, pitch: float = 1.0, speed: float = 1.0, sr: int = SR, method: str = "atempo") -> None:
    """Đổi tốc độ (giữ cao độ) và cao độ (giữ formant) trong một lần ffmpeg. speed 1.1 = nhanh hơn 10%."""
    chain = stretch_chain(speed, pitch, method)
    ffmpeg("-i", str(src), *(["-af", chain] if chain else []), "-ar", str(sr), str(dst))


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


def _loud_stats(inp: list[str], src: Path) -> dict:
    r = run(["ffmpeg", "-hide_banner", "-nostats", *inp, "-i", str(src), "-af", "loudnorm=print_format=json", "-f", "null", "-"], capture=True)
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", r.stderr, re.S)
    if not m:
        raise TitiError("loudnorm không trả số đo")
    return json.loads(m.group(0))


def master(src: Path, dst: Path, lufs: float, tp: float, *, raw_f32: tuple[int, int] | None = None,
           oversample: int = 4, attack_ms: float = 5.0, release_ms: float = 80.0) -> dict:
    """Master KHÔNG nén động: một độ lợi tĩnh đưa về `lufs` + bộ giới hạn đỉnh nhìn trước (alimiter, lấy mẫu ×4 để
    xấp xỉ đỉnh thật) chặn ở `tp` dBTP. Thay cho loudnorm hai lượt: loudnorm thiếu khoảng đỉnh thì tự rơi về chế độ
    động (nén/bơm theo cửa sổ 3 s) — đó là một nguồn "giọng méo". Trả số đo trước/sau."""
    inp = ["-f", "f32le", "-ar", str(raw_f32[0]), "-ac", str(raw_f32[1])] if raw_f32 else []
    sr = raw_f32[0] if raw_f32 else SR
    meas = _loud_stats(inp, src)
    g = float(lufs) - float(meas["input_i"])
    lim = gain(float(tp) - 0.2)                       # chừa 0,2 dB cho sai số đỉnh thật sau khi hạ mẫu
    out: dict = {}
    for _ in range(2):                                # bộ giới hạn làm tụt độ lớn chút ít → bù một lần
        af = (f"volume={g:.3f}dB,aresample={sr * oversample},"
              f"alimiter=limit={lim:.5f}:attack={attack_ms}:release={release_ms}:level=disabled:latency=true,"
              f"aresample={sr}")
        ffmpeg(*inp, "-i", str(src), "-af", af, "-ar", str(sr), "-c:a", "pcm_s24le", str(dst))
        out = measure(dst)
        if out["lufs"] is None or abs(out["lufs"] - lufs) <= 0.3:
            break
        g += lufs - out["lufs"]
    return {"input_i": meas["input_i"], "input_tp": meas["input_tp"], "gain_db": round(g, 2),
            "lufs": out.get("lufs"), "true_peak": out.get("true_peak")}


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
