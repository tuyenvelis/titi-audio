"""Đọc kịch bản có tag (cú pháp ở prompts/adapt_translate.md) thành danh sách sự kiện.

Mỗi dòng không rỗng là một tag hoặc một lời nói:
    [SCENE:villa_living]
    [NL:TĂNG]
    [DẪN] lời dẫn
    [NỮ:Lan|khóc] lời thoại
    [NỮ:Lan|khóc @bà_Hồng] lời thoại nói với bà_Hồng (người nghe tùy chọn; bắt buộc khi câu có danh xưng họ hàng không kèm tên)

Tag [SHOT: …] của hướng hình cũ đã bỏ: gặp trong kịch bản cũ → lỗi cú pháp "tag đã bỏ" (lint chặn).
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
REMOVED_TAGS = {"SHOT"}          # tag của hướng hình cũ (ảnh theo [SHOT]) — lint chặn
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
