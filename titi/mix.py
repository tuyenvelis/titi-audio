"""Trộn âm: giọng + nền ENV + SFX tiếng động cụ thể → audio/mix.wav (−14 LUFS, đỉnh thật ≤ −1,5 dBTP).

Luật (docs/AUDIO.md, docs/SFX.md; mọi số ở pipeline.yaml → mix / rules):
- ENV (bật lại 12/2026): mỗi cảnh một nền. Mã lấy từ [ENV:mã] trong cảnh, không có thì từ config/scenes.yaml → env của mã
  [SCENE]; thư viện chưa có âm → mix.env_fallback; vẫn không có → cảnh đó không nền. Kịch bản KHÔNG bị sửa (băm kịch bản
  gắn với cổng duyệt) — ENV suy ra được ghi vào audio/mix.json → beds.
  · Mức: RMS 400 ms (trung vị) = giọng + mix.env_levels[mix.env_level] (3 mức nho/vua/ro, chọn bằng tools/mix_levels.py).
  · Luôn dưới giọng: có lời thì hạ thêm mix.env_duck_db, tính từ timeline câu (attack trước câu, release chậm sau câu,
    các câu cách nhau < env_duck_hold_s coi như liền lời → nền không nhấp nhô).
  · Không tiếng to đột ngột: lọc trầm/cao, cửa sổ 400 ms nào to hơn mức nền quá env_max_swell_db thì ép xuống, đỉnh lớp nền
    kẹp ở env_peak_db (giới hạn nhìn trước + chặn cứng).
  · Đổi cảnh: crossfade năng lượng không đổi env_crossfade_s; KHÔNG chèn âm gì (không stinger/whoosh/"đùng"). [IM_LẶNG]
    tắt nền. Đầu/cuối truyện fade.
- SFX: chỉ mã trong config/sfx_whitelist.yaml; cách SFX trước ≥ rules.sfx_min_gap_s (dày hơn → bỏ); biến thể xoay vòng tất
  định theo truyện, một file ≤ rules.sfx_max_repeat_per_story lần (sfxlib.Picker). Lọc trầm 4 cực, RMS 400 ms to nhất =
  giọng + sfx_rel_db, đỉnh ≤ sfx_peak_db, fade-in 5 ms / fade-out 150 ms.
- Kiểm sau trộn: mỗi khoảng nghỉ đổi cảnh, năng lượng cửa sổ transition_window_s không tăng quá transition_max_jump_db so
  với mức thấp nhất transition_span_s trước đó
  (mix.json → transitions; vượt = cảnh báo trong log, test chặn).
- Master: độ lợi tĩnh + bộ giới hạn đỉnh thật (audio.master), không nén động.

Trộn bằng numpy theo từng khúc (mặc định 30 s) nên video 60 phút không tốn RAM, và không gọi ffmpeg với hàng trăm
đầu vào (bài học tron-am-truoc.mjs ở edit-bds: Windows lỗi ENAMETOOLONG).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

import numpy as np

from . import audio as A
from .config import Config
from .project import Story
from .sfxlib import Picker, files, make_loop, whitelist
from .util import TitiError, log, read_json, read_text, write_json

SR = A.SR
CTRL_HZ = 100          # tần số đường bao điều khiển (ducking / IM_LẶNG / fade)

# Mặc định khi pipeline.yaml chưa có khóa — số thật ở pipeline.yaml → mix (có ghi chú nguồn từng số)
MIX_DEFAULTS = {"master_lufs": -14, "master_tp": -1.5, "chunk_s": 30, "sfx_rel_db": -12.0, "sfx_peak_db": -16.0,
                "sfx_highpass_hz": 100, "sfx_max_s": 4.0, "sfx_fade_in_s": 0.005, "sfx_fade_out_s": 0.15,
                "env_enabled": False, "env_level": "vua", "env_levels": {"nho": -32, "vua": -27, "ro": -22},
                "env_duck_db": -6.0, "env_duck_attack_s": 0.3, "env_duck_release_s": 1.2, "env_duck_hold_s": 1.5,
                "env_crossfade_s": 3.0, "env_fade_in_s": 3.0, "env_fade_out_s": 4.0, "env_silence_fade_s": 0.8,
                "env_highpass_hz": 120, "env_lowpass_hz": 9000, "env_max_swell_db": 3.0, "env_max_dip_db": 3.0,
                "env_max_boost_db": 6.0, "env_peak_db": -30.0,
                "env_loop_crossfade_s": 2.0, "env_fallback": "", "transition_max_jump_db": 4.0,
                "transition_window_s": 0.4, "transition_span_s": 0.4}


def settings(cfg: Config) -> dict:
    return {**MIX_DEFAULTS, **(cfg.pipeline.get("mix") or {})}


@dataclass
class Clip:
    start: float          # giây trên timeline
    data: np.ndarray      # (n, 2) float32
    gain_db: float = 0.0


@lru_cache(maxsize=256)
def _load_stereo(path: str) -> np.ndarray:
    return A.load(Path(path), SR, 2)


def window_rms_db(m: np.ndarray, win_s: float = 0.4, hop_s: float = 0.1, sr: int = SR) -> np.ndarray:
    """dB RMS của từng cửa sổ trượt (mono)."""
    m = m if m.ndim == 1 else m.mean(axis=1)
    w, h = max(1, int(win_s * sr)), max(1, int(hop_s * sr))
    if len(m) <= w:
        return np.array([A.db(float(np.sqrt(np.mean(m.astype(np.float64) ** 2) + 1e-12)))])
    c = np.concatenate([[0.0], np.cumsum(m.astype(np.float64) ** 2)])
    starts = np.arange(0, len(m) - w + 1, h)
    return 20 * np.log10(np.sqrt((c[starts + w] - c[starts]) / w + 1e-18))


def loudest_rms(x: np.ndarray, win_s: float = 0.4, hop_s: float = 0.1) -> float:
    """RMS của cửa sổ 400 ms to nhất (kiểu độ lớn "momentary"). Dùng cho SFX thay RMS trung bình: tiếng gõ/sập cửa
    có đuôi tắt dần dài, RMS trung bình thấp nên chuẩn theo nó thì phần đầu to vọt lên."""
    return A.gain(float(window_rms_db(x, win_s, hop_s).max()))


@lru_cache(maxsize=128)
def sfx_clip(path: str, target_rms_db: float, peak_db: float, hp_hz: float, max_s: float,
             fade_in: float, fade_out: float) -> np.ndarray:
    """Một tiếng SFX đã sẵn sàng trộn: lọc trầm → cắt dài → về mức RMS đích → chặn đỉnh (hạ cả tiếng) → fade."""
    af = f"highpass=f={hp_hz}:poles=2,highpass=f={hp_hz}:poles=2" if hp_hz > 0 else ""
    x = A.load(Path(path), SR, 2, af=af)
    if max_s > 0 and len(x) > int(max_s * SR):
        x = x[: int(max_s * SR)]
    x = x * (A.gain(target_rms_db) / max(loudest_rms(x), 1e-6))
    pk = float(np.abs(x).max(initial=0.0))
    if pk > A.gain(peak_db):
        x = x * (A.gain(peak_db) / pk)
    return A.fade(x.astype(np.float32), fade_in, max(fade_out, 0.0))


# ---------------------------------------------------------------- ENV
def limit_peak(x: np.ndarray, ceil_db: float, block_s: float = 0.01, look: int = 5) -> np.ndarray:
    """Giới hạn đỉnh nhìn trước đơn giản: độ lợi theo khối 10 ms = min(1, trần/đỉnh khối), lấy min trong ±look khối
    (nhìn trước + giữ), làm mượt, rồi chặn cứng ở trần cho phần sót. Không nén động phần dưới trần."""
    ceil = A.gain(ceil_db)
    if len(x) == 0 or float(np.abs(x).max()) <= ceil:
        return x
    b = max(1, int(block_s * SR))
    nb = -(-len(x) // b)
    pad = np.zeros((nb * b - len(x),) + x.shape[1:], dtype=x.dtype)
    ab = np.abs(np.concatenate([x, pad])).reshape(nb, b, *x.shape[1:]).reshape(nb, -1).max(axis=1)
    g = np.minimum(1.0, ceil / np.maximum(ab, 1e-9))
    gp = np.pad(g, look, mode="edge")
    gm = np.min(np.stack([gp[k : k + nb] for k in range(2 * look + 1)]), axis=0)
    ker = np.ones(look) / look
    gs = np.minimum(gm, np.convolve(np.pad(gm, look, mode="edge"), ker, mode="same")[look : look + nb])
    gg = np.interp(np.arange(len(x)), np.arange(nb) * b + b / 2, gs).astype(np.float32)
    y = x * (gg[:, None] if x.ndim == 2 else gg)
    return np.clip(y, -ceil, ceil).astype(np.float32)


def even_out(x: np.ndarray, target_db: float, max_swell_db: float, max_dip_db: float = 0.0, max_boost_db: float = 0.0) -> np.ndarray:
    """Nền về mức đích (trung vị RMS 400 ms = target_db), rồi giữ mọi cửa sổ 400 ms trong dải
    [target − max_dip_db, target + max_swell_db]: chỗ to (còi, tiếng động lớn lẫn trong nền) bị ép xuống trần; chỗ hụt
    được nâng (tối đa max_boost_db) để nền không "thở" — hụt rồi vọt lên nghe như có gì bật ra. Độ lợi đổi chậm."""
    hop = 0.1
    w = window_rms_db(x, 0.4, hop)
    med = float(np.median(w))
    x = x * A.gain(target_db - med)
    w = w + (target_db - med)
    over = np.maximum(0.0, w - (target_db + max_swell_db))
    under = np.clip((target_db - max_dip_db) - w, 0.0, max_boost_db) if max_dip_db > 0 and max_boost_db > 0 else np.zeros_like(w)
    if over.max() <= 0 and under.max() <= 0:
        return x.astype(np.float32)
    k = 3                                               # giữ ±3 cửa sổ quanh chỗ to (không ép muộn/nhả sớm)
    op = np.pad(over, k, mode="edge")
    over = np.max(np.stack([op[i : i + len(over)] for i in range(2 * k + 1)]), axis=0)
    under = np.convolve(np.pad(under, 1, mode="edge"), np.ones(3) / 3, mode="valid")       # nâng chỗ hụt, mượt
    gdb = np.where(over > 0, -over, under)                                                   # chỗ ép thắng chỗ nâng
    centers = np.arange(len(w)) * hop * SR + 0.2 * SR
    g = np.interp(np.arange(len(x)), centers, 10 ** (gdb / 20)).astype(np.float32)
    return (x * (g[:, None] if x.ndim == 2 else g)).astype(np.float32)


@lru_cache(maxsize=32)
def env_bed(path: str, target_db: float, max_swell_db: float, peak_db: float, hp_hz: float, lp_hz: float,
            is_loop: bool, loop_xf_s: float, max_dip_db: float = 0.0, max_boost_db: float = 0.0) -> np.ndarray:
    """Một file nền đã sẵn sàng lặp: lọc trầm/cao → vòng lặp liền mạch → mức đích + ép chỗ to → kẹp đỉnh. (n, 2)."""
    af = ",".join(f for f in (f"highpass=f={hp_hz}:poles=2,highpass=f={hp_hz}:poles=2" if hp_hz > 0 else "",
                              f"lowpass=f={lp_hz}:poles=2" if lp_hz > 0 else "") if f)
    x = A.load(Path(path), SR, 2, af=af)
    if len(x) < SR:
        raise TitiError(f"File nền quá ngắn: {path}")
    if not is_loop:
        x = make_loop(x, loop_xf_s)
    x = even_out(x, target_db, max_swell_db, max_dip_db, max_boost_db)
    return limit_peak(x, peak_db)


def env_level_db(M: dict, level: str | None = None) -> float:
    lv = level or str(M.get("env_level", "vua"))
    levels = M.get("env_levels") or {}
    if lv not in levels:
        raise TitiError(f"mix.env_level '{lv}' không có trong mix.env_levels ({', '.join(levels)})")
    return float(levels[lv])


def _env_code_ok(cfg: Config, code: str | None) -> bool:
    return bool(code) and (cfg.sfx["codes"].get(code) or {}).get("kind") == "env" and bool(files(cfg, code))


def scene_env_codes(cfg: Config, script_text: str, n_scenes: int) -> list[dict]:
    """Mã ENV cho từng cảnh của timeline (theo thứ tự [SCENE]): [ENV:mã] trong cảnh (đầu tiên) > scenes.yaml → env.
    Trả [{scene, want, code, why}] — code = mã dùng thật (đã xét thư viện + env_fallback), None = cảnh không nền."""
    from .script import parse
    M = settings(cfg)
    scenes_cfg = cfg.scenes["scenes"]
    k, rows, override = -1, [], {}
    seq = []
    for e in parse(script_text).events:
        if e.kind == "SCENE":
            k += 1
            seq.append(e.value)
        elif e.kind == "ENV":
            override.setdefault(max(k, 0), e.value)
    for i in range(n_scenes):
        sc = seq[i] if i < len(seq) else ""
        want = override.get(i) or (scenes_cfg.get(sc) or {}).get("env")
        src = "ENV" if i in override else "SCENE"
        if _env_code_ok(cfg, want):
            rows.append({"scene": sc, "want": want, "code": want, "why": src})
        elif _env_code_ok(cfg, M.get("env_fallback")):
            rows.append({"scene": sc, "want": want, "code": M["env_fallback"], "why": f"{want}: thư viện chưa có → dự phòng"})
        else:
            rows.append({"scene": sc, "want": want, "code": None, "why": f"{want}: thư viện chưa có, không có nền dự phòng"})
    return rows


@dataclass
class Bed:
    code: str
    start: float
    end: float
    data: np.ndarray = field(repr=False)
    offset: int = 0       # mẫu bắt đầu trong vòng lặp
    name: str = ""
    first: bool = False
    last: bool = False


def plan_beds(cfg: Config, st_id: str, tl: dict, script_text: str, pick: Picker, level_db: float) -> tuple[list[Bed], list[dict]]:
    """Ghép cảnh liền nhau cùng mã ENV thành một lớp nền liên tục; mỗi lớp một biến thể (Picker) + điểm vào vòng lặp tất định."""
    from .util import seeded
    M = settings(cfg)
    voice_rms = float(cfg.pipeline["tts"].get("line_target_rms_db", -20))
    scenes = tl.get("scenes") or []
    rows = scene_env_codes(cfg, script_text, len(scenes))
    segs: list[dict] = []
    for sc, r in zip(scenes, rows):
        if segs and segs[-1]["code"] == r["code"]:
            segs[-1]["end"] = sc["end"]
        else:
            segs.append({"code": r["code"], "start": sc["start"], "end": sc["end"]})
    beds: list[Bed] = []
    for j, s in enumerate(segs):
        if not s["code"]:
            continue
        f = pick.pick(s["code"])
        meta = read_json(f.parent / "sources.json", default={}).get(f.name, {})
        data = env_bed(str(f), voice_rms + level_db, float(M["env_max_swell_db"]), float(M["env_peak_db"]),
                       float(M["env_highpass_hz"]), float(M["env_lowpass_hz"]), bool(meta.get("loop")),
                       float(M["env_loop_crossfade_s"]), float(M["env_max_dip_db"]), float(M["env_max_boost_db"]))
        off = seeded("env", st_id, j).randrange(len(data))
        beds.append(Bed(s["code"], float(s["start"]), float(s["end"]), data, off, f.name, j == 0, j == len(segs) - 1))
    return beds, rows


def control_curve(tl: dict, M: dict, total: float) -> np.ndarray:
    """Độ lợi tuyến tính của lớp nền theo thời gian (CTRL_HZ): ducking theo câu × tắt ở [IM_LẶNG] × fade đầu/cuối."""
    n = int(total * CTRL_HZ) + 2
    duck = float(M["env_duck_db"])
    att, rel, hold = float(M["env_duck_attack_s"]), float(M["env_duck_release_s"]), float(M["env_duck_hold_s"])
    spans: list[list[float]] = []
    for l in sorted(tl.get("lines") or [], key=lambda x: x["start"]):
        if spans and l["start"] - spans[-1][1] < hold:
            spans[-1][1] = max(spans[-1][1], l["end"])
        else:
            spans.append([l["start"], l["end"]])
    tgt = np.zeros(n)
    for a, b in spans:
        tgt[max(0, int((a - att) * CTRL_HZ)) : min(n, int(np.ceil(b * CTRL_HZ)) + 1)] = duck
    down = abs(duck) / max(att * CTRL_HZ, 1.0)
    up = abs(duck) / max(rel * CTRL_HZ, 1.0)
    cur, out = 0.0, np.empty(n)
    for i in range(n):           # giới hạn tốc độ đổi (dB/khung): hạ trong `att`, nâng trong `rel`
        t = tgt[i]
        cur = max(t, cur - down) if t < cur else min(t, cur + up)
        out[i] = cur
    g = 10 ** (out / 20)
    tt = np.arange(n) / CTRL_HZ
    sf = max(float(M["env_silence_fade_s"]), 1e-3)
    for s in tl.get("silences") or []:
        a, b = float(s["start"]), float(s["end"])
        m = np.clip(np.maximum((a - tt) / sf, (tt - b) / sf), 0.0, 1.0)     # 0 trong [a, b], dốc sf hai bên
        g *= np.sin(m * np.pi / 2) ** 2
    fi, fo = max(float(M["env_fade_in_s"]), 1e-3), max(float(M["env_fade_out_s"]), 1e-3)
    g *= np.sin(np.clip(tt / fi, 0, 1) * np.pi / 2) ** 2
    g *= np.sin(np.clip((total - tt) / fo, 0, 1) * np.pi / 2) ** 2
    return g.astype(np.float32)


def bed_weight(bed: Bed, t: np.ndarray, xf: float) -> np.ndarray:
    """Trọng số crossfade năng lượng không đổi (sin/cos, tâm ở ranh giới cảnh). Đầu/cuối truyện: control_curve lo fade."""
    h = xf / 2
    w = np.ones_like(t)
    if not bed.first:
        w = np.minimum(w, np.sin(np.clip((t - (bed.start - h)) / xf, 0, 1) * np.pi / 2))
    if not bed.last:
        w = np.minimum(w, np.cos(np.clip((t - (bed.end - h)) / xf, 0, 1) * np.pi / 2))
    return w


def render_env(beds: list[Bed], ctrl: np.ndarray, M: dict, c0: int, c1: int) -> np.ndarray:
    """Lớp nền của khúc mẫu [c0, c1): (n, 2)."""
    out = np.zeros((c1 - c0, 2), dtype=np.float32)
    if not beds:
        return out
    xf = float(M["env_crossfade_s"])
    t = (np.arange(c0, c1) / SR).astype(np.float64)
    for b in beds:
        lo = b.start - (0 if b.first else xf / 2)
        hi = b.end + (0 if b.last else xf / 2)
        if hi * SR <= c0 or lo * SR >= c1:
            continue
        idx = (b.offset + np.arange(c0, c1) - int(lo * SR)) % len(b.data)
        w = bed_weight(b, t, xf).astype(np.float32)
        out += b.data[idx] * w[:, None]
    g = np.interp(t, np.arange(len(ctrl)) / CTRL_HZ, ctrl).astype(np.float32)
    out *= g[:, None]
    return limit_peak(out, float(M["env_peak_db"]))


# ---------------------------------------------------------------- kiểm chuyển cảnh
def transition_gaps(tl: dict) -> list[tuple[float, float, float]]:
    """(ranh giới, đầu, cuối) khoảng không lời quanh mỗi ranh giới cảnh."""
    lines = sorted(tl.get("lines") or [], key=lambda x: x["start"])
    out = []
    for s in (tl.get("scenes") or [])[1:]:
        b = float(s["start"])
        a = max([l["end"] for l in lines if l["end"] <= b + 1e-6], default=0.0)
        z = min([l["start"] for l in lines if l["start"] >= b - 1e-6], default=tl.get("duration", b))
        out.append((b, a + 0.05, z - 0.05))
    return out


def energy_jumps(mono: np.ndarray, sr: int = SR, win_s: float = 0.1, hop_s: float = 0.025, span_s: float = 0.25,
                 floor_db: float = -70.0) -> float:
    """Mức tăng năng lượng lớn nhất (dB) của cửa sổ 100 ms so với mức thấp nhất trong 250 ms trước đó."""
    w = np.maximum(window_rms_db(mono, win_s, hop_s, sr), floor_db)
    k = max(1, int(span_s / hop_s))
    if len(w) <= k:
        return 0.0
    prev_min = np.min(np.stack([w[i : len(w) - k + i] for i in range(k)]), axis=0)
    return float((w[k:] - prev_min).max(initial=0.0))


def check_transitions(raw: Path, tl: dict, sfx_spans: list[tuple[float, float]], M: dict, n_ch: int = 2) -> list[dict]:
    x = np.memmap(raw, dtype=np.float32, mode="r").reshape(-1, n_ch)
    out = []
    try:
        for b, a, z in transition_gaps(tl):
            cuts = [(a, z)]
            # cần ít nhất một cửa sổ + khoảng so sánh trong khoảng nghỉ
            for s0, s1 in sfx_spans:            # SFX có thật nằm trong khoảng nghỉ (cửa mở trước khi đổi cảnh) không tính
                cuts = [p for c in cuts for p in ((c[0], min(c[1], s0)), (max(c[0], s1), c[1])) if p[1] - p[0] > 0.3]
            cuts = [c for c in cuts if c[1] - c[0] >= float(M["transition_window_s"]) + 0.1]
            jump = 0.0
            for lo, hi in cuts:
                seg = np.asarray(x[int(lo * SR) : int(hi * SR)]).mean(axis=1)
                jump = max(jump, energy_jumps(seg, SR, float(M["transition_window_s"]), 0.05, float(M["transition_span_s"])))
            out.append({"at": round(b, 3), "jump_db": round(jump, 2), "ok": jump <= float(M["transition_max_jump_db"])})
    finally:
        del x
    return out


# ---------------------------------------------------------------- trộn
def render(cfg: Config, st: Story, *, env_level: str | None = None, save_usage: bool = True) -> dict:
    """env_level: ghi đè mix.env_level (tools/mix_levels.py); save_usage=False: không ghi sổ biến thể (bản nghe thử)."""
    st.require("audio")
    from .timeline import build

    tl = build(cfg, st)
    M = settings(cfg)
    R = cfg.pipeline.get("rules") or {}
    voice_rms = float(cfg.pipeline["tts"].get("line_target_rms_db", -20))
    allowed = whitelist(cfg)
    total = tl["duration"]
    n_total = int(total * SR) + 1
    pick = Picker(cfg, st.id)
    clips: list[Clip] = []

    # ---- giọng ----
    for l in tl["lines"]:
        clips.append(Clip(l["start"], _load_stereo(str(st.p("voice", l["file"])))))

    # ---- SFX (chỉ danh sách cho phép, thưa, xoay vòng biến thể) ----
    sfx_used, dropped = [], list(tl.get("sfx_dropped") or [])
    min_gap = float(R.get("sfx_min_gap_s", 0) or 0)
    last_at = None
    for s in sorted(tl["sfx"], key=lambda x: x["at"]):
        meta = allowed.get(s["code"])
        if meta is None:
            dropped.append({"code": s["code"], "lineno": s.get("lineno"), "why": "không có trong sfx_whitelist"})
            continue
        if s["code"] not in cfg.sfx["codes"] or not files(cfg, s["code"]):
            dropped.append({"code": s["code"], "lineno": s.get("lineno"), "why": "thư viện chưa có âm"})
            continue
        if last_at is not None and s["at"] - last_at < min_gap:
            dropped.append({"code": s["code"], "lineno": s.get("lineno"),
                            "why": f"quá dày: cách SFX trước {s['at'] - last_at:.0f}s < rules.sfx_min_gap_s {min_gap:g}s"})
            continue
        f = pick.pick(s["code"])
        if f is None:
            dropped.append({"code": s["code"], "lineno": s.get("lineno"),
                            "why": f"mọi biến thể đã dùng đủ rules.sfx_max_repeat_per_story = {R.get('sfx_max_repeat_per_story')} lần"})
            continue
        tgt = voice_rms + float(M["sfx_rel_db"]) + float(meta.get("gain_db", 0.0))
        data = sfx_clip(str(f), tgt, float(M["sfx_peak_db"]), float(M["sfx_highpass_hz"]),
                        float(meta.get("max_s", M["sfx_max_s"])), float(M["sfx_fade_in_s"]), float(M["sfx_fade_out_s"]))
        clips.append(Clip(max(0.0, s["at"]), data))
        last_at = s["at"]
        sfx_used.append({"at": s["at"], "code": s["code"], "file": f.name, "rms_db": round(tgt, 1),
                         "peak_db": round(A.db(float(np.abs(data).max(initial=0.0))), 1), "dur": round(len(data) / SR, 2)})
    for d in dropped:
        log(f"  bỏ SFX '{d['code']}' (dòng {d.get('lineno')}): {d.get('why', 'không có trong sfx_whitelist')}")

    # ---- ENV ----
    beds: list[Bed] = []
    env_rows: list[dict] = []
    level = env_level or str(M["env_level"])
    lvl_db = env_level_db(M, level)
    if M.get("env_enabled") and R.get("env_allowed", False):
        beds, env_rows = plan_beds(cfg, st.id, tl, read_text(st.p("script.txt")), pick, lvl_db)
        for r in env_rows:
            if r["code"] != r["want"]:
                log(f"  ENV cảnh {r['scene']}: {r['why']}")
    ctrl = control_curve(tl, M, total) if beds else np.zeros(1, dtype=np.float32)

    # ---- trộn theo khúc ----
    raw = st.p("audio", "mix.f32")
    raw.parent.mkdir(parents=True, exist_ok=True)
    chunk = int(M["chunk_s"] * SR)
    clips.sort(key=lambda c: c.start)
    peak = env_peak = 0.0
    with open(raw, "wb") as fh:
        for c0 in range(0, n_total, chunk):
            c1 = min(n_total, c0 + chunk)
            buf = render_env(beds, ctrl, M, c0, c1) if beds else np.zeros((c1 - c0, 2), dtype=np.float32)
            env_peak = max(env_peak, float(np.abs(buf).max(initial=0)))
            for c in clips:
                s0 = int(c.start * SR)
                if s0 >= c1:
                    break
                s1 = s0 + len(c.data)
                lo, hi = max(s0, c0), min(s1, c1)
                if lo < hi:
                    buf[lo - c0 : hi - c0] += c.data[lo - s0 : hi - s0] * A.gain(c.gain_db)
            peak = max(peak, float(np.abs(buf).max(initial=0)))
            fh.write(buf.tobytes())
    if peak <= 0:
        raw.unlink(missing_ok=True)
        raise TitiError("Bản trộn im lặng hoàn toàn — kiểm tra voice/lines")
    spans = [(c["at"], c["at"] + c["dur"]) for c in sfx_used]
    transitions = check_transitions(raw, tl, spans, M)
    bad = [t for t in transitions if not t["ok"]]
    for t in bad:
        log(f"  ⚠ chuyển cảnh {t['at']:.1f}s: năng lượng tăng {t['jump_db']} dB > {M['transition_max_jump_db']} dB")
    out = st.p("audio", "mix.wav")
    log("Master (độ lợi tĩnh + giới hạn đỉnh thật) …")
    meas = A.master(raw, out, float(M["master_lufs"]), float(M["master_tp"]), raw_f32=(SR, 2))
    limited = _limited_pct(raw, meas["gain_db"], float(M["master_tp"]))
    raw.unlink(missing_ok=True)
    if save_usage:
        pick.save()
    info = {"duration": total, "pre_peak_db": round(A.db(peak), 2), "input_lufs": meas["input_i"],
            "master": {**meas, "limited_pct": limited},
            "env": {"enabled": bool(beds), "level": level, "rel_db": lvl_db, "peak_db": round(A.db(env_peak), 2),
                    "scenes": env_rows},
            "beds": [{"code": b.code, "name": b.name, "start": round(b.start, 3), "end": round(b.end, 3)} for b in beds],
            "transitions": transitions, "sfx": sfx_used, "sfx_dropped": dropped}
    write_json(st.p("audio", "mix.json"), info)
    log(f"✔ audio/mix.wav · {total / 60:.1f} phút · nền {len(beds)} lớp ({level}, {lvl_db:+g} dB) · {len(sfx_used)} SFX · "
        f"bỏ {len(dropped)} · {meas['lufs']} LUFS, đỉnh thật {meas['true_peak']} dBTP, bộ giới hạn chạm {limited}% mẫu"
        + (f" · ⚠ {len(bad)} chuyển cảnh tăng năng lượng" if bad else ""))
    st.mark("audio", duration=total)
    return info


def _limited_pct(raw: Path, gain_db: float, tp: float) -> float:
    """% mẫu mà bộ giới hạn phải hạ (đỉnh mẫu sau độ lợi tĩnh vượt trần) — để biết master có "ép" giọng không."""
    x = np.memmap(raw, dtype=np.float32, mode="r")
    thr = A.gain(tp - 0.2 - gain_db)
    n = over = 0
    step = SR * 2 * 30
    for k in range(0, len(x), step):
        seg = np.abs(x[k : k + step])
        over += int((seg > thr).sum())
        n += len(seg)
    del x
    return round(100 * over / max(n, 1), 4)
