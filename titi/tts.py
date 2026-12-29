"""Tạo giọng từng câu bằng OmniVoice (k2-fsa, chạy trên máy, GPU, venv riêng — titi/omni_worker.py), có cache; nghe lại bằng
Whisper khi bật tts.asr_check.

Mỗi câu → voice/lines/<băm>.wav (48 kHz mono, tốc độ ×voices.speed bằng atempo, cắt lặng, chuẩn mức). Băm gồm chữ đã
chuẩn hóa (từ điển phát âm config/lexicon.yaml) + giọng + cảm xúc + tốc độ + phiên bản hậu kỳ, nên sửa một câu trong
kịch bản chỉ đọc lại đúng câu đó. Engine + Whisper chạy trong tiến trình con (`_gpu_rounds`) → xong là trả VRAM.

Gom đoạn (docs/VOICE.md §Gom đoạn, từ video kế tiếp): câu liền nhau cùng người nói/cảm xúc đọc một lượt
(voice/lines/groups/<băm đoạn>.wav), cắt ra WAV từng câu theo khe lặng (voice_group.silence_cuts; Whisper nếu bật kiểm);
đoạn trượt → đọc lại từng câu.
"""
from __future__ import annotations

from functools import lru_cache
import difflib
import re
import threading
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from . import audio as A
from .config import Config
from .project import Story
from .script import Event, parse
from .textnorm import changed_vn_words, lexicon_key, normalize_for_tts, plain, syllables, tts_punct
from .util import TitiError, cuda_dlls, ffmpeg, log, nfc, read_json, read_text, sha1, whisper_model, write_json


@dataclass
class Voice:
    name: str              # khóa giọng trong engine/batch ("narrator#0:khóc~thoại", "narrator#0:bình_thường")
    ref: str               # đường dẫn clip giọng mẫu
    pitch: float = 1.0     # hệ số cao độ (VoiceMap luôn 1.0; _post chỉ đổi cao độ khi ≠ 1)
    speed: float = 1.0     # hệ số tốc độ (atempo, giữ cao độ)
    gain_db: float = 0.0   # cộng vào mức chuẩn từng câu
    cue_start: str = ""    # tín hiệu phi ngôn ngữ chèn đầu câu ("[thở dài]"; voices.yaml single.cues — đang tắt)
    cue_end: str = ""      # … cuối câu ("[cười]")
    cue_every: int = 1     # chèn ở ~1/N câu (chọn theo băm câu)
    pause_s: float = 0.0   # lặng thêm sau câu (nhịp theo cảm xúc)

    @property
    def group(self) -> str:
        """Câu cùng nhóm đọc chung một lô (cùng giọng + cùng xử lý)."""
        return f"{self.name}|{self.ref}|{self.pitch}|{self.speed}|{self.gain_db}" + (f"|{self.pause_s}" if self.pause_s else "")

    def text_for_engine(self, norm: str, *, force_cue: bool = False) -> str:
        """Chữ gửi engine: chèn tín hiệu phi ngôn ngữ theo cảm xúc (ổn định theo băm câu)."""
        if not (self.cue_start or self.cue_end):
            return norm
        every = max(1, int(self.cue_every or 1))
        if not force_cue and int(sha1(norm, self.name)[:8], 16) % every != 0:
            return norm
        return " ".join(x for x in (self.cue_start, norm, self.cue_end) if x)


CUE_RE = re.compile(r"\[[^\[\]]*\]")


def strip_cues(text: str) -> str:
    return re.sub(r"\s+", " ", CUE_RE.sub(" ", text)).strip()


def voice_ref(raw) -> str:
    """Mục giọng trong voices.yaml ({voice: "đường/dẫn.wav"}) → chuỗi giọng ("" nếu thiếu)."""
    return str((raw or {}).get("voice") or "").strip() if isinstance(raw, dict) else ""


def _clip_path(cfg: Config, ref: str) -> Path:
    p = Path(ref)
    return p if p.is_absolute() else cfg.path("voices") / p


def clip_problem(p: Path) -> str:
    """Clip giọng mẫu dùng được → ""; không thì lý do (thiếu file / không đọc được / không phải WAV)."""
    if not p.is_file():
        return f"không thấy file {p}"
    try:
        with open(p, "rb") as f:
            head = f.read(12)
    except OSError as e:
        return f"không đọc được {p} ({e})"
    if len(head) < 12 or head[:4] not in (b"RIFF", b"RF64") or head[8:12] != b"WAVE":
        return f"{p} không phải file WAV đọc được"
    return ""


def narrator_ref(cfg: Config, voice: str = "narrator") -> str:
    """Giọng đọc mọi tag → đường dẫn tuyệt đối tới clip giọng mẫu (OmniVoice clone theo clip + ref_text). Thiếu / hỏng → lỗi."""
    ref = voice_ref(cfg.voices.get(voice))
    why = f"chưa khai {voice}.voice" if not ref else clip_problem(_clip_path(cfg, ref))
    if why:
        raise TitiError(f"Giọng {voice} không dùng được ({why}) — sửa config/voices.yaml")
    return str(_clip_path(cfg, ref))


def raw(cfg: Config) -> bool:
    """ĐỌC THÔ (chủ kênh 18/12/2026: "quay lại cấu hình đọc mặc định của omni voice, clone đúng giọng mẫu và đọc thôi, đừng can
    thiệp thứ gì hết"): mỗi câu kịch bản = MỘT lượt OmniVoice mặc định (chỉ giọng mẫu + lời mẫu), không gom đoạn, không tách câu,
    không tốc độ/độ lớn theo cảm xúc, không cắt lặng/chuẩn mức/fade từng câu (titi chỉ đổi sang 48 kHz mono để nối), Short không
    tăng tốc. Còn lại: đọc rồi nối theo timeline + master cả bản (một độ lợi tĩnh)."""
    return bool(cfg.pipeline["tts"].get("raw"))


class VoiceMap:
    """Một giọng cho mọi tag ([DẪN]/[NAM:…]/[NỮ:…]): giọng `narrator` (clip giọng mẫu). Cảm xúc của tag thoại chỉ
    làm biến thiên nhẹ (emotion_style × single.style_scale, + single.dialogue). Clip thiếu/hỏng → lỗi."""

    def __init__(self, cfg: Config, voice: str = "narrator"):
        self.cfg, self.V = cfg, cfg.voices
        self.styles: dict = self.V.get("emotion_style") or {}
        self.base_speed = float(self.V.get("speed", 1.0))   # tốc độ chung (× emotion_style.speed)
        self.ref = narrator_ref(cfg, voice)

    def style(self, emotion: str) -> dict:
        return dict(self.styles.get(emotion) or self.styles.get("bình_thường") or {})

    def single_style(self, emotion: str, dialogue: bool) -> dict:
        """Lệch của emotion_style so với trung tính (speed 1 / gain 0 / pause 0) nhân style_scale,
        cộng lệch chung của câu thoại (single.dialogue). Tín hiệu [thở dài]/[cười] giữ nếu single.cues."""
        S = self.V.get("single") or {}
        k = float(S.get("style_scale", 1.0))
        st = self.style(emotion)
        d = (S.get("dialogue") or {}) if dialogue else {}
        out = {"speed": (1 + (float(st.get("speed", 1.0)) - 1) * k) * float(d.get("speed", 1.0)),
               "gain_db": float(st.get("gain_db", 0.0)) * k + float(d.get("gain_db", 0.0)),
               "pause_s": max(0.0, float(st.get("pause_s", 0.0)) * k + float(d.get("pause_s", 0.0)))}
        if S.get("cues", False):
            out |= {x: st[x] for x in ("cue_start", "cue_end", "cue_every") if x in st}
        return out

    def _voice(self, name: str, ref: str, pitch: float, st: dict) -> Voice:
        speed = round(self.base_speed * float(st.get("speed", 1.0)), 4)
        return Voice(name, ref, round(pitch, 4), speed, round(float(st.get("gain_db", 0.0)), 4),
                     str(st.get("cue_start", "")), str(st.get("cue_end", "")), int(st.get("cue_every", 1)),
                     round(float(st.get("pause_s", 0.0)), 4))

    def single_pick(self, emotion: str, dialogue: bool) -> Voice:
        """Giọng narrator + cách đọc theo cảm xúc, biến thiên nhẹ."""
        emo = emotion or "bình_thường"
        st = self.single_style(emo, dialogue)
        tag = "~thoại" if dialogue and st != self.single_style(emo, False) else ""
        return self._voice(f"narrator#0:{emo}{tag}", self.ref, 1.0, st)

    def narrator(self) -> Voice:
        return self.single_pick("bình_thường", False)

    def for_event(self, e: Event) -> Voice:
        if raw(self.cfg):                # đọc thô: không tốc độ / độ lớn / nghỉ / tín hiệu theo cảm xúc
            return Voice("narrator#0:thô", self.ref, 1.0, 1.0, 0.0, "", "", 1, 0.0)
        return self.narrator() if e.speaker == "DẪN" else self.single_pick(e.emotion, True)


