"""Đọc kịch bản có tag (cú pháp ở prompts/r2_write.md) thành danh sách sự kiện.

Mỗi dòng không rỗng là một tag hoặc một lời nói:
    [SCENE:villa_living]
    [NL:TĂNG]
    [DẪN] lời dẫn
    [NỮ:Lan|khóc] lời thoại
    [NỮ:Lan|khóc @bà_Hồng] lời thoại nói với bà_Hồng (người nghe tùy chọn; bắt buộc khi câu có danh xưng họ hàng không kèm tên)

Tag [SHOT: …] của hướng hình cũ đã bỏ: gặp trong kịch bản cũ → lỗi cú pháp "tag đã bỏ", `titi remake` tự xóa dòng (autofix).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Iterator

from .util import nfc

CONTROL_TAGS = {
    "PART", "BEAT", "SCENE", "ENV", "NL", "SFX", "NGẮT", "IM_LẶNG",
    "LOOP_OPEN", "LOOP_CLOSE", "REHOOK", "AD_BREAK", "SHORT_START", "SHORT_END",
}
REMOVED_TAGS = {"SHOT"}          # tag của hướng hình cũ (ảnh theo [SHOT]) — autofix xóa dòng
NEEDS_VALUE = CONTROL_TAGS - {"REHOOK", "AD_BREAK"}
ENERGIES = {"CAO", "VỪA", "TRẦM", "TĂNG"}
SPEAKERS = {"DẪN", "NAM", "NỮ"}

_TAG = re.compile(r"^\[([A-ZÀ-Ỹ_]+)(?::([^\]]*))?\]\s*$")
_SPEECH = re.compile(r"^\[(DẪN|NAM|NỮ)(?::([^|\]@]+?)\s*(?:\|\s*([^\]@]+?))?)?\s*(?:@\s*([^\]\s]+))?\s*\]\s*(.+)$")


@dataclass
class Event:
    kind: str                  # "speech" hoặc tên tag (SCENE, SFX, ...)
    lineno: int
    value: str = ""            # giá trị tag
    speaker: str = ""          # DẪN / NAM / NỮ
    key: str = ""              # khóa nhân vật trong bible
    emotion: str = ""
    text: str = ""
    listener: str = ""         # người nghe (key) — [NỮ:Lan|khóc @bà_Hồng]; TTS không đọc phần này

    @property
    def is_speech(self) -> bool:
        return self.kind == "speech"

    def num(self) -> float:
        try:
            return float(self.value.replace(",", "."))
        except ValueError:
            return 0.0


@dataclass
class ParseError:
    lineno: int
    message: str
    line: str = ""


@dataclass
class Script:
    events: list[Event] = field(default_factory=list)
    errors: list[ParseError] = field(default_factory=list)

    def speech(self) -> Iterator[Event]:
        return (e for e in self.events if e.is_speech)

    def of(self, kind: str) -> list[Event]:
        return [e for e in self.events if e.kind == kind]

    def character_keys(self) -> set[str]:
        return {e.key for e in self.speech() if e.speaker != "DẪN"}

    def to_text(self) -> str:
        return "\n".join(render_event(e) for e in self.events) + "\n"


def render_event(e: Event) -> str:
    if e.is_speech:
        if e.speaker == "DẪN":
            return f"[DẪN] {e.text}"
        to = f" @{e.listener}" if e.listener else ""
        return f"[{e.speaker}:{e.key}|{e.emotion}{to}] {e.text}"
    return f"[{e.kind}:{e.value}]" if e.kind in NEEDS_VALUE else f"[{e.kind}]"


def parse(text: str) -> Script:
    s = Script()
    for n, raw in enumerate(nfc(text).splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        m = _SPEECH.match(line)
        if m:
            spk, key, emo, to, body = m[1], (m[2] or "").strip(), (m[3] or "").strip(), (m[4] or "").strip(), m[5].strip()
            if spk == "DẪN" and (key or emo or to):
                s.errors.append(ParseError(n, "[DẪN] không có khóa nhân vật/cảm xúc/người nghe", line))
            if spk != "DẪN" and not key:
                s.errors.append(ParseError(n, f"[{spk}] thiếu khóa nhân vật, dạng [{spk}:Tên|cảm_xúc]", line))
            s.events.append(Event("speech", n, speaker=spk, key=key, emotion=(emo or "bình_thường").replace(" ", "_"), text=body,
                                  listener=to))
            continue
        m = _TAG.match(line)
        if m:
            tag, val = m[1], (m[2] or "").strip()
            if tag in SPEAKERS:
                s.errors.append(ParseError(n, f"[{tag}] không có lời nói phía sau", line))
            elif tag in REMOVED_TAGS:
                s.errors.append(ParseError(n, f"Tag [{tag}] đã bỏ (hướng hình cũ) — xóa dòng này", line))
            elif tag not in CONTROL_TAGS:
                s.errors.append(ParseError(n, f"Tag lạ: [{tag}]", line))
            elif tag in NEEDS_VALUE and not val:
                s.errors.append(ParseError(n, f"[{tag}] cần giá trị, dạng [{tag}:...]", line))
            else:
                if tag == "NL" and val not in ENERGIES:
                    s.errors.append(ParseError(n, f"Năng lượng phải là {'/'.join(sorted(ENERGIES))}", line))
                if tag in ("NGẮT", "IM_LẶNG"):
                    try:
                        float(val.replace(",", "."))
                    except ValueError:
                        s.errors.append(ParseError(n, f"[{tag}] cần số giây", line))
                s.events.append(Event(tag, n, value=val))
            continue
        if line.startswith("["):
            s.errors.append(ParseError(n, "Tag sai cú pháp", line))
        else:
            s.errors.append(ParseError(n, "Dòng không có tag (mọi lời nói phải mở đầu bằng [DẪN] / [NAM:..] / [NỮ:..])", line))
    return s


def beat_blocks(text: str) -> list[tuple[int | None, str]]:
    """Tách kịch bản theo [BEAT:n] để viết lại từng nhịp. Phần trước BEAT đầu tiên có số None."""
    blocks: list[tuple[int | None, list[str]]] = [(None, [])]
    for line in nfc(text).splitlines():
        m = re.match(r"^\[BEAT:(\d+)\]\s*$", line.strip())
        if m:
            blocks.append((int(m[1]), [line]))
        else:
            blocks[-1][1].append(line)
    return [(n, "\n".join(ls)) for n, ls in blocks if n is not None or any(x.strip() for x in ls)]


def replace_beats(text: str, new_beats: str) -> str:
    """Thay các khối [BEAT:n] trong text bằng khối cùng số trong new_beats."""
    repl = {n: body for n, body in beat_blocks(new_beats) if n is not None}
    out = [repl.get(n, body) if n is not None else body for n, body in beat_blocks(text)]
    return "\n".join(out).strip() + "\n"
