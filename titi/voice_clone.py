"""Clone giọng narrator cho VieNeu-TTS v3 Turbo + đoạn kiểm tra cố định (docs/VOICE.md).

VieNeu v3 Turbo nhận giọng tham chiếu thế nào (đọc mã gói vieneu trong .venv):
- `Vieneu.add_voice(name, wav)` → `_preclean_reference_audio` (librosa trim top_db=30, trộn mono) →
  `engine.prepare_reference(max_seconds=_MAX_REF_SECONDS=8.0)`: chỉ lấy 8 s ĐẦU, khử ồn (ONNX, 44,1 kHz), speaker embedding
  (fbank 16 kHz) + mã tham chiếu MOSS (48 kHz, 3840 mẫu/khung).
- KHÔNG cần lời mẫu: `ref_phonemes` không dùng ở v3 Turbo (prompt_v3_turbo.build_prompt_2d). Lời Whisper chỉ để ghi/kiểm.
→ Ta giao một clip 48 kHz mono, đã cắt lặng, chuẩn mức, dài trong clone.ref_seconds (trần = 8 s), chọn đoạn sạch nhất.

Mọi ngưỡng ở config/voices.yaml → clone. Mẫu + giấy đồng ý nằm ở assets/voices/private/ (git ignore).
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import time
from pathlib import Path

import numpy as np

from . import audio as A
from .config import Config
from .util import ROOT, TitiError, log, read_json, write_json

LIC_START = "<!-- titi:voice-clone:start -->"
LIC_END = "<!-- titi:voice-clone:end -->"


# ---------------- tiện ích ----------------
def C(cfg: Config) -> dict:
    return dict(cfg.voices.get("clone") or {})


def require_file(p: str | Path | None, what: str) -> Path:
    """File phải tồn tại, là file, không rỗng — nếu không: lỗi rõ ràng (chưa làm gì cả)."""
    if not p:
        raise TitiError(f"Thiếu {what}")
    q = Path(p)
    if not q.is_file():
        raise TitiError(f"Không thấy {what}: {q}")
    if q.stat().st_size == 0:
        raise TitiError(f"{what} rỗng: {q}")
    return q


def file_sha1(p: Path) -> str:
    h = hashlib.sha1()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def private_dir(cfg: Config) -> Path:
    return cfg.path("voices") / str(C(cfg).get("private_dir", "private"))


# ---------------- xử lý mẫu ----------------
def prepare(src: Path, cfg: Config) -> tuple[np.ndarray, np.ndarray, int]:
    """ffmpeg: giải mã → mono → đúng tần số → cắt lặng đầu/cuối. Trả (bản chuẩn mức, bản thô cùng độ dài, sr)."""
    K = C(cfg)
    sr = int(K["sample_rate"])
    th = float(K["silence_db"])
    one = f"silenceremove=start_periods=1:start_threshold={th}dB:start_duration=0"
    af = f"{one},areverse,{one},areverse"
    raw = A.load(src, sr, 1, af=af)
    if len(raw) == 0:
        raise TitiError(f"Mẫu {src} chỉ có khoảng lặng (ngưỡng {th} dB)")
    return normalize(raw, cfg), raw, sr


def normalize(x: np.ndarray, cfg: Config) -> np.ndarray:
    K = C(cfg)
    y = x * (A.gain(float(K["target_rms_db"])) / max(A.rms_active(x), 1e-6))
    ceil = A.gain(float(K["peak_db"]))
    pk = float(np.abs(y).max(initial=0.0))
    if pk > ceil:
        y = y * (ceil / pk)
    return y.astype(np.float32)


def _frames_db(x: np.ndarray, f: int) -> np.ndarray:
    n = len(x) // f
    if n == 0:
        return np.array([A.db(float(np.sqrt(np.mean(x ** 2))) if len(x) else 0.0)])
    fr = x[: n * f].reshape(n, f)
    return 20 * np.log10(np.maximum(np.sqrt(np.mean(fr ** 2, axis=1)), 1e-9))


def choose_segment(x: np.ndarray, raw: np.ndarray, sr: int, cfg: Config) -> dict:
    """Chọn đoạn tham chiếu sạch nhất: cắt tại chỗ nghỉ, dài trong ref_seconds, không clipping; điểm =
    SNR (so nền ồn) − độ dao động năng lượng (CV) + tỉ lệ khung có tiếng (trọng số ở clone.score_weights)."""
    K = C(cfg)
    lo, hi = (float(v) for v in K["ref_seconds"])
    f = max(1, int(float(K["frame_s"]) * sr))
    total = len(x) / sr
    if total < lo:
        raise TitiError(f"Mẫu quá ngắn: {total:.1f} s sau khi cắt lặng (cần ≥ {lo} s — clone.ref_seconds)")
    d = _frames_db(x, f)
    nf = len(d)
    # nền ồn: phân vị 10 của khung, không thấp hơn ngưỡng lặng (mẫu tổng hợp có lặng số −180 dB làm SNR vô nghĩa)
    floor, top = max(float(np.percentile(d, 10)), float(K["silence_db"])), float(np.percentile(d, 95))
    thr = min(floor + float(K["pause_db"]), top - float(K["pause_db"]))
    voiced = d > thr
    W = K.get("score_weights") or {}
    clip_mask = np.abs(raw) >= float(K["clip_level"])
    lin = 10 ** (d / 20)
    lo_f, hi_f = int(np.ceil(lo * sr / f)), int(hi * sr / f)

    def score(a: int, b: int) -> dict | None:
        v = voiced[a:b]
        if not v.any():
            return None
        clip = float(clip_mask[a * f : b * f].mean()) if b > a else 0.0
        if clip > float(K["max_clip_ratio"]):
            return None
        noise = d[a:b][~v]
        nfl = max(float(np.median(noise)), float(K["silence_db"])) if len(noise) else floor   # nền ồn trong đoạn
        snr = max(0.0, float(np.mean(d[a:b][v])) - max(nfl, floor))
        lv = lin[a:b][v]
        cv = float(np.std(lv) / max(np.mean(lv), 1e-9))
        vr = float(v.mean())
        ln = (b - a) / max(1, hi_f)                    # độ dài so với trần (VieNeu dùng tới hi giây)
        sc = (float(W.get("snr", 1.0)) * snr - float(W.get("stability", 1.0)) * cv + float(W.get("voiced", 1.0)) * vr
              + float(W.get("length", 0.0)) * ln)
        return {"score": round(sc, 3), "snr_db": round(snr, 2), "cv": round(cv, 3), "voiced": round(vr, 3), "clip": clip,
                "length": round(ln, 3)}

    # điểm cắt: giữa mỗi chuỗi khung nghỉ + hai mép (mép đã cắt lặng)
    cuts, k = [0], 0
    while k < nf:
        if not voiced[k]:
            j = k
            while j < nf and not voiced[j]:
                j += 1
            cuts.append((k + j) // 2)
            k = j
        else:
            k += 1
    cuts = sorted(set(cuts + [nf]))
    best = None
    for i, a in enumerate(cuts):
        for b in cuts[i + 1 :]:
            if b - a > hi_f:
                break
            if b - a < lo_f:
                continue
            s = score(a, b)
            if s and (best is None or s["score"] > best[2]["score"]):
                best = (a, b, s)
    if best is None:   # không có chỗ nghỉ hợp lệ → cửa sổ trượt dài tối đa
        w = min(hi_f, nf)
        step = max(1, int(0.25 * sr / f))
        for a in range(0, max(1, nf - w + 1), step):
            s = score(a, a + w)
            if s and (best is None or s["score"] > best[2]["score"]):
                best = (a, a + w, s)
    if best is None:
        raise TitiError("Không tìm được đoạn tham chiếu sạch (toàn đoạn bị clipping hoặc không có tiếng)")
    a, b, s = best
    return {"start": a * f, "end": min(len(x), b * f), "start_s": round(a * f / sr, 3),
            "end_s": round(min(len(x), b * f) / sr, 3), **s, "floor_db": round(floor, 1), "pause_thr_db": round(thr, 1)}


def transcribe(cfg: Config, wav: Path) -> str:
    """Lời đoạn tham chiếu bằng faster-whisper (như titi.tts.Checker). Lỗi/thiếu gói → "" (v3 Turbo không cần lời)."""
    T = cfg.pipeline["tts"]
    try:
        from .util import cuda_dlls, whisper_model
        cuda_dlls()
        from faster_whisper import WhisperModel
        dev = T.get("asr_device", "cuda")
        m = WhisperModel(whisper_model(T.get("asr_model", "large-v3")), device=dev,
                         compute_type="float16" if dev == "cuda" else "int8", cpu_threads=int(T.get("asr_cpu_threads", 8)))
        segs, _ = m.transcribe(A.load(wav, 16000, 1), language="vi", beam_size=5, vad_filter=False)
        txt = " ".join(s.text.strip() for s in segs).strip()
        del m
        return txt
    except Exception as e:  # noqa: BLE001
        log(f"  ⚠ không lấy được lời tham chiếu bằng Whisper ({e}) — bỏ qua (VieNeu v3 Turbo không cần)")
        return ""
    finally:
        from .tts import free_cuda
        free_cuda()


# ---------------- ghi config / manifest / LICENSES ----------------
def _write_keep_eol(path: Path, s: str) -> None:
    """Ghi giữ kiểu xuống dòng của file gốc (repo dùng LF; write_text trên Windows tự đổi sang CRLF)."""
    crlf = path.exists() and b"\r\n" in path.read_bytes()
    path.write_text(s, encoding="utf-8", newline="\r\n" if crlf else "\n")


def update_voices_yaml(path: Path, name: str, ref_rel: str, ref_text: str, note: str) -> None:
    """Thay khối top-level `<name>:` trong voices.yaml (giữ nguyên comment chỗ khác); chưa có thì thêm."""
    s = path.read_text(encoding="utf-8")
    block = (f"{name}:\n"
             f"  voice: {json.dumps(ref_rel, ensure_ascii=False)}   # {note}\n"
             f"  ref_text: {json.dumps(ref_text, ensure_ascii=False)}   # lời Whisper của đoạn tham chiếu (v3 Turbo không cần)\n")
    pat = re.compile(rf"^{re.escape(name)}:[^\n]*\n(?:(?:[ \t]+[^\n]*|[ \t]*)\n)*?(?=^\S|\Z)", re.M)
    if pat.search(s):
        s = pat.sub(lambda _: block + "\n", s, count=1)
    else:
        s = s.rstrip("\n") + "\n\n" + block
    if name == "narrator":
        s = re.sub(r"^mode:[^\n]*", "mode: single                           # single = một giọng narrator cho mọi tag · multi = giọng theo nhân vật (cũ)", s, count=1, flags=re.M)
    _write_keep_eol(path, s)


def licenses_section(entries: list[dict]) -> str:
    L = [LIC_START, "## Giọng clone", "",
         "Mục này do `titi voices clone` tự ghi — không sửa tay (chạy lại lệnh clone để cập nhật).", "",
         "| Giọng | Nguồn mẫu | sha1 mẫu | Đồng ý / quyền dùng | Ngày clone |", "|---|---|---|---|---|"]
    ai = False
    for e in entries:
        if e.get("source_kind") == "ai_generated":
            ai = True
            right = "giọng AI tổng hợp, do chủ kênh cung cấp (không phải giọng người thật — không cần giấy đồng ý)"
            src = "giọng AI tổng hợp, do chủ kênh cung cấp"
        else:
            right = f"giấy đồng ý `{e.get('consent_file', '')}` (sha1 `{e.get('consent_sha1', '')}`), người đồng ý: {e.get('owner') or 'chưa ghi'}"
            src = f"giọng người thật, mẫu `{e.get('sample_file', '')}`"
        L.append(f"| {e['name']} | {src} | `{e.get('sample_sha1', '')}` | {right} | {e.get('date', '')} |")
    L += ["", "Nhắc trước khi bật kiếm tiền:"]
    if ai:
        L.append("- (a) Điều khoản của dịch vụ đã tạo giọng mẫu (giọng AI) phải cho phép dùng và clone giọng cho mục đích thương mại — "
                 "kiểm và lưu bản điều khoản vào assets/voices/private/.")
    L.append(("- (b) " if ai else "- ") + "Giấy phép thương mại của VieNeu-TTS (model + giọng clone) phải được XÁC MINH lại trên model card "
             "trước khi bật kiếm tiền.")
    if any(e.get("source_kind") != "ai_generated" for e in entries):
        L.append("- Giọng người thật: giữ bản gốc giấy đồng ý trong assets/voices/private/ (không commit); không clone giọng người nổi tiếng.")
    L.append(LIC_END)
    return "\n".join(L) + "\n"


def update_licenses(path: Path, entries: list[dict]) -> None:
    s = path.read_text(encoding="utf-8") if path.exists() else ""
    sec = licenses_section(entries)
    if LIC_START in s and LIC_END in s:
        a, b = s.index(LIC_START), s.index(LIC_END) + len(LIC_END)
        s = s[:a] + sec.rstrip("\n") + s[b:]
    else:
        s = s.rstrip("\n") + "\n\n" + sec
    _write_keep_eol(path, s)


# ---------------- clone ----------------
def clone(cfg: Config, sample: str | Path | None, consent: str | Path | None = None, *, name: str = "narrator",
          owner: str = "", ai_generated: bool = False, asr: bool | None = None, voices_yaml: Path | None = None,
          licenses: Path | None = None) -> dict:
    """Clone giọng: kiểm đầu vào → chép mẫu (+ đồng ý) vào private/ → xử lý → chọn đoạn tham chiếu → lời Whisper →
    manifest.json → config/voices.yaml (giọng `name`) → docs/LICENSES.md mục "Giọng clone"."""
    if not re.fullmatch(r"[A-Za-z0-9_]+", name or ""):
        raise TitiError(f"Tên giọng không hợp lệ: {name!r} (chỉ chữ, số, _)")
    if not ai_generated:
        cons = require_file(consent, "file đồng ý (--consent) — giọng người thật bắt buộc có giấy đồng ý; "
                                     "giọng AI tổng hợp thì dùng --ai-generated")
    else:
        cons = Path(consent) if consent else None
        if cons is not None:
            require_file(cons, "file đồng ý (--consent)")
    src = require_file(sample, "file mẫu giọng (--sample)")
    t0 = time.time()
    K = C(cfg)
    pdir = private_dir(cfg)
    pdir.mkdir(parents=True, exist_ok=True)
    samp = pdir / f"{name}_sample{src.suffix.lower()}"
    if src.resolve() != samp.resolve():
        shutil.copy2(src, samp)
    cons_dst = None
    if cons is not None:
        cons_dst = pdir / f"{name}_consent{cons.suffix.lower()}"
        if cons.resolve() != cons_dst.resolve():
            shutil.copy2(cons, cons_dst)

    x, raw, sr = prepare(samp, cfg)
    clean = pdir / f"{name}_clean.wav"
    A.save_wav(clean, x, sr)
    seg = choose_segment(x, raw, sr, cfg)
    ref = x[seg["start"] : seg["end"]]
    ref = A.fade(A.trim(ref, float(K["silence_db"]), sr=sr), 0.01, 0.02, sr=sr)
    ref_path = pdir / f"{name}_ref.wav"
    A.save_wav(ref_path, normalize(ref, cfg), sr)
    seg["ref_seconds"] = round(len(ref) / sr, 3)
    log(f"  đoạn tham chiếu {seg['start_s']:.2f}–{seg['end_s']:.2f} s ({seg['ref_seconds']:.2f} s) · SNR {seg['snr_db']} dB · CV {seg['cv']}")

    do_asr = bool(K.get("transcribe", True)) if asr is None else asr
    ref_text = transcribe(cfg, ref_path) if do_asr else ""
    if ref_text:
        log(f"  lời tham chiếu: {ref_text}")

    entry = {"name": name, "source_kind": "ai_generated" if ai_generated else "human_consented",
             "source_note": "giọng AI tổng hợp, do chủ kênh cung cấp" if ai_generated else "giọng người thật có giấy đồng ý",
             "source_path": str(src), "sample_file": samp.name, "sample_sha1": file_sha1(samp),
             "consent_file": cons_dst.name if cons_dst else "", "consent_sha1": file_sha1(cons_dst) if cons_dst else "",
             "owner": owner, "date": time.strftime("%Y-%m-%d"), "datetime": time.strftime("%Y-%m-%dT%H:%M:%S"),
             "clean_file": clean.name, "ref_file": ref_path.name, "ref_sha1": file_sha1(ref_path), "ref_text": ref_text,
             "segment": {k: v for k, v in seg.items() if k not in ("start", "end")}, "sample_rate": sr,
             "engine": f"VieNeu-TTS {cfg.pipeline['tts'].get('vieneu_mode', 'v3turbo')}"}
    man_p = pdir / "manifest.json"
    man = read_json(man_p, default={}) or {}
    man.setdefault("voices", {})[name] = entry
    man.setdefault("history", []).append({k: entry[k] for k in ("name", "source_kind", "sample_sha1", "consent_sha1", "owner", "datetime")})
    write_json(man_p, man)

    ref_rel = ref_path.relative_to(cfg.path("voices")).as_posix()
    update_voices_yaml(voices_yaml or ROOT / "config" / "voices.yaml", name, ref_rel, ref_text,
                       f"clone {entry['date']}, {entry['source_note']}, sha1 mẫu {entry['sample_sha1'][:12]}")
    update_licenses(licenses or ROOT / "docs" / "LICENSES.md", list(man["voices"].values()))
    entry["seconds"] = round(time.time() - t0, 1)
    entry["ref_path"] = str(ref_path)
    return entry


# ---------------- đoạn kiểm tra cố định ----------------
def voice_test(cfg: Config, name: str = "narrator", out_dir: Path | None = None) -> dict:
    """Đọc test_passage (config/voices.yaml) bằng giọng `name` → .cache/voice_test/<name>.wav + .mp3 + CER Whisper từng câu."""
    from contextlib import nullcontext

    from .script import parse
    from .textnorm import normalize_for_tts
    from .tts import Checker, VoiceMap, _post, free_cuda, make_engine
    from .util import gpu_lock

    if name not in cfg.voices or not isinstance(cfg.voices.get(name), dict):
        raise TitiError(f"Không có giọng '{name}' trong config/voices.yaml")
    sc = parse(str(cfg.voices.get("test_passage") or ""))
    if sc.errors or not list(sc.speech()):
        raise TitiError(f"test_passage trong config/voices.yaml lỗi/rỗng: {[e.message for e in sc.errors]}")
    T = cfg.pipeline["tts"]
    d = Path(out_dir) if out_dir else cfg.path("cache") / "voice_test"
    ld = d / name
    ld.mkdir(parents=True, exist_ok=True)
    vm = VoiceMap(cfg, {}, sc.events)
    vm.narrator_raw = cfg.voices[name]
    lex = {str(k): str(v) for k, v in (cfg.lexicon or {}).items()}
    t0 = time.time()
    rows = []
    gpu = T["engine"] != "dummy"
    with (gpu_lock(cfg, "voice_test") if gpu else nullcontext()):
        if gpu:
            from .comfy import comfy_free
            try:
                comfy_free(cfg)
            except Exception:  # noqa: BLE001
                pass
        eng = make_engine(cfg)
        try:
            for k, e in enumerate(sc.speech()):
                v = vm.for_event(e)
                eng.register(v)
                norm = normalize_for_tts(e.text, lex)
                say = v.text_for_engine(norm)
                f = ld / f"{k:02d}.wav"
                _post(cfg, eng.infer_batch([say], v)[0], eng.sample_rate, v, f)
                rows.append({"k": k, "tag": f"{e.speaker}" + (f":{e.key}|{e.emotion}" if e.key else ""), "text": e.text,
                             "norm": norm, "say": say, "file": str(f), "speed": v.speed, "gain_db": v.gain_db})
        finally:
            if hasattr(eng, "close"):
                eng.close()
            del eng
            free_cuda()
        t_read = time.time() - t0
        chk = Checker(cfg)
        try:
            for r in rows:
                r["cer"] = chk.cer(Path(r["file"]), r["norm"])
        finally:
            chk.close()
            free_cuda()
    gap = np.zeros(int(float(cfg.get("timeline.gaps.line", 0.3)) * A.SR), np.float32)
    allw = np.concatenate([x for r in rows for x in (A.load(Path(r["file"])), gap)])
    wav, mp3 = d / f"{name}.wav", d / f"{name}.mp3"
    A.save_wav(wav, allw)
    from .util import ffmpeg
    ffmpeg("-i", str(wav), "-codec:a", "libmp3lame", "-q:a", "2", str(mp3))
    cers = [r["cer"] for r in rows if r.get("cer") is not None]
    mx = float(T["max_cer"])
    rep = {"name": name, "ref": vm.narrator().ref, "wav": str(wav), "mp3": str(mp3), "seconds_total": round(time.time() - t0, 1),
           "seconds_read": round(t_read, 1), "audio_seconds": round(len(allw) / A.SR, 1),
           "mean_cer": round(float(np.mean(cers)), 4) if cers else None, "max_cer_rule": mx,
           "flagged": [r["k"] for r in rows if r.get("cer") is not None and r["cer"] > mx], "lines": rows}
    write_json(d / f"{name}.json", rep)
    return rep
