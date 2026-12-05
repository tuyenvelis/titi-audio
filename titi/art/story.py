"""Ghép "trang tô màu" theo một truyện — hàm thuần (đầu vào là danh sách/số), CHƯA nối vào `titi visual` / `titi shorts`.

Dùng khi nối dây (sau khi chủ kênh duyệt):
    wins = prepare(st.id, tl["duration"], ad_breaks=tl["ad_breaks"], scene_bounds=[s["start"] for s in tl["scenes"]][1:],
                   out_dir=st.p("visual", "art"))
    ov = overlay_for(tl["duration"], cards_from_timeline(tl, bible), tl["time_cards"], st.id, f"Số {st.index}", wins)
    render(wins, ov, st.p("visual", "video.mp4"), st.id)
    short(wins, a, b, out, st.id, f"Số {st.index}")
"""
from __future__ import annotations

from pathlib import Path

from ..util import sha1
from . import plan as PL
from .conf import settings
from .ledger import Ledger, choose


def prepare(story_id: str, duration: float, *, ad_breaks=(), scene_bounds=(), out_dir: Path, ledger: Ledger | None = None,
            A: dict | None = None) -> list[dict]:
    """Chọn trang LẦN LƯỢT (sổ chống trùng, ghi ngay; plan.json cache ở out_dir/<k>/plan.json): mỗi trang tính thời gian tô
    tự nhiên theo độ dài nét THẬT của nó (PL.plan_seconds), cộng dồn tới khi gần độ dài giọng nhất (PL.add_page; trần
    pages.max_pages) → chia khung theo độ dài nét (mọi trang tô cùng tốc độ, phần lệch chia đều), ranh giới ưu tiên AD_BREAK,
    rồi SCENE. Không dùng độ dài trang điển hình cố định (chủ kênh 02/12/2026)."""
    A = A or settings()
    ledger = ledger or Ledger(A=A)
    chosen, secs = [], []
    while PL.add_page(duration, secs, int(A["pages"]["max_pages"])):
        k = len(chosen)
        pg, e = choose(story_id, k, ledger)
        pp = Path(out_dir) / str(k) / "plan.json"
        pl = PL.load_or_build(pg, A, pp)
        chosen.append((e, pp, pl))
        secs.append(PL.plan_seconds(pl, A))
    n = len(chosen)
    wins = PL.split_windows(duration, n, ad_breaks, scene_bounds, weights=[p["total_len"] for _, _, p in chosen])
    out = []
    for k, ((a, b), (e, pp, _)) in enumerate(zip(wins, chosen)):
        out.append({"k": k, "a": round(a, 3), "b": round(b, 3), "plan_path": str(pp),
                    "page": {"family": e["family"], "seed": e["seed"], "aspect": e["aspect"], "palette": e["palette"]}})
    return out


def cards_from_timeline(tl: dict, bible: dict) -> list[dict]:
    """Thẻ tên khi nhân vật nói lần đầu (tên + vai ngắn, không chân dung)."""
    chars = {c["key"]: c for c in (bible or {}).get("characters", [])}
    seen, out = set(), []
    for l in tl.get("lines", []):
        k = l.get("key")
        if k and k not in seen and k in chars:
            seen.add(k)
            c = chars[k]          # thẻ hiện vai NGẮN (1–4 chữ, bảng Việt hóa role_short); role = mô tả dài, chỉ để tham chiếu
            out.append({"at": max(0.3, float(l["start"])), "name": c["name"], "role": c.get("role_short") or c.get("role", "")})
    return out


def desk_of(story_id: str) -> int:
    """Số chọn bộ bàn + sổ của truyện (scene.book_spec) — overlay (vị trí nhãn) và render dùng CHUNG số này."""
    return int(sha1("desk", story_id), 16) % 1_000_000_007


def overlay_for(duration: float, cards: list[dict], time_cards: list[dict], story_id: str, num_text: str, windows: list[dict],
                fmt: str = "ngang", A: dict | None = None) -> dict:
    from .text import build_overlay
    A = A or settings()
    return build_overlay(fmt, duration, A, seed=f"{story_id}|art|{fmt}", cards=cards, time_cards=time_cards, num_text=num_text,
                         bounds=[(w["a"], w["b"]) for w in windows], desk=desk_of(story_id))


def render(windows: list[dict], overlay: dict, out: Path, story_id: str, A: dict | None = None, **kw) -> dict:
    from .render import render_pages
    A = A or settings()
    h = int(sha1("desk", story_id), 16)
    return render_pages(windows, out, overlay=overlay, desk=desk_of(story_id), seed=h % 100000, A=A, **kw)


def window_for(windows: list[dict], a: float, b: float) -> dict:
    mid = (a + b) / 2
    for w in windows:
        if w["a"] <= mid < w["b"]:
            return w
    return windows[-1]


def short(windows: list[dict], a: float, b: float, out: Path, story_id: str, num_text: str = "", A: dict | None = None, **kw) -> dict:
    """Short [a, b]: trang của khung chứa đoạn clip, tô trọn trong đúng (b − a) giây, khung 9:16, không phụ đề/thẻ."""
    from .render import render_short
    A = A or settings()
    w = window_for(windows, a, b)
    return render_short(w["page"], out, round(b - a, 3), plan_path=w.get("plan_path"), seed=f"{story_id}|short|{a}", num_text=num_text,
                        desk=desk_of(story_id), A=A, **kw)
