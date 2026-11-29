"""Tạo giọng từng câu bằng VieNeu-TTS v3 Turbo (chạy trên máy, GPU), có cache và kiểm tra lại bằng Whisper.

Mỗi câu → voice/lines/<băm>.wav (24 kHz gốc → 48 kHz mono đã cắt lặng, chuẩn mức). Băm gồm chữ đã chuẩn hóa + giọng
+ cảm xúc + cao độ, nên sửa một câu trong kịch bản chỉ đọc lại đúng câu đó.
"""
from __future__ import annotations

import difflib
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from . import audio as A
from .config import Config
from .project import Story
from .script import Event, parse
from .textnorm import normalize_for_tts, plain, syllables
from .util import TitiError, log, read_json, read_text, sha1, write_json


@dataclass
class Voice:
    name: str        # tên đăng ký trong engine ("preset:…" hoặc "slot:emotion")
    ref: str         # "preset:Tên" hoặc đường dẫn clip mẫu
    pitch: float     # hệ số cao độ (1.0 = giữ nguyên)


class VoiceMap:
    """Ánh xạ (người nói, nhân vật, cảm xúc) → giọng. Hai nhân vật cùng slot được đổi cao độ theo thứ tự xuất hiện."""

    def __init__(self, cfg: Config, bible: dict, events: list[Event]):
        self.cfg, self.V = cfg, cfg.voices
        self.chars = {c["key"]: c for c in bible.get("characters", [])}
        self.pitch: dict[str, float] = {}
        order: dict[str, list[str]] = {}
        for e in events:
            if e.is_speech and e.speaker != "DẪN" and e.key in self.chars:
                slot = self.chars[e.key]["voice"]
                lst = order.setdefault(slot, [])
                if e.key not in lst:
                    lst.append(e.key)
        pv = self.V.get("pitch_variants", [1.0])
        for slot, keys in order.items():
            for i, k in enumerate(keys):
                self.pitch[k] = pv[i % len(pv)]

    def _ref(self, table: dict, emotion: str) -> tuple[str, str]:
        emo = emotion if emotion in table else "bình_thường"
        if emo not in table:
            raise TitiError(f"Thiếu giọng mẫu 'bình_thường' trong {table}")
        ref = table[emo]
        if not ref.startswith("preset:"):
            p = Path(ref)
            ref = str(p if p.is_absolute() else self.cfg.path("voices") / p)
        return emo, ref

    def for_event(self, e: Event) -> Voice:
        if e.speaker == "DẪN":
            emo, ref = self._ref(self.V["narrator"], "bình_thường")
            return Voice(f"narrator:{emo}", ref, 1.0)
        c = self.chars.get(e.key)
        if not c:
            raise TitiError(f"Dòng {e.lineno}: nhân vật '{e.key}' không có trong bible")
        slot = c["voice"]
        emo, ref = self._ref(self.V["slots"][slot], e.emotion)
        return Voice(f"{slot}:{emo}", ref, self.pitch.get(e.key, 1.0))


# ---------------- Engine ----------------
class DummyEngine:
    """Tiếng giả (nhịp âm tiết) để chạy thử toàn pipeline khi chưa có GPU/VieNeu."""
    sample_rate = 24000

    def register(self, v: Voice) -> None:
        pass

    def infer_batch(self, texts: list[str], voice: Voice) -> list[np.ndarray]:
        out = []
        base = 140 + (abs(hash(voice.name)) % 120)
        for t in texts:
            n = max(1, syllables(t))
            sr, syl = self.sample_rate, 0.26
            tt = np.arange(int(n * syl * sr)) / sr
            env = (np.sin(np.pi * ((tt % syl) / syl)) ** 2).astype(np.float32)
            sig = 0.25 * env * np.sin(2 * np.pi * base * tt * (1 + 0.05 * np.sin(2 * np.pi * 3 * tt)))
            out.append(sig.astype(np.float32))
        return out


