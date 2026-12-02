"""Tiêu đề / câu móc — KỸ NĂNG TIÊU ĐỀ (docs/TITLE.md, chủ kênh 02/12/2026). Dùng chung cho tiêu đề
"{Câu Móc} | Ti Ti Audio Số {n} · Tập {k}" và chữ thumbnail.

`titi hook N` (sau G2, trước seo.plan): viết 5 ứng viên (một lượt model mạnh, đầu vào: tiêu đề nguồn đã nổ, dữ kiện móc, khuôn thắng
của thể loại từ data/title_kb.json) → LỌC bằng code (độ dài, khoảng phần móc của kho, từ khóa thể loại, không chữ/tên Trung, không tên
nhân vật, không dấu chấm phẩy) → ĐỌC LẠNH có đáp án (một lượt rẻ, code so với dữ kiện móc, ≥ 2/3 ý) → XẾP HẠNG MÙ trộn với tiêu đề thắng
thật cùng thể loại (một lượt rẻ) → chọn cao nhất, thứ hai làm A/B. Tập ≥ 2 cùng nguồn: chung tiêu đề tập 1, chỉ đổi nhãn tập.
→ upload/hooks.json.
"""
from __future__ import annotations

import json
import re
import time

from . import resilience
from .config import Config
from .project import Story
from .util import ROOT, TitiError, log, nfc, read_json, read_yaml, write_json


def _settings(cfg: Config) -> dict:
    return (read_yaml(ROOT / "config" / "thumb.yaml") or {}).get("hooks") or {}


def opening(st: Story, max_lines: int) -> str:
    """Phần mở đầu người nghe nghe thấy: từ đầu kịch bản qua hết BEAT thứ hai (hook + cảnh đầu)."""
    out, beats = [], 0
    for line in (st.p("script.txt").read_text(encoding="utf-8")).splitlines():
        if line.startswith("[BEAT:"):
            beats += 1
            if beats > 2:
                break
        m = re.match(r"^\[(?:DẪN|NAM|NỮ)[^\]]*\]\s*(.+)$", line)
        if m:
            out.append(m.group(1))
        if len(out) >= max_lines:
            break
    return "\n".join(out)


def source_title(st: Story) -> tuple[str, str]:
    """(tiêu đề gốc, tên kênh nguồn) — scout.json (ingest) → data/discover/used.json (theo id truyện)."""
    sc = read_json(st.p("scout.json"), default={}) or {}
    if sc.get("title"):
        return sc["title"], sc.get("owner") or sc.get("author") or ""
    used = read_json(ROOT / "data" / "discover" / "used.json", default={}) or {}
    for k, e in (used.get("stories") or {}).items():
        if (k == st.id or e.get("story") == st.id) and e.get("title"):
            return e["title"], e.get("author", "")
    raise TitiError("Không tìm thấy tiêu đề gốc của video nguồn (scout.json / data/discover/used.json) — chạy `titi ingest` lại")


def clean_source(title: str, owner: str, H: dict) -> str:
    """Bỏ nhãn không phải nội dung: 【…】, 合集, số tập, tên kênh, hashtag, ký hiệu (mẫu ở hooks.source_strip)."""
    t = nfc(title)
    if owner:
        t = t.replace(owner, " ")
    for pat in H.get("source_strip") or []:
        t = re.sub(pat, " ", t)
    return re.sub(r"\s+", " ", t).strip(" |｜/-_·•~～")


def loc_brief(st: Story) -> str:
    """Bảng Việt hóa rút gọn cho prompt: nhân vật (gốc → tên/vai Việt, giới, tuổi), quan hệ, công ty, thuật ngữ, tiền, bối cảnh."""
    loc = read_json(st.p("adapt", "localization.json"), default={}) or {}
    rel = read_json(st.p("adapt", "content_facts.json"), default={}) or {}
    return json.dumps({
        "người_kể": loc.get("narrator"), "bối_cảnh": loc.get("setting_city") or loc.get("region"),
        "nhân_vật": [{"gốc": p.get("src"), "việt": p.get("name"), "vai": p.get("role_short") or p.get("role_vn"), "giới": p.get("gender"),
                      "tuổi": p.get("age")} for p in loc.get("persons") or []][:10],
        "quan_hệ": rel.get("relations"), "công_ty": [{"gốc": c.get("src"), "việt": c.get("vn")} for c in loc.get("companies") or []],
        "thuật_ngữ": [{"gốc": x.get("src"), "việt": x.get("vn")} for x in loc.get("terms") or []][:30],
        "tiền": [{"gốc": m.get("cny") or m.get("src"), "việt": m.get("words") or m.get("vn")} for m in loc.get("money") or []][:12],
        "motif": loc.get("motifs")}, ensure_ascii=False)[:7000]


