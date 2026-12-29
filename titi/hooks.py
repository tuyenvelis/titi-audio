"""Tiêu đề / câu móc — KỸ NĂNG TIÊU ĐỀ (docs/TITLE.md, chủ kênh 02/12/2026: bỏ rào cản, giữ cốt lõi). Dùng chung cho tiêu đề
"{Câu Móc} | Ti Ti Audio Số {n} · Tập {k}" và chữ thumbnail.

`titi hook N` (sau G2, trước seo.plan): một lượt viết 8 ứng viên dạng [việc xảy ra], [diễn biến] về các DIỄN BIẾN CHÍNH của truyện,
không dựa tiêu đề nguồn → LỌC CỨNG chỉ 4 điều (dài ≤ 100 ký tự cả nhãn; không chữ Hán/pinyin, tên đúng tên Việt hóa; không sự việc ngoài
truyện — đối chiếu kịch bản; xưng hô hợp bối cảnh) → ứng viên trượt được sửa đúng chỗ, một vòng, lọc lại; vẫn trượt cả thì dùng
ứng viên số 1 → ĐỌC NGUỘI + XẾP HẠNG MÙ trộn với tiêu đề thắng thật, cộng điểm nhẹ (vai quen, tình huống, phản ứng/đảo ngược, từ khóa)
→ 3 gói A/B: điểm cao nhất của ba diễn biến khác nhau. Tập ≥ 2 cùng nguồn: chung tiêu đề tập 1, chỉ đổi nhãn tập. → upload/hooks.json.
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


def story_core(st: Story) -> str:
    """Lõi truyện từ dàn (write/outline.json) — để tiêu đề bán xung đột chính, không bán một chi tiết phụ nhặt trong kịch bản.
    Luồng chuyển thể cũ không có dàn → rỗng."""
    o = read_json(st.p("write", "outline.json"), default={}) or {}
    A = o.get("appeal") or {}
    rows = [("Tóm tắt", o.get("logline")), ("Câu hỏi giữ người nghe", A.get("question_hold")), ("Mỗi bước tệ hơn", A.get("worse_each_step"))]
    return "\n".join(f"- {k}: {v}" for k, v in rows if v)


def pick_packs(ranked: list[dict], n: int) -> list[dict]:
    """n gói A/B: ưu tiên điểm cao nhất của các diễn biến (`kind`) khác nhau; thiếu thì lấy tiếp theo điểm."""
    first, kinds = [], set()
    for c in ranked:
        if c["kind"] not in kinds:
            kinds.add(c["kind"])
            first.append(c)
    rest = [c for c in ranked if not any(c is f for f in first)]
    return sorted((first + rest)[:n], key=lambda c: (-c["score"], c["id"]))


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", nfc(str(text))).strip(" .\"'“”")


def _case_like(model: str, text: str) -> str:
    """Viết `text` theo kiểu hoa/thường của `model` (IN HOA · Viết Hoa Mỗi Từ · giữ nguyên)."""
    letters = [ch for ch in model if ch.isalpha()]
    if letters and all(ch.isupper() for ch in letters):
        return text.upper()
    ws = [w for w in model.split() if w[:1].isalpha()]
    if ws and all(w[:1].isupper() for w in ws):
        return " ".join(w[:1].upper() + w[1:] for w in text.split())
    return text


def swap_phrase(text: str, wrong: str, right: str) -> str | None:
    """SỬA ĐÚNG CỤM LỆCH (chủ kênh 02/12/2026): thay đúng một cụm `wrong` trong `text` (không phân biệt hoa/thường) bằng `right`
    viết theo kiểu chữ của cụm cũ; mọi chữ khác giữ nguyên. Không tìm thấy cụm / cụm rỗng → None (không đoán)."""
    t, w, r = nfc(text), _clean(wrong), _clean(right)
    if not w or not r or w.lower() == r.lower():
        return None
    m = re.search(rf"(?<!\w){re.escape(w)}(?!\w)", t, flags=re.I)
    if not m:
        return None
    return re.sub(r"\s+", " ", t[:m.start()] + _case_like(m.group(0), r) + t[m.end():]).strip()


def fact_items(raw) -> tuple[list[str], list[tuple[str, str]]]:
    """Dòng "sai" của lượt đối chiếu → (mô tả để log/lọc, [(cụm lệch, cụm đúng)]). Chấp nhận dạng cũ (chuỗi)."""
    texts, swaps = [], []
    for x in raw or []:
        if isinstance(x, dict):
            cum, dung = str(x.get("cum") or "").strip(), str(x.get("dung") or "").strip()
            ke = str(x.get("ke") or x.get("kich_ban") or "").strip()
            if not cum:
                continue
            texts.append(f"«{cum}» → «{dung}»" + (f" — kịch bản: {ke}" if ke else ""))
            if dung:
                swaps.append((cum, dung))
        elif str(x).strip():
            texts.append(str(x).strip())
    return texts, swaps


def hard_problems(text: str, *, title_len: int, max_chars: int, names_ok: list[str], names_used: list[str], era: str,
                  address: dict) -> list[str]:
    """LỌC CỨNG bằng code (docs/TITLE.md §4, chủ kênh 02/12/2026) — chỉ các điều a, b, d; điều c (sự việc có trong truyện) do lượt
    đối chiếu kịch bản. Ngoài các điều này KHÔNG loại ứng viên vì lý do gì khác. Rỗng = đạt."""
    from .adapt.common import HAN
    from .adapt.hard import cn_traces
    out = []
    if title_len > max_chars:                                                       # a
        out.append(f"cả tiêu đề {title_len} > {max_chars} ký tự")
    if HAN.search(text) or [f for f in cn_traces([(0, text)]) if f["severity"] == "chặn"]:   # b
        out.append("còn chữ Hán / pinyin / dấu vết Trung")
    ok = {nfc(n).lower() for n in names_ok}
    bad = [n for n in names_used if nfc(n).lower() not in ok]
    if bad:
        out.append(f"tên không đúng tên đã Việt hóa: {', '.join(bad)}")
    out += address_problems(text, era, address)                                     # d
    from .adapt.viet import era_hits                                                # d: đúng thời đại đã chọn
    code = "cổ_trang" if "cổ" in nfc(era).lower() else "hiện_đại"                  # era = era_text(): chuỗi cổ trang có chữ "cổ"
    hits = era_hits(text, code)
    if hits:
        out.append(f"lệch thời đại ({code.replace('_', ' ')}): {', '.join(hits[:3])}")
    return out


def address_problems(text: str, era: str, A: dict) -> list[str]:
    """Xưng hô hợp bối cảnh (title.yaml → address): truyện hiện đại không dùng xưng hô cổ (`archaic`; từ ghép `not_address` như
    "thần y" bỏ ra trước khi so) và truyện cổ không dùng xưng hô hiện đại (`modern`)."""
    from .iq.title_kb import has_word
    low = nfc(text).lower()
    if "cổ" in nfc(era).lower():
        bad = [w for w in A.get("modern") or [] if has_word(low, w)]
        return [f"xưng hô hiện đại trong truyện cổ: {', '.join(bad)}"] if bad else []
    for c in sorted(A.get("not_address") or [], key=len, reverse=True):
        low = re.sub(rf"(?<!\w){re.escape(nfc(c).lower())}(?!\w)", " ", low)
    bad = [w for w in A.get("archaic") or [] if has_word(low, w)]
    return [f"xưng hô cổ trong truyện hiện đại: {', '.join(bad)}"] if bad else []


def cue_hit(text: str, group: list[str]) -> bool:
    """Chuỗi có ít nhất một cụm (đồng nghĩa) của nhóm — so khớp CÓ DẤU theo ranh giới từ."""
    from .iq.title_kb import has_word
    return any(has_word(text, c) for c in group if str(c).strip())


def cold_hits(answer: dict, cues: dict) -> dict:
    """Đọc nguội do CODE chấm theo cụm nhận diện của CHÍNH ứng viên (lượt viết khai): "ai" = câu trả lời ai nêu đúng vai; "chuyện
    gì" = câu trả lời chuyện gì + cú lật nêu đúng tình huống."""
    whole = f"{answer.get('chuyen_gi') or ''} · {answer.get('cu_lat') or ''}"
    return {"ai": cue_hit(str(answer.get("ai") or ""), cues.get("ai") or []), "chuyen_gi": cue_hit(whole, cues.get("chuyen_gi") or [])}


