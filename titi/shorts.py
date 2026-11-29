"""Cắt Shorts / TikTok từ các đoạn [SHORT_START:k] … [SHORT_END:k]: khung dọc 9:16, camera đổi mỗi 3 s,
không phụ đề, không kêu gọi, kết ngang đúng chỗ cao trào (chỉ chống tiếng 'bụp' bằng 30 ms)."""
from __future__ import annotations

from .config import Config
from .project import Story
from .util import log, read_json, write_json
from .visual import mux, plan, render_specs


def cut(cfg: Config, st: Story) -> list[dict]:
    st.require("shorts")
    tl = read_json(st.p("timeline.json"))
    seo = read_json(st.p("seo_draft.json"), default={})
    hooks = {str(x.get("k")): x.get("hook", "") for x in (seo.get("shorts") or [])}
    fmt = cfg.channel.get("short_title_format", "{hook} | Ti Ti Audio {n}")
    out = []
    d = st.p("shorts")
    d.mkdir(exist_ok=True)
    for s in tl["shorts"]:
        a, b = s["start"], s["end"]
        specs = plan(cfg, st, tl, fmt="doc", window=(a, b), tag=f"short{s['k']}")
        write_json(d / f"short_{s['k']}.scenes.json", specs)   # titi qa soát vùng an toàn trên chính các spec này
        vid = render_specs(cfg, specs, d / f"short_{s['k']}.video.mp4")
        f = mux(vid, st.p("audio", "mix.wav"), d / f"short_{s['k']}.mp4", start=a, dur=round(b - a, 3))
        vid.unlink(missing_ok=True)
        title = fmt.format(hook=hooks.get(str(s["k"]), "").strip() or st.state.get("title", ""), n=st.index)
        out.append({"k": s["k"], "file": f.name, "start": a, "end": b, "duration": round(b - a, 1), "title": title})
        log(f"  ✔ {f.name} · {b - a:.0f}s · {title}")
    write_json(d / "shorts.json", out)
    st.mark("shorts", count=len(out))
    return out
