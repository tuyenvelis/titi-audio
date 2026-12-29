"""Lệnh `titi` (hoặc `python -m titi`). Gõ `titi -h` để xem danh sách."""
from __future__ import annotations

import argparse
import re
import time
import shutil
import sys
from pathlib import Path

from . import config as C
from .project import STEPS, Story, shorts_on
from .util import ROOT, TitiError, log, read_json, read_text


def _story(cfg, ref: str) -> Story:
    return Story(cfg, ref)


def cmd_new(cfg, a):
    st = Story.create(cfg, a.title, practice=getattr(a, "practice", False))
    log(f"✔ tạo {st.id} ({'bài tập ' + st.ref if st.practice else f'số {st.index}'})")
    if a.source:
        from .ingest import ingest
        ingest(cfg, st, a.source)


def cmd_ingest(cfg, a):
    from .ingest import ingest
    ingest(cfg, _story(cfg, a.id), a.source)


def _scope(x):
    if x in (None, ""):
        return None
    try:
        return float(x)
    except (TypeError, ValueError):
        return str(x)


def cmd_remake(cfg, a):
    """Mặc định: SÁNG TÁC TỪ CỐT (titi/write, docs/RULES.md §2.8: cốt → dàn → kiểm dàn → viết theo cảnh → kiểm → sửa theo câu →
    lời bình / nhãn / AD_BREAK; verdict G2 như cũ). `--chuyen-the`: luồng chuyển thể 1-1 cũ (titi/adapt, docs/ADAPT.md)."""
    st = _story(cfg, a.id)
    if getattr(a, "practice", False) and not st.practice:
        st.set_practice(True)
        log(f"  {st.id}: đánh dấu BÀI TẬP (không Số N, không ghi sổ thật)")
    if getattr(a, "chuyen_the", False):
        from .adapt import run
        upto = getattr(a, "upto", None) or "G2"
        v = run(cfg, st, upto=upto, practice=st.practice, scope=_scope(getattr(a, "scope", None))) or {}
    else:
        from .write import run as write_run
        v = write_run(cfg, st, practice=st.practice) or {}
    st = _story(cfg, a.id)
    log(f"  verdict {v.get('stage', '?')}: {'ĐẠT' if v.get('pass') else 'CHƯA ĐẠT'}"
        + "".join(f"\n    ✘ [{f.get('severity', '')}] {f.get('msg', '')}" for f in (v.get("failures") or [])[:8]))
    if v.get("stage") == "G2" and not st.done("remake"):
        st.mark("remake", stage="G2", pass_=bool(v.get("pass")))
    log(next_step(st, v))


def next_step(st, v: dict) -> str:
    """Lời nhắc bước kế theo verdict thật: chỉ chỉ tới DUYỆT 1 khi G2 đạt (có script.txt đã qua cổng)."""
    rep = "write/report.md" if st.p("write").exists() else "adapt/report.md"
    if v.get("stage") == "G2" and v.get("pass"):
        return (f"→ dừng ở DUYỆT 1: đọc {st.p('script.txt')} rồi `titi run {st.ref}` (đóng băng chữ) và `titi approve {st.ref} 1`")
    if v.get("stage") == "G2":
        return (f"→ CHƯA tới DUYỆT 1: kịch bản chưa qua cổng G2 — đọc {st.p(*rep.split('/'))} (lỗi còn lại); sửa câu theo lỗi "
                f"`titi fixlines {st.ref} --line N \"lý do\"` rồi kiểm lại, hoặc chạy lại `titi remake {st.ref}`")
    where = st.p("write", "outline_check.md") if st.p("write").exists() else st.p(*rep.split("/"))
    return (f"→ CHƯA tới DUYỆT 1: {v.get('stage') or 'cổng'} chưa đạt, chưa có kịch bản — đọc {where}; chạy lại "
            f"`titi remake {st.ref}` để làm tiếp từ chỗ dở (cache)")


def cmd_fixlines(cfg, a):
    """Sửa theo câu do người soát chỉ ra (trước DUYỆT 1): chỉ các dòng script.txt trong danh sách, một vòng, rồi kiểm lại G2."""
    from .adapt import fix_operator_lines
    from .project import run_log
    notes: dict[int, str] = {}
    for n, why in a.line or []:
        try:
            notes[int(n)] = why
        except ValueError:
            raise TitiError(f"--line cần số dòng: '{n}'")
    if not notes:
        raise TitiError('cần ít nhất một --line N "lý do"')
    st = _story(cfg, a.id)
    from .adapt import gates
    with run_log(st, "remake"):
        if (gates.last_g2(st).get("inputs") or {}).get("flow") == "sáng_tác":
            from .write import fixlines as write_fixlines
            r = write_fixlines(cfg, st, notes)
        else:
            r = fix_operator_lines(cfg, st, notes)
    v = r["verdict"]
    log(f"  verdict G2: {'ĐẠT' if v.get('pass') else 'CHƯA ĐẠT'} · sửa {len(r['fixed'])}/{len(notes)} câu"
        + (f" · không sửa được dòng {r['missed']}" if r["missed"] else ""))


def cmd_lint(cfg, a):
    from .lint import lint
    from .script import parse
    st = _story(cfg, a.id)
    bible = read_json(st.p("bible.json"), default={}) or None
    rep = lint(parse(read_text(st.p("script.txt"))), cfg, bible, index=st.index)
    print(rep.text())
    sys.exit(0 if rep.ok else 1)


def cmd_promote(cfg, a):
    from .promote import promote
    st = promote(cfg, _story(cfg, a.id))
    log(f"→ chạy `titi run {st.ref}` (dừng ở DUYỆT 1)")


def cmd_kinship(cfg, a):
    from .kinship import family_md
    from .util import write_text
    st = _story(cfg, a.id)
    md = family_md(read_json(st.p("bible.json"), default={}) or {}, st.state.get("title", ""))
    write_text(st.p("family.md"), md)
    print(md)
    log(f"✔ {st.p('family.md')}")


def _tty() -> bool:
    return sys.stdin.isatty() and sys.stdout.isatty()


