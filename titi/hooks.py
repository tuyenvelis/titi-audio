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


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", nfc(str(text))).strip(" .\"'“”")


def filter_problems(text: str, *, title_len: int, max_chars: int, lo: int, hi: int, keywords: list[str], names: list[str],
                    role_terms: dict | None = None) -> list[str]:
    """Lọc bằng code (docs/TITLE.md §4). Rỗng = đạt."""
    from .adapt.common import HAN
    from .adapt.hard import cn_traces
    from .iq.title_kb import has_word, role_calques
    out = []
    if role_terms:                 # "nữ + chức danh" kiểu dịch Trung: chỉ nhận cách gọi có trong kho tiêu đề ngách (kho rỗng → bỏ qua)
        bad = [t for t in role_calques(text) if t not in role_terms]
        if bad:
            out.append(f"cách gọi vai kiểu dịch không có trong kho: {', '.join(bad)} (→ sếp nữ / bà sếp / chị sếp…)")
    if title_len > max_chars:
        out.append(f"cả tiêu đề {title_len} > {max_chars} ký tự")
    if not lo <= len(text) <= hi:
        out.append(f"phần móc {len(text)} ký tự ngoài khoảng {lo}–{hi} của kho")
    if keywords and not any(has_word(text, w) for w in keywords):
        out.append("không có từ khóa thể loại của gói")
    if HAN.search(text) or [f for f in cn_traces([(0, text)]) if f["severity"] == "chặn"]:
        out.append("còn chữ / dấu vết Trung")
    hit = [n for n in names if has_word(text, n)]
    if hit:
        out.append(f"có tên nhân vật: {', '.join(hit)}")
    if ";" in text:
        out.append("có dấu chấm phẩy")
    return out


def cue_hit(text: str, group: list[str]) -> bool:
    """Chuỗi có ít nhất một cụm (đồng nghĩa) của nhóm — so khớp CÓ DẤU theo ranh giới từ."""
    from .iq.title_kb import has_word
    return any(has_word(text, c) for c in group if str(c).strip())


def idea_in(text: str, idea: dict) -> bool:
    """Ý móc có trong chuỗi khi MỖI nhóm cụm nhận diện của ý có ít nhất một cụm."""
    groups = [g for g in idea.get("cues") or [] if g]
    return bool(groups) and all(cue_hit(text, g) for g in groups)


def keep_problems(text: str, ideas: list[dict]) -> list[str]:
    """Giữ ý gốc (code, LỖI CHẶN): mọi ý LÕI của tiêu đề nguồn phải có; ý phụ được bỏ."""
    miss = [i["text"] for i in ideas if i.get("rank") == "lõi" and not idea_in(text, i)]
    return [f"thiếu ý lõi: {'; '.join(miss)}"] if miss else []


def cold_hits(answer: dict, ideas: list[dict], opposite: dict) -> dict:
    """Đọc lạnh do CODE chấm: ý "ai" đạt khi câu trả lời nêu đúng vai đối diện (cụm nhận diện). Mỗi ý LÕI chấm trên TOÀN BỘ câu
    trả lời "chuyện gì" + "cú lật" (người đọc chia ô thế nào cũng được), vẫn phải chứa đủ cụm nhận diện; nhóm cụm của vai đối diện
    đã chấm ở ý "ai" thì không bắt lặp lại. Ô "chuyện gì" / "cú lật" đạt khi mọi ý lõi thuộc ô đó có; ô không có ý lõi thì không chấm."""
    out = {"ai": cue_hit(str(answer.get("ai") or ""), opposite.get("cues") or [])}
    whole = f"{answer.get('chuyen_gi') or ''} · {answer.get('cu_lat') or ''}"
    opp = {nfc(c).lower() for c in opposite.get("cues") or []}
    for slot in ("chuyen_gi", "cu_lat"):
        its = [i for i in ideas if i.get("rank") == "lõi" and i.get("slot") == slot]
        if its:
            out[slot] = all(idea_in(whole, {**i, "cues": [g for g in i.get("cues") or [] if not opp & {nfc(c).lower() for c in g}]
                                                or i.get("cues")}) for i in its)
    return out


