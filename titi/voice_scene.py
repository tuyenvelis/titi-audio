"""ĐỌC CẢ CẢNH (chủ kênh 18/12/2026: "Tao yêu cầu đọc cả cảnh … Làm B"). Bật khi tts.raw + tts.unit: scene.

- Mỗi cảnh ([SCENE:…] tới cảnh sau) = MỘT lượt OmniVoice mặc định (chỉ giọng mẫu + lời mẫu, titi/omni_worker.py raw): lời mọi câu có
  giọng trong cảnh nối thành một đoạn, đọc liền. File cảnh giữ NGUYÊN (chỉ đổi sang 48 kHz mono), không cắt, không chuẩn mức.
- Video dài: timeline đặt nguyên file từng cảnh nối nhau (timeline.json → clips); tag giữa cảnh ([NGẮT], [AD_BREAK]…) chỉ còn là mốc,
  không chèn lặng vào giữa cảnh.
- Mốc từng câu trong cảnh chỉ là ƯỚC (theo số âm tiết, dời về chỗ lặng gần nhất) — dùng cho phụ đề, Short, QA; không cắt audio
  video dài theo mốc này. Short lấy khúc liền của file cảnh từ mốc câu đầu tới mốc câu cuối.
"""
from __future__ import annotations

import time
from pathlib import Path

import numpy as np

from . import audio as A
from .config import Config
from .project import Story
from .textnorm import syllables
from .util import log, sha1, write_json

SCENE_VERSION = 1      # đổi cách ghép lời cảnh → tăng số này (nằm trong băm cảnh → đọc lại)
END = ".!?…\"”'"


def on(cfg: Config) -> bool:
    T = cfg.pipeline["tts"]
    return bool(T.get("raw")) and str(T.get("unit", "line")) == "scene"


def scene_text(says: list[str]) -> str:
    """Lời cả cảnh: các câu nối bằng dấu cách; câu không có dấu kết thì thêm dấu chấm (OmniVoice ngắt câu theo dấu)."""
    out = []
    for s in says:
        s = s.strip()
        if s:
            out.append(s if s[-1] in END else s + ".")
    return " ".join(out)


