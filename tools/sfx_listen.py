"""File nghe nhanh toàn bộ thư viện SFX/ENV để chủ kênh loại file dở một lần.

    python tools/sfx_listen.py [--sec 5] [--out .cache/sfx_listen]
→ <out>/fx.mp3 + env.mp3: mỗi file = giọng narrator đọc "số N, <mã>" + 5 giây âm (cắt/đệm, fade), nối liền;
  <out>/index.md: bảng số → mã → file → mốc thời gian trong mp3 (để ghi lại số cần loại, rồi `titi sfx reject <mã>`).
Đọc bằng giọng narrator trong config/voices.yaml (VieNeu, giữ gpu_lock). Không sửa thư viện.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402

from titi import audio as A  # noqa: E402
from titi import config as C  # noqa: E402
from titi.util import ffmpeg, log, mmss  # noqa: E402


def say_all(cfg, texts: list[str], d: Path) -> list[Path]:
    """Đọc từng câu bằng giọng narrator (giống titi voices test)."""
    from titi.script import parse
    from titi.textnorm import normalize_for_tts
    from titi.tts import VoiceMap, _post, free_cuda, make_engine
    from titi.util import gpu_lock
    sc = parse("\n".join(f"[DẪN] {t}" for t in texts))
    vm = VoiceMap(cfg, {}, sc.events)
    vm.narrator_raw = cfg.voices["narrator"]
    lex = {str(k): str(v) for k, v in (cfg.lexicon or {}).items()}
    out = []
    with gpu_lock(cfg, "sfx_listen"):
        eng = make_engine(cfg)
        try:
            for k, e in enumerate(sc.speech()):
                f = d / "_say" / f"{k:03d}.wav"
                f.parent.mkdir(parents=True, exist_ok=True)
                if not f.exists():
                    v = vm.for_event(e)
                    eng.register(v)
                    _post(cfg, eng.infer_batch([v.text_for_engine(normalize_for_tts(e.text, lex))], v)[0], eng.sample_rate, v, f)
                out.append(f)
                if k % 20 == 0:
                    log(f"  đọc mã {k + 1}/{len(texts)}")
        finally:
            if hasattr(eng, "close"):
                eng.close()
            del eng
            free_cuda()
    return out


def clip(f: Path, sec: float) -> np.ndarray:
    x = A.load(f)
    n = int(sec * A.SR)
    x = x[:n] if len(x) >= n else np.concatenate([x, np.zeros(n - len(x), np.float32)])
    fade = int(0.08 * A.SR)
    x = x.copy()
    x[:fade] *= np.linspace(0, 1, fade)
    x[-fade:] *= np.linspace(1, 0, fade)
    peak = float(np.max(np.abs(x))) or 1.0
    return x * min(1.0, 0.7 / peak)   # chuẩn đỉnh để nghe so sánh, không file nào chói


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sec", type=float, default=5.0)
    ap.add_argument("--out", default=str(ROOT / ".cache" / "sfx_listen"))
    a = ap.parse_args()
    cfg = C.load()
    lib = cfg.path("sfx")
    d = Path(a.out)
    d.mkdir(parents=True, exist_ok=True)
    rows, idx = [], ["# Nghe nhanh thư viện SFX/ENV", "", "| Số | Loại | Mã | File | Mốc |", "|---|---|---|---|---|"]
    for kind in ("fx", "env"):
        for f in sorted((lib / kind).glob("*/*.wav")):
            rows.append((kind, f.parent.name, f))
    log(f"{len(rows)} file — đọc mã bằng giọng narrator…")
    says = say_all(cfg, [f"Số {i}, {code.replace('_', ' ')}" for i, (_, code, _) in enumerate(rows, 1)], d)
    gap = np.zeros(int(0.4 * A.SR), np.float32)
    for kind in ("fx", "env"):
        parts, t = [], 0.0
        for i, ((k, code, f), s) in enumerate(zip(rows, says), 1):
            if k != kind:
                continue
            idx.append(f"| {i} | {k} | {code} | {f.relative_to(lib).as_posix()} | {kind}.mp3 {mmss(t)} |")
            seg = [A.load(s), gap, clip(f, a.sec), gap, gap]
            parts += seg
            t += sum(len(x) for x in seg) / A.SR
        if not parts:
            continue
        wav = d / f"{kind}.wav"
        A.save_wav(wav, np.concatenate(parts))
        mp3 = d / f"{kind}.mp3"
        ffmpeg("-y", "-i", str(wav), "-c:a", "libmp3lame", "-b:a", "128k", str(mp3))
        wav.unlink()
        log(f"✔ {mp3} · {mmss(t)}")
    (d / "index.md").write_text("\n".join(idx) + "\n", encoding="utf-8")
    log(f"✔ {d / 'index.md'}")


if __name__ == "__main__":
    main()