class VieneuEngine:
    def __init__(self, cfg: Config):
        try:
            from vieneu import Vieneu
        except ImportError:
            raise TitiError("Chưa cài VieNeu-TTS (xem README mục Cài đặt, hoặc đặt tts.engine: dummy để chạy thử)") from None
        T = cfg.pipeline["tts"]
        self.tts = Vieneu(mode=T.get("vieneu_mode", "v3turbo"))
        self.sample_rate = self.tts.sample_rate
        self.kw = T.get("infer_kwargs") or {}
        self.registered: set[str] = set()

    def register(self, v: Voice) -> None:
        if v.ref.startswith("preset:") or v.name in self.registered:
            return
        if not Path(v.ref).exists():
            raise TitiError(f"Không thấy clip giọng mẫu: {v.ref} (xem config/voices.yaml)")
        self.tts.add_voice(v.name, v.ref)
        self.registered.add(v.name)

    def _voice_arg(self, v: Voice) -> str:
        return v.ref.split(":", 1)[1] if v.ref.startswith("preset:") else v.name

    def infer_batch(self, texts: list[str], voice: Voice) -> list[np.ndarray]:
        return [np.asarray(a, dtype=np.float32) for a in self.tts.infer_batch(texts, voice=self._voice_arg(voice), **self.kw)]


def make_engine(cfg: Config):
    eng = cfg.pipeline["tts"]["engine"]
    return DummyEngine() if eng == "dummy" else VieneuEngine(cfg)


# ---------------- ASR kiểm tra ----------------
class Checker:
    def __init__(self, cfg: Config):
        T = cfg.pipeline["tts"]
        self.on = bool(T.get("asr_check")) and cfg.pipeline["tts"]["engine"] != "dummy"
        self.model = None
        if self.on:
            try:
                from faster_whisper import WhisperModel
            except ImportError:
                log("  ⚠ thiếu faster-whisper → bỏ kiểm tra ASR")
                self.on = False
                return
            self.model = WhisperModel(T.get("asr_model", "large-v3"), device=T.get("asr_device", "cuda"), compute_type="float16" if T.get("asr_device", "cuda") == "cuda" else "int8")

    def cer(self, wav: Path, expected: str) -> float | None:
        if not self.on:
            return None
        segs, _ = self.model.transcribe(str(wav), language="vi", beam_size=3, vad_filter=False)
        got = plain(" ".join(s.text for s in segs)).replace(" ", "")
        exp = plain(expected).replace(" ", "")
        if not exp:
            return 0.0
        sm = difflib.SequenceMatcher(None, exp, got, autojunk=False)
        return round(1 - sm.ratio(), 3)


# ---------------- Chạy ----------------
def synth(cfg: Config, st: Story, *, only_flagged: bool = False) -> dict:
    st.require("voice")
    T = cfg.pipeline["tts"]
    sc = parse(read_text(st.p("script.txt")))
    if sc.errors:
        raise TitiError(f"Kịch bản còn {len(sc.errors)} lỗi cú pháp — chạy `titi lint {st.index}`")
    vm = VoiceMap(cfg, st.bible(), sc.events)
    lex = {str(k): str(v) for k, v in (cfg.lexicon or {}).items()}
    d = st.p("voice", "lines")
    d.mkdir(parents=True, exist_ok=True)
    prev = {x["hash"]: x for x in read_json(st.p("voice", "lines.json"), default={"lines": []})["lines"]}

    jobs = []
    for i, e in enumerate(sc.events):
        if not e.is_speech:
            continue
        v = vm.for_event(e)
        norm = normalize_for_tts(e.text, lex)
        h = sha1(norm, v.name, v.ref, v.pitch, T.get("engine"), T.get("vieneu_mode"))
        jobs.append({"i": i, "lineno": e.lineno, "speaker": e.speaker, "key": e.key, "emotion": e.emotion, "text": e.text,
                     "norm": norm, "voice": v, "hash": h, "file": f"lines/{h}.wav"})

    todo = [j for j in jobs if not (d / f"{j['hash']}.wav").exists()]
    if only_flagged:
        todo = [j for j in jobs if prev.get(j["hash"], {}).get("flag")]
    log(f"Giọng: {len(jobs)} câu, cần đọc {len(todo)}")
    eng = make_engine(cfg) if todo else None
    chk = Checker(cfg) if todo else None
    by_voice: dict[str, list[dict]] = {}
    for j in todo:
        by_voice.setdefault(j["voice"].name + f"@{j['voice'].pitch}", []).append(j)
    bs = int(T.get("batch_size", 16))
    done = 0
    for _, js in by_voice.items():
        v = js[0]["voice"]
        eng.register(v)
        for k in range(0, len(js), bs):
            batch = js[k : k + bs]
            for j in batch:
                j["cer"] = None
            pending = batch
            for attempt in range(int(T.get("max_retakes", 3))):
                auds = eng.infer_batch([j["norm"] for j in pending], v)
                retry = []
                for j, a in zip(pending, auds):
                    out = d / f"{j['hash']}.wav"
                    _post(cfg, a, eng.sample_rate, v.pitch, out)
                    c = chk.cer(out, j["norm"])
                    if c is not None and (j.get("best") is None or c < j["best"]):
                        j["best"] = c
                        _keep_best(out, j)
                    j["cer"] = j.get("best", c)
                    if c is not None and c > T["max_cer"]:
                        retry.append(j)
                if not retry:
                    break
                pending = retry
            for j in batch:
                _restore_best(d / f"{j['hash']}.wav", j)
            done += len(batch)
            log(f"  {done}/{len(todo)}")

    lines = []
    for j in jobs:
        f = d / f"{j['hash']}.wav"
        cer = j.get("cer", prev.get(j["hash"], {}).get("cer"))
        lines.append({k: j[k] for k in ("i", "lineno", "speaker", "key", "emotion", "text", "norm", "hash", "file")} |
                     {"voice": j["voice"].name, "pitch": j["voice"].pitch, "duration": round(A.load(f).shape[0] / A.SR, 3),
                      "cer": cer, "flag": bool(cer is not None and cer > T["max_cer"])})
    flagged = [l for l in lines if l["flag"]]
    write_json(st.p("voice", "lines.json"), {"lines": lines})
    log(f"✔ voice · {len(lines)} câu · {len(flagged)} câu nghi lỗi")
    st.mark("voice", lines=len(lines), flagged=len(flagged))
    return {"lines": len(lines), "flagged": len(flagged)}


