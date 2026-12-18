"""ĐỌC THEO KHÚC TRONG CẢNH + SOÁT (chủ kênh 18/12/2026). Bật khi tts.raw + tts.unit: scene.

Lịch sử: "đọc cả cảnh" một lượt (sáng 18/12) → OmniVoice tự chia văn bản > 30 s thành khúc ~15 s, cắt cả ở dấu phẩy, nối bằng
lặng 0,3 s + cross-fade → giật cục, âm lạ; tốc độ mặc định 1,0 → nhanh, nuốt chữ; không soát → lọt lỗi. Chủ kênh chốt ("Oke làm đi"):
- Mỗi cảnh chia thành KHÚC các câu liền nhau, mỗi khúc ước ≤ `tts.chunk_s` (25 s, dưới ngưỡng 30 s OmniVoice tự chia) — chỉ ngắt ở
  RANH GIỚI CÂU, không bao giờ ở dấu phẩy. Mỗi khúc = MỘT lượt OmniVoice mặc định + giọng mẫu + tốc độ `tts.omnivoice.speed` (0,9).
- File khúc giữ NGUYÊN (chỉ đổi sang 48 kHz mono), nối nhau theo timeline (nghỉ `gaps.line` giữa khúc, `gaps.scene` khi đổi cảnh);
  không cắt câu, không chuẩn mức, không fade.
- SOÁT: Whisper nghe lại từng khúc, so với chữ kịch bản (CER, `tts.max_cer`); khúc vượt → đọc lại đúng khúc đó, tối đa
  `tts.max_retakes` lượt (gồm lượt đầu), giữ bản CER thấp nhất; còn vượt → mọi câu của khúc gắn cờ (QA liệt kê kèm mốc để nghe).
- Mốc từng câu trong khúc là ƯỚC (âm tiết + chỗ lặng gần nhất) cho phụ đề / Short / QA; không cắt audio video dài theo mốc này.
"""
from __future__ import annotations

import time
from pathlib import Path

import numpy as np

from . import audio as A
from .config import Config
from .project import Story
from .textnorm import syllables
from .util import log, sha1, write_json, read_json

CHUNK_VERSION = 2      # đổi cách chia khúc / ghép lời → tăng số này (nằm trong băm khúc → đọc lại)
END = ".!?…\"”'"


def on(cfg: Config) -> bool:
    T = cfg.pipeline["tts"]
    return bool(T.get("raw")) and str(T.get("unit", "line")) == "scene"


def scene_text(says: list[str]) -> str:
    """Lời một khúc: các câu nối bằng dấu cách; câu không có dấu kết thì thêm dấu chấm (OmniVoice ngắt câu theo dấu)."""
    out = []
    for s in says:
        s = s.strip()
        if s:
            out.append(s if s[-1] in END else s + ".")
    return " ".join(out)


def est_s(norm: str, T: dict) -> float:
    """Ước giây đọc một câu (âm tiết / tts.syllables_per_minute, chia tốc độ)."""
    spm = float(T.get("syllables_per_minute", 230))
    sp = float((T.get("omnivoice") or {}).get("speed") or 1.0)
    return syllables(norm) / spm * 60 / sp


def chunk(members: list[dict], T: dict) -> list[list[dict]]:
    """Câu liền nhau của một cảnh → khúc ≤ chunk_s giây ước; chỉ ngắt giữa hai câu (câu dài hơn trần thì đứng riêng một khúc)."""
    mx = float(T.get("chunk_s", 25))
    out, cur, s = [], [], 0.0
    for m in members:
        d = est_s(m["norm"], T)
        if cur and s + d > mx:
            out.append(cur)
            cur, s = [], 0.0
        cur.append(m)
        s += d
    if cur:
        out.append(cur)
    return out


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
    """Mốc ước (đầu, cuối) từng câu trong file khúc: chia độ dài theo số âm tiết, ranh giới dời về chỗ lặng gần nhất."""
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


def _read(cfg: Config, units: list[dict], vdir: Path, v, tag: str) -> None:
    """MỘT lượt mở engine: đọc mọi khúc trong `units` vào <file>.try.wav (48 kHz mono, nguyên tiếng engine)."""
    from .tts import make_engine
    eng = make_engine(cfg)
    try:
        for q, u in enumerate(units, 1):
            t0 = time.time()
            a = eng.infer_batch([u["text"]], v)[0]
            tmp, out = vdir / (u["file"] + ".raw.wav"), vdir / (u["file"] + ".try.wav")
            A.save_wav(tmp, a, eng.sample_rate)
            A.save_wav(out, A.load(tmp, A.SR, 1).astype(np.float32))
            tmp.unlink(missing_ok=True)
            log(f"  {tag} khúc {q}/{len(units)} · cảnh {u['scene'] + 1} · {len(u['members'])} câu · {len(u['text'])} ký tự → "
                f"{len(A.load(out, A.SR, 1)) / A.SR:.1f} s · {time.time() - t0:.1f} s")
    finally:
        close = getattr(eng, "close", None)
        if close:
            close()


def _check(cfg: Config, units: list[dict], vdir: Path, lex: dict, max_cer: float) -> list[dict]:
    """Whisper (sau khi engine đã rời GPU) chấm từng bản .try.wav; bản tốt hơn bản đang giữ → thay file khúc. → khúc còn vượt CER."""
    from .tts import Checker, free_cuda
    chk = Checker(cfg, lex) if units else None
    bad = []
    try:
        for u in units:
            tr, f = vdir / (u["file"] + ".try.wav"), vdir / u["file"]
            c = chk.cer(tr, " ".join(m["text"] for m in u["members"])) if chk and chk.on else None
            if u.get("cer") is None or (c is not None and c < u["cer"]) or not f.exists():
                tr.replace(f)
                u["cer"] = c
            else:
                tr.unlink(missing_ok=True)
            if u["cer"] is not None and u["cer"] > max_cer:
                bad.append(u)
    finally:
        if chk:
            chk.close()
        free_cuda()
    return bad