def _fill(tpl: str, **kw) -> str:
    for k, v in kw.items():
        tpl = tpl.replace("{{" + k + "}}", str(v))
    return tpl


def _prompt(name: str) -> str:
    return (ROOT / "prompts" / f"{name}.md").read_text(encoding="utf-8")


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", nfc(str(text))).strip(" .\"'“”")


def _cn_block() -> list[str]:
    G = (read_yaml(ROOT / "config" / "vn_guard.yaml") or {}).get("cn_traces") or {}
    return [nfc(x).lower() for x in G.get("block") or []]


def filter_problems(text: str, *, title_len: int, max_chars: int, lo: int, hi: int, keywords: list[str], names: list[str],
                    role_terms: dict | None = None) -> list[str]:
    """Lọc bằng code (docs/TITLE.md §4). Rỗng = đạt."""
    low = nfc(text).lower()
    out = []
    if role_terms is not None:     # "nữ + chức danh" kiểu dịch Trung: chỉ nhận cách gọi có trong kho tiêu đề ngách
        bad = [m.group(0) for m in re.finditer(r"(?<!\w)nữ \w+", low) if m.group(0) not in role_terms]
        if bad:
            out.append(f"cách gọi vai kiểu dịch không có trong kho: {', '.join(bad)} (→ sếp nữ / bà sếp / chị sếp…)")
    if title_len > max_chars:
        out.append(f"cả tiêu đề {title_len} > {max_chars} ký tự")
    if not lo <= len(text) <= hi:
        out.append(f"phần móc {len(text)} ký tự ngoài khoảng {lo}–{hi} của kho")
    if keywords and not any(re.search(rf"(?<!\w){re.escape(w)}(?!\w)", low) for w in keywords):
        out.append("không có từ khóa thể loại của gói")
    if re.search(r"[㐀-鿿]", text) or [w for w in _cn_block() if re.search(rf"(?<!\w){re.escape(w)}(?!\w)", low)]:
        out.append("còn chữ / dấu vết Trung")
    hit = [n for n in names if re.search(rf"(?<!\w){re.escape(nfc(n).lower())}(?!\w)", low)]
    if hit:
        out.append(f"có tên nhân vật: {', '.join(hit)}")
    if ";" in text:
        out.append("có dấu chấm phẩy")
    return out


def _content_words(s: str) -> set[str]:
    from .iq.common import STOP, fold_words
    return {w for w in fold_words(s) if len(w) > 1 and w not in STOP}


def cold_match(fact: str, answer: str, need_ratio: float) -> bool:
    """Một ý đúng khi ≥ need_ratio từ nội dung của dữ kiện móc có trong câu trả lời (bỏ dấu, bỏ từ dừng)."""
    F = _content_words(fact)
    if not F:
        return False
    return len(F & _content_words(answer)) / len(F) >= need_ratio


def _names(loc: dict) -> list[str]:
    out = set()
    for p in loc.get("persons") or []:
        if p.get("name"):
            out.add(p["name"])
        if p.get("given") and len(nfc(p["given"])) > 2:
            out.add(p["given"])
    return sorted(out, key=len, reverse=True)


def series_first(cfg: Config, st: Story) -> Story | None:
    """Tập 1 của cùng nguồn (cùng video Bilibili trong scout.json, Story.episode.n == 1) — các tập chung tiêu đề."""
    me = read_json(st.p("scout.json"), default={}) or {}
    key = me.get("bvid") or me.get("title")
    if not key:
        return None
    for d in sorted(st.dir.parent.iterdir()):
        if d == st.dir or not (d / "state.json").exists() or not (d / "scout.json").exists():
            continue
        sc = read_json(d / "scout.json", default={}) or {}
        if (sc.get("bvid") or sc.get("title")) != key:
            continue
        o = Story(cfg, str(d))
        if int(o.episode.get("n") or 0) == 1 and bool(o.practice) == bool(st.practice):
            return o
    return None


def _save(st: Story, out: dict) -> dict:
    st.p("upload").mkdir(exist_ok=True)
    write_json(st.p("upload", "hooks.json"), out)
    return out