def answer_key(ideas: list[dict], opposite: dict, first_person: bool) -> dict:
    """Đáp án đọc lạnh ghép bằng CODE từ ý móc (để báo cáo)."""
    return {"ai": (f"tôi và {opposite.get('text', '')}" if first_person else f"nhân vật chính và {opposite.get('text', '')}"),
            **{slot: "; ".join(i["text"] for i in ideas if i.get("rank") == "lõi" and i.get("slot") == slot) for slot in ("chuyen_gi", "cu_lat")}}


def address_problems(text: str, archaic: list[str], era: str, compounds: list[str] | None = None) -> list[str]:
    """Cách gọi hợp bối cảnh: truyện hiện đại không dùng cách gọi cổ (title.yaml → address.archaic). Từ ghép không phải cách gọi
    (address.not_address: "thần y", "y tá"…) bỏ ra trước khi so."""
    from .iq.title_kb import has_word
    if "cổ" in nfc(era).lower():
        return []
    low = nfc(text).lower()
    for c in sorted(compounds or [], key=len, reverse=True):
        low = re.sub(rf"(?<!\w){re.escape(nfc(c).lower())}(?!\w)", " ", low)
    bad = [w for w in archaic if has_word(low, w)]
    return [f"cách gọi cổ trong truyện hiện đại: {', '.join(bad)}"] if bad else []


def kw_position_problems(text: str, keywords: list[str], best: str | None, genre_word: str | None = None) -> list[str]:
    """Nguồn có từ khóa thể loại → bắt buộc có, đặt ở vị trí lift cao nhất của kho (đầu / giữa / cuối). Vị trí đo theo ĐÚNG từ thể
    loại của nguồn (genre_word, vd 大女主 → "nữ cường") khi có; không có thì theo từ khóa gói."""
    from .iq.title_kb import keyword_position
    pos = keyword_position(text, [genre_word] if genre_word else keywords)
    if pos == "không":
        return ["nguồn có từ khóa thể loại nhưng ứng viên bỏ mất"]
    return [f"từ khóa thể loại ở {pos}, kho: lift cao nhất ở {best}"] if best and pos != best else []


def _names(loc: dict) -> list[str]:
    out = set()
    for p in loc.get("persons") or []:
        if p.get("name"):
            out.add(p["name"])
        if p.get("given") and len(nfc(p["given"])) > 2:
            out.add(p["given"])
    return sorted(out, key=len, reverse=True)


def series_all(cfg: Config, st: Story) -> list[Story]:
    """Mọi tập của cùng nguồn (cùng video Bilibili trong scout.json), kể cả truyện này."""
    me = read_json(st.p("scout.json"), default={}) or {}
    key = me.get("bvid") or me.get("title")
    out = [st]
    if not key:
        return out
    for d in sorted(st.dir.parent.iterdir()):
        if d == st.dir or not (d / "state.json").exists() or not (d / "scout.json").exists():
            continue
        sc = read_json(d / "scout.json", default={}) or {}
        if (sc.get("bvid") or sc.get("title")) == key:
            o = Story(cfg, str(d))
            if o.episode and bool(o.practice) == bool(st.practice):
                out.append(o)
    return out


TITLE_DEPENDENT = ("seo_plan", "seo_pack", "visual", "shorts", "thumb", "qa", "gate2")


def fail_series(cfg: Config, st: Story, why: str) -> list[str]:
    """Bước tiêu đề lỗi: MỌI tập cùng nguồn không được dùng lại tiêu đề cũ — ghi hooks.json lỗi (không còn `chosen`) và đánh dấu
    các bước phụ thuộc tiêu đề (đóng băng chữ, SEO, hình, Shorts, thumbnail, QA, duyệt 2) phải làm lại. Trả danh sách id đã dừng."""
    done = []
    for o in series_all(cfg, st):
        _save(o, {"failed": why, "chosen": None, "at": time.strftime("%Y-%m-%d %H:%M:%S")})
        for s in TITLE_DEPENDENT:
            if (o.state.get("steps") or {}).get(s, {}).get("status") == "done":
                o.state["steps"][s]["status"] = "stale"
        o.save()
        done.append(o.id)
    return done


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


