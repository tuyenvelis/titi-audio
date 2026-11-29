"""Một truyện = một thư mục stories/<NNN>-<slug>/ với state.json theo dõi các bước và 2 điểm duyệt.

    source.txt        truyện gốc (tiếng Trung)          ← ingest
    bible.json        kế hoạch remake                   ← remake (R1)
    script.txt        kịch bản có tag                   ← remake (R2 + sửa)
    lint.json, qa_llm.json, seo_draft.json              ← remake (R3)
    ── DUYỆT 1 ──
    voice/, timeline.json, transcript.json              ← voice
    audio/mix.wav                                       ← audio
    visual/, video.mp4, final.mp4                       ← visual
    shorts/                                             ← shorts
    upload/ (metadata.md, thumbnail_*.png, captions.srt, chapters…)  ← seo, thumb
    qa_final.json, REVIEW.md                            ← qa
    ── DUYỆT 2 ──
"""
from __future__ import annotations

import re
import unicodedata
from datetime import datetime
from pathlib import Path

from .config import Config
from .util import TitiError, read_json, write_json

STEPS = ["ingest", "remake", "gate1", "shots", "voice", "audio", "visual", "shorts", "seo", "thumb", "qa", "gate2"]
REQUIRES = {
    "remake": ["ingest"],
    "shots": ["gate1"],
    "voice": ["gate1"],
    "audio": ["voice"],
    "visual": ["audio", "shots"],
    "shorts": ["visual"],
    "seo": ["audio"],
    "thumb": ["remake"],
    "qa": ["visual", "seo"],
    "gate2": ["qa"],
}


def slugify(s: str) -> str:
    s = unicodedata.normalize("NFD", s.replace("đ", "d").replace("Đ", "D"))
    s = "".join(c for c in s if unicodedata.category(c) != "Mn").lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")[:40] or "truyen"


class Registry:
    """Sổ số thứ tự Ti Ti Audio: mỗi truyện một số duy nhất, không bao giờ dùng lại."""

    def __init__(self, cfg: Config):
        self.path = cfg.path("registry")
        self.data = read_json(self.path, default={"next": 1, "items": {}})

    def allocate(self, slug: str) -> int:
        n = self.data["next"]
        while str(n) in self.data["items"]:
            n += 1
        self.data["items"][str(n)] = {"slug": slug, "created": datetime.now().isoformat(timespec="seconds"), "status": "draft"}
        self.data["next"] = n + 1
        write_json(self.path, self.data)
        return n

    def set(self, n: int, **kw) -> None:
        self.data["items"].setdefault(str(n), {}).update(kw)
        write_json(self.path, self.data)

    def recent_motifs(self, k: int = 10) -> list[str]:
        items = sorted(self.data["items"].items(), key=lambda kv: int(kv[0]), reverse=True)[:k]
        out: list[str] = []
        for _, v in items:
            out += v.get("motifs", [])
        return out

    def previous(self, n: int) -> dict | None:
        prev = [int(k) for k in self.data["items"] if int(k) < n]
        return self.data["items"].get(str(max(prev))) if prev else None


class Story:
    def __init__(self, cfg: Config, ref: str):
        self.cfg = cfg
        d = Path(ref)
        if not d.is_absolute():
            cand = [p for p in cfg.stories.glob("*") if p.is_dir() and (p.name == ref or p.name.startswith(f"{int(ref):03d}-") if ref.isdigit() else p.name == ref)]
            if not cand:
                raise TitiError(f"Không thấy truyện '{ref}' trong {cfg.stories}")
            d = cand[0]
        self.dir = d
        self.state = read_json(d / "state.json")

    # ---- tạo mới ----
    @classmethod
    def create(cls, cfg: Config, title: str) -> "Story":
        slug = slugify(title)
        n = Registry(cfg).allocate(slug)
        d = cfg.stories / f"{n:03d}-{slug}"
        d.mkdir(parents=True, exist_ok=False)
        write_json(d / "state.json", {"index": n, "slug": slug, "title": title, "steps": {}, "created": datetime.now().isoformat(timespec="seconds")})
        return cls(cfg, str(d))

    @property
    def index(self) -> int:
        return int(self.state["index"])

    @property
    def id(self) -> str:
        return self.dir.name

    def p(self, *parts: str) -> Path:
        return self.dir.joinpath(*parts)

    def save(self) -> None:
        write_json(self.dir / "state.json", self.state)

    # ---- trạng thái bước ----
    def done(self, step: str) -> bool:
        return self.state["steps"].get(step, {}).get("status") == "done"

    def mark(self, step: str, status: str = "done", **info) -> None:
        self.state["steps"][step] = {"status": status, "at": datetime.now().isoformat(timespec="seconds"), **info}
        # bước trước bị làm lại → các bước sau hết hiệu lực
        if status == "done":
            later = STEPS[STEPS.index(step) + 1 :] if step in STEPS else []
            for s in later:
                if s in self.state["steps"] and self.state["steps"][s].get("status") == "done" and step in _all_requires(s):
                    self.state["steps"][s]["status"] = "stale"
        self.save()

    def require(self, step: str) -> None:
        for r in REQUIRES.get(step, []):
            if not self.done(r):
                hint = f"chạy `titi approve {self.index} 1`" if r == "gate1" else f"chạy `titi {r} {self.index}`"
                raise TitiError(f"Bước '{step}' cần '{r}' xong trước ({hint}).")

    def bible(self) -> dict:
        return read_json(self.p("bible.json"))

    def status_line(self) -> str:
        marks = []
        for s in STEPS:
            st = self.state["steps"].get(s, {}).get("status")
            marks.append({"done": "✔", "stale": "↻", "failed": "✘", "pending": "…"}.get(st, "·") + s)
        return f"{self.index:>4} {self.id:<40} " + " ".join(marks)


def _all_requires(step: str) -> set[str]:
    out, stack = set(), list(REQUIRES.get(step, []))
    while stack:
        s = stack.pop()
        if s not in out:
            out.add(s)
            stack += REQUIRES.get(s, [])
    return out


from contextlib import contextmanager  # noqa: E402


@contextmanager
def run_log(st: "Story", step: str):
    """Ghi stories/<id>/run.log: bắt đầu / kết thúc / lỗi của mỗi bước — biết đứt ở đâu khi chạy dài."""
    import time
    import traceback
    f = st.p("run.log")

    def w(line: str) -> None:
        with open(f, "a", encoding="utf-8") as fh:
            fh.write(f"{datetime.now().isoformat(timespec='seconds')} {line}\n")

    t0 = time.time()
    w(f"▶ {step}")
    try:
        yield
    except BaseException as e:
        tb = "".join(traceback.format_exception_only(type(e), e)).strip().replace("\n", " | ")
        w(f"✘ {step} sau {time.time() - t0:.1f}s: {tb[:800]}")
        raise
    w(f"✔ {step} {time.time() - t0:.1f}s")