def approve_gate(cfg, st: Story, gate: str, *, note: str = "", force: str | None = None, by: str = "người") -> None:
    """Điều kiện duyệt (dùng chung cho `titi approve` và duyệt tự động truyện bài tập). Nội dung (verdict G2 của đúng bản
    script.txt) KHÔNG bỏ qua được kể cả --force; --force "lý do" chỉ bỏ qua QA kỹ thuật chưa đạt ở DUYỆT 2."""
    from .content_gate import require as need_content
    if gate == "1":
        if not st.done("remake"):
            raise TitiError("Chưa có kịch bản để duyệt")
        need_content(cfg, st, "gate1")
        if not st.done("seo_plan"):
            raise TitiError(f"Chưa đóng băng chữ (tiêu đề, từ khóa, chữ thumbnail, nhãn) — chạy `titi seo {st.ref}`")
    elif gate == "2":
        if not st.done("qa"):
            raise TitiError("Chưa chạy QA tổng (titi qa)")
        need_content(cfg, st, "gate2")
        if not read_json(st.p("qa_final.json")).get("pass") and not force:
            raise TitiError('QA kỹ thuật chưa đạt; sửa lỗi hoặc thêm --force "lý do" nếu bạn chấp nhận')
    else:
        raise TitiError(f"Không có điểm duyệt {gate}")
    st.mark(f"gate{gate}", note=note or "", by=by, **({"force": force} if force else {}))
    if gate == "2" and not st.practice:
        from .project import Registry
        Registry(cfg).set(st.index, status="approved")
    log(f"✔ đã duyệt gate{gate} cho {st.id}" + (f" (bỏ qua QA kỹ thuật: {force})" if force else ""))


def auto_approve_practice(cfg, st: Story, gate: str) -> bool:
    """Truyện BÀI TẬP: máy tự duyệt (runner gọi) — các cổng nội dung/QA vẫn chặn như thường. Trả True nếu đã duyệt."""
    if not st.practice:
        raise TitiError("Chỉ truyện bài tập mới được máy tự duyệt")
    try:
        approve_gate(cfg, st, gate, note="tự duyệt (bài tập)", by="máy")
        return True
    except TitiError as e:
        log(f"  bài tập: chưa tự duyệt gate{gate} — {e}")
        return False


CHAT_APPROVE = re.compile(r"duyệt\s*(?:gate\s*)?([12])(?!\d).*?số\s*(\w+)", re.I | re.S)


CHAT_APPROVE_BARE = re.compile(r"duyệt\s*(?:gate\s*)?([12])(?!\d)", re.I)


def waiting(cfg, gate: str) -> list[Story]:
    """Truyện đang chờ DUYỆT `gate` (1: remake xong, chưa gate1; 2: qa xong, chưa gate2); bỏ stories/_retired."""
    out = []
    for d in sorted(cfg.stories.glob("*")):
        if not d.is_dir() or d.name.startswith("_") or not (d / "state.json").exists():
            continue
        s = Story(cfg, str(d))
        if s.done("remake" if gate == "1" else "qa") and not s.done(f"gate{gate}"):
            out.append(s)
    return out


def chat_approval(quote: str, st: Story, gate: str, force: str | None, only: bool = False) -> str:
    """Duyệt trong khung chat (chủ kênh 05/12/2026: "duyệt ở đây"): `--chat` = NGUYÊN VĂN câu chủ kênh gõ, phải có "duyệt <1|2>
    … số <N>" đúng điểm duyệt + đúng số truyện (vd "duyệt 1 số 1"); --force thì câu phải có "bỏ qua QA". Agent chỉ chép câu của
    chủ kênh, không tự viết, không suy ra đồng ý. → ghi chú lưu vào sổ duyệt."""
    q = " ".join(str(quote or "").split())
    m = CHAT_APPROVE.search(q)
    if not m and only and (b := CHAT_APPROVE_BARE.search(q)) and b.group(1) == gate:
        # chủ kênh 18/12/2026: chỉ MỘT truyện đang chờ điểm duyệt này thì "duyệt 1" là duyệt truyện đó, khỏi gõ số
        if force and "bỏ qua qa" not in q.lower():
            raise TitiError('--force qua chat cần câu của chủ kênh có "bỏ qua QA" — chưa duyệt')
        return f"duyệt trong chat: «{q}» (truyện duy nhất chờ DUYỆT {gate}: {st.ref})"
    if not m:
        raise TitiError('câu duyệt phải có dạng "duyệt <1|2> số <N>" (hoặc "duyệt <1|2>" khi chỉ một truyện đang chờ) — chưa duyệt')
    if m.group(1) != gate or m.group(2).lower() not in (st.ref.lower(), str(st.index)) or (st.practice and m.group(2).lower() != st.ref.lower()):
        raise TitiError(f'câu duyệt "{q}" không khớp điểm duyệt {gate} / số truyện {st.ref} — chưa duyệt')
    if force and "bỏ qua qa" not in q.lower():
        raise TitiError('--force qua chat cần câu của chủ kênh có "bỏ qua QA" — chưa duyệt')
    return f"duyệt trong chat: «{q}»"


CHAT_APPROVE_ALL = re.compile(r"duyệt\s*(?:gate\s*)?(?:([12])\s+)?(?:(?:hết|tất cả|toàn bộ)(?:\s+cả)?(?:\s+(\d+))?(?!\w)"
                              r"|cả\s+(\d+)(?:\s+(?:truyện|đi|luôn|nhé|nha))*[\s.!]*$)", re.I)   # "duyệt 2 cả 5" (chủ kênh 29/12/2026); "cả 5 và 6" không nhận
CHAT_NOT_ALL = re.compile(r"\?|(?<!\w)(?:chưa|đừng|khoan|không|trừ|số|sửa)(?!\w)", re.I)      # hỏi, phủ định, có ngoại lệ → phải ghi rõ số


def chat_approval_all(quote: str, waits: dict[str, list]) -> list[tuple]:
    """Duyệt gộp (chủ kênh 28/12/2026 "Cho nhận duyệt gộp"): "duyệt hết" = mọi truyện đang chờ, "duyệt 1 hết" = mọi truyện chờ điểm
    duyệt đó. Câu có con số ("duyệt hết cả 4") thì phải đúng bằng số truyện đang chờ. `waits` = {"1": [...], "2": [...]} → [(truyện, điểm)]."""
    q = " ".join(str(quote or "").split())
    m = CHAT_APPROVE_ALL.search(q)
    if not m or CHAT_NOT_ALL.search(q):
        raise TitiError('duyệt gộp cần câu dạng "duyệt hết" / "duyệt <1|2> hết", không kèm ngoại lệ — chưa duyệt')
    todo = [(s, g) for g in ("1", "2") if m.group(1) in (None, g) for s in waits.get(g, []) if not s.practice]
    names = ", ".join(f"DUYỆT {g} Số {s.ref}" for s, g in todo) or "không có truyện nào"
    count = m.group(2) or m.group(3)
    if not todo or (count and int(count) != len(todo)):
        raise TitiError(f'câu duyệt "{q}" không khớp số truyện đang chờ ({len(todo)}: {names}) — chưa duyệt')
    return todo