def _judge(ctx, *, prompt: str, step: str, label: str, model: str | None, key: str, ids, **kv) -> dict | None:
    """Một lượt chấm rẻ (giữ ý gốc / đọc lạnh / xếp hạng): JSON có danh sách `key` phủ đủ `ids` (trường "id"; với "order" là chính
    phần tử). Lỗi mãi → None (bỏ kiểm, ghi cảnh báo). Trả {id: dòng}."""
    from .adapt.common import tpl
    need = {str(i) for i in ids}

    def val(x):
        got = {str(r if key == "order" else r.get("id")) for r in x.get(key) or []}
        assert need <= got, f"{key} thiếu id {sorted(need - got)}"
    res = resilience.optional(label, lambda: ctx.llm(tpl(prompt, **kv), role="judge", model=model, step=step, as_json=True, validate=val))
    if res is None:
        return None
    rows = res.get(key) or []
    return {str(r): k for k, r in enumerate(rows)} if key == "order" else {str(r.get("id")): r for r in rows}


def pick_packages(ranked: list[dict], directions: list[str], n: int = 3) -> tuple[list[dict], list[str]]:
    """Gói A/B theo HƯỚNG (docs/TITLE.md §7): mỗi hướng lấy ứng viên tốt nhất của hướng đó (`ranked` = đã qua lọc + đọc lạnh, đã
    xếp hạng). Hướng không có ứng viên đạt → lấy ứng viên đạt tiếp theo (hạng cao nhất còn lại) của hướng khác, ghi rõ. Gói xếp
    theo hạng: gói 1 = hạng cao nhất (mặc định). Trả (gói, ghi chú)."""
    out, notes = [], []
    for d in directions[:n]:
        c = next((c for c in ranked if c.get("direction") == d), None)
        if c:
            out.append({**c, "package_direction": d})
    for d in [d for d in directions[:n] if d not in {c["package_direction"] for c in out}]:
        used = {x["id"] for x in out}
        c = next((c for c in ranked if c["id"] not in used), None)
        if c:
            out.append({**c, "package_direction": d, "substitute": True})
            notes.append(f"hướng {d} không có ứng viên đạt — thay bằng ứng viên đạt tiếp theo {c['id']} (hướng {c.get('direction')})")
        else:
            notes.append(f"hướng {d} không có ứng viên đạt và không còn ứng viên thay")
    rank = {c["id"]: k for k, c in enumerate(ranked)}
    return sorted(out, key=lambda c: rank.get(c["id"], 999)), notes


def _save(st: Story, out: dict) -> dict:
    st.p("upload").mkdir(exist_ok=True)
    write_json(st.p("upload", "hooks.json"), out)
    return out


def propose(cfg: Config, st: Story) -> dict:
    """Tiêu đề lỗi → dừng mọi tập cùng nguồn (không dùng lại tiêu đề cũ), báo ngay, rồi ném lỗi lên."""
    try:
        return _propose(cfg, st)
    except Exception as e:  # noqa: BLE001
        if int(st.episode.get("n") or 1) == 1:
            ids = fail_series(cfg, st, str(e)[:300])
            log(f"✘ tiêu đề lỗi: {str(e)[:200]}")
            log(f"  → dừng các bước phụ thuộc tiêu đề (SEO, thumbnail, video) của: {', '.join(ids)}")
        raise