def check_voice_config(cfg: Config) -> list[tuple[str, bool, str]]:
    """Kiểm tra voices.yaml cho `titi doctor` → [(mục, đạt, gợi ý)]."""
    out: list[tuple[str, bool, str]] = []
    ref = voice_ref(cfg.voices.get("narrator"))
    if not ref:
        out.append(("giọng narrator", False, "thêm narrator.voice (clip giọng mẫu) vào config/voices.yaml"))
    else:
        why = clip_problem(_clip_path(cfg, ref))
        out.append((f"giọng narrator: {ref}", not why, f"{why} → đặt clip giọng mẫu đúng chỗ (docs/VOICE.md §OmniVoice)"))
        if not why:
            ok = bool(ref_texts(cfg).get(str(_clip_path(cfg, ref))))
            out.append(("ref_text của giọng narrator", ok, "thêm narrator.ref_text (lời đúng từng chữ của clip) vào config/voices.yaml"))
    styles = cfg.voices.get("emotion_style") or {}
    for emo in cfg.emotions:
        if emo not in styles:
            out.append((f"emotion_style: {emo}", False, "thêm mục vào config/voices.yaml → emotion_style"))
    return out


# ---------------- Engine ----------------
class DummyEngine:
    """Tiếng giả (nhịp âm tiết) để chạy thử toàn pipeline khi chưa có GPU / OmniVoice."""
    sample_rate = 24000

    def register(self, v: Voice) -> None:
        pass

    def infer_batch(self, texts: list[str], voice: Voice) -> list[np.ndarray]:
        out = []
        base = 140 + (abs(hash(voice.name)) % 120)
        for t in texts:
            n = max(1, syllables(strip_cues(t)))
            sr, syl = self.sample_rate, 0.26
            tt = np.arange(int(n * syl * sr)) / sr
            env = (np.sin(np.pi * ((tt % syl) / syl)) ** 2).astype(np.float32)
            sig = 0.25 * env * np.sin(2 * np.pi * base * tt * (1 + 0.05 * np.sin(2 * np.pi * 3 * tt)))
            out.append(sig.astype(np.float32))
        return out


def ref_texts(cfg: Config) -> dict[str, str]:
    """Clip giọng mẫu (đường dẫn tuyệt đối) → lời mẫu `ref_text` khai trong config/voices.yaml (OmniVoice cần lời khớp mẫu)."""
    out = {}
    for v in (cfg.voices or {}).values():
        if isinstance(v, dict) and v.get("ref_text") and voice_ref(v):
            out[str(_clip_path(cfg, voice_ref(v)))] = str(v["ref_text"])
    return out