def _approve_all(cfg, a) -> None:
    if a.force is not None:
        raise TitiError("duyệt gộp không dùng được với --force — duyệt riêng truyện đó")
    if a.gate:
        raise TitiError('duyệt gộp: `titi approve all --chat "…"` — điểm duyệt lấy từ câu của chủ kênh')
    if not (isinstance(a.chat, str) and a.chat.strip()):
        raise TitiError('duyệt gộp cần --chat "<nguyên văn câu duyệt của chủ kênh>"')
    q, bad = " ".join(a.chat.split()), []
    for st, g in chat_approval_all(a.chat, {g: waiting(cfg, g) for g in ("1", "2")}):
        try:
            approve_gate(cfg, st, g, note="; ".join(x for x in (f"duyệt gộp trong chat: «{q}»", a.note or "") if x), by="chủ kênh (chat)")
        except TitiError as e:
            bad.append(f"DUYỆT {g} Số {st.ref}: {e}")
    if bad:
        raise TitiError("chưa duyệt được: " + " · ".join(bad))


def cmd_approve(cfg, a):
    """Duyệt 1/2. Hai cách: terminal tương tác (gõ lại số truyện) hoặc `--chat "<nguyên văn câu chủ kênh>"` (duyệt trong khung
    chat, chủ kênh 05/12/2026). --force "lý do" chỉ bỏ qua QA kỹ thuật ở DUYỆT 2."""
    if str(a.id).lower() == "all":
        return _approve_all(cfg, a)
    if not a.gate:
        raise TitiError("thiếu điểm duyệt: titi approve <N> <1|2>")
    st = _story(cfg, a.id)
    force = a.force or None
    if force is not None and not str(force).strip():
        raise TitiError('--force cần lý do: --force "lý do"')
    if isinstance(getattr(a, "chat", None), str) and a.chat.strip():
        how = chat_approval(a.chat, st, a.gate, force, only=[s.dir for s in waiting(cfg, a.gate)] == [st.dir])
        approve_gate(cfg, st, a.gate, note="; ".join(x for x in (how, a.note or "") if x), force=force, by="chủ kênh (chat)")
        return
    if not _tty():
        raise TitiError('`titi approve` ngoài terminal cần --chat "<nguyên văn câu duyệt của chủ kênh>"')
    ans = input(f"Duyệt {a.gate} cho {st.id}. Gõ lại số truyện ({st.ref}) để xác nhận: ").strip().lower()
    if ans not in (st.ref.lower(), str(st.index)) or (st.practice and ans != st.ref.lower()):
        raise TitiError("Số truyện không khớp — chưa duyệt.")
    approve_gate(cfg, st, a.gate, note=a.note or "", force=force)


def cmd_voice(cfg, a):
    from .tts import synth
    out = getattr(a, "out", None)
    synth(cfg, _story(cfg, a.id), only_flagged=a.flagged, out_dir=Path(out) if out else None)


def cmd_audio(cfg, a):
    from .mix import render
    render(cfg, _story(cfg, a.id))


def cmd_visual(cfg, a):
    from .visual import render
    render(cfg, _story(cfg, a.id))


def cmd_shorts(cfg, a):
    from .shorts import cut
    out = cut(cfg, _story(cfg, a.id), plan_only=bool(getattr(a, "plan_only", False)))
    if getattr(a, "plan_only", False):
        log(f"  → {_story(cfg, a.id).p('shorts', 'plan.md')} ({len(out)} Short, chưa dựng)")


def cmd_seo(cfg, a):
    """Đóng băng chữ (seo.plan); đã có audio thì đóng gói luôn (seo.pack). Mục đóng băng đổi → báo bước phải làm lại + phút,
    cần xác nhận ở terminal; các bước đó thành ↻ và `titi run` làm lại (vd. đổi tiêu đề ở DUYỆT 2 → dựng lại video + Shorts)."""
    from .seo import pack, plan
    st = _story(cfg, a.id)
    plan(cfg, st)
    st = _story(cfg, a.id)
    if st.done("audio"):
        pack(cfg, st)


def cmd_seo_pack(cfg, a):
    from .seo import pack
    pack(cfg, _story(cfg, a.id))


def cmd_iq(cfg, a):
    from .iq.cli import main as iq_main
    iq_main(cfg, a)


def cmd_hook(cfg, a):
    from . import resilience
    from .hooks import propose
    st = _story(cfg, a.id)
    propose(cfg, st)
    resilience.report(st, title="titi hook")


def cmd_thumb(cfg, a):
    from .thumb import make
    make(cfg, _story(cfg, a.id), use_llm=not getattr(a, "no_llm", False))


def cmd_qa(cfg, a):
    from .qa import run_qa
    r = run_qa(cfg, _story(cfg, a.id))
    for e in r["errors"]:
        print("  ✘", e)
    for w in r["warnings"]:
        print("  ⚠", w)


def cmd_scout(cfg, a):
    """Chấm điểm độ win một hoặc nhiều link Bilibili, xếp hạng."""
    from . import bilibili as B
    cli = B.Client(cfg)
    rows = []
    for ref in a.links:
        try:
            v = B.fetch_info(cli, B.parse_ref(ref))
            sc = B.score(cfg, v)
            rows.append((sc["score"], v, sc))
            print(B.report(v, sc) + "\n")
        except TitiError as e:
            print(f"✘ {ref}: {e}\n")
    if len(rows) > 1:
        print("XẾP HẠNG")
        for sc, v, s in sorted(rows, key=lambda r: -r[0]):
            print(f"  {sc:>5}  {s['verdict']:<9} {v.bvid}  {v.title[:50]}")