def propose(cfg: Config, st: Story) -> dict:
    """docs/TITLE.md: viết 5 ứng viên (một lượt) → lọc bằng code → đọc lạnh có đáp án (một lượt rẻ) → xếp hạng mù trộn với tiêu đề
    thắng thật (một lượt rẻ) → chọn cao nhất, thứ hai làm A/B. Tập ≥ 2 cùng nguồn: chung tiêu đề tập 1, chỉ đổi nhãn tập."""
    import random

    from .adapt.common import Ctx, text_sha
    from .iq import title_kb as KB
    from .seo import full_title, title_label
    label = title_label(cfg, st)
    max_chars = int(cfg.channel["title"]["max_chars"])
    if int(st.episode.get("n") or 1) > 1:
        first = series_first(cfg, st)
        src = (read_json(first.p("upload", "hooks.json"), default={}) or {}) if first else {}
        if not src.get("chosen"):
            raise TitiError(f"Tập {st.episode['n']}: chưa có tiêu đề của tập 1 cùng nguồn — chạy `titi hook` cho tập 1 trước")
        order = [src["chosen"]] + [c["text"] for c in src.get("ranked") or [] if c["text"] != src["chosen"]]
        text = next((t for t in order if len(full_title(cfg, t, label)) <= max_chars), src["chosen"])
        out = {**src, "text": text, "chosen": text, "title": full_title(cfg, text, label), "shared_from": first.id, "calls": []}
        log(f"✔ tiêu đề (chung với tập 1 {first.id}): {out['title']}")
        return _save(st, out)
    T = KB.tcfg()
    H = _settings(cfg)
    kb = KB.load()
    locj = read_json(st.p("adapt", "localization.json"), default={}) or {}
    genre = (locj.get("genre") or {}).get("genre")
    G = KB.for_genre(kb, genre)
    room = max_chars - len(full_title(cfg, "", label)) - 1
    lo, hi = [int(x) for x in G.get("hook_len") or [30, room]]
    hi = min(hi, room)
    kws = list(G.get("keywords") or [])
    ctx = Ctx(cfg, st, practice=st.practice)
    t0 = time.time()
    raw, owner = source_title(st)
    src = clean_source(raw, owner, H)
    log(f"  tiêu đề nguồn: {src}")
    log(f"  kho: thể loại {G.get('name', genre)} · móc {lo}–{hi} ký tự · từ khóa {', '.join(kws[:8])}")
    W = T.get("write") or {}
    n = int(W.get("candidates", 5))
    role_terms = kb.get("role_terms") or {}
    pats = "\n".join(f"- {w['pattern']} (lift ×{w['median_lift']}, {w['n']} video, trọng số {w.get('weight', 1)}): "
                     + " | ".join(w["examples"]) for w in (G.get("patterns") or [])[:6]) or "(chưa có dữ liệu)"

    fw = int((T.get("cold") or {}).get("fact_words", 10))

    first_person = "thứ nhất" in str(locj.get("pov") or "")

    def val_write(d):
        f = d.get("facts") or {}
        assert [x for x in d.get("source_ideas") or [] if str(x).strip()], "thiếu source_ideas (các ý móc của tiêu đề nguồn)"
        assert all(str(f.get(k) or "").strip() for k in ("ai", "chuyen_gi", "cu_lat")), "facts thiếu ai/chuyen_gi/cu_lat"
        if first_person:   # ngôi thứ nhất: "ai" = quan hệ giữa "tôi" và vai đối diện (không nghề/giới của người kể)
            a = nfc(str(f["ai"])).lower()
            assert a.startswith("tôi") and " và " in a, "facts.ai phải là quan hệ «tôi và <vai đối diện>»"
        long_ = [k for k in ("ai", "chuyen_gi", "cu_lat") if len(str(f[k]).split()) > fw]
        assert not long_, f"dữ kiện móc {long_} dài quá {fw} chữ — viết ngắn như người lạ nói lại (đáp án đọc lạnh)"
        assert len([c for c in d.get("candidates") or [] if str(c.get("text") or "").strip()]) == n, f"cần đúng {n} ứng viên"
    d = ctx.llm(_fill(_prompt("title_write"), CHANNEL=cfg.channel["name"], SOURCE=src, LOC=loc_brief(st),
                      OPENING=opening(st, int(W.get("opening_lines", 40))), GENRE=G.get("name", genre or "—"), KEYWORDS=", ".join(kws),
                      PATTERNS=pats, LEN_LO=lo, LEN_HI=hi, N=n, FACT_WORDS=fw,
                      ROLE_TERMS=", ".join(list(role_terms)[:25]) or "(chưa có)",
                      AI_RULE=('quan hệ giữa "tôi" và vai đối diện, dạng "tôi và <vai>" (vd. "tôi và người mình thầm thương", '
                               '"tôi và mẹ chồng") — KHÔNG nêu nghề hay giới tính của người kể') if first_person else
                      "nhân vật chính và vai đối diện, nêu QUAN HỆ (vd. \"con dâu và mẹ chồng\")"),
                role=W.get("model_role", "write"), step="hook.write", as_json=True, validate=val_write)
    facts = {k: str(v) for k, v in (d.get("facts") or {}).items()}
    names = _names(locj)
    cands = []
    for i, c in enumerate(d["candidates"], 1):
        text = _clean(c["text"]).rstrip(",")
        tl = len(full_title(cfg, text, label))
        probs = filter_problems(text, title_len=tl, max_chars=max_chars, lo=lo, hi=hi, keywords=kws, names=names, role_terms=role_terms)
        cands.append({"id": f"c{i}", "text": text, "pattern": c.get("pattern"), "len": len(text), "title_len": tl,
                      "patterns_code": KB.features(text, KB.packs())["patterns"], "filter": probs, "passed": not probs})
        log(f"  ứng viên {i} ({len(text)} ký tự): {text} → " + ("qua lọc" if not probs else "LOẠI: " + "; ".join(probs)))
    ideas = [str(x).strip() for x in d.get("source_ideas") or [] if str(x).strip()]
    # giữ ý gốc (LỖI CHẶN): ứng viên phải là cách diễn đạt khác của tiêu đề nguồn — đủ ý móc, không thêm móc mới
    pre = [c for c in cands if c["passed"]]
    Ck = T.get("keep") or {}

    def val_keep(x):
        got = {str(r.get("id")) for r in x.get("results") or []}
        assert {c["id"] for c in pre} <= got, "thiếu kết quả cho một số id"
    keep = resilience.optional("hook.keep (giữ ý gốc)", lambda: ctx.llm(
        _fill(_prompt("title_keep"), SOURCE=src, IDEAS="\n".join(f"- {x}" for x in ideas),
              TITLES="\n".join(f"{c['id']} · {c['text']}" for c in pre)),
        role="judge", model=Ck.get("model"), step="hook.keep", as_json=True, validate=val_keep)) if pre else None
    kr = {str(r.get("id")): r for r in (keep or {}).get("results") or []}
    for c in pre:
        r = kr.get(c["id"])
        if r is None:
            continue
        c["keep"] = {"keeps": bool(r.get("keeps")), "missing": r.get("missing") or [], "added": r.get("added") or []}
        miss, add = [x for x in c["keep"]["missing"] if str(x).strip()], [x for x in c["keep"]["added"] if str(x).strip()]
        if not c["keep"]["keeps"] or miss or add:
            c["filter"].append("lệch ý gốc" + (f" — thiếu: {'; '.join(miss)}" if miss else "") + (f" — thêm: {'; '.join(add)}" if add else ""))
            c["passed"] = False
        log(f"  giữ ý gốc {c['id']}: " + ("ĐẠT" if c["passed"] else "LOẠI — " + c["filter"][-1]))
    passed = [c for c in cands if c["passed"]]
    if not passed:
        raise TitiError("Không ứng viên tiêu đề nào qua lọc: " + " | ".join(f"{c['id']}: {'; '.join(c['filter'])}" for c in cands))
    # a. đọc lạnh có đáp án (model rẻ, không biết truyện)
    Cc = T.get("cold") or {}

    def val_cold(x):
        got = {str(a.get("id")) for a in x.get("answers") or []}
        assert {c["id"] for c in passed} <= got, "thiếu câu trả lời cho một số id"
    cold = resilience.optional("hook.cold (đọc lạnh)", lambda: ctx.llm(
        _fill(_prompt("title_cold"), TITLES="\n".join(f"{c['id']} · {c['text']}" for c in passed)),
        role="judge", model=Cc.get("model"), step="hook.cold", as_json=True, validate=val_cold))
    by_ans = {str(a.get("id")): a for a in (cold or {}).get("answers") or []}
    for c in passed:
        a = by_ans.get(c["id"]) or {}
        hits = {k: cold_match(facts.get(k, ""), str(a.get(k) or ""), float(Cc.get("match", 0.34))) for k in ("ai", "chuyen_gi", "cu_lat")}
        c["cold"] = {"answer": {k: a.get(k) for k in ("ai", "chuyen_gi", "cu_lat")}, "hits": hits, "score": sum(hits.values()),
                     "ok": sum(hits.values()) >= int(Cc.get("need", 2))}
        log(f"  đọc lạnh {c['id']}: {c['cold']['score']}/3 {'ĐẠT' if c['cold']['ok'] else 'trượt'} — ai «{a.get('ai')}» · "
            f"chuyện «{a.get('chuyen_gi')}» · cú lật «{a.get('cu_lat')}»")
    warns = []
    good = [c for c in passed if c["cold"]["ok"]]
    if cold is None:
        warns.append("chưa đọc lạnh được (model lỗi mãi) — xếp hạng trên các ứng viên qua lọc")
        good = passed
    elif not good:
        warns.append("không ứng viên nào qua đọc lạnh — xếp hạng trên các ứng viên qua lọc")
        good = passed
    # b. xếp hạng mù: trộn với tiêu đề thắng thật cùng thể loại
    wins = [{"id": f"w{i}", "text": w["hook"], "real": True} for i, w in enumerate((G.get("winners") or [])[: int((T.get("kb") or {}).get("winners", 10))], 1)]
    pool = [{"id": c["id"], "text": c["text"]} for c in good] + wins
    rng = random.Random(text_sha(st.id + "rank"))
    rng.shuffle(pool)
    alias = {f"t{i}": x["id"] for i, x in enumerate(pool, 1)}       # id mù: model không biết câu nào của kênh
    Cr = T.get("rank") or {}

    def val_rank(x):
        assert set(alias) <= {str(i) for i in x.get("order") or []}, "order thiếu id"
    rk = resilience.optional("hook.rank (xếp hạng mù)", lambda: ctx.llm(
        _fill(_prompt("title_rank"), GENRE=G.get("name", genre or "—"),
              TITLES="\n".join(f"{k} · {x['text']}" for k, x in zip(alias, pool))),
        role="judge", model=Cr.get("model"), step="hook.rank", as_json=True, validate=val_rank))
    if rk:
        full_order = [alias[str(i)] for i in rk["order"] if str(i) in alias]
    else:
        warns.append("chưa xếp hạng mù được — giữ thứ tự ứng viên")
        full_order = [c["id"] for c in good]
    pos = {cid: k + 1 for k, cid in enumerate(full_order)}
    ranked = sorted(good, key=lambda c: pos.get(c["id"], 999))
    for c in cands:
        c["rank_overall"] = pos.get(c["id"])
    chosen, ab = ranked[0], (ranked[1] if len(ranked) > 1 else None)
    thumb_alts = [c["text"] for c in ranked[1:] if c["len"] < chosen["len"]]
    for w in warns:
        log(f"  ⚠ {w}")
        resilience.note("bỏ kiểm", f"tiêu đề: {w}")
    calls = [c for c in ctx.calls() if str(c.get("step", "")).startswith("hook.")]
    if keep is None and pre:
        warns.append("chưa kiểm được giữ ý gốc (model lỗi mãi)")
    out = {"source_title": raw, "source_owner": owner, "clean": src, "source_ideas": ideas, "genre": genre, "kb": {"built": kb.get("built"), "hook_len": [lo, hi],
           "keywords": kws}, "facts": facts, "candidates": cands, "rank_order": full_order,
           "winners_in_rank": [{"id": w["id"], "text": w["text"], "rank": pos.get(w["id"])} for w in wins],
           "ranked": [{"id": c["id"], "text": c["text"]} for c in ranked], "text": chosen["text"], "chosen": chosen["text"],
           "chosen_id": chosen["id"], "pattern": chosen["patterns_code"], "ab": ab["text"] if ab else None,
           "title": full_title(cfg, chosen["text"], label), "thumb_alts": thumb_alts, "warnings": warns,
           "seconds": round(time.time() - t0, 1), "calls": calls[-6:]}
    log(f"✔ tiêu đề: {out['title']} ({len(out['title'])} ký tự) · A/B: {out['ab'] or '—'} · {out['seconds']}s")
    return _save(st, out)


def chosen(st: Story) -> str | None:
    return (read_json(st.p("upload", "hooks.json"), default={}) or {}).get("chosen")