class OmniEngine:
    """OmniVoice (k2-fsa) trong venv RIÊNG (`tts.omnivoice.python`): mở `titi/omni_worker.py` một lần, nạp mô hình một lần,
    gửi chữ theo lô qua stdin/stdout (JSON), nhận .npy. docs/VOICE.md §OmniVoice."""

    def __init__(self, cfg: Config):
        import subprocess
        import os
        from .util import ROOT
        T = cfg.pipeline["tts"]
        self.O = dict(T.get("omnivoice") or {})
        self.raw = bool(T.get("raw"))
        py = Path(str(self.O.get("python") or ""))
        py = py if py.is_absolute() else (ROOT / py)
        if not str(self.O.get("python") or "") or not py.is_file():
            raise TitiError(f"Không thấy Python của venv OmniVoice: {py} (tts.omnivoice.python trong config/pipeline.yaml "
                            "— xem docs/VOICE.md §OmniVoice mục Cài đặt)")
        self.refs = ref_texts(cfg)
        env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1", USE_HUB_KERNELS="0")
        self.p = subprocess.Popen([str(py), "-I", str(ROOT / "titi" / "omni_worker.py"), str(self.O.get("model", "k2-fsa/OmniVoice"))],
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf-8", env=env, cwd=str(ROOT))
        hello = self._recv()
        if not hello.get("ready"):
            self.close()
            raise TitiError(f"OmniVoice không khởi động được: {hello.get('error', hello)}")
        self.sample_rate = int(hello["sr"])
        self.registered: set[str] = set()

    def _recv(self) -> dict:
        import json
        line = self.p.stdout.readline() if self.p and self.p.stdout else ""
        if not line:
            raise TitiError(f"Tiến trình OmniVoice thoát (mã {self.p.poll() if self.p else '?'}) — xem log phía trên")
        return json.loads(line)

    def register(self, v: Voice) -> None:
        if v.ref in self.registered:
            return
        if not Path(v.ref).exists():
            raise TitiError(f"Không thấy clip giọng mẫu: {v.ref} (xem config/voices.yaml)")
        if not self.refs.get(v.ref):
            raise TitiError(f"Clip {v.ref} chưa có ref_text (lời đúng từng chữ của clip) trong config/voices.yaml — OmniVoice cần "
                            "lời khớp mẫu, lệch thì nuốt chữ đầu câu")
        self.registered.add(v.ref)

    def infer_batch(self, texts: list[str], voice: Voice) -> list[np.ndarray]:
        import json
        import tempfile
        self.register(voice)
        opt = ({"raw": True, "durations": [pace_s(t, self.O) for t in texts]} if self.raw else
               {k: self.O[k] for k in ("speed", "position_temperature", "num_step") if self.O.get(k) is not None})
        with tempfile.TemporaryDirectory(prefix="titi_omni_") as td:
            self.p.stdin.write(json.dumps({"texts": list(texts), "ref": voice.ref, "ref_text": self.refs[voice.ref],
                                           "out": td, "opt": opt}) + "\n")   # JSON thuần ASCII: không phụ thuộc bảng mã ống dẫn
            self.p.stdin.flush()
            r = self._recv()
            if "error" in r:
                raise TitiError(f"OmniVoice lỗi: {r['error']}")
            return [np.load(f).astype(np.float32) for f in r["files"]]

    def close(self) -> None:
        p, self.p = getattr(self, "p", None), None
        if p is None:
            return
        try:
            p.stdin.close()
            p.wait(timeout=30)
        except Exception:  # noqa: BLE001 — dọn dẹp
            p.kill()


def pace_s(text: str, O: dict) -> float:
    """Độ dài đưa OmniVoice (tham số `duration`) — OmniVoice là mô hình khuếch tán, PHẢI chốt độ dài trước khi sinh; bộ ước sẵn
    của nó đếm chữ cái (dấu phẩy ~25 ms) → hụt với tiếng Việt → nén, nuốt chữ (p7 18/12/2026: 28/153 khúc). Ở đây: âm tiết ×
    giây/âm tiết của giọng mẫu + nghỉ ở mỗi dấu phẩy và mỗi dấu kết câu giữa dòng (tts.omnivoice.pace)."""
    P = O.get("pace") or {}
    t = text.strip()
    commas = len(re.findall(r",", t))
    stops = len(re.findall(r"[.?!]+(?=\s+\S)", t))
    return round(syllables(t) * float(P.get("syllable_s", 0.185)) + commas * float(P.get("comma_s", 0.2))
                 + stops * float(P.get("stop_s", 0.35)) + float(P.get("edge_s", 0.15)), 2)


def engine_sig(cfg: Config, ref: str) -> list:
    """Phần băm cache riêng của engine: tham số đọc OmniVoice + lời mẫu — đổi là đọc lại. dummy: rỗng."""
    T = cfg.pipeline["tts"]
    if T.get("engine") != "omnivoice":
        return []
    O = T.get("omnivoice") or {}
    if T.get("raw"):
        return [str(O.get("model", "k2-fsa/OmniVoice")), "thô2", sorted((O.get("pace") or {}).items()), ref_texts(cfg).get(ref, "")]
    return [str(O.get("model", "k2-fsa/OmniVoice")), O.get("speed"), O.get("position_temperature"), O.get("num_step"),
            ref_texts(cfg).get(ref, "")]


def make_engine(cfg: Config):
    eng = cfg.pipeline["tts"]["engine"]
    if eng == "dummy":
        return DummyEngine()
    if eng == "omnivoice":
        return OmniEngine(cfg)
    raise TitiError(f"tts.engine «{eng}» không có — chỉ omnivoice | dummy (config/pipeline.yaml)")


# ---------------- ASR kiểm tra ----------------
# Engine TTS (torch) và Whisper (ctranslate2) cùng tiến trình, hai luồng: gọi CUDA cùng lúc thì tiến trình chết native (0xC0000409,
# p005 06/12/2026, lô 32 đoạn gom) → thay phiên dùng GPU; phần CPU (nạp/cắt/hậu kỳ/CER) vẫn chạy chồng
GPU_TURN = threading.Lock()


class Checker:
    def __init__(self, cfg: Config, lex: dict[str, str] | None = None):
        T = cfg.pipeline["tts"]
        self.on = bool(T.get("asr_check")) and cfg.pipeline["tts"]["engine"] != "dummy"
        self.aliases = {str(k): str(v) for k, v in (T.get("asr_aliases") or {}).items()}
        self.fold_rules = [tuple(x) for x in (T.get("asr_fold_initials") or [])]
        self.lex = dict(lex) if lex is not None else {str(k): str(v) for k, v in (cfg.lexicon or {}).items()}
        self.interj = {nfc(str(w)).lower() for w in T.get("asr_skip_interjections") or []}
        self.model = None
        if self.on:
            try:
                cuda_dlls()
                from faster_whisper import WhisperModel
            except ImportError:
                log("  ⚠ thiếu faster-whisper → bỏ kiểm tra ASR")
                self.on = False
                return
            dev = T.get("asr_device", "cuda")
            self.model = WhisperModel(whisper_model(T.get("asr_model", "large-v3")), device=dev,
                                      compute_type="float16" if dev == "cuda" else "int8", cpu_threads=int(T.get("asr_cpu_threads", 8)))

    def close(self) -> None:
        self.model = None

    def cer(self, wav: Path, text: str) -> float | None:
        """CER so bản Whisper với CHỮ GỐC kịch bản `text` (không với norm đã lưu): cả hai chuẩn hóa tại đây bằng cùng từ điển phát âm
        (đã chặn đổi chữ Việt) — chữ do từ điển đổi nhầm ("ai" → "ây ai") thì Whisper nghe "ây ai" lệch chữ gốc "ai" → bị bắt.
        Whisper hay chép lại chữ gốc ("email", "HCM") → quy đổi cùng cách. Chủ kênh 03/12/2026 sau p004."""
        if not self.on or interjection_only(text, self.interj):
            return None                                   # tiếng hét / thán từ: không có chữ để Whisper so
        a = A.load(wav, 16000, 1)
        with GPU_TURN:                                    # transcribe trả generator: giải mã thật khi duyệt → duyệt trong khóa
            got = " ".join(s.text for s in self.model.transcribe(a, language="vi", beam_size=3, vad_filter=False)[0])
        got = normalize_for_tts(got, self.lex)
        exp = normalize_for_tts(text, self.lex)
        self.miss = missing_run(exp, got, self.aliases, self.fold_rules)
        return cer_text(exp, got, self.aliases, self.fold_rules)

    def words(self, wav: Path) -> list[tuple[float, float, str]] | None:
        """Mốc từng từ (giây) Whisper trên file — để tách mốc từng câu trong đoạn gom (docs/VOICE.md §Gom đoạn)."""
        if not self.on:
            return None
        a = A.load(wav, 16000, 1)
        with GPU_TURN:
            segs = list(self.model.transcribe(a, language="vi", beam_size=3, vad_filter=False, word_timestamps=True)[0])
        return [(float(w.start), float(w.end), str(w.word)) for sg in segs for w in (sg.words or [])]

    def fold(self, text: str) -> str:
        """Dạng so khớp của một chuỗi Whisper/kịch bản (cùng cách quy đổi như cer)."""
        return asr_fold(strip_cues(normalize_for_tts(text, self.lex)), self.aliases, self.fold_rules)

    def cer_words(self, text: str, words: list[str]) -> float:
        """Như cer: so với chữ GỐC `text` của câu."""
        return cer_text(normalize_for_tts(text, self.lex), normalize_for_tts(" ".join(words), self.lex), self.aliases, self.fold_rules)


def interjection_only(text: str, words: set[str]) -> bool:
    """Câu chỉ gồm thán từ (vd. "A a a a!", "Ối!") → True."""
    ws = re.findall(r"\w+", nfc(text).lower())
    return bool(ws) and bool(words) and all(w in words for w in ws)


def asr_fold(text: str, aliases: dict[str, str] | None = None, fold: list | None = None) -> str:
    """Dạng so khớp ASR: plain() → bí danh tên riêng (Whisper hay viết "TT Audio") → quy đồng phụ âm đầu
    phương ngữ (giọng Bắc đọc tr=ch, s=x, gi=r=d nên Whisper chép lệch dù đọc đúng)."""
    t = " " + plain(text) + " "
    for a, b in (aliases or {}).items():
        t = t.replace(" " + plain(a) + " ", " " + plain(b) + " ")
    words = t.split()
    for src, dst in fold or []:
        words = [dst + w[len(src):] if w.startswith(src) else w for w in words]
    return " ".join(words)


def missing_run(expected: str, got: str, aliases: dict[str, str] | None = None, fold: list | None = None) -> int:
    """Số chữ kịch bản LIỀN NHAU dài nhất mà Whisper không nghe thấy (OmniVoice bỏ chữ ngẫu nhiên — issue k2-fsa/OmniVoice #253,
    #293; CER cả câu không bắt được khi câu dài, chủ kênh 27/12/2026)."""
    e = asr_fold(strip_cues(expected), aliases, fold).split()
    g = asr_fold(got, aliases, fold).split()
    ops = difflib.SequenceMatcher(None, e, g, autojunk=False).get_opcodes()
    return max([(i2 - i1) - (j2 - j1) for op, i1, i2, j1, j2 in ops if op in ("delete", "replace")] + [0])


def bad_read(cer: float | None, miss: int | None, T: dict) -> bool:
    """Câu đọc hỏng: CER > tts.max_cer hoặc thiếu ≥ tts.max_missing_words chữ liền."""
    return bool((cer is not None and cer > float(T["max_cer"])) or (miss or 0) >= int(T.get("max_missing_words", 2)))


def cer_text(expected: str, got: str, aliases: dict[str, str] | None = None, fold: list | None = None) -> float:
    exp = asr_fold(strip_cues(expected), aliases, fold).replace(" ", "")
    hyp = asr_fold(got, aliases, fold).replace(" ", "")
    if not exp:
        return 0.0
    return round(1 - difflib.SequenceMatcher(None, exp, hyp, autojunk=False).ratio(), 3)


# ---------------- Chạy ----------------
SPLIT_AT = re.compile(r"(?<=[,;:])\s+|\s+(?=(?:nhưng|rồi|vì vậy|vì thế|cho nên|nên|và|mà|thì|khi|để|bởi vì|còn)\s)", re.I)


def split_for_tts(text: str, max_syl: int) -> list[str]:
    """Câu > max_syl âm tiết → tách tại dấu phẩy/chấm phẩy rồi tại liên từ; vẫn dài thì cắt đều theo âm tiết.
    Gộp mảnh quá ngắn vào mảnh bên cạnh để không đọc rời rạc."""
    if syllables(text) <= max_syl:
        return [text]
    pieces = [p.strip() for p in SPLIT_AT.split(text) if p and p.strip()]
    out: list[str] = []
    for p in pieces:
        if syllables(p) <= max_syl:
            out.append(p)
            continue
        words = p.split()
        n = -(-syllables(p) // max_syl)                    # số mảnh cần
        step = -(-len(words) // n)
        out += [" ".join(words[k : k + step]) for k in range(0, len(words), step)]
    merged: list[str] = []
    for p in out:
        if merged and syllables(merged[-1]) + syllables(p) <= max_syl:
            merged[-1] = f"{merged[-1]} {p}"
        else:
            merged.append(p)
    return merged


def split_swallowed(jobs: list[dict], T: dict) -> int:
    """Vòng đọc lại CUỐI: câu vẫn thiếu chữ (OmniVoice bỏ đầu câu, để im) thì tách theo dấu câu, đọc từng mảnh rồi ghép — đọc nguyên
    câu thêm lần nữa thường vẫn nuốt (Số 13, 15, 17; chủ kênh 28/12/2026 "Oke máy tự sửa"). Trả số câu đã tách."""
    n = 0
    for j in jobs:
        if (j.get("miss") or 0) < int(T.get("max_missing_words", 2)):
            continue
        parts: list[str] = []
        for p in (x.strip() for t in j["parts"] for x in re.split(r"(?<=[.!?…,;:])\s+", t)):
            if parts and (syllables(parts[-1]) < 2 or syllables(p) < 2):       # mảnh cụt một chữ đọc rời dễ hỏng
                parts[-1] = f"{parts[-1]} {p}"
            elif p:
                parts.append(p)
        if len(parts) > len(j["parts"]):
            j.update(parts=parts, split=True)
            n += 1
    return n


def _is_oom(e: BaseException) -> bool:
    return "out of memory" in str(e).lower() or type(e).__name__ == "OutOfMemoryError"


def free_cuda() -> None:
    import gc
    gc.collect()
    try:
        import torch
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
    except ImportError:
        pass


def infer_adaptive(eng, texts: list[str], v: Voice, bs: int, ladder: list[int]) -> tuple[list[np.ndarray], int]:
    """infer_batch theo lô; CUDA OOM → giảm batch theo ladder (16 → 8 → 4 → 1) thay vì dừng. Trả (audio, batch đang dùng)."""
    out: list[np.ndarray] = []
    k = 0
    while k < len(texts):
        chunk = texts[k : k + bs]
        try:
            out += eng.infer_batch(chunk, v)
            k += len(chunk)
        except (RuntimeError, MemoryError) as e:
            if not _is_oom(e):
                raise
            free_cuda()
            smaller = [b for b in ladder if b < bs]
            if not smaller:
                raise TitiError("Hết VRAM cả khi đọc từng câu một — đóng ComfyUI/trình duyệt nặng rồi chạy lại "
                                "(hoặc đặt tts.asr_device: cpu)") from None
            log(f"  ⚠ hết VRAM ở batch {bs} → giảm còn {smaller[0]}")
            bs = smaller[0]
    return out, bs


def _read_round(cfg: Config, jobs: list[dict], d: Path, eng=None, on_batch=None) -> None:
    """Pha 1: engine đọc các câu (theo giọng) THEO LÔ, ghép mảnh của câu dài, hậu kỳ → wav. `eng` truyền vào = model nạp một lần
    cho cả bước (không nạp lại mỗi vòng); `on_batch(jobs)` gọi ngay khi một lô ghi xong (Whisper CPU kiểm song song)."""
    import time as _t
    T = cfg.pipeline["tts"]
    ladder = [int(x) for x in T.get("batch_ladder", [16, 8, 4, 1])]
    own = eng is None
    eng = eng or make_engine(cfg)
    bs = getattr(eng, "bs", None) or int(T.get("batch_size", 16))
    gap = float(T.get("split_gap_s", 0.18))
    try:
        by_voice: dict[str, list[dict]] = {}
        for j in jobs:
            by_voice.setdefault(j["voice"].group, []).append(j)
        done, t0 = 0, _t.time()
        for _, js in by_voice.items():
            v = js[0]["voice"]
            eng.register(v)
            k = 0
            while k < len(js):
                chunk, n = [], 0                         # lô = các câu có tổng số mảnh ≤ bs
                while k < len(js) and (not chunk or n + len(js[k]["parts"]) <= bs):
                    chunk.append(js[k])
                    n += len(js[k]["parts"])
                    k += 1
                with GPU_TURN:
                    auds, bs = infer_adaptive(eng, [p for j in chunk for p in j["parts"]], v, bs, ladder)
                eng.bs = bs
                pos = 0
                for j in chunk:
                    segs = auds[pos : pos + len(j["parts"])]
                    pos += len(j["parts"])
                    if j.get("split"):                   # mảnh đọc rời có lặng đầu/đuôi riêng: cắt đi kẻo ghép thành khoảng im dài
                        cut = [A.trim(s, T.get("trim_db", -45), sr=eng.sample_rate) for s in segs]
                        segs = [A.fade(s, 0.005, 0.005, sr=eng.sample_rate) for s in cut if len(s)] or segs
                    sil = np.zeros(int(gap * eng.sample_rate), np.float32)
                    a = segs[0] if len(segs) == 1 else np.concatenate([x for s in segs for x in (s, sil)][:-1])
                    _post(cfg, a, eng.sample_rate, v, d / f"{j['hash']}.wav")
                done += len(chunk)
                log(f"  đọc {done}/{len(jobs)} · lô {bs} · {_t.time() - t0:.0f} s")
                if on_batch:
                    on_batch(chunk)
    finally:
        if own:
            if hasattr(eng, "close"):
                eng.close()
            del eng
            free_cuda()


def _check_one(chk: "Checker", j: dict, d: Path, T: dict) -> bool:
    """Whisper kiểm một câu vừa đọc; giữ bản tốt nhất (ít chữ thiếu nhất, rồi CER thấp nhất; j['best'], file .best.wav).
    Trả True nếu câu còn hỏng (bad_read) → đọc lại."""
    out = d / f"{j['hash']}.wav"
    c = chk.cer(out, j.get("text") or j["norm"])
    if c is None:
        return False
    m = getattr(chk, "miss", 0)
    if j.get("best") is None or (m, c) < (j.get("best_miss", 0), j["best"]):
        j["best"], j["best_miss"] = c, m
        _keep_best(out, j)
    j["cer"], j["miss"] = j["best"], j["best_miss"]
    return bad_read(c, m, T)


def _check_round(cfg: Config, jobs: list[dict], d: Path, lex: dict | None = None) -> list[dict]:
    """Pha 2: Whisper kiểm từng câu (engine đã rời GPU). Giữ bản tốt nhất; trả các câu còn hỏng (bad_read)."""
    T = cfg.pipeline["tts"]
    chk = Checker(cfg, lex)
    try:
        retry = []
        for k, j in enumerate(jobs, 1):
            if k % 50 == 0 or k == len(jobs):
                log(f"  kiểm Whisper {k}/{len(jobs)} câu")
            if _check_one(chk, j, d, T):
                retry.append(j)
        return retry
    finally:
        chk.close()
        free_cuda()


def _cut_group(cfg: Config, g: dict, d: Path, chk: "Checker") -> bool:
    """Một đoạn gom đã đọc: mốc cắt giữa các câu (OmniVoice: voice_group.silence_cuts trước; Whisper align_cuts; + plausible) → CER từng câu trên các từ
    của câu đó. Đạt hết → cắt file đoạn thành wav từng câu (fade 5 ms ở mép cắt), ghi cer/mode/joined vào câu. Trả False khi
    lỗi / không tách được (đoạn lùi về đọc từng câu)."""
    from . import voice_group as VG
    T = cfg.pipeline["tts"]
    wav = d / f"{g['hash']}.wav"
    norms = [m["norm"] for m in g["members"]]
    x = A.load(wav, A.SR, 1)
    total = len(x) / A.SR
    words = chk.words(wav) if chk.on else []
    if chk.on and not words:
        return False
    cuts = None
    if T.get("engine") == "omnivoice":   # khớp dấu câu ↔ khoảng lặng (đo 17/12: 27/27 đoạn, Whisper tách mốc chỉ 22/27)
        cuts = VG.silence_cuts(x, A.SR, norms, db=float(T.get("trim_db", -45)))
        cuts = cuts if cuts is not None and VG.plausible(cuts, total, norms) else None
    if cuts is None and words:
        cuts = VG.align_cuts(norms, words, chk.fold)
    if cuts is None or not VG.plausible(cuts, total, norms):
        g["why"] = "không tách được mốc từng câu"
        return False
    edges = [0.0, *cuts, total]
    cers = []
    for k, m in enumerate(g["members"]):
        ws = [w for a, b, w in words if edges[k] <= (a + b) / 2 < edges[k + 1]]
        cers.append(chk.cer_words(m.get("text") or m["norm"], ws) if chk.on else None)
    if chk.on and max(cers) > float(T["max_cer"]):
        g["why"] = f"CER câu {max(cers):.2f} > {T['max_cer']}"
        return False
    for k, m in enumerate(g["members"]):
        seg = x[int(edges[k] * A.SR): int(edges[k + 1] * A.SR)]
        A.save_wav(d / f"{m['hash']}.wav", A.fade(seg.astype(np.float32), 0.005 if k else 0.0,
                                                   0.005 if k < len(g["members"]) - 1 else 0.0))
        m.update(cer=cers[k], best=cers[k], mode="group", joined=k < len(g["members"]) - 1)
    return True


def _group_rounds(cfg: Config, groups: list[dict], d: Path, lex: dict | None = None) -> list[dict]:
    """Pha đoạn gom: engine đọc mọi đoạn một lần → Whisper kiểm + tách. Trả các câu của đoạn lỗi (lùi về đọc từng câu)."""
    if not groups:
        return []
    (d / "groups").mkdir(parents=True, exist_ok=True)
    _read_round(cfg, groups, d)
    chk = Checker(cfg, lex)
    back = []
    try:
        for k, g in enumerate(groups, 1):
            if k % 20 == 0 or k == len(groups):
                log(f"  kiểm + tách đoạn gom {k}/{len(groups)}")
            if not _cut_group(cfg, g, d, chk):
                for m in g["members"]:
                    m["mode"] = "group_fallback"
                back += g["members"]
                log(f"  ⚠ đoạn {g['gh'][:8]} ({len(g['members'])} câu): {g.get('why', 'không kiểm được')} → đọc từng câu")
    finally:
        chk.close()
        free_cuda()
    log(f"  gom đoạn: {len(groups) - len({m['group'] for m in back})}/{len(groups)} đoạn đạt")
    return back


class VramOver(TitiError):
    """VRAM đỉnh vượt `tts.overlap_max_vram_mib` khi đọc chồng → tắt đọc chồng cho truyện này, đọc tuần tự."""


class _VramPeak:
    """Đo VRAM đỉnh cả máy (nvidia-smi, mỗi `every` s) trong lúc đọc giọng; vượt `cap` MiB → bật cờ `over`."""
    def __init__(self, cap: int | None, on: bool = True, every: float = 2.0):
        from .util import gpu_used_mib
        self.cap, self.on, self.every, self._f = cap, on, every, gpu_used_mib
        self.peak, self.over, self._stop = 0, threading.Event(), threading.Event()
        self._th = threading.Thread(target=self._run, daemon=True)

    def _run(self):
        while not self._stop.is_set():
            v = self._f()
            if v is None:
                return
            self.peak = max(self.peak, v)
            if self.cap and v > self.cap:
                self.over.set()
            self._stop.wait(self.every)

    def __enter__(self):
        if self.on:
            self._th.start()
        return self

    def __exit__(self, *a):
        self._stop.set()
        if self.on:
            self._th.join(timeout=15)


def _all_rounds(cfg: Config, todo: list[dict], groups: list[dict], d: Path, lex: dict | None = None,
                no_overlap: str = "") -> dict:
    """Đoạn gom trước, câu lẻ + câu của đoạn lỗi sau. → {băm câu: {cer, best, mode, joined}, "_meta": số đo lần đọc}.
    `tts.overlap` → đọc CHỒNG: engine + Whisper nạp một lần, Whisper kiểm lô vừa đọc trong lúc engine đọc lô sau. VRAM đỉnh vượt
    `tts.overlap_max_vram_mib` → dừng đọc chồng, đọc lại tuần tự, cảnh báo (chủ kênh 06/12/2026). `no_overlap` = lý do đã tắt sẵn."""
    import copy
    import time as _t
    T = cfg.pipeline["tts"]
    t0 = _t.time()
    meta: dict = {"overlap": False, "retake_lines": 0, **({"overlap_off": no_overlap} if no_overlap else {})}
    have = [j for j in todo if j.pop("have", False)]          # file có sẵn, chưa kiểm: chỉ kiểm; câu hỏng nhập vào hàng đọc
    if have:
        bad = _check_round(cfg, have, d, lex)
        ids, bids = {id(j) for j in have}, {id(j) for j in bad}
        todo = [j for j in todo if id(j) not in ids] + bad
        have = [j for j in have if id(j) not in bids]
        for j in have:
            _restore_best(d / f"{j['hash']}.wav", j)
        log(f"  kiểm bù xong: {len(have)} câu đạt, {len(bad)} câu phải đọc lại")
    on = T["engine"] != "dummy" and _overlap_on(T, no_overlap) and bool(todo or groups)
    cap = int(T["overlap_max_vram_mib"]) if on and T.get("overlap_max_vram_mib") else None
    with _VramPeak(cap, on=T["engine"] != "dummy") as vp:
        singles = None
        if on:
            todo0, groups0 = copy.deepcopy(todo), copy.deepcopy(groups)
            try:
                singles = _overlap_rounds(cfg, todo, groups, d, lex, over=vp.over, meta=meta)
                meta["overlap"] = True
            except VramOver as e:
                meta.update(overlap_off=str(e), retake_lines=0)
                log(f"  ⚠ {e} → TẮT đọc chồng cho truyện này, đọc lại tuần tự")
                todo[:], groups[:] = todo0, groups0
        if singles is None:
            singles = list(todo) + _group_rounds(cfg, groups, d, lex)
            _rounds(cfg, singles, d, lex, meta=meta)
    meta.update(peak_vram_mib=vp.peak or None, gpu_wall_s=round(_t.time() - t0, 1))
    out: dict = {}
    for j in [*have, *singles, *(m for g in groups for m in g["members"])]:
        out[j["hash"]] = {k: j[k] for k in ("cer", "best", "miss", "best_miss", "mode", "joined") if k in j}
    out["_meta"] = meta
    return out


def _overlap_on(T: dict, no_overlap: str = "") -> bool:
    """Đọc chồng được bật cho lần đọc này: `tts.overlap` + có kiểm Whisper + chưa bị tắt cho truyện (VRAM / lỗi GPU)."""
    return bool(T.get("overlap", True) and T.get("asr_check")) and not no_overlap


def _overlap_rounds(cfg: Config, todo: list[dict], groups: list[dict], d: Path, lex: dict | None = None,
                    over: threading.Event | None = None, meta: dict | None = None) -> list[dict]:
    """Engine đọc lô k+1 trong lúc Whisper (luồng riêng — ctranslate2 nhả GIL) kiểm lô k. Engine và Whisper nạp MỘT lần cho cả
    bước, cùng nằm trên GPU (Whisper turbo fp16 ≈ 1,6 GB; Whisper CPU int8 chậm hơn ~20×). Câu nghi sai gom lại đọc lại theo lô, tối đa `max_retakes` vòng (gồm vòng đầu). Trả các câu lẻ đã đọc."""
    import queue
    import threading
    import time as _t
    T = cfg.pipeline["tts"]
    t0 = _t.time()
    eng = make_engine(cfg)
    chk = Checker(cfg, lex)
    log(f"  nạp engine + Whisper ({T.get('asr_model')} · {T.get('asr_device', 'cuda')}) {_t.time() - t0:.0f} s — đọc chồng kiểm")
    q: queue.Queue = queue.Queue()
    back: list[dict] = []
    errs: list[BaseException] = []
    seen = {"n": 0}

    def work():
        while True:
            item = q.get()
            try:
                if item is None:
                    return
                kind, x = item
                if kind == "g":
                    if not _cut_group(cfg, x, d, chk):
                        for m in x["members"]:
                            m["mode"] = "group_fallback"
                        back.extend(x["members"])
                        log(f"  ⚠ đoạn {x['gh'][:8]} ({len(x['members'])} câu): {x.get('why', 'không kiểm được')} → đọc từng câu")
                else:
                    x["_fail"] = _check_one(chk, x, d, T)
                seen["n"] += 1
                if seen["n"] % 50 == 0:
                    log(f"  kiểm Whisper {seen['n']} mục · {_t.time() - t0:.0f} s")
            except BaseException as e:  # noqa: BLE001 — báo ở luồng chính
                errs.append(e)
            finally:
                q.task_done()

    th = threading.Thread(target=work, daemon=True)
    th.start()

    def feed(kind: str):
        def put(ch):
            if over is not None and over.is_set():
                raise VramOver(f"VRAM đỉnh vượt {T.get('overlap_max_vram_mib')} MiB khi đọc chồng")
            for x in ch:
                q.put((kind, x))
        return put

    def drain(what: str):
        tw = _t.time()
        q.join()
        if _t.time() - tw > 5:
            log(f"  chờ Whisper kiểm nốt {what} {_t.time() - tw:.0f} s")
        if errs:
            raise errs[0]
    singles = list(todo)
    try:
        if groups:
            (d / "groups").mkdir(parents=True, exist_ok=True)
            _read_round(cfg, groups, d, eng, feed("g"))
            drain("đoạn gom")
            log(f"  gom đoạn: {len(groups) - len({m['group'] for m in back})}/{len(groups)} đoạn đạt")
            singles += back
        pending = list(singles)
        for rnd in range(int(T.get("max_retakes", 2))):
            if not pending:
                break
            if rnd:
                log(f"  đọc lại {len(pending)} câu nghi lỗi theo lô (vòng {rnd + 1})")
                if meta is not None:
                    meta["retake_lines"] += len(pending)
                _split_last(pending, rnd, T)
            _read_round(cfg, pending, d, eng, feed("s"))
            drain("câu lẻ")
            pending = [j for j in pending if j.pop("_fail", False)]
        for j in singles:
            _restore_best(d / f"{j['hash']}.wav", j)
    finally:
        q.put(None)
        th.join(timeout=60)
        chk.close()
        if hasattr(eng, "close"):
            eng.close()
        del eng
        free_cuda()
    log(f"  giọng xong {_t.time() - t0:.0f} s")
    return singles


def _split_last(pending: list[dict], rnd: int, T: dict) -> None:
    if rnd == int(T.get("max_retakes", 3)) - 1:
        n = split_swallowed(pending, T)
        if n:
            log(f"  {n} câu vẫn thiếu chữ → tách theo dấu câu, đọc từng phần rồi ghép")


def _rounds(cfg: Config, todo: list[dict], d: Path, lex: dict | None = None, meta: dict | None = None) -> None:
    """Đọc → kiểm Whisper → đọc lại câu lỗi (tối đa max_retakes vòng) → giữ bản tốt nhất. Ghi j['cer'] / j['best']."""
    T = cfg.pipeline["tts"]
    pending = todo
    for rnd in range(int(T.get("max_retakes", 3))):
        if not pending:
            break
        if rnd:
            log(f"  đọc lại {len(pending)} câu nghi lỗi (vòng {rnd + 1})")
            if meta is not None:
                meta["retake_lines"] = meta.get("retake_lines", 0) + len(pending)
            _split_last(pending, rnd, T)
        _read_round(cfg, pending, d)
        pending = _check_round(cfg, pending, d, lex)
    for j in todo:
        _restore_best(d / f"{j['hash']}.wav", j)


def _gpu_rounds(cfg: Config, todo: list[dict], d: Path, groups: list[dict] | None = None, lex: dict | None = None,
                no_overlap: str = "") -> dict:
    """Chạy `_rounds` trong TIẾN TRÌNH CON (tts.subprocess, mặc định bật): torch/engine/Whisper chỉ sống
    trong tiến trình con, nên khi bước giọng xong tiến trình chính giữ 0 MiB VRAM (ComfyUI/visual dùng được trọn 6 GB).
    Đo trên RTX 2060: xem legacy/sfx/SFX.md §Giọng (bản chụp tài liệu cũ)."""
    T = cfg.pipeline["tts"]
    groups = groups or []
    if not todo and not groups:
        return {}
    if T["engine"] == "dummy" or not T.get("subprocess", True):
        return _all_rounds(cfg, todo, groups, d, lex, no_overlap)
    import pickle
    import subprocess
    import sys
    import tempfile

    from .util import ROOT
    with tempfile.TemporaryDirectory(prefix="titi_voice_") as td:
        inp, out = Path(td) / "in.pkl", Path(td) / "out.pkl"
        def run(off: str):
            inp.write_bytes(pickle.dumps({"cfg": cfg, "jobs": todo, "groups": groups, "d": str(d), "lex": lex, "no_overlap": off}))
            return subprocess.run([sys.executable, "-m", "titi.tts", "--worker", str(inp), str(out)], cwd=str(ROOT))
        r = run(no_overlap)
        if (r.returncode != 0 or not out.exists()) and _overlap_on(T, no_overlap):
            # lỗi GPU khi đọc chồng (vd. 0xC0000409 khi torch + ctranslate2 tranh CUDA) → tắt đọc chồng cho truyện này, đọc tuần tự
            why = f"tiến trình đọc chồng lỗi GPU (mã {r.returncode})"
            log(f"  ⚠ {why} → TẮT đọc chồng cho truyện này, đọc lại tuần tự")
            r = run(why)
        if r.returncode != 0 or not out.exists():
            raise TitiError(f"Tiến trình đọc giọng lỗi (mã {r.returncode}) — xem log phía trên")
        return pickle.loads(out.read_bytes())


def _worker(inp: Path, out: Path) -> None:
    import pickle
    job = pickle.loads(Path(inp).read_bytes())
    res = _all_rounds(job["cfg"], job["jobs"], job.get("groups") or [], Path(job["d"]), job.get("lex"), job.get("no_overlap") or "")
    Path(out).write_bytes(pickle.dumps(res))



def ref_sig(ref: str) -> str:
    """Dấu của giọng mẫu cho mã băm cache câu: NỘI DUNG file clip (sha1), không phải đường dẫn — clone lại giọng vào cùng
    đường dẫn thì mọi câu đọc lại; dời repo/đổi ổ thì không."""
    p = Path(ref)
    if not p.is_file():
        return ref
    return _file_sha1(str(p), p.stat().st_mtime_ns, p.stat().st_size)


@lru_cache(maxsize=16)
def _file_sha1(path: str, mtime_ns: int, size: int) -> str:
    import hashlib
    return hashlib.sha1(Path(path).read_bytes()).hexdigest()

def story_lexicon(cfg: Config, st: Story) -> dict[str, str]:
    """Từ điển phát âm của truyện: config/lexicon.yaml < config/adapt_lexicon.yaml < adapt/localization.json["lexicon"]
    (bảng Việt hóa quyết cách đọc từ ngoại lai riêng từng truyện, vd router → rau tơ)."""
    from .util import ROOT
    lex = {str(k): str(v) for k, v in (cfg.lexicon or {}).items()}
    extra = ROOT / "config" / "adapt_lexicon.yaml"
    if extra.exists():
        import yaml
        data = yaml.safe_load(extra.read_text(encoding="utf-8")) or {}
        lex.update({str(k): str(v) for k, v in (data.get("lexicon", data) or {}).items() if isinstance(v, (str, int, float))})
    loc = read_json(st.p("adapt", "localization.json"), default={}) or {}
    if isinstance(loc, dict) and isinstance(loc.get("lexicon"), dict):
        lex.update({lexicon_key(k): str(v) for k, v in loc["lexicon"].items() if str(v).strip()})   # "ai" → chỉ "AI"
    return lex


def reuse_unchanged(groups: list[dict], prev_lines: list[dict], d: Path) -> int:
    """Sửa chữ vài câu của truyện đã có giọng (chủ kênh 06/12/2026: chỉ đọc lại câu đổi chữ): đoạn gom có câu đổi → câu KHÔNG đổi
    (cùng chữ đọc + giọng) dùng lại bản thu cũ, câu đổi đọc riêng; không đọc lại cả đoạn. Bỏ đoạn đó khỏi `groups`. Trả số câu
    dùng lại."""
    import shutil
    old: dict = {}
    for l in prev_lines:
        f = d / Path(l["file"]).name
        if f.exists():
            old.setdefault((l.get("say"), l.get("ref"), l.get("pitch"), l.get("speed"), l.get("gain_db")), l)
    kept = 0
    for g in list(groups):
        ms = g["members"]
        if all((d / f"{m['hash']}.wav").exists() for m in ms):
            continue
        hits = [old.get((m["say"], m["voice"].ref, m["voice"].pitch, m["voice"].speed, m["voice"].gain_db)) for m in ms]
        if not any(hits):
            continue
        groups.remove(g)
        for k, (m, h) in enumerate(zip(ms, hits)):
            if h:
                shutil.copyfile(d / Path(h["file"]).name, d / f"{m['hash']}.wav")
                nxt_kept = k + 1 < len(ms) and bool(hits[k + 1])       # câu sau đọc riêng → không nối liền
                m.update(mode=h.get("mode", "group"), joined=bool(h.get("joined")) and nxt_kept, cer=h.get("cer"), reused=True)
                kept += 1
            else:
                m["mode"] = "single"
    if kept:
        log(f"  dùng lại {kept} câu không đổi chữ trong đoạn gom có câu sửa — chỉ đọc câu đổi")
    return kept


def keep_timing(f: Path, old_s: float, T: dict, lineno: int = 0) -> bool:
    """Đọc lại vài câu nghi lỗi (`titi voice --flagged`): nắn bản mới về ĐÚNG độ dài bản cũ (ngắn hơn → thêm lặng cuối câu;
    dài hơn → tăng tốc đều atempo) để mốc thời gian không đổi — video dài dùng lại hình đã dựng, Shorts giữ điểm cắt + hình
    (chủ kênh 05/12/2026). Lệch quá trần (`tts.flagged_keep_timing`) thì để nguyên (dựng lại hình như cũ). Trả True nếu đã nắn."""
    K = T.get("flagged_keep_timing") or {}
    a = A.load(f)
    new_s, n_old = len(a) / A.SR, int(round(old_s * A.SR))
    if len(a) == n_old:
        return True
    if new_s < old_s and old_s - new_s <= float(K.get("max_pad_s", 0.6)):
        A.save_wav(f, np.concatenate([a, np.zeros(n_old - len(a), np.float32)]))
    elif new_s > old_s and new_s / old_s <= float(K.get("max_speedup", 1.10)):
        chain, b = A.stretch_chain(new_s / old_s), a
        if chain:
            tmp = f.with_suffix(".fit.wav")
            ffmpeg("-i", str(f), "-af", chain, "-ar", str(A.SR), "-c:a", "pcm_f32le", str(tmp))
            b = A.load(tmp)
            tmp.unlink(missing_ok=True)
        A.save_wav(f, np.concatenate([b, np.zeros(max(0, n_old - len(b)), np.float32)])[:n_old])
    else:
        log(f"  ⚠ dòng {lineno}: bản đọc lại {new_s:.2f} s, bản cũ {old_s:.2f} s — lệch quá trần giữ nhịp → mốc thời gian đổi, "
            "hình sẽ dựng lại")
        return False
    log(f"  dòng {lineno}: giữ nhịp {new_s:.2f} s → {old_s:.2f} s (mốc thời gian không đổi)")
    return True


def synth(cfg: Config, st: Story, *, only_flagged: bool = False, out_dir: Path | None = None) -> dict:
    """out_dir: chạy thử (đo) — đọc vào out_dir/lines + out_dir/lines.json, KHÔNG đụng voice/ của truyện, không đánh dấu bước."""
    import time as _t
    t_start = _t.time()
    st.require("voice")
    T = cfg.pipeline["tts"]
    sc = parse(read_text(st.p("script.txt")))
    if sc.errors:
        raise TitiError(f"Kịch bản còn {len(sc.errors)} lỗi cú pháp — chạy `titi lint {st.index}`")
    vm = VoiceMap(cfg)
    log(f"  một giọng: {vm.ref} cho mọi tag")
    lex = story_lexicon(cfg, st)
    vdir = Path(out_dir) if out_dir else st.p("voice")
    d = vdir / "lines"
    d.mkdir(parents=True, exist_ok=True)
    prev_doc = read_json(vdir / "lines.json", default={"lines": []})
    prev = {x["hash"]: x for x in prev_doc["lines"]}
    max_syl = 10 ** 6 if raw(cfg) else int(T.get("max_syllables_tts", 40))     # đọc thô: không tách câu
    # gom đoạn (docs/VOICE.md §Gom đoạn): áp cho truyện chưa có giọng; truyện đã đọc từng câu giữ nguyên (không đọc lại).
    # Không kiểm được bằng Whisper (dummy / tắt asr_check) thì không tách được mốc → đọc từng câu.
    # OmniVoice: gom kể cả khi tắt Whisper — tách câu ở khoảng lặng (voice_group.silence_cuts); câu ngắn liền nhau đọc một luồng
    grouping = (not raw(cfg) and T["engine"] != "dummy" and (bool(T.get("asr_check")) or T["engine"] == "omnivoice")
                and not (prev_doc["lines"] and prev_doc.get("mode") != "group"))
    esig = engine_sig(cfg, vm.ref)

    jobs = []
    for i, e in enumerate(sc.events):
        if not e.is_speech:
            continue
        v = vm.for_event(e)
        norm = normalize_for_tts(e.text, lex)
        if raw(cfg):
            norm = tts_punct(norm)       # chỉ chữ + . , ? ! ... (chủ kênh 27/12/2026)
        say = v.text_for_engine(norm)   # + tín hiệu [thở dài]/[cười] theo cảm xúc
        parts = split_for_tts(norm, max_syl)
        if say != norm:                  # tín hiệu đầu/cuối gắn vào mảnh đầu/cuối
            if v.cue_start and say.startswith(v.cue_start):
                parts[0] = f"{v.cue_start} {parts[0]}"
            if v.cue_end and say.endswith(v.cue_end):
                parts[-1] = f"{parts[-1]} {v.cue_end}"
        h = sha1(say, ref_sig(v.ref), v.pitch, v.speed, v.gain_db, T.get("engine"), *esig,
                 parts if len(parts) > 1 else "", POST_VERSION, T.get("stretch", "atempo"),
                 *([v.pause_s] if v.pause_s else []))   # pause_s chỉ vào băm khi khác 0 → cache cũ còn dùng được
        jobs.append({"i": i, "lineno": e.lineno, "speaker": e.speaker, "key": e.key, "emotion": e.emotion, "text": e.text,
                     "norm": norm, "say": say, "parts": parts, "voice": v, "hash": h, "file": f"lines/{h}.wav", "mode": "single"})

    bad = [(j["lineno"], w) for j in jobs for w in changed_vn_words(j["text"], j["norm"])]
    if bad:     # từ điển phát âm đổi nhầm chữ Việt ("ai" → "ây ai") — chặn TRƯỚC khi đọc (chủ kênh 03/12/2026 sau p004)
        rows = sorted({n for n, _ in bad})
        raise TitiError(f"Từ điển phát âm đổi chữ tiếng Việt ở {len(rows)} câu (dòng {', '.join(map(str, rows[:15]))}"
                        f"{'…' if len(rows) > 15 else ''}: {', '.join(sorted({w for _, w in bad})[:8])}) — sửa mục phát âm "
                        "(config/lexicon.yaml, adapt/localization.json → lexicon) rồi chạy lại")

    from . import voice_scene as VS
    if VS.on(cfg) and not only_flagged:     # đọc CẢ CẢNH một lượt (chủ kênh 18/12/2026), không cắt — titi/voice_scene.py
        return VS.synth_scenes(cfg, st, sc, jobs, vdir, vm, esig, t_start, out_dir, lex)

    groups = []
    if grouping:
        from .voice_group import group_runs
        by_i = {j["i"]: j for j in jobs}
        G = cfg.pipeline.get("voice_group") or {}
        for idx in group_runs(sc.events, G, spm=float(T.get("syllables_per_minute", 230)), max_syl=max_syl,
                              speed=float(cfg.voices.get("speed", 1.0))):
            if len(idx) < 2:
                continue
            ms = [by_i[i] for i in idx]
            v = max(ms, key=lambda m: syllables(m["norm"]))["voice"]       # giọng của câu dài nhất (cùng người nói)
            gh = sha1("group", GROUP_VERSION, [m["say"] for m in ms], ref_sig(v.ref), v.pitch, v.speed, v.gain_db, v.pause_s, *esig,
                      T.get("engine"), POST_VERSION, T.get("stretch", "atempo"))
            for k, m in enumerate(ms):                  # sửa một câu → băm đoạn đổi → đọc lại đúng đoạn chứa câu đó
                m.update(hash=sha1(gh, k), group=gh, mode="group", file=f"lines/{sha1(gh, k)}.wav")
            groups.append({"hash": f"groups/{gh}", "gh": gh, "members": ms, "voice": v, "parts": [" ".join(m["say"] for m in ms)],
                           "norm": " ".join(m["norm"] for m in ms)})
    if groups and prev_doc["lines"] and not only_flagged:
        reuse_unchanged(groups, prev_doc["lines"], d)

    if only_flagged:
        todo, gtodo = [j for j in jobs if prev.get(j["hash"], {}).get("flag")], []
        for j in todo:
            j["mode"] = "group_fallback" if j.get("group") else "single"
    else:
        gtodo = [g for g in groups if not all((d / f"{m['hash']}.wav").exists() for m in g["members"])]
        gm = {m["hash"] for g in groups for m in g["members"]}
        todo = [j for j in jobs if j["hash"] not in gm and not (d / f"{j['hash']}.wav").exists()]
        if T.get("asr_check") and T["engine"] != "dummy":
            # lần đọc trước bị ngắt (tắt app giữa chừng) → file có nhưng chưa ghi số kiểm: kiểm bù, hỏng mới đọc lại (Số 32, 29/12/2026: 385 câu)
            skip = {nfc(str(w)).lower() for w in T.get("asr_skip_interjections") or []}
            new = {j["hash"] for j in todo}
            left = [j for j in jobs if j["hash"] not in gm and j["hash"] not in new and prev.get(j["hash"], {}).get("cer") is None
                    and not interjection_only(j["text"], skip)]
            if left:
                log(f"  {len(left)} câu đã đọc nhưng chưa kiểm (lần trước bị ngắt) → kiểm bù")
                todo += [{**j, "have": True} for j in left]
    split_n = sum(1 for j in jobs if len(j["parts"]) > 1)
    log(f"Giọng: {len(jobs)} câu, cần đọc {len(todo)} câu lẻ" + (f" + {len(gtodo)} đoạn gom ({sum(len(g['members']) for g in gtodo)} câu)"
        if grouping else " (đọc từng câu)") + (f" · {split_n} câu dài được tách" if split_n else ""))
    if (todo or gtodo) and T["engine"] != "dummy":
        from .comfy import comfy_free
        if comfy_free(cfg):
            log("  (đã bảo ComfyUI nhả VRAM)")
    from contextlib import nullcontext
    from .util import gpu_lock
    with (gpu_lock(cfg, "voice") if (todo or gtodo) and T["engine"] != "dummy" else nullcontext()):
        res = _gpu_rounds(cfg, todo, d, gtodo, lex, no_overlap=str(prev_doc.get("overlap_off") or ""))
    run = res.pop("_meta", None)
    for j in jobs:
        j.update(res.get(j["hash"]) or {})
    if only_flagged:
        for j in todo:
            if j["hash"] in res and prev.get(j["hash"], {}).get("duration"):
                keep_timing(d / f"{j['hash']}.wav", float(prev[j["hash"]]["duration"]), T, j["lineno"])

    lines = []
    interj = {nfc(str(w)).lower() for w in T.get("asr_skip_interjections") or []}
    for j in jobs:
        f = d / f"{j['hash']}.wav"
        pv = prev.get(j["hash"], {})
        # câu chỉ toàn thán từ: không đo CER — kể cả số CER cũ trong cache đo trước luật này (p001 "A a a a!" mang 0,333 sang)
        cer = None if interjection_only(j["text"], interj) else j.get("cer", pv.get("cer"))
        miss = None if cer is None else j.get("miss", pv.get("miss"))
        lines.append({k: j[k] for k in ("i", "lineno", "speaker", "key", "emotion", "text", "norm", "hash", "file")} |
                     {"say": j["say"], "parts": len(j["parts"]), "voice": j["voice"].name, "ref": j["voice"].ref, "pitch": j["voice"].pitch,
                      "speed": j["voice"].speed, "gain_db": j["voice"].gain_db, "duration": round(A.load(f).shape[0] / A.SR, 3),
                      "cer": cer, "miss": miss, "flag": bad_read(cer, miss, T),
                      "mode": j.get("mode") if j["hash"] in res else pv.get("mode", j.get("mode")),
                      "joined": bool(j.get("joined") if (j["hash"] in res or j.get("reused")) else pv.get("joined", False)),
                      **({"group": j["group"]} if j.get("group") else {})})
    flagged = [l for l in lines if l["flag"]]
    off = (run or {}).get("overlap_off") or prev_doc.get("overlap_off")
    if run:   # số đo lần đọc này — so tốc độ / VRAM / câu nghi lỗi giữa các truyện (docs/VOICE.md §Đọc chồng)
        run.update(lines_read=len(todo) + sum(len(g["members"]) for g in gtodo), flagged=len(flagged),
                   audio_s=round(sum(l["duration"] for l in lines), 1), wall_s=round(_t.time() - t_start, 1))
        log(f"  số đo giọng: {'đọc chồng' if run['overlap'] else 'tuần tự'} · đọc {run['lines_read']} câu · đọc lại "
            f"{run['retake_lines']} lượt câu · VRAM đỉnh {run.get('peak_vram_mib') or '?'} MiB · GPU {run['gpu_wall_s']} s")
        if run.get("overlap_off") and not prev_doc.get("overlap_off"):
            log(f"  ⚠ CẢNH BÁO: đọc chồng đã TẮT cho truyện này — {run['overlap_off']}")
    run = run or prev_doc.get("run")
    write_json(vdir / "lines.json", {"mode": "group" if grouping else "single", "lines": lines,
                                     **({"overlap_off": off} if off else {}), **({"run": run} if run else {})})
    ng = sum(1 for l in lines if l["mode"] == "group")
    nf = sum(1 for l in lines if l["mode"] == "group_fallback")
    audio_s = sum(l["duration"] for l in lines)
    log(f"✔ voice · {len(lines)} câu · {len(flagged)} câu nghi lỗi" + (f" · {ng} câu đọc theo đoạn, {nf} câu lùi về đọc riêng" if grouping else "")
        + f" · {_t.time() - t_start:.0f} s máy / {audio_s:.0f} s audio")
    if out_dir:
        return {"lines": len(lines), "flagged": len(flagged), "wall_s": round(_t.time() - t_start, 1), "audio_s": round(audio_s, 1)}
    st.mark("voice", lines=len(lines), flagged=len(flagged))
    return {"lines": len(lines), "flagged": len(flagged)}


GROUP_VERSION = 1  # đổi cách gom / tách đoạn → tăng số này (nằm trong băm đoạn)
POST_VERSION = 2   # đổi cách hậu kỳ → tăng số này để mọi câu đọc lại (nằm trong băm câu)


def _post(cfg: Config, a: np.ndarray, sr: int, v: Voice, out: Path) -> None:
    """Hậu kỳ một câu: tốc độ (tts.stretch, mặc định atempo/WSOLA — giữ cao độ) và cao độ (CHỈ khi bất đắc dĩ:
    rubberband giữ formant) → 48 kHz mono → cắt lặng → chuẩn mức RMS (+ gain_db cảm xúc) → nếu đỉnh vượt
    tts.line_peak_db thì hạ CẢ câu (không kẹp/cắt đỉnh như bản cũ np.clip)."""
    T = cfg.pipeline["tts"]
    if raw(cfg):                          # đọc thô: chỉ đổi sang 48 kHz mono để nối — không cắt, không chuẩn mức, không fade
        tmp = out.with_suffix(".raw.wav")
        A.save_wav(tmp, a, sr)
        A.save_wav(out, A.load(tmp, A.SR, 1).astype(np.float32))
        tmp.unlink(missing_ok=True)
        return
    tmp = out.with_suffix(".raw.wav")
    A.save_wav(tmp, a, sr)
    src = tmp
    if abs(v.pitch - 1.0) > 1e-3 or abs(v.speed - 1.0) > 1e-3:
        ps = out.with_suffix(".ps.wav")
        method = str(T.get("stretch", "atempo")) if abs(v.pitch - 1.0) <= 1e-3 else "rubberband"
        A.pitch_tempo(tmp, ps, v.pitch, v.speed, A.SR, method)
        src = ps
    x = A.load(src, A.SR, 1)
    x = A.trim(x, T.get("trim_db", -45))
    if len(x) == 0:
        x = np.zeros(int(0.3 * A.SR), dtype=np.float32)
    x = x * (A.gain(T.get("line_target_rms_db", -20) + v.gain_db) / max(A.rms_active(x), 1e-6))
    ceiling = A.gain(float(T.get("line_peak_db", -1.0)))
    peak = float(np.abs(x).max(initial=0.0))
    if peak > ceiling:
        x = x * (ceiling / peak)
    x = A.fade(x, 0.01, 0.02)
    if v.pause_s > 0:                     # nhịp theo cảm xúc: lặng thêm sau câu (timeline cộng tiếp khoảng nghỉ chung)
        x = np.concatenate([x, np.zeros(int(v.pause_s * A.SR), np.float32)])
    A.save_wav(out, x.astype(np.float32))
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
    v = VoiceMap(cfg).narrator()
    eng.register(v)
    a = eng.infer_batch([normalize_for_tts(text)], v)[0]
    x = A.trim(a, -45, sr=eng.sample_rate)
    spm = syllables(text) / (len(x) / eng.sample_rate) * 60
    log(f"Giọng dẫn đọc ≈ {spm:.0f} âm tiết/phút → đặt tts.syllables_per_minute: {spm:.0f} trong config/pipeline.local.yaml")
    return spm


if __name__ == "__main__":   # python -m titi.tts --worker in.pkl out.pkl (tiến trình con của _gpu_rounds)
    import sys
    if len(sys.argv) == 4 and sys.argv[1] == "--worker":
        _worker(Path(sys.argv[2]), Path(sys.argv[3]))
    else:
        raise SystemExit("dùng: python -m titi.tts --worker in.pkl out.pkl")