def _propose(cfg: Config, st: Story) -> dict:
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
            why = f" (tập 1 lỗi: {src['failed']})" if src.get("failed") else ""
            raise TitiError(f"Tập {st.episode['n']}: chưa có tiêu đề của tập 1 cùng nguồn{why} — chạy `titi hook` cho tập 1 trước")
        order = [src["chosen"]] + [c["text"] for c in src.get("ranked") or [] if c["text"] != src["chosen"]]
        text = next((t for t in order if len(full_title(cfg, t, label)) <= max_chars), src["chosen"])
        thumb_alts = []
        out = {**src, "text": text, "chosen": text, "title": full_title(cfg, text, label), "thumb_alts": thumb_alts,
               "shared_from": first.id, "calls": []}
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
    from .thumb import hook_capacity
    cap = hook_capacity(cfg, st, [w["hook"] for w in (G.get("winners") or [])[:10] if w.get("hook")])
    if cap and cap < hi:        # khối chữ thumbnail chứa ít hơn khoảng của kho → co khoảng theo tỉ lệ (mọi gói A/B phải có thumbnail)
        lo, hi = round(lo * cap / hi), cap
        log(f"  khối chữ thumbnail chứa ~{cap} ký tự → khoảng phần móc {lo}–{hi}")
    hi = min(hi, room)
    kws = list(G.get("keywords") or [])
    ctx = Ctx(cfg, st, practice=st.practice, group="hook")
    t0 = time.time()
    raw, owner = source_title(st)
    src = clean_source(raw, owner, H)
    log(f"  tiêu đề nguồn: {src}")
    log(f"  kho: thể loại {G.get('name', genre)} · móc {lo}–{hi} ký tự · từ khóa {', '.join(kws[:8])}")
    W = T.get("write") or {}
    n = int(W.get("candidates", 5))
    role_terms = kb.get("role_terms") or {}
    dnames = list((T.get("directions") or {}).get("names") or ["su_viec", "cam_xuc", "cau_hoi_dao_nguoc"])
    dlift = "; ".join(f"{k} ×{v['median_lift']} ({v['n']} video" + (f", trọng số A/B ×{v['weight']}" if v.get("weight", 1) != 1 else "") + ")"
                      for k, v in (G.get("directions") or {}).items() if v.get("n")) or "(chưa có dữ liệu)"
    pats = "\n".join(f"- {w['pattern']} (lift ×{w['median_lift']}, {w['n']} video, trọng số {w.get('weight', 1)}): "
                     + " | ".join(w["examples"]) for w in (G.get("patterns") or [])[:6]) or "(chưa có dữ liệu)"

    first_person = "thứ nhất" in str(locj.get("pov") or "")
    era = str(locj.get("era") or "Việt Nam hiện đại")
    A = T.get("address") or {}
    best_pos = KB.best_keyword_position(kb)

    def val_write(d):
        ideas_ = d.get("ideas") or []
        assert ideas_, "thiếu ideas (ý móc của tiêu đề nguồn)"
        core = [i for i in ideas_ if i.get("rank") == "lõi"]
        assert core, "phải có ít nhất một ý lõi"
        for i in ideas_:
            assert i.get("rank") in ("lõi", "phụ"), f"rank phải lõi|phụ: {i.get('text')}"
            g = i.get("cues") or []
            assert g and all(isinstance(x, list) and [c for c in x if str(c).strip()] for x in g), f"ý «{i.get('text')}» thiếu nhóm cụm nhận diện"
        for i in core:
            assert i.get("slot") in ("chuyen_gi", "cu_lat"), f"ý lõi «{i.get('text')}» phải có slot chuyen_gi|cu_lat"
        assert [c for c in (d.get("opposite") or {}).get("cues") or [] if str(c).strip()], "thiếu opposite.cues (vai đối diện)"
        cs = [c for c in d.get("candidates") or [] if str(c.get("text") or "").strip()]
        assert len(cs) == n, f"cần đúng {n} ứng viên"
        bad = [c.get("direction") for c in cs if c.get("direction") not in dnames]
        assert not bad, f"direction phải là một trong {dnames}: {bad}"
        miss = [x for x in dnames if x not in {c["direction"] for c in cs}]
        assert not miss, f"mỗi hướng cần ít nhất một ứng viên — thiếu {miss}"
        if kws:                    # luật lọc §4 "từ khóa thể loại của gói" — bắt ngay trong lượt (model sửa), không đợi lọc loại cả lô
            from .iq.title_kb import has_word
            nokw = [i + 1 for i, c in enumerate(cs) if not any(has_word(str(c["text"]), w) for w in kws)]
            assert not nokw, (f"ứng viên {nokw} thiếu từ khóa của gói ({', '.join(kws[:10])}) — chữ thể loại của nguồn không thay "
                              "được từ khóa gói")
    from .adapt.common import tpl
    d = ctx.llm(tpl("title_write", CHANNEL=cfg.channel["name"], SOURCE=src, LOC=loc_brief(st),
                      OPENING=opening(st, int(W.get("opening_lines", 40))), GENRE=G.get("name", genre or "—"), KEYWORDS=", ".join(kws),
                      PATTERNS=pats, LEN_LO=lo, LEN_HI=hi, N=n, ERA=era, KW_POS=best_pos or "đầu", DIRECTION_LIFT=dlift,
                      ROLE_TERMS=", ".join(list(role_terms)[:25]) or "(chưa có)",
                      ADDRESS_RULE=f"không dùng cách gọi cổ ({', '.join(A.get('archaic') or [])}); dùng {A.get('modern_hint', 'cô ấy, anh ta')}",
                      AI_RULE=('Truyện kể ngôi thứ nhất: người kể là "tôi" — không nêu nghề hay giới tính người kể; đáp án ý "ai" sẽ là '
                               '"tôi và <vai đối diện>".') if first_person else "Đáp án ý \"ai\" sẽ là \"nhân vật chính và <vai đối diện>\"."),
                role=W.get("model_role", "write"), step="hook.write", as_json=True, validate=val_write)
    ideas = [{"text": str(i.get("text") or "").strip(), "rank": i.get("rank"), "slot": i.get("slot") or "khac",
              "cues": [[nfc(str(c)).lower().strip() for c in g if str(c).strip()] for g in i.get("cues") or []]} for i in d["ideas"]]
    opposite = {"text": str((d.get("opposite") or {}).get("text") or "").strip(),
                "cues": [nfc(str(c)).lower().strip() for c in (d.get("opposite") or {}).get("cues") or [] if str(c).strip()]}
    genre_src = bool(d.get("genre_in_source"))
    facts = answer_key(ideas, opposite, first_person)
    for i in ideas:
        log(f"  ý móc [{i['rank']}{'/' + i['slot'] if i['rank'] == 'lõi' else ''}]: {i['text']} — nhận diện: "
            + " + ".join("/".join(g) for g in i["cues"]))
    log(f"  vai đối diện: {opposite['text']} ({'/'.join(opposite['cues'])}) · nguồn có từ khóa thể loại: {'có' if genre_src else 'không'}")
    names = _names(locj)
    gword = nfc(str(d.get("genre_word") or "")).strip().lower() or None
    from .thumb import fit_problem as thumb_fit
    P = KB.packs()
    cands = []
    for i, c in enumerate(d["candidates"], 1):
        text = _clean(c["text"]).rstrip(",")
        tl = len(full_title(cfg, text, label))
        probs = filter_problems(text, title_len=tl, max_chars=max_chars, lo=lo, hi=hi, keywords=kws, names=names, role_terms=role_terms)
        probs += address_problems(text, A.get("archaic") or [], era, A.get("not_address") or [])
        if genre_src:
            probs += kw_position_problems(text, kws, best_pos, gword)
        probs += keep_problems(text, ideas)              # giữ ý gốc: LỖI CHẶN, do code
        fp = thumb_fit(cfg, st, text)                    # mọi gói A/B phải dựng được thumbnail (chữ = câu móc của chính tiêu đề)
        probs += [fp] if fp else []
        cands.append({"id": f"c{i}", "text": text, "pattern": c.get("pattern"), "direction": c.get("direction"),
                      "direction_code": KB.direction_of(text), "len": len(text), "title_len": tl,
                      "patterns_code": KB.features(text, P)["patterns"], "filter": probs, "passed": not probs})
        log(f"  ứng viên {i} [{c.get('direction')}] ({len(text)} ký tự): {text} → " + ("qua lọc" if not probs else "LOẠI: " + "; ".join(probs)))
    warns = []
    passed = [c for c in cands if c["passed"]]
    if not passed:
        raise TitiError("Không ứng viên tiêu đề nào qua lọc: " + " | ".join(f"{c['id']}: {'; '.join(c['filter'])}" for c in cands))
    # a. đọc lạnh có đáp án (model rẻ, không biết truyện)
    Cc = T.get("cold") or {}
    by_ans = _judge(ctx, prompt="title_cold", step="hook.cold", label="hook.cold (đọc lạnh)", model=Cc.get("model"), key="answers",
                    ids=[c["id"] for c in passed], TITLES="\n".join(f"{c['id']} · {c['text']}" for c in passed))
    for c in passed:
        a = (by_ans or {}).get(c["id"]) or {}
        hits = cold_hits(a, ideas, opposite)
        need = min(int(Cc.get("need", 2)), len(hits))
        c["cold"] = {"answer": {k: a.get(k) for k in ("ai", "chuyen_gi", "cu_lat")}, "hits": hits, "score": sum(hits.values()),
                     "of": len(hits), "ok": sum(hits.values()) >= need}
        log(f"  đọc lạnh {c['id']}: {c['cold']['score']}/{len(hits)} {'ĐẠT' if c['cold']['ok'] else 'trượt'} — ai «{a.get('ai')}» · "
            f"chuyện «{a.get('chuyen_gi')}» · cú lật «{a.get('cu_lat')}»")
    good = [c for c in passed if c["cold"]["ok"]]
    if by_ans is None or not good:
        warns.append(("chưa đọc lạnh được (model lỗi mãi)" if by_ans is None else "không ứng viên nào qua đọc lạnh")
                     + " — xếp hạng trên các ứng viên qua lọc")
        good = passed
    # b. xếp hạng mù: trộn với tiêu đề thắng thật cùng thể loại
    wins = [{"id": f"w{i}", "text": w["hook"], "real": True} for i, w in enumerate((G.get("winners") or [])[: int((T.get("kb") or {}).get("winners", 10))], 1)]
    pool = [{"id": c["id"], "text": c["text"]} for c in good] + wins
    rng = random.Random(text_sha(st.id + "rank"))
    rng.shuffle(pool)
    alias = {f"t{i}": x["id"] for i, x in enumerate(pool, 1)}       # id mù: model không biết câu nào của kênh
    rk = _judge(ctx, prompt="title_rank", step="hook.rank", label="hook.rank (xếp hạng mù)", model=(T.get("rank") or {}).get("model"),
                key="order", ids=list(alias), GENRE=G.get("name", genre or "—"),
                TITLES="\n".join(f"{k} · {x['text']}" for k, x in zip(alias, pool)))
    if rk:
        full_order = [alias[i] for i in sorted(rk, key=rk.get) if i in alias]
    else:
        warns.append("chưa xếp hạng mù được — giữ thứ tự ứng viên")
        full_order = [c["id"] for c in good]
    pos = {cid: k + 1 for k, cid in enumerate(full_order)}
    ranked = sorted(good, key=lambda c: pos.get(c["id"], 999))
    for c in cands:
        c["rank_overall"] = pos.get(c["id"])
    packs, pnotes = pick_packages(ranked, dnames, int((T.get("ab") or {}).get("packages", 3)))   # gói A/B: mỗi hướng một gói
    warns += pnotes
    chosen, ab = packs[0], (packs[1] if len(packs) > 1 else None)
    for k, c in enumerate(packs, 1):
        log(f"  gói A/B {k} [{c['package_direction']}{' — thay' if c.get('substitute') else ''}]: {c['text']} "
            f"(khuôn {', '.join(c['patterns_code'])}; hạng mù {pos.get(c['id'], '—')})")
    thumb_alts = []
    for w in warns:
        log(f"  ⚠ {w}")
        resilience.note("bỏ kiểm", f"tiêu đề: {w}")
    calls = [c for c in ctx.calls() if str(c.get("step", "")).startswith("hook.")]
    out = {"source_title": raw, "source_owner": owner, "clean": src, "ideas": ideas, "opposite": opposite, "genre_in_source": genre_src,
           "genre_word": d.get("genre_word"), "keyword_position": best_pos, "genre": genre, "kb": {"built": kb.get("built"), "hook_len": [lo, hi],
           "keywords": kws}, "facts": facts, "candidates": cands, "rank_order": full_order,
           "winners_in_rank": [{"id": w["id"], "text": w["text"], "rank": pos.get(w["id"])} for w in wins],
           "ranked": [{"id": c["id"], "text": c["text"]} for c in ranked], "text": chosen["text"], "chosen": chosen["text"],
           "chosen_id": chosen["id"], "pattern": chosen["patterns_code"], "ab": ab["text"] if ab else None,
           "title": full_title(cfg, chosen["text"], label), "thumb_alts": thumb_alts, "warnings": warns,
           "packages": [{"n": k, "id": c["id"], "text": c["text"], "patterns": c["patterns_code"], "rank": pos.get(c["id"]),
                         "direction": c["package_direction"], "candidate_direction": c.get("direction"),
                         "substitute": bool(c.get("substitute"))} for k, c in enumerate(packs, 1)],
           "seconds": round(time.time() - t0, 1), "calls": calls[-6:]}
    log(f"✔ tiêu đề: {out['title']} ({len(out['title'])} ký tự) · A/B: {out['ab'] or '—'} · {out['seconds']}s")
    return _save(st, out)


def chosen(st: Story) -> str | None:
    return (read_json(st.p("upload", "hooks.json"), default={}) or {}).get("chosen")
