"""Tạo giọng từng câu bằng VieNeu-TTS v3 Turbo (chạy trên máy, GPU), có cache và kiểm tra lại bằng Whisper.

Mỗi câu → voice/lines/<băm>.wav (48 kHz mono, tốc độ ×voices.speed bằng atempo, cắt lặng, chuẩn mức). Băm gồm chữ đã
chuẩn hóa (từ điển phát âm config/lexicon.yaml) + giọng + cảm xúc + tốc độ + phiên bản hậu kỳ, nên sửa một câu trong
kịch bản chỉ đọc lại đúng câu đó. VieNeu + Whisper chạy trong tiến trình con (`_gpu_rounds`) → xong là trả VRAM.
"""
from __future__ import annotations

from functools import lru_cache
import difflib
import re
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from . import audio as A
from .config import Config
from .project import Story
from .script import Event, parse
from .textnorm import normalize_for_tts, plain, syllables
from .util import TitiError, cuda_dlls, log, read_json, read_text, sha1, whisper_model, write_json


@dataclass
class Voice:
    name: str              # khóa giọng trong engine/batch ("NỮ_trẻ#0:khóc", "narrator#0:bình_thường")
    ref: str               # "preset:Tên" hoặc đường dẫn clip mẫu
    pitch: float = 1.0     # hệ số cao độ (1.0 = giữ nguyên)
    speed: float = 1.0     # hệ số tốc độ (atempo, giữ cao độ)
    gain_db: float = 0.0   # cộng vào mức chuẩn từng câu
    cue_start: str = ""    # tín hiệu VieNeu chèn đầu câu ("[thở dài]")
    cue_end: str = ""      # … cuối câu ("[cười]")
    cue_every: int = 1     # chèn ở ~1/N câu (chọn theo băm câu)
    pause_s: float = 0.0   # lặng thêm sau câu (nhịp theo cảm xúc, chế độ một giọng)

    @property
    def is_preset(self) -> bool:
        return self.ref.startswith("preset:")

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


def _as_list(x) -> list[str]:
    if x is None:
        return []
    return [str(v) for v in (x if isinstance(x, list) else [x])]


def slot_spec(raw: dict) -> dict:
    """Chuẩn hóa một mục giọng. Hỗ trợ dạng mới {voice, clips, pitch} và dạng cũ {cảm_xúc: ref}."""
    raw = dict(raw or {})
    if "voice" in raw or "clips" in raw:
        voices = _as_list(raw.get("voice"))
        clips = dict(raw.get("clips") or {})
    else:  # dạng cũ: bình_thường là giọng chính, các cảm xúc khác là clip
        voices = _as_list(raw.get("bình_thường"))
        clips = {k: v for k, v in raw.items() if k != "bình_thường"}
    if not voices:
        raise TitiError(f"Mục giọng thiếu 'voice': {raw}")
    return {"voices": voices, "clips": clips, "pitch": float(raw.get("pitch", 1.0))}


def preset_catalog() -> dict[str, dict]:
    """Danh sách giọng preset đi kèm gói vieneu (đọc JSON, không nạp model). Rỗng nếu chưa cài vieneu."""
    try:
        import importlib.util
        spec = importlib.util.find_spec("vieneu")
    except (ImportError, ValueError):
        spec = None
    if not spec or not spec.origin:
        return {}
    p = Path(spec.origin).parent / "assets" / "voices_v3_turbo.json"
    if not p.exists():
        return {}
    data = read_json(p, default={}) or {}
    out: dict[str, dict] = {}
    for name, v in (data.get("presets") or {}).items():
        info = {k: v.get(k, "") for k in ("description", "gender", "region")}
        out[name] = info
        for al in v.get("aliases") or []:
            out.setdefault(al, info)
    return out


def single_voice(V: dict) -> bool:
    """voices.yaml → mode: single (một giọng narrator cho mọi tag). Thiếu khóa → cách cũ (multi), giữ tương thích."""
    return str((V or {}).get("mode") or "multi").strip().lower() == "single"


