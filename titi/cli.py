"""Lệnh `titi` (hoặc `python -m titi`). Gõ `titi -h` để xem danh sách."""
from __future__ import annotations

import argparse
import time
import shutil
import sys
from pathlib import Path

from . import config as C
from .project import STEPS, Story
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
    """Chuyển thể (titi/adapt: cổng máy G0 → G1 → G2, chạy lại đi tiếp theo mã băm). Chưa có titi.adapt → remake cũ."""
    st = _story(cfg, a.id)
    if getattr(a, "practice", False) and not st.practice:
        st.set_practice(True)
        log(f"  {st.id}: đánh dấu BÀI TẬP (không Số N, không ghi sổ thật)")
    try:
        from . import adapt
        run = getattr(adapt, "run", None)
    except ImportError:
        run = None
    if run is None:
        from .remake import remake
        remake(cfg, st, from_step=getattr(a, "from_step", "auto") or "auto")
        return
    upto = getattr(a, "upto", None) or "G2"
    v = run(cfg, st, upto=upto, practice=st.practice, scope=_scope(getattr(a, "scope", None))) or {}
    st = _story(cfg, a.id)
    log(f"  verdict {v.get('stage', '?')}: {'ĐẠT' if v.get('pass') else 'CHƯA ĐẠT'}"
        + "".join(f"\n    ✘ [{f.get('severity', '')}] {f.get('msg', '')}" for f in (v.get("failures") or [])[:8]))
    if v.get("stage") == "G2" and not st.done("remake"):
        st.mark("remake", stage="G2", pass_=bool(v.get("pass")))


def cmd_lint(cfg, a):
    from .lint import lint
    from .script import parse
    st = _story(cfg, a.id)
    bible = read_json(st.p("bible.json"), default={}) or None
    rep = lint(parse(read_text(st.p("script.txt"))), cfg, bible, index=st.index)
    print(rep.text())
    sys.exit(0 if rep.ok else 1)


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
        try:
            from .lint import format_errors, gate_errors
        except ImportError:
            gate_errors = None
        if gate_errors:
            errs = gate_errors(cfg, st)
            if errs:
                raise TitiError(f"Kịch bản còn {len(errs)} lỗi chặn của lint — sửa rồi `titi remake {st.ref}`:\n" + format_errors(errs))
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


def cmd_approve(cfg, a):
    """Chỉ chạy trong terminal tương tác; người duyệt gõ lại số truyện. --force "lý do" cũng chỉ ở terminal."""
    if not _tty():
        raise TitiError("`titi approve` chỉ chạy trong terminal tương tác (người duyệt gõ lại số truyện) — không chạy từ script/agent.")
    st = _story(cfg, a.id)
    force = a.force or None
    if force is not None and not str(force).strip():
        raise TitiError('--force cần lý do: --force "lý do"')
    what = "bảng Việt hóa" if a.gate == "plan" else a.gate
    ans = input(f"Duyệt {what} cho {st.id}. Gõ lại số truyện ({st.ref}) để xác nhận: ").strip().lower()
    if ans not in (st.ref.lower(), str(st.index)) or (st.practice and ans != st.ref.lower()):
        raise TitiError("Số truyện không khớp — chưa duyệt.")
    if a.gate == "plan":   # bảng Việt hóa có dòng "cần duyệt" (plan_gate) → duyệt gắn mã băm localization.json
        from .adapt import gates
        gates.approve_plan(st, a.note or "")
        log(f"✔ đã duyệt bảng Việt hóa cho {st.id} — chạy tiếp `titi remake {st.ref}`")
        return
    approve_gate(cfg, st, a.gate, note=a.note or "", force=force)


def cmd_proof(cfg, a):
    from .proof import build
    st = _story(cfg, a.id)
    if st.practice:
        raise TitiError("Truyện bài tập không đóng gói bằng chứng (proof)")
    build(cfg, st, commit=not a.no_commit)