def bonus(text: str, *, cold: dict, roles: list[str], keywords: list[str], best_pos: str | None, R: dict) -> dict:
    """ĐIỂM CỘNG nhẹ khi xếp hạng (title.yaml → rank.bonus) — không bao giờ là điều kiện loại."""
    from .iq.title_kb import direction_of, has_word, keyword_position
    W = R.get("bonus") or {}
    react = any(has_word(text, w) for w in R.get("reaction_words") or []) or direction_of(text) == "cau_hoi_dao_nguoc"
    got = {"vai_quen": any(has_word(text, r) for r in roles),
           "tinh_huong": bool(cold.get("chuyen_gi")),
           "phan_ung": react,
           "tu_khoa": bool(keywords) and keyword_position(text, keywords) != "không",
           "vi_tri_tu_khoa": bool(keywords and best_pos) and keyword_position(text, keywords) == best_pos}
    return {k: float(W.get(k, 0)) for k, v in got.items() if v and W.get(k)}


def script_plain(st: Story, max_chars: int) -> str:
    """Kịch bản bỏ thẻ (để viết tình huống và đối chiếu sự việc)."""
    out = []
    for line in st.p("script.txt").read_text(encoding="utf-8").splitlines():
        m = re.match(r"^\[(?:DẪN|NAM|NỮ)[^\]]*\]\s*(.+)$", line)
        if m:
            out.append(m.group(1))
    return "\n".join(out)[:max_chars]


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


