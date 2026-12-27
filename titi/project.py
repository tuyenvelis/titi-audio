"""Một truyện = một thư mục stories/<NNN>-<slug>/ với state.json theo dõi các bước và 2 điểm duyệt.

    source.txt        truyện gốc (tiếng Trung)          ← ingest
    bible.json        kế hoạch remake                   ← remake (R1)
    script.txt        kịch bản có tag                   ← remake (R2 + sửa)
    adapt/…, seo_draft.json                             ← remake (titi/adapt)
    ── DUYỆT 1 ──
    voice/, timeline.json, transcript.json              ← voice
    audio/mix.wav                                       ← audio
    upload/ (metadata.md, captions.srt, chapters…)      ← seo (chốt tiêu đề trước khi dựng hình: nhãn sổ in tiêu đề)
    visual/, video.mp4, final.mp4                       ← visual
    shorts/                                             ← shorts
    upload/thumbnail.png                                ← thumb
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

# Chuỗi bước: ingest → remake (chuyển thể: cổng máy G0 → G1 → G2, titi/adapt) → seo_plan (ĐÓNG BĂNG chữ: tiêu đề, từ khóa,
# mô tả ngắn, chữ thumbnail, nhãn sổ, hashtag) → DUYỆT 1 → voice → audio → seo_pack (chương, .srt, mốc quảng cáo, mô tả đủ)
# → visual → shorts → thumb → qa → DUYỆT 2. Tiêu đề chốt TRƯỚC khi dựng hình → nhãn sổ in đúng ngay lần đầu.
# Mọi bước sau G2 (CLI) chỉ chạy khi verdict chuyển thể của ĐÚNG bản script.txt hiện tại là đạt (titi/gates.py).
STEPS = ["ingest", "remake", "seo_plan", "gate1", "voice", "audio", "seo_pack", "visual", "shorts", "thumb", "qa", "gate2"]
REQUIRES = {
    "remake": ["ingest"],
    "seo_plan": ["remake"],
    "gate1": ["remake"],
    "voice": ["gate1"],
    "audio": ["voice"],
    "seo_pack": ["audio"],
    "visual": ["audio"],
    "shorts": ["visual"],
    "thumb": ["remake"],
    "qa": ["visual", "seo_pack"],
    "gate2": ["qa"],
}
AFTER_G2 = ["seo_plan", "gate1", "voice", "audio", "seo_pack", "visual", "shorts", "thumb", "qa", "gate2"]
PRACTICE_LABEL = "Bài tập"


def slugify(s: str) -> str:
    s = unicodedata.normalize("NFD", s.replace("đ", "d").replace("Đ", "D"))
    s = "".join(c for c in s if unicodedata.category(c) != "Mn").lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")[:40] or "truyen"


def shorts_on(cfg) -> bool:
    """`shorts.enabled: false` (chủ kênh 27/12/2026: "toàn bộ quy trình short tạm ngưng") → titi run bỏ bước shorts; qa / kho / đăng
    / SEO coi như truyện không có Short (file Short cũ trong thư mục truyện bị bỏ qua)."""
    return bool((cfg.pipeline.get("shorts") or {}).get("enabled", True))


def short_items(cfg, st) -> list[dict]:
    """Các Short đã dựng của truyện (shorts/shorts.json, file còn) — rỗng khi Short tạm ngưng."""
    if not shorts_on(cfg):
        return []
    return [s for s in (read_json(st.p("shorts", "shorts.json"), default=[]) or []) if st.p("shorts", s["file"]).is_file()]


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


class Story:
    def __init__(self, cfg: Config, ref: str):
        self.cfg = cfg
        d = Path(ref)
        if not d.is_absolute():
            r = ref.lower()
            if r.isdigit():
                pre = f"{int(r):03d}-"
            elif re.fullmatch(r"p\d+", r):   # truyện bài tập: p3 / P3 → p003-…
                pre = f"p{int(r[1:]):03d}-"
            else:
                pre = None
            cand = [p for p in cfg.stories.glob("*") if p.is_dir() and (p.name == ref or (pre is not None and p.name.startswith(pre)))]
            if not cand:
                raise TitiError(f"Không thấy truyện '{ref}' trong {cfg.stories}")
            d = cand[0]
        self.dir = d
        self.state = read_json(d / "state.json")
        steps = self.state.setdefault("steps", {})
        if "seo" in steps and "seo_plan" not in steps:   # state.json cũ: bước "seo" gộp → tách plan + pack
            old = steps.pop("seo")
            steps["seo_plan"] = dict(old)
            steps["seo_pack"] = dict(old)

    # ---- tạo mới ----
    @classmethod
    def create(cls, cfg: Config, title: str, practice: bool = False) -> "Story":
        """practice = truyện BÀI TẬP: không cấp số Ti Ti Audio (sổ số thật không đổi), nhãn ghi "Bài tập", không ghi sổ chống trùng thật."""
        slug = slugify(title)
        if practice:
            n = _practice_allocate(cfg)
            d = cfg.stories / f"p{n:03d}-{slug}"
        else:
            n = Registry(cfg).allocate(slug)
            d = cfg.stories / f"{n:03d}-{slug}"
        d.mkdir(parents=True, exist_ok=False)
        st = {"index": n, "slug": slug, "title": title, "steps": {}, "created": datetime.now().isoformat(timespec="seconds")}
        if practice:
            st["practice"] = True
        write_json(d / "state.json", st)
        return cls(cfg, str(d))

    @property
    def index(self) -> int:
        return int(self.state["index"])

    @property
    def ref(self) -> str:
        """Cách gọi truyện trong lệnh: "12" hoặc "p3" (bài tập)."""
        return f"p{self.index}" if self.practice else str(self.index)

    @property
    def practice(self) -> bool:
        """Truyện bài tập: không "Số N", không ghi registry / used.json / sổ motif-tên / used_art.json / log iq / proof thật."""
        return bool(self.state.get("practice"))

    @property
    def episode(self) -> dict:
        """{"n", "total"} khi truyện là MỘT TẬP của một nguồn chia nhiều tập (`titi remake --scope epN` ghi); không thì {}."""
        return self.state.get("episode") or {}

    def set_practice(self, on: bool = True) -> None:
        self.state["practice"] = bool(on)
        self.save()

    @property
    def num_text(self) -> str:
        """Chữ số truyện trên nhãn sổ / chữ trôi: "Số N" — bài tập: "Bài tập"."""
        return PRACTICE_LABEL if self.practice else f"Số {self.index}"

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
                ref = self.ref
                hint = f"chạy `titi approve {ref} 1`" if r == "gate1" else f"chạy `titi {r.replace('seo_plan', 'seo').replace('seo_pack', 'seo')} {ref}`"
                raise TitiError(f"Bước '{step}' cần '{r}' xong trước ({hint}).")

    def bible(self) -> dict:
        return read_json(self.p("bible.json"))

    def status_line(self) -> str:
        marks = []
        for s in STEPS:
            st = self.state["steps"].get(s, {}).get("status")
            marks.append({"done": "✔", "stale": "↻", "failed": "✘", "pending": "…"}.get(st, "·") + s)
        return f"{('P' + str(self.index)) if self.practice else self.index:>4} {self.id:<40} " + " ".join(marks)


def _practice_allocate(cfg: Config) -> int:
    """Số thứ tự riêng của truyện bài tập (stories/.practice.json) — không đụng sổ số thật."""
    p = cfg.stories / ".practice.json"
    d = read_json(p, default={"next": 1}) or {"next": 1}
    n = int(d.get("next", 1))
    while any(cfg.stories.glob(f"p{n:03d}-*")):
        n += 1
    d["next"] = n + 1
    write_json(p, d)
    return n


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