def cmd_go(cfg, a):
    """Một lệnh: tạo truyện → lấy phụ đề → remake → dừng ở DUYỆT 1 (chọn nguồn là việc của titi discover / titi scout)."""
    from . import bilibili as B
    from .ingest import ingest
    from .util import write_json
    from .discover_reddit import is_reddit
    if a.link and is_reddit(a.link):      # truyện chữ Reddit (titi discover reddit): tạo truyện + lấy chữ bài
        return _go_text(cfg, a)
    if not a.link:          # không link → truyện điểm cao nhất chưa dùng trong các báo cáo discover còn trong cửa sổ
        from . import discover as D
        c, rep, warn = D.pick_latest(cfg)
        if warn:
            log(f"⚠ {warn}")
        log(f"Lấy từ báo cáo discover {rep.get('stamp')}: {c['bvid']} · điểm {c.get('score')} · {c['title'][:60]}")
        a.link = c["link"]
    cli = B.Client(cfg)
    ref = B.parse_ref(a.link)
    v = B.fetch_info(cli, ref, with_channel=False)
    print(f"{v.title}\nhttps://www.bilibili.com/video/{v.bvid} · {v.owner}")
    practice = bool(getattr(a, "practice", False))
    st = Story.create(cfg, a.title or f"bilibili {v.bvid}", practice=practice)
    write_json(st.p("scout.json"), {"bvid": v.bvid, "title": v.title, "owner": v.owner})
    if not practice:
        from .project import Registry
        Registry(cfg).set(st.index, source_bvid=v.bvid)   # titi discover bỏ BV đã làm
    log(f"✔ tạo {st.id} ({'bài tập ' + st.ref if practice else f'số {st.index}'})")
    ingest(cfg, st, a.link)
    cmd_remake(cfg, argparse.Namespace(id=str(st.dir), practice=practice, upto="G2", scope=None,
                                       chuyen_the=bool(getattr(a, "chuyen_the", False))))


def _go_text(cfg, a):
    """titi go <link Reddit>: tạo truyện + source.txt (tiếng Anh) → sáng tác từ cốt (rút cốt nhận nguồn mọi ngôn ngữ). Chuyển thể
    1-1 cũ chỉ nhận nguồn tiếng Trung → với `--chuyen-the` thì dừng sau khi lấy chữ."""
    from .discover_reddit import post_id
    from .ingest import ingest
    from .util import write_json
    practice = bool(getattr(a, "practice", False))
    st = Story.create(cfg, a.title or f"reddit {post_id(a.link)}", practice=practice)
    write_json(st.p("scout.json"), {"reddit": post_id(a.link), "link": a.link})
    log(f"✔ tạo {st.id} ({'bài tập ' + st.ref if practice else f'số {st.index}'})")
    ingest(cfg, st, a.link)
    if getattr(a, "chuyen_the", False):
        log("⚠ nguồn tiếng Anh: chuyển thể 1-1 (G0→G2) chỉ nhận nguồn tiếng Trung — đã lấy chữ vào source.txt, CHƯA chạy remake "
            "(docs/DISCOVER.md mục Truyện chữ)")
        return
    cmd_remake(cfg, argparse.Namespace(id=str(st.dir), practice=practice, upto="G2", scope=None, chuyen_the=False))


def cmd_discover(cfg, a):
    """titi discover [--keywords …] [--window-days N] [--no-llm] [--vn] [--auto N] | used | unuse <BV> (docs/DISCOVER.md)."""
    from . import discover as D
    act = getattr(a, "action", None) or "run"
    if act == "reddit":     # truyện chữ tiếng Anh (titi/discover_reddit.py) → data/discover/text/<ngày_giờ>_reddit.md
        from . import discover_reddit as R
        res = R.run(cfg, use_llm=not a.no_llm)
        for i, x in enumerate(res["top"], 1):
            print(f"  {i:>2}. {x['heat']:>5}  r/{x['sub']:<22} {x['words']:>6} từ ≈ {x['minutes']:.0f}′  {x['title'][:60]}\n      {x['link']}")
        return
    if act == "used":
        D.print_used()
        return
    if act == "unuse":
        if not a.bv:
            raise TitiError("dùng: titi discover unuse <BV…>")
        print(D.do_unuse(a.bv))
        return
    kws = [k.strip() for k in a.keywords.split(",") if k.strip()] if a.keywords else None
    res = D.run(cfg, keywords=kws, use_llm=not a.no_llm, vn=a.vn, window_days=a.window_days)
    D.print_summary(res)
    if a.auto:
        for c in res["top"][: a.auto]:
            log(f"── titi go {c['link']} ──")
            try:
                cmd_go(cfg, argparse.Namespace(link=c["link"], title=None, practice=False))
            except TitiError as e:
                log(f"  ✘ {c['bvid']}: {e}")


LOGGED = {"ingest", "remake", "voice", "audio", "visual", "shorts", "seo", "thumb", "qa"}   # ghi run.log
# sau DUYỆT 1. seo_plan (đóng băng chữ) chạy trước DUYỆT 1; seo_pack sau audio; tiêu đề chốt TRƯỚC visual → nhãn sổ in đúng ngay
AUTO = ["voice", "audio", "seo_pack", "visual", "shorts", "thumb", "qa"]
RUN_DEPS = {"audio": ["voice"], "seo_pack": ["audio"], "visual": ["audio", "seo_pack"], "shorts": ["audio", "visual"], "thumb": [],
            "qa": ["voice", "audio", "seo_pack", "visual", "shorts", "thumb"]}   # thumb chỉ cần câu móc đã đóng băng
CONTENT_GATED = {"seo", "voice", "audio", "visual", "shorts", "thumb", "qa"}   # lệnh CLI sau G2: cần verdict nội dung đạt


