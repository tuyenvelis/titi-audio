"""ĐỔI BÀI TẬP → TRUYỆN THẬT (chủ kênh 27/12/2026: "chuyển truyện này thành truyện thật 1").

`titi promote <pN>`:
- Cấp số thật kế tiếp (data/registry.json), đổi thư mục `pNNN-slug` → `NNN-slug`, bỏ cờ practice.
- Câu nhãn "Đây là Ti Ti Audio, bài tập luyện chuyển thể." → "…, truyện số <N>." (câu do code đặt, `write.script.label_line`)
  trong script.txt + write/script_draft.txt. Không đổi câu nào khác.
- Chấm lại G2 bằng code trên script.txt mới (final_checks + trend — như cuối `titi/write.run`, không gọi model); lỗi model còn mở
  (S1/S2 của người đọc độc lập) trong verdict cũ mang theo. Đạt → ghi sổ tên / dàn / motif như truyện thật qua G2.
- Bước sau G2 hết hiệu lực (seo_plan, DUYỆT 1, giọng…): DUYỆT 1 và DUYỆT 2 do chủ kênh duyệt lại (truyện thật không tự duyệt).
"""
from __future__ import annotations

import datetime as _dt

from .config import Config
from .util import TitiError
from .project import AFTER_G2, Registry, Story
from .util import log, read_json, read_text, write_text


def promote(cfg: Config, st: Story) -> Story:
    from .adapt import gates
    from .adapt.common import file_sha
    from .adapt.localize import bible_view, record_used_names
    from .adapt.review import final_checks
    from .write import WCtx, _counts
    from .write import check as CK
    from .write import outline as OL
    from .write.script import label_line

    if not st.practice:
        raise TitiError(f"{st.id} đã là truyện thật (số {st.index})")
    old = gates.last_g2(st)
    if not (st.done("remake") and old and old.get("pass")):
        raise TitiError(f"{st.id}: chưa qua G2 — không đổi sang truyện thật")
    old_ref, old_lab = st.ref, label_line(cfg, st)
    slug = st.state["slug"]
    n = Registry(cfg).allocate(slug)
    new_dir = cfg.stories / f"{n:03d}-{slug}"
    if new_dir.exists():
        raise TitiError(f"đã có {new_dir}")
    st.dir.rename(new_dir)
    st = Story(cfg, str(new_dir))
    st.state["index"] = n
    st.state.pop("practice", None)
    st.state["promoted"] = {"from": old_ref, "at": _dt.datetime.now().isoformat(timespec="seconds")}
    st.save()
    new_lab = label_line(cfg, st)
    changed = 0
    for parts in (("script.txt",), ("write", "script_draft.txt")):
        p = st.p(*parts)
        if not p.exists():
            continue
        ls = read_text(p).splitlines()
        k = sum(1 for l in ls if l == old_lab)
        if k:
            write_text(p, "\n".join(new_lab if l == old_lab else l for l in ls) + "\n")
            changed += k if parts == ("script.txt",) else 0
    log(f"✔ {old_ref} → số {n} · {new_dir.name} · câu nhãn đổi {changed} chỗ: «{new_lab}»")

    # chấm lại G2 bằng code (như cuối write.run), mang theo lỗi model còn mở
    ctx = WCtx(cfg, st, practice=False)
    loc = read_json(st.p("adapt", "localization.json"))
    bible = bible_view(loc)
    text = read_text(st.p("script.txt"))
    F = final_checks(ctx, text, loc, bible)
    sp = [(i, l) for i, l in enumerate(text.splitlines(), 1) if l.startswith(("[DẪN]", "[NAM", "[NỮ"))]
    F += CK.trends_in_script(sp, bible, OL.trends(), _dt.date.today())
    F += [f for f in old.get("failures") or [] if f.get("id_in") and f.get("severity") in ("S1", "S2")]
    v = gates.write_verdict(st, "G2", F, [], practice=False,
                            inputs={**(old.get("inputs") or {}), "promoted_from": old_ref,
                                    "outline_sha": file_sha(ctx.p("outline.json"))},
                            counts={**(old.get("counts") or {}), **_counts(ctx, {})})
    ctx.write("verdict.json", v)
    b = gates.blocking(F)
    if v["pass"]:
        record_used_names(loc, st.id)
        OL.record_outline(st.id, read_json(ctx.p("outline.json")))
        Registry(cfg).set(n, motifs=loc.get("motifs", []), title_seed=loc.get("logline", ""), flow="sáng_tác",
                          title=st.state.get("title", ""))
    st.mark("remake", pass_=bool(v["pass"]), stage="G2", practice=False, flow="sáng_tác", promoted_from=old_ref)
    for s in AFTER_G2:                       # DUYỆT 1/2 + thành phẩm làm lại theo số thật
        if s in st.state["steps"]:
            st.mark(s, "stale", reason=f"đổi {old_ref} → số {n}")
    log(f"  G2 (code, truyện thật): {'ĐẠT' if v['pass'] else 'CHƯA ĐẠT'} · {len(b)} lỗi chặn")
    for f in b[:20]:
        log(f"    dòng {f.get('line')}: {f.get('msg')}")
    return st
