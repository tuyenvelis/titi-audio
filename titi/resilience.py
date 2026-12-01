"""Tự xử lý lỗi, không dừng chờ người (áp cho mọi lệnh titi).

- Gọi model: titi.llm._claude_code tự thử lại (chờ tăng dần, nới thời hạn), đổi model dự phòng, tự chờ hạn mức — mọi lần tự xử lý
  được ghi vào sổ ở đây (note).
- Bước KIỂM PHỤ (đọc là hiểu, lộ kết, chấm điểm, đọc ảnh…): bọc bằng `optional(...)` — lỗi mãi thì bỏ qua, ghi cảnh báo, chạy tiếp.
  Chỉ bước TẠO SẢN PHẨM mới bắt buộc xong.
- Cuối lệnh: `report(st)` in + ghi stories/<id>/run_report.json: đã tự xử lý gì, bỏ qua kiểm nào, còn gì chưa xong.
"""
from __future__ import annotations

import time
from typing import Callable, TypeVar

from .util import log, read_json, write_json

T = TypeVar("T")
_EVENTS: list[dict] = []


def note(kind: str, msg: str) -> None:
    """kind: "thử lại" | "đổi model" | "chờ hạn mức" | "bỏ kiểm" | "việc hỏng" | "thử lại cuối" | "xong sau khi thử lại"."""
    _EVENTS.append({"at": time.strftime("%H:%M:%S"), "kind": kind, "msg": msg})
    log(f"  ⚠ [{kind}] {msg}")


def optional(name: str, fn: Callable[[], T], default: T = None) -> T:
    """Chạy một bước KIỂM PHỤ; lỗi (sau khi lớp gọi model đã tự thử lại/đổi model) → bỏ qua, ghi cảnh báo, trả default."""
    try:
        return fn()
    except KeyboardInterrupt:
        raise
    except Exception as e:  # noqa: BLE001
        note("bỏ kiểm", f"{name}: {str(e)[:160]}")
        return default


def events() -> list[dict]:
    return list(_EVENTS)


def report(st, *, pending: list[str] | None = None, title: str = "") -> dict:
    """In tóm tắt cuối lệnh + gộp vào stories/<id>/run_report.json."""
    ev = events()
    out = {"at": time.strftime("%Y-%m-%d %H:%M:%S"), "title": title, "events": ev, "pending": pending or []}
    if st is not None:
        old = read_json(st.p("run_report.json"), default=[]) or []
        write_json(st.p("run_report.json"), (old if isinstance(old, list) else [old])[-19:] + [out])
    if ev or pending:
        log("── tự xử lý trong lần chạy này ──")
        for kind in ("chờ hạn mức", "thử lại", "đổi model", "bỏ kiểm", "việc hỏng", "thử lại cuối", "xong sau khi thử lại"):
            xs = [e for e in ev if e["kind"] == kind]
            if xs:
                log(f"  {kind}: {len(xs)}")
                for e in xs[:8]:
                    log(f"    · {e['msg']}")
        if pending:
            log("  còn chưa xong: " + ", ".join(pending))
    return out