def cmd_voice(cfg, a):
    from .tts import synth
    synth(cfg, _story(cfg, a.id), only_flagged=a.flagged)


def cmd_audio(cfg, a):
    from .mix import render
    render(cfg, _story(cfg, a.id))


def cmd_visual(cfg, a):
    from .visual import render
    render(cfg, _story(cfg, a.id))


def cmd_shorts(cfg, a):
    from .shorts import cut
    cut(cfg, _story(cfg, a.id))


def cmd_seo(cfg, a):
    """Đóng băng chữ (seo.plan); đã có audio thì đóng gói luôn (seo.pack). Mục đóng băng đổi → báo bước phải làm lại + phút,
    cần xác nhận ở terminal; các bước đó thành ↻ và `titi run` làm lại (vd. đổi tiêu đề ở DUYỆT 2 → dựng lại video + Shorts)."""
    from .seo import pack, plan
    st = _story(cfg, a.id)
    plan(cfg, st, choose=a.title)
    st = _story(cfg, a.id)
    if st.done("audio"):
        pack(cfg, st)


def cmd_seo_pack(cfg, a):
    from .seo import pack
    pack(cfg, _story(cfg, a.id))


def cmd_iq(cfg, a):
    from .iq.cli import main as iq_main
    iq_main(cfg, a)


def cmd_style(cfg, a):
    from .style.cli import main as style_main
    style_main(cfg, a)


def cmd_hook(cfg, a):
    from . import resilience
    from .hooks import propose
    st = _story(cfg, a.id)
    propose(cfg, st)
    resilience.report(st, title="titi hook")


def cmd_thumb(cfg, a):
    from .thumb import make
    make(cfg, _story(cfg, a.id), use_comfy=not a.no_comfy, use_llm=not getattr(a, "no_llm", False), only=(getattr(a, "only", None) or "ABC").upper())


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
    from .util import write_json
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
    log_path = ROOT / "data" / "scout_log.json"
    data = read_json(log_path, default={})
    for _, v, s in rows:
        data[v.bvid] = {"title": v.title, "owner": v.owner, "score": s["score"], "verdict": s["verdict"], "stat": s["stat"]}
    write_json(log_path, data)


def cmd_go(cfg, a):
    """Một lệnh: chấm điểm → (đạt) tạo truyện → lấy phụ đề → remake → dừng ở DUYỆT 1."""
    from . import bilibili as B
    from .ingest import ingest
    from .util import write_json
    cli = B.Client(cfg)
    ref = B.parse_ref(a.link)
    v = B.fetch_info(cli, ref)
    sc = B.score(cfg, v)
    print(B.report(v, sc))
    if sc["verdict"] == "BỎ" and not a.force:
        raise TitiError("Điểm thấp → không làm (thêm --force nếu vẫn muốn)")
    if sc["verdict"] == "CÂN NHẮC" and not (a.force or a.yes):
        raise TitiError("Điểm ở mức cân nhắc → thêm --yes để làm tiếp")
    practice = bool(getattr(a, "practice", False))
    st = Story.create(cfg, a.title or f"bilibili {v.bvid}", practice=practice)
    write_json(st.p("scout.json"), {"bvid": v.bvid, "title": v.title, **sc})
    if not practice:
        from .project import Registry
        Registry(cfg).set(st.index, source_bvid=v.bvid)   # titi discover bỏ BV đã làm
    log(f"✔ tạo {st.id} ({'bài tập ' + st.ref if practice else f'số {st.index}'})")
    ingest(cfg, st, a.link)
    cmd_remake(cfg, argparse.Namespace(id=str(st.dir), practice=practice, upto="G2", scope=None, from_step="auto"))
    log(f"→ dừng ở DUYỆT 1: đọc {st.p('script.txt')} rồi `titi run {st.ref}` (đóng băng chữ) và `titi approve {st.ref} 1`")


