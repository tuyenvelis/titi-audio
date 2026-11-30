"""Cắt Shorts / TikTok từ các đoạn [SHORT_START:k] … [SHORT_END:k]: khung dọc 9:16, cùng bộ dựng tranh tô màu (titi/art) —
tua nhanh tô TRỌN trang của khung trang chứa đoạn clip trong đúng thời lượng Short; cùng nhãn sổ, chữ trôi chống reup;
không phụ đề, không thẻ, không kêu gọi, kết ngang đúng chỗ cao trào (chỉ chống tiếng 'bụp' bằng 30 ms)."""
from __future__ import annotations

import os

from .config import Config
from .project import Story
from .util import log, read_json, sha1, write_json
from .visual import label_of, mux


def cut(cfg: Config, st: Story) -> list[dict]:
    st.require("shorts")
    tl = read_json(st.p("timeline.json"))
    seo = read_json(st.p("seo_draft.json"), default={})
    hooks = {str(x.get("k")): x.get("hook", "") for x in (seo.get("shorts") or [])}
    fmt = cfg.channel.get("short_title_format", "{hook} | Ti Ti Audio {n}")
    out = []
    d = st.p("shorts")
    d.mkdir(exist_ok=True)
    from .art import story as ART
    from .art.conf import settings
    from .art.text import build_overlay
    A = settings()
    art = read_json(st.p("visual", "art.json"))          # khung trang của video dài (titi visual)
    wins = art["windows"]
    label = label_of(st)
    for s in tl["shorts"]:
        a, b = s["start"], s["end"]
        dur = round(b - a, 3)
        w = ART.window_for(wins, a, b)
        seed = f"{st.id}|short{s['k']}"
        ov = build_overlay("doc", dur, A, seed=seed, num_text=f"Số {st.index}")
        write_json(d / f"short_{s['k']}.art.json", {"window": w, "duration": dur, "overlay": ov, "label": label})   # titi qa soát vùng an toàn
        vid = d / f"short_{s['k']}.video.mp4"
        h = int(sha1("desk", st.id), 16)
        from .art.render import render_window
        render_window({"out": str(vid), "fmt": "doc", "size": tuple(A["render"]["short_size"]), "fps": int(art.get("fps", A["render"]["fps"])),
                       "a": 0.0, "b": dur, "page": w["page"], "plan_path": w.get("plan_path"), "prev": None, "overlay": ov, "overlay_rel": True,
                       "label": label, "desk": h % len(A["render"]["desks"]), "seed": h % 100000, "threads": os.cpu_count() or 8, "A": A})
        f = mux(vid, st.p("audio", "mix.wav"), d / f"short_{s['k']}.mp4", start=a, dur=dur)
        vid.unlink(missing_ok=True)
        title = fmt.format(hook=hooks.get(str(s["k"]), "").strip() or st.state.get("title", ""), n=st.index)
        out.append({"k": s["k"], "file": f.name, "start": a, "end": b, "duration": round(b - a, 1), "title": title})
        log(f"  ✔ {f.name} · {b - a:.0f}s · {title}")
    write_json(d / "shorts.json", out)
    st.mark("shorts", count=len(out))
    return out