def cmd_run(cfg, a):
    """Chạy tiếp các bước còn thiếu cho tới điểm duyệt kế tiếp: chuyển thể (G0→G2) → đóng băng chữ → DUYỆT 1 → voice → audio →
    seo_pack → visual → shorts → thumb → qa → DUYỆT 2. Truyện bài tập: máy tự duyệt 1/2 (cổng vẫn chặn)."""
    from .content_gate import require as need_content, status as content_status
    from .project import run_log
    st = _story(cfg, a.id)
    if not st.done("remake"):
        with run_log(st, "remake"):
            cmd_remake(cfg, argparse.Namespace(id=a.id, upto="G2", scope=None, practice=st.practice,
                                               chuyen_the=st.p("adapt", "verdict.json").exists() and not st.p("write").exists()))
        st = _story(cfg, a.id)
        if not st.done("remake"):
            log("→ dừng: chuyển thể chưa tới G2")
            return
    cs = content_status(st)
    if not cs["ok"]:
        log(f"→ dừng: nội dung chưa qua G2 — {cs['reason']}")
        return
    if not st.done("seo_plan"):
        from .hooks import chosen, propose
        from .seo import plan
        from .hooks import stale as hooks_stale
        old = hooks_stale(st)
        if old:              # kịch bản viết lại sau khi có tiêu đề → tiêu đề cũ kể chuyện cũ (Số 3, 27/12: "kể cho chó" còn sót)
            log("  tiêu đề cũ hơn kịch bản → làm lại tiêu đề")
        if old or not chosen(st):   # câu móc = dịch tiêu đề nguồn (dùng cho tiêu đề + thumbnail), trước khi đóng băng chữ
            with run_log(st, "hook"):
                propose(cfg, st)
        with run_log(st, "seo"):
            plan(cfg, st)
        st = _story(cfg, a.id)
    if not st.done("gate1"):
        if not (st.practice and auto_approve_practice(cfg, st, "1")):
            log(f"→ dừng ở DUYỆT 1: đọc script.txt, adapt/report.md, upload/plan.json rồi `titi approve {st.ref} 1`")
            return
        st = _story(cfg, a.id)
    fns = {"voice": cmd_voice, "audio": cmd_audio, "seo_pack": cmd_seo_pack, "visual": cmd_visual, "shorts": cmd_shorts,
           "thumb": cmd_thumb, "qa": cmd_qa}
    if not getattr(a, "skip_check", False):
        from .preflight import check
        errs, warns = check(cfg, st)
        for w in warns:
            log(f"  ℹ {w}")
        if errs:
            raise TitiError("Chưa chạy được — xử lý trước (hoặc --skip-check):\n  " + "\n  ".join(errs))
    from . import resilience
    from .llm import LLMQuotaError
    failed: dict[str, str] = {}

    off = set() if shorts_on(cfg) else {"shorts"}
    if off:
        log("  ℹ Short đang tạm ngưng (shorts.enabled: false) — chỉ ra video dài")

    def attempt(s: str) -> bool:
        st = _story(cfg, a.id)
        if st.done(s) or s in off:
            return True
        if any(d not in off and (d in failed or not st.done(d)) for d in RUN_DEPS.get(s, [])):
            return False   # phụ thuộc việc đã hỏng / chưa xong → để vòng cuối
        need_content(cfg, st, s)
        ns = argparse.Namespace(id=a.id, flagged=False, title=None, no_llm=False)
        t0 = time.time()
        log(f"▶ {s}…")
        try:
            with run_log(st, "seo" if s == "seo_pack" else s):
                fns[s](cfg, ns)
        except (KeyboardInterrupt, LLMQuotaError):
            raise   # hạn mức đã tự chờ tới trần → dừng sạch, chạy lại sẽ đi tiếp
        except Exception as e:  # noqa: BLE001 — việc hỏng: làm tiếp việc không phụ thuộc, cuối cùng thử lại
            failed[s] = str(e)[:200]
            resilience.note("việc hỏng", f"{s}: {failed[s]} — làm tiếp việc khác, thử lại ở cuối")
            return False
        log(f"✔ {s} · {time.time() - t0:.0f}s")
        return True
    from .qa import outdated as qa_outdated
    why = qa_outdated(_story(cfg, a.id))
    if why:                                   # qa cũ không còn đúng ảnh đang đăng → chạy lại (duyệt 2 theo qa mới)
        st = _story(cfg, a.id)
        for s in ("qa", "gate2"):
            if st.done(s):
                st.mark(s, "stale", reason=why)
        log(f"  ℹ qa chạy lại: {why}")
    for s in AUTO:
        attempt(s)
    retry = [s for s in AUTO if s not in off and not _story(cfg, a.id).done(s)]
    for s in retry:   # vòng cuối: thử lại một lần các việc hỏng / bị chặn vì phụ thuộc
        was = failed.pop(s, None)
        if was:
            resilience.note("thử lại cuối", f"{s}")
        if attempt(s) and was:
            resilience.note("xong sau khi thử lại", s)
    st = _story(cfg, a.id)
    pending = [s for s in AUTO if s not in off and not st.done(s)]
    resilience.report(st, pending=pending, title="titi run")
    if pending:
        log(f"→ còn chưa xong: {', '.join(pending)} — chạy lại `titi run {st.ref}` (đi tiếp từ chỗ dở)")
        return
    if st.practice and not st.done("gate2") and auto_approve_practice(cfg, st, "2"):
        log(f"→ bài tập xong (máy đã duyệt 2): {st.p('REVIEW.md')}")
        return
    log(f"→ dừng ở DUYỆT 2: mở {st.p('REVIEW.md')}")


def cmd_status(cfg, a):
    if a.id:
        st = _story(cfg, a.id)
        print(st.status_line())
        for s in STEPS:
            info = st.state["steps"].get(s)
            if info:
                print(f"  {s:<8} {info}")
        return
    if not cfg.stories.exists():
        print("(chưa có truyện)")
        return
    for d in sorted(p for p in cfg.stories.iterdir() if (p / "state.json").exists()):
        print(Story(cfg, str(d)).status_line())


def cmd_tts(cfg, a):
    from .tts import calibrate
    calibrate(cfg, a.text)


def cmd_voices(cfg, a):
    if a.action == "clone":
        from .voice_clone import clone
        e = clone(cfg, a.sample, a.consent, name=a.name or "narrator", owner=a.owner or "", ai_generated=a.ai_generated,
                  asr=False if a.no_asr else None)
        sg = e["segment"]
        log(f"✔ clone '{e['name']}' ({e['source_note']}) · tham chiếu {sg['start_s']:.2f}–{sg['end_s']:.2f} s → {e['ref_path']}")
        log(f"  lời: {e['ref_text'] or '(không lấy)'} · {e['seconds']} s · đã ghi config/voices.yaml + docs/LICENSES.md")
        log("  nghe thử: titi voices test" + (f" --name {e['name']}" if e["name"] != "narrator" else ""))
    elif a.action == "test":
        from .voice_clone import voice_test
        r = voice_test(cfg, a.name or "narrator", Path(a.out) if a.out else None)
        for x in r["lines"]:
            c = x.get("cer")
            log(f"  {x['k']:>2} CER {'—' if c is None else f'{c:.3f}'}{' ⚠' if c is not None and c > r['max_cer_rule'] else ''}  [{x['tag']}] {x['text']}")
        log(f"✔ CER trung bình {r['mean_cer']} · {len(r['flagged'])} câu > {r['max_cer_rule']} · {r['seconds_total']} s")
        log(f"  nghe: {r['mp3']}")