def cmd_discover(cfg, a):
    """titi discover [--keywords …] [--window-days N] [--no-llm] [--vn] [--auto N] | used | unuse <BV> (docs/DISCOVER.md)."""
    from . import discover as D
    act = getattr(a, "action", None) or "run"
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
            try:   # discover đã chọn theo tiêu chí Bilibili → không chặn lại bằng điểm scout cũ
                cmd_go(cfg, argparse.Namespace(link=c["link"], title=None, yes=True, force=True, practice=False))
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
            cmd_remake(cfg, argparse.Namespace(id=a.id, from_step="auto", upto="G2", scope=None, practice=st.practice))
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
        if not chosen(st):   # câu móc = dịch tiêu đề nguồn (dùng cho tiêu đề + thumbnail), trước khi đóng băng chữ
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
    try:
        from .lint import format_errors, gate_errors
        errs = [] if st.done("voice") else gate_errors(cfg, st)
    except ImportError:
        errs = []
    if errs:   # kịch bản bị sửa sau khi duyệt mà sinh lỗi chặn → không sang voice
        raise TitiError(f"Kịch bản còn {len(errs)} lỗi chặn của lint — không chạy tiếp voice:\n" + format_errors(errs))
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

    def attempt(s: str) -> bool:
        st = _story(cfg, a.id)
        if st.done(s):
            return True
        if any(d in failed or not st.done(d) for d in RUN_DEPS.get(s, [])):
            return False   # phụ thuộc việc đã hỏng / chưa xong → để vòng cuối
        need_content(cfg, st, s)
        ns = argparse.Namespace(id=a.id, flagged=False, title=None, no_comfy=a.no_comfy, no_llm=False)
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
    for s in AUTO:
        attempt(s)
    retry = [s for s in AUTO if not _story(cfg, a.id).done(s)]
    for s in retry:   # vòng cuối: thử lại một lần các việc hỏng / bị chặn vì phụ thuộc
        was = failed.pop(s, None)
        if was:
            resilience.note("thử lại cuối", f"{s}")
        if attempt(s) and was:
            resilience.note("xong sau khi thử lại", s)
    st = _story(cfg, a.id)
    pending = [s for s in AUTO if not st.done(s)]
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
    from .tts import preset_catalog, preview, slot_spec
    if a.action == "list":
        cat = preset_catalog()
        if not cat:
            raise TitiError("Chưa cài vieneu (README mục Cài đặt)")
        used = {r.split(":", 1)[1]: s for s, raw in {"narrator": cfg.voices["narrator"], **(cfg.voices.get("slots") or {})}.items()
                for r in slot_spec(raw)["voices"] if r.startswith("preset:")}
        for name, info in cat.items():
            print(f"  {name:<16} {info.get('description', '')}" + (f"   ← {used[name]}" if name in used else ""))
    elif a.action == "clone":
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
    else:
        out = Path(a.out) if a.out else ROOT / "samples" / "voices_preview"
        made = preview(cfg, out, a.slot or None, a.emotion or None)
        log(f"✔ {len(made)} file nghe thử trong {out}")