def cold_fix(ctx, cands: list[dict], script: str, warns: list[str], check, room=None, keep: int | None = None) -> list[dict]:
    """Đọc nguội phải nói đúng "ai làm gì với ai, trớ trêu ở đâu" (chủ kênh 06/12/2026, bài học Số 1: "…lại là vợ của bố" — người
    đọc không biết đó là vợ cả bị bố phản bội). MỘT lượt model biết kịch bản đối chiếu câu trả lời đọc nguội; sai vì một cụm quan hệ
    mơ hồ → code thay ĐÚNG cụm đó (swap_phrase, lọc cứng lại); bản sửa trượt lọc cứng / không có cụm → hỏi lại MỘT lần nữa cho đúng
    tiêu đề đó kèm "lan_truoc" (cụm, bản sửa, lỗi) — sai thì sửa, không loại (chủ kênh 06/12/2026). Rồi đọc nguội lại các tiêu đề đã
    sửa (ghi kết quả). Trả các ứng viên đã sửa. `keep`: đã có đủ bấy nhiêu tiêu đề đọc đúng thì KHÔNG vá cụm vào các tiêu đề đọc sai (vá
    làm câu lủng củng) — drop_cold_wrong bỏ chúng."""
    from .iq import title_kb as KB
    T = KB.tcfg()
    fixed, todo, prev = [], list(cands), {}
    for lan in (1, 2):   # bản sửa trượt lọc cứng (vd. vượt 100 ký tự) → hỏi sửa LẠI đúng tiêu đề đó kèm lý do, không loại (chủ kênh 06/12/2026)
        # du_ky_tu: cụm sửa được DÀI HƠN cụm cũ tối đa bấy nhiêu ký tự (trần cả tiêu đề) — Số 2: hai bản sửa vượt 100 ký tự 1–2 chữ
        items = [{"id": c["id"], "tieu_de": c["text"], "doc_nguoi": c["cold"]["answer"],
                  **({"du_ky_tu": max(0, int(room(c)))} if room else {}), **prev.get(c["id"], {})} for c in todo]
        sfx = "" if lan == 1 else "2"
        res = _judge(ctx, prompt="title_cold_check", step=f"hook.cold_check{sfx}",
                     label=f"hook.cold_check{sfx} (đọc nguội nêu đúng quan hệ?)",
                     model=(T.get("cold_check") or {}).get("model"), key="checks", ids=[c["id"] for c in todo], SCRIPT=script,
                     ITEMS=json.dumps(items, ensure_ascii=False))
        if res is None:
            warns.append("chưa đối chiếu được đọc nguội với kịch bản (model lỗi mãi)")
            if lan == 2:
                warns += [f"{c['id']}: đọc nguội không nêu đúng quan hệ ({c['cold'].get('thieu', '')}) — chưa sửa được" for c in todo]
            break
        retry, prev = [], {}
        if lan == 1 and keep and sum(bool((res.get(c["id"]) or {}).get("dung")) for c in todo) >= keep:
            for c in todo:
                r = res.get(c["id"]) or {}
                c["cold"].update(dung=bool(r.get("dung")), **({} if r.get("dung") else {"thieu": str(r.get("thieu") or "")}))
            return []
        for c in todo:
            r = res.get(c["id"]) or {}
            if lan == 1:
                c["cold"]["dung"] = bool(r.get("dung"))
                if r.get("dung"):
                    continue
                c["cold"]["thieu"] = str(r.get("thieu") or "")
            t = swap_phrase(c["text"], str(r.get("cum") or ""), str(r.get("sua") or ""))
            hp = check(t, c) if t else ["không có cụm cụ thể để sửa"]
            if t and not hp:
                c["before_cold"], c["text"] = c["text"], t
                fixed.append(c)
                log(f"  {c['id']}: đọc nguội thiếu «{c['cold']['thieu']}» → sửa cụm «{r.get('cum')}» → «{r.get('sua')}»: {t}")
            elif lan == 1:
                retry.append(c)
                prev[c["id"]] = {"thieu": c["cold"]["thieu"], "lan_truoc": {"cum": r.get("cum") or "", "sua": r.get("sua") or "",
                                                                            "loi": hp}}
                log(f"  {c['id']}: bản sửa lần 1 trượt ({'; '.join(hp)}) — sửa lại có nêu lý do")
            else:
                warns.append(f"{c['id']}: đọc nguội không nêu đúng quan hệ ({c['cold']['thieu']}) — sửa 2 lần vẫn trượt: {'; '.join(hp)}")
        todo = retry
        if not todo:
            break
    if fixed:
        again = _judge(ctx, prompt="title_cold", step="hook.cold2", label="hook.cold2 (đọc nguội lại sau sửa)",
                       model=(T.get("cold") or {}).get("model"), key="answers", ids=[c["id"] for c in fixed],
                       TITLES="\n".join(f"{c['id']} · {c['text']}" for c in fixed))
        for c in fixed:
            a = (again or {}).get(c["id"]) or {}
            c["cold"]["answer"] = {k: a.get(k) for k in ("ai", "chuyen_gi", "cu_lat")}
            c["cold"].update(cold_hits(a, c["cues"]))
    return fixed