def _doctor_llm(cfg) -> list[tuple[str, bool | None, str]]:
    """LLM: claude_code → lệnh `claude` chạy được + đã đăng nhập (`claude auth status`, không tốn hạn mức).
    anthropic/openai_compat → chỉ kiểm có key (không đọc nội dung .env)."""
    import json
    import os
    import subprocess
    L = cfg.pipeline["llm"]
    if L["provider"] != "claude_code":
        env_ok = (ROOT / ".env").exists() or bool(os.environ.get(L.get("api_key_env") or "ANTHROPIC_API_KEY"))
        return [(f"LLM {L['provider']}: .env / key (chỉ kiểm có file)", env_ok, "tạo .env ở gốc repo — cần cho remake/go")]
    from .llm import claude_bin
    exe = claude_bin(cfg)
    if not exe:
        return [("LLM claude_code: không thấy lệnh `claude`", False, "cài Claude Code hoặc đặt llm.claude_bin (README)")]
    try:
        v = subprocess.run([exe, "--version"], capture_output=True, text=True, timeout=30).stdout.strip()
        st = json.loads(subprocess.run([exe, "auth", "status"], capture_output=True, text=True, timeout=30).stdout or "{}")
    except Exception as e:  # noqa: BLE001
        return [(f"LLM claude_code: `{exe}` không chạy được ({e})", False, "kiểm tra llm.claude_bin")]
    out = [(f"LLM claude_code: {v or exe}", True, "")]
    ok = bool(st.get("loggedIn"))
    out.append((f"Claude Code đăng nhập: {st.get('authMethod', '?') if ok else 'chưa'}", ok,
                f"chạy \"{exe}\" rồi gõ /login (README bước 5) — cần cho remake/go"))
    return out


def _doctor_comfy(cfg) -> list[tuple[str, bool | None, str]]:
    """ComfyUI: chỉ cho thumbnail mẫu B minh họa (gói A/B số 2, Z-Image). Thiếu thì chỉ ảnh hưởng việc đó."""
    import json
    import urllib.request
    C = cfg.pipeline["comfy"]

    def info(node: str) -> dict:
        with urllib.request.urlopen(C["url"].rstrip("/") + f"/object_info/{node}", timeout=5) as r:
            return (json.loads(r.read()) or {}).get(node) or {}

    def choices(node: str, field: str) -> list:
        try:
            return info(node)["input"]["required"][field][0]
        except Exception:  # noqa: BLE001
            return []

    out: list[tuple[str, bool | None, str]] = []
    try:
        info("CheckpointLoaderSimple")
    except Exception:  # noqa: BLE001
        return [(f"ComfyUI không chạy ở {C['url']}", None, "chạy start_comfy.bat khi cần thumbnail mẫu B (gói A/B)")]
    out.append((f"ComfyUI chạy ở {C['url']}", True, ""))
    have = {"UnetLoaderGGUF": choices("UnetLoaderGGUF", "unet_name"), "CLIPLoaderGGUF": choices("CLIPLoaderGGUF", "clip_name"),
            "VAELoader": choices("VAELoader", "vae_name"), "CheckpointLoaderSimple": choices("CheckpointLoaderSimple", "ckpt_name")}
    field = {"UnetLoaderGGUF": "unet_name", "CLIPLoaderGGUF": "clip_name", "VAELoader": "vae_name", "CheckpointLoaderSimple": "ckpt_name"}
    wfs = {"thumbnail mẫu B (Z-Image)": ((cfg.pipeline.get("thumb_b") or {}).get("workflow") or "")}
    for label, w in wfs.items():
        p = Path(w) if Path(w).is_absolute() else ROOT / w
        if not w or not p.exists():
            if w:
                out.append((f"workflow {label}: {w}", False, "thiếu file workflow"))
            continue
        for x in json.loads(p.read_text(encoding="utf-8")).values():
            ct = x.get("class_type")
            if ct in field:
                n = x["inputs"].get(field[ct])
                if ct.endswith("GGUF") and not have[ct]:
                    out.append((f"{label}: node {ct}", False, "cài custom node ComfyUI-GGUF (city96) rồi khởi động lại ComfyUI"))
                    continue
                out.append((f"model {label}: {n}", n in have[ct], f"đặt vào thư mục models tương ứng của ComfyUI (docs/LICENSES.md)"))
    return out


def _doctor_runtime(cfg) -> list[tuple[str, bool | None, str]]:
    """GPU, model Whisper, trình duyệt dựng hình, ComfyUI, file bí mật (chỉ kiểm có file, không đọc). None = chỉ thông tin."""
    import os
    out: list[tuple[str, bool | None, str]] = []
    T = cfg.pipeline["tts"]
    if T["engine"] != "dummy" or T.get("asr_device") == "cuda":
        try:
            import torch
            ok = torch.cuda.is_available()
            out.append((f"GPU: {torch.cuda.get_device_name(0) if ok else 'không thấy CUDA'} · torch {torch.__version__}", ok,
                        "cài torch bản CUDA (README bước 3)"))
        except ImportError:
            out.append(("GPU: chưa cài torch", False, "cài torch bản CUDA (README bước 3)"))
    hub = Path(os.environ.get("HF_HOME", Path.home() / ".cache" / "huggingface")) / "hub"
    try:
        from faster_whisper.utils import _MODELS as fw_models
    except ImportError:
        fw_models = {}
    for label, model in (("kiểm tra giọng", T.get("asr_model", "large-v3")), ("nhận diện tiếng Trung", cfg.pipeline["ingest"].get("asr_model", "large-v3"))):
        from .util import whisper_dir
        repo = fw_models.get(model, f"Systran/faster-whisper-{model}")
        have = ((whisper_dir(model) / "model.bin").exists() or Path(model).exists()
                or (hub / ("models--" + repo.replace("/", "--")) / "snapshots").exists())
        out.append((f"Whisper {model} ({label}) " + ("đã tải" if have else "chưa tải — tự tải lần chạy đầu"), None if not have else True,
                    "large-v3 ≈ 3 GB; máy 6 GB VRAM có thể dùng large-v3-turbo (≈ 1,6 GB)" if not have else ""))
    out += _doctor_comfy(cfg)
    out += _doctor_llm(cfg)
    ck = Path(os.path.expanduser(cfg.pipeline["bilibili"]["cookie_file"]))
    out.append((f"cookie Bilibili {'có' if ck.exists() else 'chưa có'} ({ck})", None, "" if ck.exists() else "cần để lấy phụ đề AI (README)"))
    return out