class VoiceMap:
    """Ánh xạ (người nói, nhân vật, cảm xúc) → giọng + cách đọc.

    mode: single — mọi tag ([DẪN]/[NAM:…]/[NỮ:…]) đọc bằng giọng narrator; cảm xúc của tag thoại chỉ làm biến thiên nhẹ
    (emotion_style × single.style_scale, + single.dialogue). Không cần bible.

    mode: multi (cũ) — nhân vật trong cùng slot lấy lần lượt các giọng trong `voice` theo thứ tự xuất hiện; hết danh sách thì quay vòng
    và đổi cao độ theo pitch_variants. Clip mẫu theo cảm xúc (nếu có file) chỉ áp cho nhân vật đầu tiên của slot.
    """

    def __init__(self, cfg: Config, bible: dict, events: list[Event], narrator_gender: str = ""):
        self.cfg, self.V = cfg, cfg.voices
        # người kể ngôi thứ nhất là nam → giọng dẫn nam (voices.yaml → narrator_male); trống/nữ → narrator
        self.single = single_voice(self.V)
        g = (narrator_gender or "").strip().lower()
        male = g in ("nam", "male", "m") and self.V.get("narrator_male") and not self.single   # một giọng: không đổi theo giới
        self.narrator_raw = self.V["narrator_male"] if male else self.V["narrator"]
        self.styles: dict = self.V.get("emotion_style") or {}
        self.style_on_clips = set(self.V.get("style_on_clips", ["gain_db"]))
        self.base_speed = float(self.V.get("speed", 1.0))   # tốc độ chung mọi giọng (× emotion_style.speed)
        self.chars = {c["key"]: c for c in bible.get("characters", [])}
        self.index: dict[str, int] = {}     # nhân vật → thứ tự xuất hiện trong slot
        self.spare: dict[str, str] = {}
        if self.single:
            return
        order: dict[str, list[str]] = {}
        for e in events:
            if e.is_speech and e.speaker != "DẪN" and e.key in self.chars:
                lst = order.setdefault(self.chars[e.key]["voice"], [])
                if e.key not in lst:
                    lst.append(e.key)
        for keys in order.values():
            for i, k in enumerate(keys):
                self.index[k] = i
        self.spare = self._assign_spares(order)

    def _assign_spares(self, order: dict[str, list[str]]) -> dict[str, str]:
        """Nhân vật vượt số giọng của slot → giọng dự phòng cùng giới chưa ai dùng trong truyện (không đổi cao độ)."""
        slots = self.V.get("slots") or {}
        pool = self.V.get("spare_voices") or {}
        used = set(slot_spec(self.narrator_raw)["voices"][:1])
        for slot, keys in order.items():
            if slot in slots:
                used |= set(slot_spec(slots[slot])["voices"][: len(keys)])
        out: dict[str, str] = {}
        for slot, keys in order.items():
            if slot not in slots:
                continue
            n = len(slot_spec(slots[slot])["voices"])
            gender = "female" if slot.startswith("NỮ") else "male" if slot.startswith("NAM") else ""
            for k in keys[n:]:
                ref = next((r for r in pool.get(gender, []) if r not in used), None)
                if ref is None:
                    break                     # hết dự phòng → pick() rơi về pitch_variants
                used.add(ref)
                out[k] = ref
        return out

    def _resolve(self, ref: str) -> str:
        if ref.startswith("preset:"):
            return ref
        p = Path(ref)
        return str(p if p.is_absolute() else self.cfg.path("voices") / p)

    def style(self, emotion: str) -> dict:
        return dict(self.styles.get(emotion) or self.styles.get("bình_thường") or {})

    def single_style(self, emotion: str, dialogue: bool) -> dict:
        """Một giọng: lệch của emotion_style so với trung tính (speed 1 / gain 0 / pause 0) nhân style_scale,
        cộng lệch chung của câu thoại (single.dialogue). Tín hiệu [thở dài]/[cười] giữ nếu single.cues."""
        S = self.V.get("single") or {}
        k = float(S.get("style_scale", 1.0))
        st = self.style(emotion)
        d = (S.get("dialogue") or {}) if dialogue else {}
        out = {"speed": (1 + (float(st.get("speed", 1.0)) - 1) * k) * float(d.get("speed", 1.0)),
               "gain_db": float(st.get("gain_db", 0.0)) * k + float(d.get("gain_db", 0.0)),
               "pause_s": max(0.0, float(st.get("pause_s", 0.0)) * k + float(d.get("pause_s", 0.0)))}
        if S.get("cues", True):
            out |= {x: st[x] for x in ("cue_start", "cue_end", "cue_every") if x in st}
        return out

    def _make(self, name: str, ref: str, pitch: float, emotion: str, *, clip: bool) -> Voice:
        st = self.style(emotion)
        if clip:  # clip mẫu theo cảm xúc đã mang phong cách đọc → chỉ áp các thuộc tính trong style_on_clips
            st = {k: v for k, v in st.items() if k in self.style_on_clips}
        return self._voice(name, ref, pitch, st)

    def _voice(self, name: str, ref: str, pitch: float, st: dict) -> Voice:
        speed = round(self.base_speed * float(st.get("speed", 1.0)), 4)
        return Voice(name, ref, round(pitch, 4), speed, round(float(st.get("gain_db", 0.0)), 4),
                     str(st.get("cue_start", "")), str(st.get("cue_end", "")), int(st.get("cue_every", 1)),
                     round(float(st.get("pause_s", 0.0)), 4))

    def single_pick(self, emotion: str, dialogue: bool) -> Voice:
        """Một giọng: giọng narrator (clip clone hoặc preset) + cách đọc theo cảm xúc, biến thiên nhẹ."""
        ref = self._resolve(slot_spec(self.narrator_raw)["voices"][0])
        emo = emotion or "bình_thường"
        st = self.single_style(emo, dialogue)
        tag = "~thoại" if dialogue and st != self.single_style(emo, False) else ""
        return self._voice(f"narrator#0:{emo}{tag}", ref, 1.0, st)

    def pick(self, raw: dict, idx: int, emotion: str, label: str) -> Voice:
        """Giọng cho nhân vật thứ `idx` (0 = đầu tiên) của một slot ở cảm xúc `emotion`."""
        spec = slot_spec(raw)
        vs, pv = spec["voices"], self.V.get("pitch_variants") or [1.0]
        pitch = spec["pitch"] * float(pv[(idx // len(vs)) % len(pv)])
        clip = spec["clips"].get(emotion)
        if idx == 0 and clip:
            path = self._resolve(str(clip))
            if Path(path).exists():
                return self._make(f"{label}#0:{emotion}", path, pitch, emotion, clip=True)
        k = idx % len(vs)
        return self._make(f"{label}#{k}:{emotion}", self._resolve(vs[k]), pitch, emotion, clip=False)

    def narrator(self) -> Voice:
        if self.single:
            return self.single_pick("bình_thường", False)
        return self.pick(self.narrator_raw, 0, "bình_thường", "narrator")

    def for_event(self, e: Event) -> Voice:
        if e.speaker == "DẪN":
            return self.narrator()
        if self.single:                     # một giọng: tag thoại chỉ điều cảm xúc/nhịp, không cần bible/slot
            return self.single_pick(e.emotion, True)
        c = self.chars.get(e.key)
        if not c:
            raise TitiError(f"Dòng {e.lineno}: nhân vật '{e.key}' không có trong bible")
        slot = c["voice"]
        if slot not in self.V["slots"]:
            raise TitiError(f"Dòng {e.lineno}: slot giọng '{slot}' không có trong config/voices.yaml")
        if e.key in self.spare:
            ref = self.spare[e.key]
            return self._make(f"{slot}+{ref.split(':', 1)[-1]}:{e.emotion}", ref, 1.0, e.emotion, clip=False)
        return self.pick(self.V["slots"][slot], self.index.get(e.key, 0), e.emotion, slot)


def check_voice_config(cfg: Config, catalog: dict[str, dict] | None = None) -> list[tuple[str, bool, str]]:
    """Kiểm tra voices.yaml cho `titi doctor` → [(mục, đạt, gợi ý)]. Clip tùy chọn thiếu file không tính lỗi."""
    cat = preset_catalog() if catalog is None else catalog
    out: list[tuple[str, bool, str]] = []
    single = single_voice(cfg.voices)
    extra = {"narrator_male": cfg.voices["narrator_male"]} if cfg.voices.get("narrator_male") and not single else {}
    slots = {} if single else (cfg.voices.get("slots") or {})
    for slot, raw in {"narrator": cfg.voices["narrator"], **extra, **slots}.items():
        spec = slot_spec(raw)
        want = "female" if slot.startswith("NỮ") else "male" if slot.startswith("NAM") or slot == "narrator_male" else ""
        for ref in spec["voices"]:
            if ref.startswith("preset:"):
                if not cat:
                    continue
                info = cat.get(ref.split(":", 1)[1])
                if info is None:
                    out.append((f"giọng {slot}: {ref}", False, "không có trong danh sách preset (titi voices list)"))
                else:
                    g = info.get("gender") or ""
                    out.append((f"giọng {slot}: {ref}", not want or not g or g == want, f"giọng {g} đặt vào slot {slot}"))
            else:
                p = Path(ref) if Path(ref).is_absolute() else cfg.path("voices") / ref
                out.append((f"giọng {slot}: {ref}", p.exists(), f"chạy `titi voices clone` hoặc đặt clip tham chiếu vào {p}"))
        for emo in spec["clips"]:
            if emo not in cfg.emotions:
                out.append((f"clip {slot}/{emo}", False, "cảm xúc không có trong emotions"))
    styles = cfg.voices.get("emotion_style") or {}
    for emo in cfg.emotions:
        if emo not in styles:
            out.append((f"emotion_style: {emo}", False, "thêm mục vào config/voices.yaml → emotion_style"))
    return out


def optional_clips(cfg: Config) -> list[tuple[str, str, bool]]:
    """Clip mẫu tùy chọn đã khai: (slot, cảm xúc, có file)."""
    out = []
    for slot, raw in {"narrator": cfg.voices["narrator"], **(cfg.voices.get("slots") or {})}.items():
        for emo, ref in slot_spec(raw)["clips"].items():
            p = Path(ref) if Path(ref).is_absolute() else cfg.path("voices") / ref
            out.append((slot, emo, p.exists()))
    return out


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
            n = max(1, syllables(strip_cues(t)))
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

    @staticmethod
    def _clip_name(v: Voice) -> str:
        return "clip:" + sha1(v.ref)[:12]   # một clip đăng ký một lần, dù dùng cho nhiều cảm xúc

    def register(self, v: Voice) -> None:
        if v.is_preset or self._clip_name(v) in self.registered:
            return
        if not Path(v.ref).exists():
            raise TitiError(f"Không thấy clip giọng mẫu: {v.ref} (xem config/voices.yaml)")
        self.tts.add_voice(self._clip_name(v), v.ref)
        self.registered.add(self._clip_name(v))

    def close(self) -> None:
        """Giải phóng VieNeu khỏi GPU (để Whisper/ComfyUI dùng VRAM). Đường chính chạy giọng trong tiến trình con
        (`_gpu_rounds`) nên VRAM chắc chắn về 0 khi tiến trình con thoát; đây là dọn trong tiến trình."""
        tts, self.tts = self.tts, None
        try:
            if tts is not None and hasattr(tts, "close"):
                tts.close()
        except Exception:  # noqa: BLE001 — dọn dẹp, không để lỗi đóng che lỗi chính
            pass
        del tts
        free_cuda()

    def _voice_arg(self, v: Voice) -> str:
        return v.ref.split(":", 1)[1] if v.is_preset else self._clip_name(v)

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
        self.aliases = {str(k): str(v) for k, v in (T.get("asr_aliases") or {}).items()}
        self.fold = [tuple(x) for x in (T.get("asr_fold_initials") or [])]
        self.lex = {str(k): str(v) for k, v in (cfg.lexicon or {}).items()}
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

    def cer(self, wav: Path, expected: str) -> float | None:
        if not self.on:
            return None
        segs, _ = self.model.transcribe(A.load(wav, 16000, 1), language="vi", beam_size=3, vad_filter=False)
        # `expected` đã qua từ điển phát âm ("i meo"); Whisper hay chép lại chữ gốc ("email", "HCM") → quy đổi cùng cách
        got = normalize_for_tts(" ".join(s.text for s in segs), self.lex)
        return cer_text(expected, got, self.aliases, self.fold)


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


def _read_round(cfg: Config, jobs: list[dict], d: Path) -> None:
    """Pha 1: VieNeu đọc hết các câu (theo giọng), ghép mảnh của câu dài, hậu kỳ → wav. Xong thì giải phóng VieNeu."""
    T = cfg.pipeline["tts"]
    ladder = [int(x) for x in T.get("batch_ladder", [16, 8, 4, 1])]
    bs = int(T.get("batch_size", 16))
    gap = float(T.get("split_gap_s", 0.18))
    eng = make_engine(cfg)
    try:
        by_voice: dict[str, list[dict]] = {}
        for j in jobs:
            by_voice.setdefault(j["voice"].group, []).append(j)
        done = 0
        for _, js in by_voice.items():
            v = js[0]["voice"]
            eng.register(v)
            flat = [(j, p) for j in js for p in j["parts"]]
            auds, bs = infer_adaptive(eng, [p for _, p in flat], v, bs, ladder)
            pos = 0
            for j in js:
                segs = auds[pos : pos + len(j["parts"])]
                pos += len(j["parts"])
                sil = np.zeros(int(gap * eng.sample_rate), np.float32)
                a = segs[0] if len(segs) == 1 else np.concatenate([x for s in segs for x in (s, sil)][:-1])
                _post(cfg, a, eng.sample_rate, v, d / f"{j['hash']}.wav")
            done += len(js)
            log(f"  đọc {done}/{len(jobs)}")
    finally:
        if hasattr(eng, "close"):
            eng.close()
        del eng
        free_cuda()


def _check_round(cfg: Config, jobs: list[dict], d: Path) -> list[dict]:
    """Pha 2: Whisper kiểm từng câu (VieNeu đã rời GPU). Giữ bản tốt nhất; trả các câu còn vượt max_cer."""
    T = cfg.pipeline["tts"]
    chk = Checker(cfg)
    try:
        retry = []
        for j in jobs:
            out = d / f"{j['hash']}.wav"
            c = chk.cer(out, j["norm"])
            if c is None:
                continue
            if j.get("best") is None or c < j["best"]:
                j["best"] = c
                _keep_best(out, j)
            j["cer"] = j["best"]
            if c > T["max_cer"]:
                retry.append(j)
        return retry
    finally:
        chk.close()
        free_cuda()


def _rounds(cfg: Config, todo: list[dict], d: Path) -> None:
    """Đọc → kiểm Whisper → đọc lại câu lỗi (tối đa max_retakes vòng) → giữ bản tốt nhất. Ghi j['cer'] / j['best']."""
    T = cfg.pipeline["tts"]
    pending = todo
    for rnd in range(int(T.get("max_retakes", 3))):
        if not pending:
            break
        if rnd:
            log(f"  đọc lại {len(pending)} câu nghi lỗi (vòng {rnd + 1})")
        _read_round(cfg, pending, d)
        pending = _check_round(cfg, pending, d)
    for j in todo:
        _restore_best(d / f"{j['hash']}.wav", j)


def _gpu_rounds(cfg: Config, todo: list[dict], d: Path) -> None:
    """Chạy `_rounds` trong TIẾN TRÌNH CON (tts.subprocess, mặc định bật với VieNeu): torch/VieNeu/Whisper chỉ sống
    trong tiến trình con, nên khi bước giọng xong tiến trình chính giữ 0 MiB VRAM (ComfyUI/visual dùng được trọn 6 GB).
    Đo trên RTX 2060: xem docs/SFX.md §Giọng."""
    T = cfg.pipeline["tts"]
    if not todo:
        return
    if T["engine"] == "dummy" or not T.get("subprocess", True):
        _rounds(cfg, todo, d)
        return
    import pickle
    import subprocess
    import sys
    import tempfile

    from .util import ROOT
    with tempfile.TemporaryDirectory(prefix="titi_voice_") as td:
        inp, out = Path(td) / "in.pkl", Path(td) / "out.pkl"
        inp.write_bytes(pickle.dumps({"cfg": cfg, "jobs": todo, "d": str(d)}))
        r = subprocess.run([sys.executable, "-m", "titi.tts", "--worker", str(inp), str(out)], cwd=str(ROOT))
        if r.returncode != 0 or not out.exists():
            raise TitiError(f"Tiến trình đọc giọng lỗi (mã {r.returncode}) — xem log phía trên")
        res = pickle.loads(out.read_bytes())
    for j, rj in zip(todo, res):
        j.update(rj)


def _worker(inp: Path, out: Path) -> None:
    import pickle
    job = pickle.loads(Path(inp).read_bytes())
    todo = job["jobs"]
    _rounds(job["cfg"], todo, Path(job["d"]))
    Path(out).write_bytes(pickle.dumps([{k: j[k] for k in ("cer", "best") if k in j} for j in todo]))



def ref_sig(ref: str) -> str:
    """Dấu của giọng mẫu cho mã băm cache câu: NỘI DUNG file clip (sha1), không phải đường dẫn — clone lại giọng vào cùng
    đường dẫn thì mọi câu đọc lại; dời repo/đổi ổ thì không. Preset: giữ chuỗi preset."""
    p = Path(ref)
    if ref.startswith("preset:") or not p.is_file():
        return ref
    return _file_sha1(str(p), p.stat().st_mtime_ns, p.stat().st_size)


@lru_cache(maxsize=16)
def _file_sha1(path: str, mtime_ns: int, size: int) -> str:
    import hashlib
    return hashlib.sha1(Path(path).read_bytes()).hexdigest()

def narrator_gender(st: Story) -> str:
    """Giới người kể ngôi thứ nhất từ adapt/localization.json ({"narrator": {"gender": "nam"|"nữ"}}); chưa có → ""."""
    loc = read_json(st.p("adapt", "localization.json"), default={}) or {}
    nar = loc.get("narrator") if isinstance(loc, dict) else None
    return str((nar or {}).get("gender") or "") if isinstance(nar, dict) else ""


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
        lex.update({str(k): str(v) for k, v in loc["lexicon"].items() if str(v).strip()})
    return lex


def synth(cfg: Config, st: Story, *, only_flagged: bool = False) -> dict:
    st.require("voice")
    T = cfg.pipeline["tts"]
    sc = parse(read_text(st.p("script.txt")))
    if sc.errors:
        raise TitiError(f"Kịch bản còn {len(sc.errors)} lỗi cú pháp — chạy `titi lint {st.index}`")
    vm = VoiceMap(cfg, st.bible(), sc.events, narrator_gender=narrator_gender(st))
    if vm.single:
        log(f"  một giọng: {slot_spec(vm.narrator_raw)['voices'][0]} cho mọi tag")
    elif vm.narrator_raw is not cfg.voices["narrator"]:
        log(f"  người kể là nam → giọng dẫn {slot_spec(vm.narrator_raw)['voices'][0]}")
    lex = story_lexicon(cfg, st)
    d = st.p("voice", "lines")
    d.mkdir(parents=True, exist_ok=True)
    prev = {x["hash"]: x for x in read_json(st.p("voice", "lines.json"), default={"lines": []})["lines"]}
    max_syl = int(T.get("max_syllables_tts", 40))

    jobs = []
    for i, e in enumerate(sc.events):
        if not e.is_speech:
            continue
        v = vm.for_event(e)
        norm = normalize_for_tts(e.text, lex)
        say = v.text_for_engine(norm)   # + tín hiệu [thở dài]/[cười] theo cảm xúc
        parts = split_for_tts(norm, max_syl)
        if say != norm:                  # tín hiệu đầu/cuối gắn vào mảnh đầu/cuối
            if v.cue_start and say.startswith(v.cue_start):
                parts[0] = f"{v.cue_start} {parts[0]}"
            if v.cue_end and say.endswith(v.cue_end):
                parts[-1] = f"{parts[-1]} {v.cue_end}"
        h = sha1(say, ref_sig(v.ref), v.pitch, v.speed, v.gain_db, T.get("engine"), T.get("vieneu_mode"),
                 parts if len(parts) > 1 else "", POST_VERSION, T.get("stretch", "atempo"),
                 *([v.pause_s] if v.pause_s else []))   # pause_s chỉ vào băm khi khác 0 → cache cũ còn dùng được
        jobs.append({"i": i, "lineno": e.lineno, "speaker": e.speaker, "key": e.key, "emotion": e.emotion, "text": e.text,
                     "norm": norm, "say": say, "parts": parts, "voice": v, "hash": h, "file": f"lines/{h}.wav"})

    todo = [j for j in jobs if not (d / f"{j['hash']}.wav").exists()]
    if only_flagged:
        todo = [j for j in jobs if prev.get(j["hash"], {}).get("flag")]
    split_n = sum(1 for j in jobs if len(j["parts"]) > 1)
    log(f"Giọng: {len(jobs)} câu, cần đọc {len(todo)}" + (f" · {split_n} câu dài được tách" if split_n else ""))
    if todo and T["engine"] != "dummy":
        from .comfy import comfy_free
        if comfy_free(cfg):
            log("  (đã bảo ComfyUI nhả VRAM)")
    from contextlib import nullcontext
    from .util import gpu_lock
    with (gpu_lock(cfg, "voice") if todo and T["engine"] != "dummy" else nullcontext()):
        _gpu_rounds(cfg, todo, d)

    lines = []
    for j in jobs:
        f = d / f"{j['hash']}.wav"
        cer = j.get("cer", prev.get(j["hash"], {}).get("cer"))
        lines.append({k: j[k] for k in ("i", "lineno", "speaker", "key", "emotion", "text", "norm", "hash", "file")} |
                     {"say": j["say"], "parts": len(j["parts"]), "voice": j["voice"].name, "ref": j["voice"].ref, "pitch": j["voice"].pitch,
                      "speed": j["voice"].speed, "gain_db": j["voice"].gain_db, "duration": round(A.load(f).shape[0] / A.SR, 3),
                      "cer": cer, "flag": bool(cer is not None and cer > T["max_cer"])})
    flagged = [l for l in lines if l["flag"]]
    write_json(st.p("voice", "lines.json"), {"lines": lines})
    log(f"✔ voice · {len(lines)} câu · {len(flagged)} câu nghi lỗi")
    st.mark("voice", lines=len(lines), flagged=len(flagged))
    return {"lines": len(lines), "flagged": len(flagged)}


POST_VERSION = 2   # đổi cách hậu kỳ → tăng số này để mọi câu đọc lại (nằm trong băm câu)


def _post(cfg: Config, a: np.ndarray, sr: int, v: Voice, out: Path) -> None:
    """Hậu kỳ một câu: tốc độ (tts.stretch, mặc định atempo/WSOLA — giữ cao độ) và cao độ (CHỈ khi bất đắc dĩ:
    rubberband giữ formant) → 48 kHz mono → cắt lặng → chuẩn mức RMS (+ gain_db cảm xúc) → nếu đỉnh vượt
    tts.line_peak_db thì hạ CẢ câu (không kẹp/cắt đỉnh như bản cũ np.clip)."""
    T = cfg.pipeline["tts"]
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
    v = VoiceMap(cfg, {}, []).narrator()
    eng.register(v)
    a = eng.infer_batch([normalize_for_tts(text)], v)[0]
    x = A.trim(a, -45, sr=eng.sample_rate)
    spm = syllables(text) / (len(x) / eng.sample_rate) * 60
    log(f"Giọng dẫn đọc ≈ {spm:.0f} âm tiết/phút → đặt tts.syllables_per_minute: {spm:.0f} trong config/pipeline.local.yaml")
    return spm


PREVIEW_LINES = {
    "bình_thường": "Con về rồi đây mẹ. Hôm nay ở công ty cũng không có chuyện gì đâu.",
    "giận": "Anh còn mặt mũi nào mà đứng đây nói chuyện với tôi nữa!",
    "khóc": "Mẹ ơi, con xin mẹ, đừng đuổi con đi giữa đêm mưa thế này.",
    "sợ": "Ai, ai đứng ngoài cửa vậy? Đừng lại gần tôi.",
    "mỉa_mai": "Ồ, hóa ra cô cũng biết xấu hổ cơ đấy.",
    "thì_thầm": "Nói khẽ thôi, bà ấy đang ở ngay phòng bên cạnh.",
    "vui": "Thật sao? Vậy là cuối cùng chúng ta cũng làm được rồi!",
    "lạnh_lùng": "Ký vào đây. Từ hôm nay, cô không còn là người nhà họ Trần nữa.",
}
NARRATOR_PREVIEW = ("Đêm đó trời mưa rất to. Lan đứng trước cổng biệt thự, tay vẫn còn cầm chiếc vali cũ. "
                    "Không ai trong nhà ra mở cửa cho cô.")


def preview(cfg: Config, out_dir: Path, slots: list[str] | None = None, emotions: list[str] | None = None) -> list[Path]:
    """Đọc thử từng giọng của từng slot × cảm xúc (luôn chèn tín hiệu để nghe được) → <slot>__<giọng>.wav (nối các cảm xúc)
    và <slot>__<giọng>__<cảm xúc>.wav."""
    import unicodedata

    def slug(x: str) -> str:
        x = unicodedata.normalize("NFD", x.replace("đ", "d").replace("Đ", "D"))
        x = "".join(c for c in x if unicodedata.category(c) != "Mn").lower()
        return re.sub(r"[^a-z0-9]+", "_", x).strip("_")

    lines = {**PREVIEW_LINES, **(cfg.voices.get("preview_lines") or {})}
    vm = VoiceMap(cfg, {}, [])
    entries = {"narrator": cfg.voices["narrator"], **({} if vm.single else (cfg.voices.get("slots") or {}))}
    eng = make_engine(cfg)
    gap = np.zeros(int(0.6 * A.SR), dtype=np.float32)
    made: list[Path] = []
    for slot, raw in entries.items():
        if slots and slot not in slots:
            continue
        spec = slot_spec(raw)
        emos = ["bình_thường"] if slot == "narrator" else (emotions or cfg.emotions)
        for idx in range(len(spec["voices"])):
            parts = []
            vname = slug(spec["voices"][idx].split(":", 1)[-1])
            for emo in emos:
                v = vm.pick(raw, idx, emo, slot)
                text = NARRATOR_PREVIEW if slot == "narrator" else lines.get(emo, lines["bình_thường"])
                eng.register(v)
                say = v.text_for_engine(normalize_for_tts(text), force_cue=True)
                f = out_dir / f"{slug(slot)}__{vname}__{slug(emo)}.wav"
                _post(cfg, eng.infer_batch([say], v)[0], eng.sample_rate, v, f)
                parts += [A.load(f), gap]
                made.append(f)
                log(f"  {slot} · {spec['voices'][idx]} · {emo}: {say}")
            allf = out_dir / f"{slug(slot)}__{vname}.wav"
            A.save_wav(allf, np.concatenate(parts))
            made.append(allf)
    return made


if __name__ == "__main__":   # python -m titi.tts --worker in.pkl out.pkl (tiến trình con của _gpu_rounds)
    import sys
    if len(sys.argv) == 4 and sys.argv[1] == "--worker":
        _worker(Path(sys.argv[2]), Path(sys.argv[3]))
    else:
        raise SystemExit("dùng: python -m titi.tts --worker in.pkl out.pkl")