def _quiet_near(x: np.ndarray, t: float, win: float = 0.8, frame: float = 0.02) -> float:
    """Chỗ lặng nhất (khung 20 ms năng lượng thấp nhất) trong ±win giây quanh t — chỉ để đặt MỐC, không cắt video dài."""
    sr = A.SR
    a, b = max(0, int((t - win) * sr)), min(len(x), int((t + win) * sr))
    n = int(frame * sr)
    if b - a < 2 * n:
        return t
    seg = x[a:b]
    k = (len(seg) // n) * n
    e = (seg[:k].reshape(-1, n) ** 2).mean(axis=1)
    j = int(np.argmin(e + 1e-12 * np.abs(np.arange(len(e)) - len(e) / 2)))   # hòa thì lấy gần t
    return (a + j * n + n / 2) / sr


def marks(x: np.ndarray, norms: list[str]) -> list[tuple[float, float]]:
    """Mốc ước (đầu, cuối) từng câu trong file cảnh: chia độ dài theo số âm tiết, ranh giới dời về chỗ lặng gần nhất."""
    dur = len(x) / A.SR
    w = [max(1, syllables(s)) for s in norms]
    tot = float(sum(w))
    cuts, acc = [0.0], 0.0
    for k in w[:-1]:
        acc += k
        cuts.append(_quiet_near(x, dur * acc / tot))
    cuts.append(dur)
    for k in range(1, len(cuts)):
        cuts[k] = max(cuts[k], cuts[k - 1])
    return [(round(cuts[k], 3), round(cuts[k + 1], 3)) for k in range(len(w))]


def synth_scenes(cfg: Config, st: Story, sc, jobs: list[dict], vdir: Path, vm, esig: list, t_start: float, out_dir) -> dict:
    """jobs (từ tts.synth: i, lineno, text, norm, say, voice…) → đọc từng cảnh một lượt; ghi voice/scenes/<băm>.wav + lines.json
    (mode scene)."""
    from .tts import make_engine, ref_sig
    T = cfg.pipeline["tts"]
    scene_of, k = {}, -1
    for i, e in enumerate(sc.events):
        if e.kind == "SCENE":
            k += 1
        elif e.is_speech:
            scene_of[i] = max(k, 0)
    units: dict[int, list[dict]] = {}
    for j in jobs:
        units.setdefault(scene_of[j["i"]], []).append(j)
    v = vm.for_event(next(e for e in sc.events if e.is_speech))
    d = vdir / "scenes"
    d.mkdir(parents=True, exist_ok=True)
    U = []
    for n, ms in sorted(units.items()):
        text = scene_text([m["say"] for m in ms])
        h = sha1("scene", SCENE_VERSION, text, ref_sig(v.ref), *esig, T.get("engine"))
        U.append({"n": n, "members": ms, "text": text, "hash": h, "file": f"scenes/{h}.wav"})
    todo = [u for u in U if not (vdir / u["file"]).exists()]
    log(f"Giọng: đọc CẢ CẢNH — {len(U)} cảnh, {len(jobs)} câu; cần đọc {len(todo)} cảnh (OmniVoice mặc định, không cắt)")
    if todo and T["engine"] != "dummy":
        from contextlib import nullcontext

        from .comfy import comfy_free
        from .util import gpu_lock
        if comfy_free(cfg):
            log("  (đã bảo ComfyUI nhả VRAM)")
        lock = gpu_lock(cfg, "voice")
    else:
        from contextlib import nullcontext
        lock = nullcontext()
    if todo:
        with lock:
            eng = make_engine(cfg)
            try:
                for q, u in enumerate(todo, 1):
                    t0 = time.time()
                    a = eng.infer_batch([u["text"]], v)[0]
                    tmp = vdir / (u["file"] + ".tmp.wav")
                    A.save_wav(tmp, a, eng.sample_rate)
                    x = A.load(tmp, A.SR, 1).astype(np.float32)
                    A.save_wav(vdir / u["file"], x)
                    tmp.unlink(missing_ok=True)
                    log(f"  cảnh {q}/{len(todo)} · {len(u['members'])} câu · {len(u['text'])} ký tự → {len(x) / A.SR:.0f} s audio · "
                        f"{time.time() - t0:.0f} s")
            finally:
                close = getattr(eng, "close", None)
                if close:
                    close()
    lines, scenes = [], []
    for u in U:
        x = A.load(vdir / u["file"], A.SR, 1)
        dur = round(len(x) / A.SR, 3)
        mk = marks(x, [m["norm"] for m in u["members"]])
        scenes.append({"n": u["n"], "file": u["file"], "duration": dur, "lines": [m["i"] for m in u["members"]], "hash": u["hash"]})
        for m, (s0, s1) in zip(u["members"], mk):
            lines.append({k: m[k] for k in ("i", "lineno", "speaker", "key", "emotion", "text", "norm", "say")}
                         | {"hash": sha1(u["hash"], m["i"]), "file": u["file"], "offset": s0, "duration": round(s1 - s0, 3),
                            "scene": u["n"], "scene_duration": dur, "parts": 1, "voice": v.name, "ref": v.ref, "pitch": 1.0,
                            "speed": 1.0, "gain_db": 0.0, "cer": None, "flag": False, "mode": "scene", "joined": True})
    write_json(vdir / "lines.json", {"mode": "scene", "lines": lines, "scenes": scenes})
    audio_s = sum(s["duration"] for s in scenes)
    log(f"✔ voice · {len(scenes)} cảnh / {len(lines)} câu · đọc cả cảnh, không cắt · {time.time() - t_start:.0f} s máy / "
        f"{audio_s:.0f} s audio")
    if out_dir:
        return {"lines": len(lines), "flagged": 0, "wall_s": round(time.time() - t_start, 1), "audio_s": round(audio_s, 1)}
    st.mark("voice", lines=len(lines), flagged=0, scenes=len(scenes))
    return {"lines": len(lines), "flagged": 0}