def cmd_sfx(cfg, a):
    from . import sfxlib
    if a.action == "status":
        rows = sfxlib.status(cfg)
        miss = [r for r in rows if r["have"] < r["need"]]
        for r in rows:
            mark = "✔" if r["have"] >= r["need"] else "✘"
            print(f"{mark} {r['kind']:<3} {r['code']:<18} {r['have']}/{r['need']}  {r['desc']}" + (f"  · tìm: {' | '.join(r['keywords'])}" if r["have"] < r["need"] else ""))
        print(f"\nThiếu {len(miss)}/{len(rows)} mã. Nguồn được dùng: {', '.join(cfg.sfx['sources_allowed'])}")
    elif a.action == "import":
        if not a.code or not a.files:
            raise TitiError("dùng: titi sfx import <mã> <file...> [--source 'Freesound CC0 #123']")
        files = [Path(f) for x in a.files for f in (sorted(Path(x).glob("*")) if Path(x).is_dir() else [x])]
        n = sfxlib.import_files(cfg, a.code, files, a.source or "")
        log(f"✔ nhập {n} file vào {a.code}")
    elif a.action == "import-legacy":
        if not a.code:
            raise TitiError("dùng: titi sfx import-legacy <thư mục sfx/ của edit-bds>")
        sfxlib.import_legacy(cfg, Path(a.code))
    elif a.action == "fetch":
        from . import sfxfetch
        codes = [c for c, m in cfg.sfx["codes"].items() if len(sfxlib.files(cfg, c)) < int(m.get("variants", cfg.sfx.get("variants_default", 4)))]             if a.code in (None, "all") else [a.code]
        for c in codes:
            log(f"── {c} ──")
            sfxfetch.fetch(cfg, c, a.n)
    elif a.action == "gen":
        from . import sfxfetch
        if not a.code:
            raise TitiError("dùng: titi sfx gen <mã> [-n 4]")
        sfxfetch.gen(cfg, a.code, a.n if a.n != 8 else 4)
    elif a.action in ("review", "accept", "reject"):
        from . import sfxfetch
        if not a.code:
            raise TitiError(f"dùng: titi sfx {a.action} <mã>" + (" 1,3,5" if a.action == "accept" else ""))
        if a.action == "review":
            sfxfetch.review(cfg, a.code)
        elif a.action == "accept":
            if not a.files:
                raise TitiError("dùng: titi sfx accept <mã> 1,3,5")
            sfxfetch.accept(cfg, a.code, ",".join(a.files))
        else:
            log(f"✔ bỏ {sfxfetch.reject_rest(cfg, a.code)} ứng viên chưa chọn của {a.code}")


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
    """ComfyUI: chỉ cho thumbnail (Z-Image Q5 + Qwen3-4B + ae VAE qua ComfyUI-GGUF; dự phòng RealVisXL) và `titi sfx gen`
    (Stable Audio Open + t5-base). Thiếu thì chỉ ảnh hưởng hai việc đó (thumbnail rơi về nền trơn)."""
    import json
    import urllib.request
    from .thumb import settings as thumb_settings
    C = cfg.pipeline["comfy"]
    T = thumb_settings(cfg)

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
        return [(f"ComfyUI không chạy ở {C['url']}", None, "chạy start_comfy.bat khi cần thumbnail (không có thì nền trơn) hoặc titi sfx gen")]
    out.append((f"ComfyUI chạy ở {C['url']}", True, ""))
    have = {"UnetLoaderGGUF": choices("UnetLoaderGGUF", "unet_name"), "CLIPLoaderGGUF": choices("CLIPLoaderGGUF", "clip_name"),
            "VAELoader": choices("VAELoader", "vae_name"), "CheckpointLoaderSimple": choices("CheckpointLoaderSimple", "ckpt_name")}
    field = {"UnetLoaderGGUF": "unet_name", "CLIPLoaderGGUF": "clip_name", "VAELoader": "vae_name", "CheckpointLoaderSimple": "ckpt_name"}
    wfs = {"thumbnail (Z-Image)": T.get("workflow", ""), "thumbnail dự phòng (RealVisXL)": T.get("fallback_workflow", ""),
           "sinh âm (Stable Audio)": (cfg.pipeline.get("sfx_gen") or {}).get("workflow", "")}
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
    for mod, hint in (("vieneu", "cài VieNeu-TTS (README)"), ("faster_whisper", "pip install faster-whisper"), ("yaml", "pip install pyyaml"), ("numpy", "pip install numpy")):
        try:
            __import__(mod)
            have = True
        except ImportError:
            have = False
        optional = mod == "vieneu" and cfg.pipeline["tts"]["engine"] == "dummy"
        chk(f"python: {mod}" + (" (bỏ qua: tts.engine = dummy)" if optional and not have else ""), have or optional, hint)
    from .tts import check_voice_config, optional_clips
    for name, cond, hint in check_voice_config(cfg):
        chk(name, cond, hint)
    clips = optional_clips(cfg)
    if clips:
        have = [f"{s}/{e}" for s, e, ok in clips if ok]
        print(f"ℹ clip mẫu tùy chọn: {len(have)}/{len(clips)} có file" + (f" ({', '.join(have)})" if have else "") + " — thiếu thì dùng giọng preset")
    for name, cond, hint in _doctor_runtime(cfg):
        if cond is None:
            print(f"ℹ {name}" + (f"  → {hint}" if hint else ""))
        else:
            chk(name, cond, hint)
    from . import sfxlib
    miss = [r["code"] for r in sfxlib.status(cfg) if r["have"] == 0]
    chk(f"SFX/ENV: {len(miss)} mã chưa có file", not miss, "titi sfx status")
    print("\nSẵn sàng." if ok else "\nCòn mục cần xử lý (pipeline vẫn chạy được tới bước cần mục đó).")