def drop_cold_wrong(cands: list[dict], warns: list[str]) -> list[dict]:
    """PHƯƠNG ÁN CUỐI, sau khi cold_fix đã sửa 2 lần: tiêu đề đọc nguội hiểu SAI (dung = False) mà vẫn không sửa được → loại khỏi ứng viên, không vào gói A/B (Số 2: «Thiên
    Kim Giả…» làm người đọc hiểu cô là thiên kim giả — sai truyện). Mọi ứng viên đều sai thì giữ nguyên + cảnh báo (không để trống)."""
    bad = [c for c in cands if c.get("cold", {}).get("dung") is False and "before_cold" not in c]
    if not bad:
        return cands
    if len(bad) == len(cands):
        warns.append("mọi tiêu đề đều đọc nguội sai quan hệ, không sửa được — giữ để xếp hạng, cần chủ kênh xem")
        return cands
    for c in bad:
        log(f"  loại {c['id']} (đọc nguội hiểu sai, không sửa được): {c['text']}")
    return [c for c in cands if not any(c is b for b in bad)]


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
    """docs/TITLE.md (xem docstring module). Tập ≥ 2 cùng nguồn: chung tiêu đề tập 1, chỉ đổi nhãn tập."""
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
    kws = list(G.get("keywords") or [])
    ctx = Ctx(cfg, st, practice=st.practice, group="hook")
    t0 = time.time()
    raw, owner = source_title(st)
    src = clean_source(raw, owner, H)
    log(f"  tiêu đề nguồn: {src}")
    W, R, A = T.get("write") or {}, T.get("rank") or {}, T.get("address") or {}
    n = int(W.get("candidates", 8))
    core = story_core(st)
    from .adapt.era import era_text
    era = era_text(locj)          # "Việt Nam hiện đại" | "cổ trang Việt Nam …" (bảng Việt hóa → era, chủ kênh 03/12/2026)
    names_ok = _names(locj)
    roles = list(dict.fromkeys([*(R.get("familiar_roles") or []), *list(kb.get("role_terms") or {})]))
    best_pos = KB.best_keyword_position(kb)
    script = script_plain(st, int(W.get("script_chars", 60000)))
    own = sorted((kb.get("own") or {}).values(), key=lambda o: o.get("at") or "", reverse=True)[: int(W.get("own_recent", 5))]
    n_win = int((T.get("kb") or {}).get("winners", 10))
    wins = [w["hook"] for w in (G.get("winners") or [])[:n_win] if w.get("hook")]
    by_genre = [[w["hook"] for w in g.get("winners") or [] if w.get("hook")] for g in (kb.get("genres") or {}).values()]
    if genre not in (kb.get("genres") or {}) and any(by_genre):     # không rõ gói: lấy đều các gói, không để vài video đột biến chiếm hết mẫu
        from itertools import chain, zip_longest
        wins = list(dict.fromkeys(x for x in chain.from_iterable(zip_longest(*by_genre)) if x))[:n_win]
    addr_rule = (f"truyện cổ: không dùng xưng hô hiện đại ({', '.join(A.get('modern') or [])})" if "cổ" in era.lower() else
                 f"truyện hiện đại: không dùng xưng hô cổ ({', '.join(A.get('archaic') or [])}); dùng {A.get('modern_hint', 'cô ấy, anh ta')}")
    log(f"  kho: thể loại {G.get('name', genre)} · từ khóa (điểm cộng) {', '.join(kws[:8])} · tối đa {room} ký tự phần móc")

    min_n = int((T.get("ab") or {}).get("packages", 3))      # viết thiếu vài câu vẫn dùng được, miễn đủ gói A/B

    def val_write(d):
        cs = [c for c in d.get("candidates") or [] if str(c.get("text") or "").strip()]
        assert len(cs) >= min_n, f"cần ít nhất {min_n} ứng viên"
        for i, c in enumerate(cs, 1):
            q = c.get("cues") or {}
            assert not (T.get("cold") or {}).get("enabled", True) or [x for x in q.get("ai") or [] if str(x).strip()] and [x for x in q.get("chuyen_gi") or [] if str(x).strip()], \
                f"ứng viên {i} thiếu cues.ai / cues.chuyen_gi"
    from .adapt.common import tpl
    d = ctx.llm(tpl("title_write", CHANNEL=cfg.channel["name"], CORE=core or "(không có dàn — tự rút từ kịch bản)", LOC=loc_brief(st), SCRIPT=script, ERA=era,
                    ADDRESS_RULE=addr_rule, MAX_LEN=room, N=n, NAMES=", ".join(names_ok) or "(không có)",
                    ROLES=", ".join(roles[:30]) or "(chưa có)", KEYWORDS=", ".join(kws) or "(chưa có)",
                    WINNERS="\n".join(f"- {w}" for w in wins) or "(chưa có)",
                    OWN="\n".join(f"- {o.get('title')}" for o in own) or "(kênh chưa có video)"),
                role=W.get("model_role", "write"), model=W.get("model"), step="hook.write", as_json=True, validate=val_write)
    gword = nfc(str(d.get("genre_word") or "")).strip().lower()
    kw_all = [*kws, *([gword] if gword else [])]
    P = KB.packs()
    cands = []
    for i, c in enumerate(d["candidates"], 1):
        cands.append({"id": f"c{i}", "kind": c.get("kind") or "tinh_huong",
                      "text": _clean(c["text"]).rstrip(","), "names": [str(x) for x in c.get("names") or [] if str(x).strip()],
                      "cues": {k: [nfc(str(x)).lower().strip() for x in (c.get("cues") or {}).get(k) or [] if str(x).strip()]
                               for k in ("ai", "chuyen_gi")}})

    def facts(cs: list[dict]) -> None:
        """Điều c: đối chiếu kịch bản — sự việc/kết quả không có trong truyện. Lượt lỗi mãi → bỏ kiểm (ghi cảnh báo)."""
        res = _judge(ctx, prompt="title_facts", step="hook.facts", label="hook.facts (đối chiếu kịch bản)",
                     model=(T.get("facts") or {}).get("model"), key="checks", ids=[c["id"] for c in cs], SCRIPT=script,
                     TITLES="\n".join(f"{c['id']} · {c['text']}" for c in cs))
        for c in cs:
            r = (res or {}).get(c["id"]) or {}
            c["facts"], c["facts_fix"] = fact_items(r.get("sai")) if res is not None and r.get("ok") is False else ([], [])
            c["facts_checked"] = res is not None

    def hp_of(t: str, c: dict) -> list[str]:   # lọc cứng một tiêu đề (dùng chung: lọc lần đầu, sau sửa cụm, sau sửa đọc nguội)
        return hard_problems(t, title_len=len(full_title(cfg, t, label)), max_chars=max_chars, names_ok=names_ok,
                             names_used=c["names"], era=era, address=A)

    def check(cs: list[dict]) -> None:
        facts(cs)
        for c in cs:
            c["title_len"] = len(full_title(cfg, c["text"], label))
            c["filter"] = hp_of(c["text"], c) \
                + ([f"sự việc không có trong truyện: {'; '.join(c['facts'])}"] if c["facts"] else [])
            c["passed"] = not c["filter"]
            c["len"] = len(c["text"])
            log(f"  ứng viên {c['id']} [{c['kind']}] ({c['len']} ký tự): {c['text']} → "
                + ("qua lọc cứng" if c["passed"] else "TRƯỢT: " + "; ".join(c["filter"])))
    warns = []
    check(cands)
    if not cands[0]["facts_checked"]:
        warns.append("chưa đối chiếu kịch bản được (model lỗi mãi) — điều c bỏ kiểm")
    bad = [c for c in cands if not c["passed"]]
    if bad:     # SAI CÂU NÀO SỬA CÂU ĐÓ: sửa đúng chỗ vi phạm của ứng viên trượt, một vòng, rồi lọc lại
        swapped = []
        for c in bad:   # chi tiết lệch kịch bản (vật, ai làm/ai chịu, số lượng, quan hệ): code thay đúng cụm lệch, không viết lại câu
            t, all_ok = c["text"], bool(c["facts_fix"]) and len(c["facts_fix"]) == len(c["facts"])
            for w_, r_ in c["facts_fix"]:
                t2 = swap_phrase(t, w_, r_)
                all_ok = all_ok and t2 is not None
                t = t2 or t
            if t != c["text"]:
                c["before"], c["text"] = {"text": c["text"], "filter": c["filter"]}, t
                log(f"  {c['id']}: sửa đúng cụm lệch → {t}")
                hp = hp_of(t, c)
                if all_ok and not hp:
                    swapped.append(c)
                else:
                    c["filter"] = hp + [f"sự việc không có trong truyện: {x}" for x in c["facts"]]
        bad = [c for c in bad if c not in swapped]
        ids = {c["id"] for c in bad}

        def val_fix(x):
            got = {str(r.get("id")) for r in x.get("fixes") or []}
            assert got == ids, f"chỉ sửa đúng các id {sorted(ids)} (nhận {sorted(got)})"
        fx = None if not bad else resilience.optional("hook.fix (sửa ứng viên trượt)", lambda: ctx.llm(
            tpl("title_fix", ERA=era, ADDRESS_RULE=addr_rule, MAX_LEN=room, NAMES=", ".join(names_ok) or "(không có)",
                ITEMS=json.dumps([{"id": c["id"], "text": c["text"], "loi": c["filter"]} for c in bad], ensure_ascii=False)),
            role=(T.get("fix") or {}).get("model_role", "judge"), model=(T.get("fix") or {}).get("model"), step="hook.fix",
            as_json=True, validate=val_fix))
        fixed = list(swapped)
        for r in (fx or {}).get("fixes") or []:
            c = next(c for c in bad if c["id"] == str(r["id"]))
            c["before"], c["text"] = {"text": c["text"], "filter": c["filter"]}, _clean(r.get("text") or c["text"]).rstrip(",")
            c["names"] = [str(x) for x in r.get("names") or [] if str(x).strip()]
            fixed.append(c)
        if fixed:
            log(f"  sửa {len(fixed)} ứng viên trượt rồi lọc lại:")
            check(fixed)
        if bad and not fx:
            warns.append("không sửa được ứng viên trượt (model lỗi mãi)")
    passed = [c for c in cands if c["passed"]]
    if not passed:      # vẫn trượt cả: dùng ứng viên số 1 đã sửa — không dừng quy trình
        passed = [cands[0]]
        warns.append(f"cả {n} ứng viên trượt lọc cứng sau khi sửa — dùng ứng viên số 1: {cands[0]['text']} "
                     f"(lỗi còn: {'; '.join(cands[0]['filter'])})")
    # đọc nguội (model rẻ, không biết truyện) — chấm bằng cụm nhận diện của chính ứng viên; chỉ thành điểm cộng
    # tắt được (title.yaml → cold.enabled / rank.enabled; chủ kênh 29/12/2026: máy có tiêu chuẩn khác nên không chấm được độ hấp dẫn,
    # kết quả thật mới là thước đo) → giữ thứ tự của lượt viết, chỉ còn kiểm đúng truyện
    Cc = T.get("cold") or {}
    cold_on, rank_on = Cc.get("enabled", True), R.get("enabled", True)
    by_ans = None if not cold_on else _judge(ctx, prompt="title_cold", step="hook.cold", label="hook.cold (đọc nguội)", model=Cc.get("model"), key="answers",
                    ids=[c["id"] for c in passed], TITLES="\n".join(f"{c['id']} · {c['text']}" for c in passed))
    for c in passed if cold_on else []:
        a = (by_ans or {}).get(c["id"]) or {}
        c["cold"] = {"answer": {k: a.get(k) for k in ("ai", "chuyen_gi", "cu_lat")}, **cold_hits(a, c["cues"])}
        log(f"  đọc nguội {c['id']}: ai «{a.get('ai')}» {'✓' if c['cold']['ai'] else '✗'} · chuyện «{a.get('chuyen_gi')}» "
            f"{'✓' if c['cold']['chuyen_gi'] else '✗'} · cú lật «{a.get('cu_lat')}»")
    if not cold_on:
        pass
    elif by_ans is None:
        warns.append("chưa đọc nguội được (model lỗi mãi)")
    else:
        cold_fix(ctx, passed, script, warns, check=hp_of, room=lambda c: max_chars - len(full_title(cfg, c["text"], label)),
                 keep=min_n)
        passed = drop_cold_wrong(passed, warns)
    # xếp hạng mù: trộn với tiêu đề thắng thật cùng thể loại
    wpool = [{"id": f"w{i}", "text": w} for i, w in enumerate(wins, 1)]
    pool = [{"id": c["id"], "text": c["text"]} for c in passed] + wpool
    rng = random.Random(text_sha(st.id + "rank"))
    rng.shuffle(pool)
    alias = {f"t{i}": x["id"] for i, x in enumerate(pool, 1)}       # id mù: model không biết câu nào của kênh
    rk = None if not rank_on else _judge(ctx, prompt="title_rank", step="hook.rank", label="hook.rank (xếp hạng mù)", model=R.get("model"),
                key="order", ids=list(alias), GENRE=G.get("name", genre or "—"),
                TITLES="\n".join(f"{k} · {x['text']}" for k, x in zip(alias, pool)))
    if rk:
        full_order = [alias[i] for i in sorted(rk, key=rk.get) if i in alias]
    elif not rank_on:
        full_order = [c["id"] for c in passed]
    else:
        warns.append("chưa xếp hạng mù được — điểm nền như nhau")
        full_order = [c["id"] for c in passed]
    pos = {cid: k + 1 for k, cid in enumerate(full_order)}
    N = max(2, len(full_order))
    for c in passed:
        c["rank_overall"] = pos.get(c["id"])
        base = round(100 * (N - pos[c["id"]]) / (N - 1), 1) if (rk or not rank_on) and c["id"] in pos else 50.0
        c["bonus"] = {} if not rank_on else bonus(c["text"], cold=c.get("cold") or {}, roles=roles, keywords=kw_all, best_pos=best_pos, R=R)
        c["score"] = round(base + sum(c["bonus"].values()), 1)
        c["score_base"] = base
        c["patterns_code"] = KB.features(c["text"], P)["patterns"]
        c["direction_code"] = KB.direction_of(c["text"])
    ranked = sorted(passed, key=lambda c: (-c["score"], c["id"]))
    packs = pick_packs(ranked, int((T.get("ab") or {}).get("packages", 3)))
    for k, c in enumerate(packs, 1):
        log(f"  gói A/B {k}: {c['text']} — điểm {c['score']} (nền {c['score_base']} · {'hạng mù' if rank_on else 'thứ tự lượt viết'} {pos.get(c['id'], '—')}/{len(full_order)}"
            + "".join(f" · +{v:g} {b}" for b, v in c["bonus"].items()) + ")")
    for w in warns:
        log(f"  ⚠ {w}")
        resilience.note("bỏ kiểm", f"tiêu đề: {w}")
    chosen = packs[0]
    calls = [c for c in ctx.calls() if str(c.get("step", "")).startswith("hook.")]
    out = {"source_title": raw, "source_owner": owner, "clean": src, "genre": genre, "genre_word": gword or None,
           "kb": {"built": kb.get("built"), "keywords": kws, "keyword_position": best_pos}, "candidates": cands,
           "rank_order": full_order, "winners_in_rank": [{"id": w["id"], "text": w["text"], "rank": pos.get(w["id"])} for w in wpool],
           "ranked": [{"id": c["id"], "text": c["text"], "score": c["score"]} for c in ranked], "text": chosen["text"],
           "chosen": chosen["text"], "chosen_id": chosen["id"], "pattern": chosen["patterns_code"],
           "ab": packs[1]["text"] if len(packs) > 1 else None, "title": full_title(cfg, chosen["text"], label), "thumb_alts": [],
           "warnings": warns,
           "packages": [{"n": k, "id": c["id"], "text": c["text"], "kind": c["kind"], "score": c["score"], "bonus": c["bonus"],
                         "patterns": c["patterns_code"], "rank": pos.get(c["id"]), "direction": c["direction_code"]}
                        for k, c in enumerate(packs, 1)],
           "seconds": round(time.time() - t0, 1), "calls": calls[-8:]}
    log(f"✔ tiêu đề: {out['title']} ({len(out['title'])} ký tự) · {len(packs)} gói A/B · {out['seconds']}s")
    return _save(st, out)


def stale(st) -> bool:
    """Tiêu đề làm trước khi kịch bản được viết lại → kể chuyện cũ, phải làm lại (Số 3, 27/12/2026)."""
    hk, sc = st.p("upload", "hooks.json"), st.p("script.txt")
    return hk.exists() and sc.exists() and hk.stat().st_mtime < sc.stat().st_mtime


def chosen(st: Story) -> str | None:
    return (read_json(st.p("upload", "hooks.json"), default={}) or {}).get("chosen")