def _post(cfg: Config, a: np.ndarray, sr: int, pitch: float, out: Path) -> None:
    """Đổi cao độ (nếu cần) → 48 kHz mono → cắt lặng → chuẩn mức RMS."""
    T = cfg.pipeline["tts"]
    tmp = out.with_suffix(".raw.wav")
    A.save_wav(tmp, a, sr)
    src = tmp
    if abs(pitch - 1.0) > 1e-3:
        ps = out.with_suffix(".ps.wav")
        A.pitch_shift(tmp, ps, pitch, sr)
        src = ps
    x = A.load(src, A.SR, 1)
    x = A.trim(x, T.get("trim_db", -45))
    if len(x) == 0:
        x = np.zeros(int(0.3 * A.SR), dtype=np.float32)
    g = A.gain(T.get("line_target_rms_db", -20)) / max(A.rms_active(x), 1e-6)
    x = np.clip(x * g, -0.99, 0.99)
    x = A.fade(x, 0.01, 0.02)
    A.save_wav(out, x)
    for f in (tmp, out.with_suffix(".ps.wav")):
        f.unlink(missing_ok=True)


def _keep_best(out: Path, j: dict) -> None:
    best = out.with_suffix(".best.wav")
    best.write_bytes(out.read_bytes())


def _restore_best(out: Path, j: dict) -> None:
    best = out.with_suffix(".best.wav")
    if best.exists():
        out.write_bytes(best.read_bytes())
        best.unlink()


def calibrate(cfg: Config, sample: str | None = None) -> float:
    """Đo số âm tiết/phút thật của giọng dẫn để ước tính thời lượng chính xác."""
    text = sample or ("Đêm đó trời mưa rất to. Lan đứng trước cổng biệt thự, tay vẫn còn cầm chiếc vali cũ. "
                      "Bà Hồng đứng trên bậc thềm, nhìn xuống cô bằng ánh mắt lạnh như băng. "
                      "Không ai trong nhà lên tiếng, kể cả người chồng mà cô đã tin tưởng suốt năm năm qua.")
    eng = make_engine(cfg)
    emo, ref = VoiceMap(cfg, {}, [])._ref(cfg.voices["narrator"], "bình_thường")
    v = Voice(f"narrator:{emo}", ref, 1.0)
    eng.register(v)
    a = eng.infer_batch([normalize_for_tts(text)], v)[0]
    x = A.trim(a, -45, sr=eng.sample_rate)
    spm = syllables(text) / (len(x) / eng.sample_rate) * 60
    log(f"Giọng dẫn đọc ≈ {spm:.0f} âm tiết/phút → đặt tts.syllables_per_minute: {spm:.0f} trong config/pipeline.local.yaml")
    return spm