def cmd_doctor(cfg, a):
    ok = True

    def chk(name, cond, hint=""):
        nonlocal ok
        print(f"{'✔' if cond else '✘'} {name}" + ("" if cond else f"  → {hint}"))
        ok &= bool(cond)

    chk("ffmpeg", shutil.which("ffmpeg"), "cài ffmpeg và thêm vào PATH")
    for mod, hint in (("faster_whisper", "pip install faster-whisper"), ("yaml", "pip install pyyaml"), ("numpy", "pip install numpy")):
        try:
            __import__(mod)
            have = True
        except ImportError:
            have = False
        chk(f"python: {mod}", have, hint)
    if cfg.pipeline["tts"]["engine"] == "omnivoice":
        from .util import ROOT
        py = Path(str((cfg.pipeline["tts"].get("omnivoice") or {}).get("python") or ""))
        py = py if py.is_absolute() else ROOT / py
        chk(f"OmniVoice venv: {py}", py.is_file(), "cài venv OmniVoice (docs/VOICE.md §OmniVoice mục Cài đặt)")
    from .tts import check_voice_config
    for name, cond, hint in check_voice_config(cfg):
        chk(name, cond, hint)
    for name, cond, hint in _doctor_runtime(cfg):
        if cond is None:
            print(f"ℹ {name}" + (f"  → {hint}" if hint else ""))
        else:
            chk(name, cond, hint)
    print("\nSẵn sàng." if ok else "\nCòn mục cần xử lý (pipeline vẫn chạy được tới bước cần mục đó).")