def synth_scenes(cfg: Config, st: Story, sc, jobs: list[dict], vdir: Path, vm, esig: list, t_start: float, out_dir,
                 lex: dict | None = None) -> dict:
    """jobs (từ tts.synth: i, lineno, text, norm, say, voice…) → đọc theo khúc + soát; ghi voice/scenes/<băm>.wav + lines.json
    (mode scene, mỗi câu trỏ tới file khúc của nó)."""
    from .tts import ref_sig
    T = cfg.pipeline["tts"]
    scene_of, k = {}, -1
    for i, e in enumerate(sc.events):
        if e.kind == "SCENE":
            k += 1
        elif e.is_speech:
            scene_of[i] = max(k, 0)
    by_scene: dict[int, list[dict]] = {}
    for j in jobs:
        by_scene.setdefault(scene_of[j["i"]], []).append(j)
    v = vm.for_event(next(e for e in sc.events if e.is_speech))
    d = vdir / "scenes"
    d.mkdir(parents=True, exist_ok=True)
    prev = {u["hash"]: u for u in (read_json(vdir / "lines.json", default={}) or {}).get("units") or []}
    U = []
    for n, ms in sorted(by_scene.items()):
        for part in chunk(ms, T):
            text = scene_text([m["say"] for m in part])
            h = sha1("chunk", CHUNK_VERSION, text, ref_sig(v.ref), *esig, T.get("engine"))
            U.append({"scene": n, "members": part, "text": text, "hash": h, "file": f"scenes/{h}.wav",
                      "cer": (prev.get(h) or {}).get("cer"), "tries": (prev.get(h) or {}).get("tries", 0)})
    max_cer, rounds = float(T.get("max_cer", 0.12)), int(T.get("max_retakes", 3))
    todo = [u for u in U if not (vdir / u["file"]).exists()]
    log(f"Giọng: {len(by_scene)} cảnh → {len(U)} khúc ≤ {float(T.get('chunk_s', 25)):g} s (ngắt ở ranh giới câu), {len(jobs)} câu; "
        f"cần đọc {len(todo)} khúc · OmniVoice mặc định, tốc độ {(T.get('omnivoice') or {}).get('speed') or 1.0} · soát Whisper "
        f"CER ≤ {max_cer:g}, tối đa {rounds} lượt")
    if todo:
        from contextlib import nullcontext
        from .util import gpu_lock
        lock = nullcontext()
        if T["engine"] != "dummy":
            from .comfy import comfy_free
            if comfy_free(cfg):
                log("  (đã bảo ComfyUI nhả VRAM)")
            lock = gpu_lock(cfg, "voice")
        with lock:
            for r in range(1, rounds + 1):
                if not todo:
                    break
                _read(cfg, todo, vdir, v, f"lượt {r}:")
                for u in todo:
                    u["tries"] = int(u.get("tries") or 0) + 1
                todo = _check(cfg, todo, vdir, lex or {}, max_cer)
                log(f"  soát lượt {r}: {len(todo)} khúc còn CER > {max_cer:g}"
                    + (f" (khúc {', '.join(str(U.index(u) + 1) for u in todo[:12])}) → đọc lại" if todo and r < rounds else ""))
    lines, units = [], []
    for u in U:
        x = A.load(vdir / u["file"], A.SR, 1)
        dur = round(len(x) / A.SR, 3)
        flag = bool(u["cer"] is not None and u["cer"] > max_cer)
        units.append({"scene": u["scene"], "file": u["file"], "hash": u["hash"], "duration": dur, "cer": u["cer"], "tries": u["tries"],
                      "lines": [m["i"] for m in u["members"]]})
        for m, (s0, s1) in zip(u["members"], marks(x, [m["norm"] for m in u["members"]])):
            lines.append({k: m[k] for k in ("i", "lineno", "speaker", "key", "emotion", "text", "norm", "say")}
                         | {"hash": sha1(u["hash"], m["i"]), "file": u["file"], "offset": s0, "duration": round(s1 - s0, 3),
                            "scene": u["scene"], "scene_duration": dur, "parts": 1, "voice": v.name, "ref": v.ref, "pitch": 1.0,
                            "speed": 1.0, "gain_db": 0.0, "cer": u["cer"], "flag": flag, "mode": "scene", "joined": True})
    write_json(vdir / "lines.json", {"mode": "scene", "lines": lines, "units": units})
    audio_s = sum(u["duration"] for u in units)
    nflag = sum(1 for u in units if u["cer"] is not None and u["cer"] > max_cer)
    log(f"✔ voice · {len(units)} khúc / {len(lines)} câu · {nflag} khúc còn nghi lỗi sau soát · {time.time() - t_start:.0f} s máy / "
        f"{audio_s:.0f} s audio")
    flagged = sum(1 for l in lines if l["flag"])
    if out_dir:
        return {"lines": len(lines), "flagged": flagged, "wall_s": round(time.time() - t_start, 1), "audio_s": round(audio_s, 1)}
    st.mark("voice", lines=len(lines), flagged=flagged, units=len(units))
    return {"lines": len(lines), "flagged": flagged}