def main(argv=None):
    p = argparse.ArgumentParser(prog="titi", description="Ti Ti Audio — pipeline truyện audio")
    sp = p.add_subparsers(dest="cmd", required=True)
    s = sp.add_parser("new", help="tạo truyện mới (cấp số Ti Ti Audio; --practice = bài tập, không số)"); s.add_argument("title"); s.add_argument("--source"); s.add_argument("--practice", action="store_true", help="truyện bài tập: không Số N, không ghi registry/sổ chống trùng/proof"); s.set_defaults(fn=cmd_new)
    s = sp.add_parser("scout", help="chấm điểm độ win link Bilibili (nhiều link → xếp hạng)"); s.add_argument("links", nargs="+"); s.set_defaults(fn=cmd_scout)
    s = sp.add_parser("go", help="chấm điểm → tạo truyện → lấy phụ đề → remake (dừng ở DUYỆT 1)"); s.add_argument("link"); s.add_argument("--title"); s.add_argument("--yes", action="store_true", help="làm cả khi điểm ở mức cân nhắc"); s.add_argument("--force", action="store_true"); s.add_argument("--practice", action="store_true", help="truyện bài tập"); s.set_defaults(fn=cmd_go)
    s = sp.add_parser("discover", help="săn truyện MỚI ĐĂNG đã nổ trên Bilibili (chỉ dựa vào Bilibili) → data/discover/<ngày_giờ>.md; used | unuse <BV> (docs/DISCOVER.md)"); s.add_argument("action", nargs="?", default="run", choices=["run", "used", "unuse"]); s.add_argument("bv", nargs="?"); s.add_argument("--keywords", help="danh sách từ khóa, phân cách bằng dấu phẩy (mặc định discover.keywords)"); s.add_argument("--window-days", type=int, help="chỉ video đăng trong N ngày (3–5, mặc định discover.window_days)"); s.add_argument("--auto", type=int, default=0, help="chạy titi go cho N truyện điểm cao nhất (dừng ở DUYỆT 1)"); s.add_argument("--no-llm", action="store_true", help="bỏ gắn key/kiểm thể loại/đã kết/chữ ký bằng Claude (ghi 'chưa kiểm')"); s.add_argument("--vn", action="store_true", help="tham khảo bản Việt trên YouTube cho top 5 SAU khi xếp hạng (tốn hạn mức YouTube, không đổi điểm)"); s.add_argument("--no-yt", action="store_true", help=argparse.SUPPRESS); s.set_defaults(fn=cmd_discover)
    s = sp.add_parser("ingest", help="lấy truyện gốc từ link Bilibili hoặc file text"); s.add_argument("id"); s.add_argument("source"); s.set_defaults(fn=cmd_ingest)
    s = sp.add_parser("remake", help="chuyển thể (titi/adapt): cổng máy G0 → G1 → G2; chạy lại đi tiếp theo mã băm"); s.add_argument("id"); s.add_argument("--upto", choices=["G0", "G1", "G2"], default="G2"); s.add_argument("--scope", help="0..1 (vd. 0.68) hoặc ep1/ep2 — chỉ chuyển thể một phần"); s.add_argument("--practice", action="store_true", help="đánh dấu truyện bài tập"); s.add_argument("--from", dest="from_step", choices=["auto", "bible", "write", "qa"], default="auto", help="(remake cũ, khi chưa có titi/adapt)"); s.set_defaults(fn=cmd_remake)
    s = sp.add_parser("lint", help="kiểm tra kịch bản (không gọi LLM)"); s.add_argument("id"); s.set_defaults(fn=cmd_lint)
    s = sp.add_parser("kinship", help="cây gia phả + bảng xưng hô (bible.family) → family.md"); s.add_argument("id"); s.set_defaults(fn=cmd_kinship)
    s = sp.add_parser("approve", help="duyệt (plan: bảng Việt hóa có dòng cần duyệt, 1: kịch bản + chữ đóng băng, 2: thành phẩm) — chỉ ở terminal, gõ lại số truyện"); s.add_argument("id"); s.add_argument("gate", choices=["plan", "1", "2"]); s.add_argument("--note"); s.add_argument("--force", metavar="LÝ_DO", default=None, help="DUYỆT 2: chấp nhận QA kỹ thuật chưa đạt (ghi lý do); không bỏ qua được cổng nội dung"); s.set_defaults(fn=cmd_approve)
    s = sp.add_parser("proof", help="đóng gói bằng chứng (băm SHA-256) vào stories/<id>/proof và commit riêng"); s.add_argument("id"); s.add_argument("--no-commit", action="store_true"); s.set_defaults(fn=cmd_proof)
    s = sp.add_parser("voice", help="đọc giọng từng câu (VieNeu)"); s.add_argument("id"); s.add_argument("--flagged", action="store_true", help="chỉ đọc lại câu nghi lỗi"); s.set_defaults(fn=cmd_voice)
    s = sp.add_parser("audio", help="dựng timeline + trộn âm"); s.add_argument("id"); s.set_defaults(fn=cmd_audio)
    s = sp.add_parser("visual", help="dựng hình + ghép final.mp4"); s.add_argument("id"); s.set_defaults(fn=cmd_visual)
    s = sp.add_parser("shorts", help="cắt Shorts/TikTok"); s.add_argument("id"); s.set_defaults(fn=cmd_shorts)
    s = sp.add_parser("seo", help="đóng băng chữ (tiêu đề, từ khóa, mô tả ngắn, chữ thumbnail, nhãn, hashtag → upload/plan.json); có audio thì đóng gói (chương, srt, mốc QC → metadata)"); s.add_argument("id"); s.add_argument("--title", type=int, default=None, help="chọn phương án tiêu đề (0,1,2…); bỏ trống = điểm titi iq cao nhất"); s.set_defaults(fn=cmd_seo)
    s = sp.add_parser("hook", help="câu móc = dịch tiêu đề video nguồn, Việt hóa theo bảng của truyện; kiểm đọc là hiểu + không lộ kết (dùng cho tiêu đề và thumbnail)"); s.add_argument("id"); s.set_defaults(fn=cmd_hook)
    s = sp.add_parser("thumb", help="3 thumbnail mẫu kênh (giấy trái + câu móc tiêu đề, hình phải): A linh vật / B minh họa Z-Image / C đồ vật; kiểm claude -p đọc 168×94"); s.add_argument("id"); s.add_argument("--no-comfy", action="store_true", help="bỏ B/C"); s.add_argument("--no-llm", action="store_true", help="cắt cụm theo bảng, không kiểm đọc"); s.add_argument("--only", help="vd. A hoặc BC"); s.set_defaults(fn=cmd_thumb)
    s = sp.add_parser("qa", help="QA tổng + REVIEW.md"); s.add_argument("id"); s.set_defaults(fn=cmd_qa)
    s = sp.add_parser("run", help="chạy tiếp tới điểm duyệt kế tiếp"); s.add_argument("id"); s.add_argument("--no-comfy", action="store_true"); s.add_argument("--skip-check", action="store_true", help="bỏ kiểm tra trước khi chạy"); s.set_defaults(fn=cmd_run)
    s = sp.add_parser("status", help="trạng thái"); s.add_argument("id", nargs="?"); s.set_defaults(fn=cmd_status)
    s = sp.add_parser("tts-calibrate", help="đo âm tiết/phút của giọng dẫn"); s.add_argument("--text"); s.set_defaults(fn=cmd_tts)
    s = sp.add_parser("voices", help="giọng: list (preset VieNeu) | preview | clone --sample <f> --consent <f> (hoặc --ai-generated) | test (đoạn kiểm tra cố định + CER) — docs/VOICE.md"); s.add_argument("action", choices=["list", "preview", "clone", "test"]); s.add_argument("--slot", action="append", help="chỉ slot này (lặp được)"); s.add_argument("--emotion", action="append", help="chỉ cảm xúc này (lặp được)"); s.add_argument("--out"); s.add_argument("--sample", help="clone: file giọng mẫu"); s.add_argument("--consent", help="clone: file đồng ý của người có giọng (bắt buộc, trừ --ai-generated)"); s.add_argument("--ai-generated", action="store_true", help="clone: mẫu là giọng AI tổng hợp do chủ kênh cung cấp → không cần --consent"); s.add_argument("--owner", help="clone: người đồng ý (ghi manifest + LICENSES)"); s.add_argument("--name", help="clone/test: tên giọng (mặc định narrator)"); s.add_argument("--no-asr", action="store_true", help="clone: không lấy lời tham chiếu bằng Whisper"); s.set_defaults(fn=cmd_voices)
    s = sp.add_parser("sfx", help="thư viện âm: status | import <mã> <file…> | import-legacy <dir> | fetch <mã|all> | gen <mã> | review <mã> | accept <mã> 1,3 | reject <mã>"); s.add_argument("action", choices=["status", "import", "import-legacy", "fetch", "gen", "review", "accept", "reject"]); s.add_argument("code", nargs="?"); s.add_argument("files", nargs="*"); s.add_argument("--source"); s.add_argument("-n", type=int, default=8, help="fetch: số ứng viên mỗi mã (mặc định 8); gen: số bản sinh (mặc định 4)"); s.set_defaults(fn=cmd_sfx)
    s = sp.add_parser("doctor", help="kiểm tra cài đặt"); s.set_defaults(fn=cmd_doctor)
    s = sp.add_parser("iq", help="SEO kiểu vidIQ: keywords \"<từ khóa>\" | rivals [list] (đối thủ = channelId trong video top, chỉ báo cáo) | track <video|truyện> | audit | daily (docs/IQ.md)")
    s.add_argument("action", choices=["keywords", "rivals", "track", "audit", "daily"]); s.add_argument("args", nargs="*")
    s.add_argument("--limit", type=int, help="rivals/daily: chỉ N kênh đầu danh sách"); s.add_argument("--video", help="track: gắn video id cho truyện")
    s.add_argument("--offline", action="store_true", help="keywords: chỉ dùng cache gợi ý, không gọi mạng"); s.set_defaults(fn=cmd_iq)
    s = sp.add_parser("style", help="benchmark phong cách: bench (data/style/benchmark.json) | genres (config/genres/*.md) | pick <motif…> (docs/STYLE.md)")
    s.add_argument("action", choices=["bench", "genres", "pick"]); s.add_argument("args", nargs="*")
    s.add_argument("--reselect", action="store_true", help="bench: chọn lại danh sách video"); s.add_argument("--select-only", action="store_true", help="bench: chỉ chọn video + lấy phụ đề, không gọi LLM"); s.add_argument("--reanalyze", action="store_true", help="bench: gọi LLM lại cho video có cách tách câu đã đổi (mặc định dùng cache data/style/subs/*.analysis.json)")
    s.add_argument("--workers", type=int, default=3, help="bench: số video phân tích song song"); s.set_defaults(fn=cmd_style)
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