def main(argv=None):
    p = argparse.ArgumentParser(prog="titi", description="Ti Ti Audio — pipeline truyện audio")
    sp = p.add_subparsers(dest="cmd", required=True)
    s = sp.add_parser("new", help="tạo truyện mới (cấp số Ti Ti Audio; --practice = bài tập, không số)"); s.add_argument("title"); s.add_argument("--source"); s.add_argument("--practice", action="store_true", help="truyện bài tập: không Số N, không ghi registry/sổ chống trùng"); s.set_defaults(fn=cmd_new)
    s = sp.add_parser("scout", help="chấm điểm độ win link Bilibili (nhiều link → xếp hạng)"); s.add_argument("links", nargs="+"); s.set_defaults(fn=cmd_scout)
    s = sp.add_parser("go", help="tạo truyện → lấy phụ đề → remake (dừng ở DUYỆT 1); không link = truyện điểm cao nhất chưa dùng trong các báo cáo discover còn trong cửa sổ (window_days)"); s.add_argument("link", nargs="?"); s.add_argument("--title"); s.add_argument("--practice", action="store_true", help="truyện bài tập"); s.add_argument("--chuyen-the", action="store_true", help="luồng chuyển thể 1-1 cũ (docs/ADAPT.md) thay cho sáng tác từ cốt"); s.set_defaults(fn=cmd_go)
    s = sp.add_parser("discover", help="săn truyện MỚI ĐĂNG đã nổ trên Bilibili (chỉ dựa vào Bilibili) → data/discover/<ngày_giờ>.md; used | unuse <BV> (docs/DISCOVER.md)"); s.add_argument("action", nargs="?", default="run", choices=["run", "reddit", "used", "unuse"]); s.add_argument("bv", nargs="?"); s.add_argument("--keywords", help="danh sách từ khóa, phân cách bằng dấu phẩy (mặc định discover.keywords)"); s.add_argument("--window-days", type=int, help="chỉ video đăng trong N ngày (3–5, mặc định discover.window_days)"); s.add_argument("--auto", type=int, default=0, help="chạy titi go cho N truyện điểm cao nhất (dừng ở DUYỆT 1)"); s.add_argument("--no-llm", action="store_true", help="bỏ gắn key/kiểm thể loại/đã kết/chữ ký bằng Claude (ghi 'chưa kiểm')"); s.add_argument("--vn", action="store_true", help="tham khảo bản Việt trên YouTube cho top 5 SAU khi xếp hạng (tốn hạn mức YouTube, không đổi điểm)"); s.set_defaults(fn=cmd_discover)
    s = sp.add_parser("ingest", help="lấy truyện gốc từ link Bilibili hoặc file text"); s.add_argument("id"); s.add_argument("source"); s.set_defaults(fn=cmd_ingest)
    s = sp.add_parser("remake", help="sáng tác từ cốt (titi/write, RULES 2.8) → verdict G2; --chuyen-the: chuyển thể 1-1 cũ (titi/adapt)"); s.add_argument("id"); s.add_argument("--chuyen-the", action="store_true", help="luồng chuyển thể 1-1 cũ (--upto/--scope chỉ dùng ở luồng này)"); s.add_argument("--upto", choices=["G0", "G2"], default="G2"); s.add_argument("--scope", help="0..1 (vd. 0.68) hoặc ep1/ep2 — chỉ chuyển thể một phần"); s.add_argument("--practice", action="store_true", help="đánh dấu truyện bài tập"); s.set_defaults(fn=cmd_remake)
    s = sp.add_parser("fixlines", help='sửa theo câu do người soát chỉ ra (trước DUYỆT 1): --line N "lý do" (lặp lại được); chỉ các dòng đó, một vòng, rồi kiểm lại G2'); s.add_argument("id"); s.add_argument("--line", nargs=2, action="append", metavar=("N", "LÝ_DO")); s.set_defaults(fn=cmd_fixlines)
    s = sp.add_parser("lint", help="kiểm tra kịch bản (không gọi LLM)"); s.add_argument("id"); s.set_defaults(fn=cmd_lint)
    s = sp.add_parser("promote", help="đổi bài tập (pN) đã qua G2 thành truyện thật: cấp số, câu nhãn, chấm lại G2 bằng code; duyệt 1/2 lại")
    s.add_argument("id"); s.set_defaults(fn=cmd_promote)
    s = sp.add_parser("kinship", help="cây gia phả + bảng xưng hô (bible.family) → family.md"); s.add_argument("id"); s.set_defaults(fn=cmd_kinship)
    s = sp.add_parser("approve", help="duyệt (1: kịch bản + chữ đóng băng, 2: thành phẩm) — terminal (gõ lại số truyện) hoặc --chat \"duyệt <1|2> số <N>\""); s.add_argument("id", help='số truyện, hoặc "all" = duyệt gộp theo câu "duyệt hết"'); s.add_argument("gate", nargs="?", choices=["1", "2"]); s.add_argument("--note"); s.add_argument("--force", metavar="LÝ_DO", default=None, help="DUYỆT 2: chấp nhận QA kỹ thuật chưa đạt (ghi lý do); không bỏ qua được cổng nội dung"); s.add_argument("--chat", metavar="CÂU", default=None, help='duyệt trong chat: nguyên văn câu chủ kênh, dạng "duyệt <1|2> số <N>"'); s.set_defaults(fn=cmd_approve)
    s = sp.add_parser("voice", help="đọc giọng từng câu (OmniVoice)"); s.add_argument("id"); s.add_argument("--flagged", action="store_true", help="chỉ đọc lại câu nghi lỗi"); s.add_argument("--out", metavar="THƯ_MỤC", help="chạy thử để đo: đọc vào thư mục này, không đụng voice/ của truyện"); s.set_defaults(fn=cmd_voice)
    s = sp.add_parser("audio", help="dựng timeline + trộn âm"); s.add_argument("id"); s.set_defaults(fn=cmd_audio)
    s = sp.add_parser("visual", help="dựng hình + ghép final.mp4"); s.add_argument("id"); s.set_defaults(fn=cmd_visual)
    s = sp.add_parser("shorts", help="chọn Short sau giọng (shorts/plan.json) rồi dựng Shorts/TikTok"); s.add_argument("id"); s.add_argument("--plan-only", action="store_true", help="chỉ chọn đoạn, ghi shorts/plan.md để duyệt chữ (không dựng)"); s.set_defaults(fn=cmd_shorts)
    s = sp.add_parser("seo", help="đóng băng chữ (tiêu đề, từ khóa, mô tả ngắn, chữ thumbnail, nhãn, hashtag → upload/plan.json); có audio thì đóng gói (chương, srt, mốc QC → metadata)"); s.add_argument("id"); s.set_defaults(fn=cmd_seo)
    s = sp.add_parser("hook", help="câu móc = dịch tiêu đề video nguồn, Việt hóa theo bảng của truyện; kiểm đọc là hiểu (dùng cho tiêu đề và thumbnail)"); s.add_argument("id"); s.set_defaults(fn=cmd_hook)
    s = sp.add_parser("thumb", help="thumbnail mẫu kênh (giấy trái + câu móc tiêu đề, linh vật phải) → upload/thumbnail.png; kiểm claude -p đọc 320×180 và 168×94"); s.add_argument("id"); s.add_argument("--no-llm", action="store_true", help="cắt cụm theo bảng, không kiểm đọc"); s.set_defaults(fn=cmd_thumb)
    s = sp.add_parser("qa", help="QA tổng + REVIEW.md"); s.add_argument("id"); s.set_defaults(fn=cmd_qa)
    s = sp.add_parser("run", help="chạy tiếp tới điểm duyệt kế tiếp"); s.add_argument("id"); s.add_argument("--skip-check", action="store_true", help="bỏ kiểm tra trước khi chạy"); s.set_defaults(fn=cmd_run)
    s = sp.add_parser("status", help="trạng thái"); s.add_argument("id", nargs="?"); s.set_defaults(fn=cmd_status)
    s = sp.add_parser("tts-calibrate", help="đo âm tiết/phút của giọng dẫn"); s.add_argument("--text"); s.set_defaults(fn=cmd_tts)
    s = sp.add_parser("voices", help="giọng: clone --sample <f> --consent <f> (hoặc --ai-generated) | test (đoạn kiểm tra cố định + CER) — docs/VOICE.md"); s.add_argument("action", choices=["clone", "test"]); s.add_argument("--out", help="test: thư mục ghi (mặc định .cache/voice_test)"); s.add_argument("--sample", help="clone: file giọng mẫu"); s.add_argument("--consent", help="clone: file đồng ý của người có giọng (bắt buộc, trừ --ai-generated)"); s.add_argument("--ai-generated", action="store_true", help="clone: mẫu là giọng AI tổng hợp do chủ kênh cung cấp → không cần --consent"); s.add_argument("--owner", help="clone: người đồng ý (ghi manifest + LICENSES)"); s.add_argument("--name", help="clone/test: tên giọng (mặc định narrator)"); s.add_argument("--no-asr", action="store_true", help="clone: không lấy lời tham chiếu bằng Whisper"); s.set_defaults(fn=cmd_voices)
    s = sp.add_parser("doctor", help="kiểm tra cài đặt"); s.set_defaults(fn=cmd_doctor)
    s = sp.add_parser("iq", help="SEO kiểu vidIQ: keywords \"<từ khóa>\" | rivals [list] (đối thủ = channelId trong video top, chỉ báo cáo) | track <video|truyện> | audit | daily | titlekb (kho kiến thức tiêu đề, docs/TITLE.md) | ab <video|truyện> <gói thắng>")
    s.add_argument("action", choices=["keywords", "rivals", "track", "audit", "daily", "titlekb", "ab"]); s.add_argument("args", nargs="*")
    s.add_argument("--limit", type=int, help="rivals/daily: chỉ N kênh đầu danh sách"); s.add_argument("--video", help="track: gắn video id cho truyện")
    s.add_argument("--offline", action="store_true", help="keywords: chỉ dùng cache gợi ý, không gọi mạng"); s.set_defaults(fn=cmd_iq)
    from .publish import add_parser as publish_parser   # titi publish N: đăng một truyện (kho gọi; chạy tay khi cần)
    publish_parser(sp)
    from .kho import add_parser as kho_parser           # titi kho: giao diện kho đăng (hàng chờ, giờ đăng, lịch Short)
    kho_parser(sp)
    from .office import add_parser as office_parser     # titi office: văn phòng ảo 3D (xem agent, giao việc, DỪNG)
    office_parser(sp)
    from .studio import add_parser as studio_parser   # YouTube Studio tự động: A/B tiêu đề+thumbnail, Video liên quan cho Short
    studio_parser(sp)
    try:   # lệnh `titi art …` của bộ dựng tranh tô màu (titi/art, đang xây) — chưa có thì bỏ qua
        from .art import cli as art_cli
        art_cli.register(sp)
    except ImportError:
        pass
    a = p.parse_args(argv)
    try:
        cfg = C.load()
        if a.cmd in CONTENT_GATED and getattr(a, "id", None):
            from .content_gate import require as need_content
            need_content(cfg, _story(cfg, a.id), a.cmd)
        if a.cmd in LOGGED and getattr(a, "id", None):
            from .project import run_log
            with run_log(_story(cfg, a.id), a.cmd):
                a.fn(cfg, a)
        else:
            a.fn(cfg, a)
    except TitiError as e:
        print(f"✘ {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
