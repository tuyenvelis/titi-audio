"""Chuyển thể HAI BƯỚC (chủ kênh 02/12/2026, docs/ADAPT.md §Hai bước) — thay mục 3–5 của luồng rút gọn, từ truyện kế tiếp.

BƯỚC 1 — DỊCH CHUẨN (`script_faithful.txt`, model `faithful` rẻ hơn model viết): theo lượt 1–3 cảnh, dịch đủ từng câu nguồn, đúng
  nghĩa, đúng người nói, áp bảng Việt hóa, giữ ⟦n⟧. Kiểm như cũ (`translate.check_and_fix`): code (phủ 100% câu nguồn, chữ Hán, tên,
  tiền đúng bảng…) + MỘT lượt model (sai nghĩa / sai người nói…) → sửa theo câu, một vòng. Bản này KHÔNG đọc thành audio.
BƯỚC 2 — VIẾT LẠI THEO CẢNH, SONG SONG (`script.txt`, model `rewrite` = opus; chủ kênh 02/12/2026 "rút ngắn chuyển thể"): đầu vào
  là bản dịch chuẩn của cảnh (không tiếng Trung), bảng Việt hóa (bỏ chữ Hán), "truyện đến đây" và đoạn nối. "Truyện đến đây" của
  cảnh k dựng từ BẢN DỊCH CHUẨN các cảnh 1..k-1 (có ngay sau bước 1; một lượt model rẻ / cảnh, `adapt/sofar.json`), đoạn nối = vài
  câu cuối bản dịch chuẩn cảnh trước (`two_step.tail_lines`) — nên không cảnh nào phải chờ cảnh trước viết xong. Viết lại + kiểm +
  sửa theo câu từng cảnh chạy song song (tối đa `two_step.parallel_scenes`, giới hạn gói); trích sự kiện (model rẻ) chạy cùng lúc
  trên bản dịch chuẩn. Chỗ nối giữa cảnh: lượt đọc toàn truyện (mục 6) xử lý như cũ.
KIỂM BƯỚC 2 (gom 1–3 cảnh / lượt kiểm, chạy song song): (a) đủ sự kiện — model rẻ trích danh sách sự kiện (từ khóa cứng + số câu
  nguồn) từ bản dịch chuẩn, CODE so với bản viết lại; thiếu = lỗi chặn; (b) không quá giống bản dịch chuẩn — tỉ lệ câu gần như chép
  vượt `two_step.copy_max_share` → lỗi các câu chép; (c) GIỮ THOẠI — tỉ lệ câu nguồn được kể bằng lời thoại từng cảnh thấp hơn tỉ lệ
  thoại của nguồn quá `two_step.dialogue_drop_max` → S2, mỗi câu thoại nguồn bị chuyển thành lời kể là một lỗi; (d) các kiểm cũ
  (code + một lượt model so với nguồn). Tất cả sửa theo câu trong CÙNG một vòng sửa.
Kết quả trả về cùng dạng `translate.run_translate` → mục 6–7 + cổng G2 chạy như cũ.
"""
from __future__ import annotations

import difflib
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor

from ..textnorm import syllables
from ..util import TitiError, log, nfc, write_text
from .clean import load_clean, load_scenes
from .common import SPEECH, Ctx, acfg, ent_keys, han_count, speech_text, text_sha, tpl
from .translate import (check_and_fix, code_checks, fix_lines, genre_text, loc_for_pass, marks_of, model_check,
                        parse_lines, parse_marked, place_beats, plan_passes, resolve, source_rows, split_raw, style_notes)


def enabled(ctx: Ctx) -> bool:
    """Hai bước cho truyện MỚI. Truyện đã dịch bằng cách cũ (có adapt/passes/, chưa có adapt/faithful/) giữ cách cũ."""
    if not (acfg().get("two_step") or {}).get("enabled", False):
        return False
    old = ctx.p("passes").exists() and any(ctx.p("passes").glob("*.json"))
    return not old or ctx.p("faithful").exists()


def _T() -> dict:
    return acfg().get("two_step") or {}


# ---------------- bước 1: dịch chuẩn ----------------
def faithful_pass(ctx: Ctx, loc: dict, sents: list[dict], p: dict, keys: dict) -> str:
    scenes = ", ".join(f"{sid} ({'bắt đầu — viết [SCENE]' if sid in p['starts'] else 'tiếp cảnh trước'})" for sid in p["scenes"])
    prompt = tpl("adapt_faithful", LOC=loc_for_pass(loc, sents, p), SCENES=scenes,
                 SOURCE=source_rows(sents, p["lines"][0], p["lines"][1], keys), EMOTIONS=", ".join(ctx.cfg.emotions))
    return ctx.llm(prompt, role="faithful", step=f"faithful p{p['id']}")


EV_SEP = "=== SỰ KIỆN ==="


def split_events(raw: str) -> tuple[str, list | None]:
    """Lượt dịch chuẩn trả kèm danh sách sự kiện ở cuối (sau dòng "=== SỰ KIỆN ===", một JSON {"events": [...]}) — gộp lượt trích sự
    kiện riêng vào lượt dịch (chủ kênh 04/12/2026, bớt lượt gọi). → (bản dịch, sự kiện thô | None nếu thiếu / hỏng)."""
    body, sep, tail = nfc(raw).partition(EV_SEP)
    if not sep:
        return raw, None
    t = re.sub(r"^```(?:json)?|```$", "", tail.strip(), flags=re.M).strip()
    try:
        ev = json.loads(t[t.index("{"): t.rindex("}") + 1]).get("events")
    except (ValueError, AttributeError):
        ev = None
    return body.rstrip() + "\n", ev if isinstance(ev, list) else None


def step1(ctx: Ctx, loc: dict, bible: dict, sents: list[dict], passes: list[dict], keys: dict,
          scenes: list[dict]) -> tuple[list[dict], list[list]]:
    """→ (kết quả từng lượt dạng check_and_fix, sự kiện thô từng lượt). Viết song song (không cần đuôi lượt trước); kiểm CODE + sửa
    theo câu song song — bước 1 không còn lượt kiểm bằng model (chủ kênh 04/12/2026: lượt kiểm nhóm cảnh ở bước 2 so kịch bản cuối
    với nguồn, bắt cả lỗi nghĩa lọt từ bản dịch chuẩn)."""
    log(f"Bước 1 — dịch chuẩn: {len(passes)} lượt")
    split = [split_events(r) for r in ctx.pmap(lambda p: faithful_pass(ctx, loc, sents, p, keys), passes)]
    raws = [b for b, _ in split]
    pev = ctx.pmap(lambda k: split[k][1] if split[k][1] is not None else
                   events_llm(ctx, split_raw(raws[k])[0], f"events p{passes[k]['id']}"), list(range(len(passes))))
    prevs, acc = [], ""
    for raw in raws:
        prevs.append(acc)
        acc += parse_marked(raw)["text"]
    loc_sha = text_sha(json.dumps(loc, ensure_ascii=False, sort_keys=True))
    ctx.p("faithful").mkdir(exist_ok=True)

    def one(k):
        p, raw = passes[k], raws[k]
        key = text_sha(f"{loc_sha}|{json.dumps(p)}|{text_sha(raw)}|{text_sha(prevs[k])}")   # theo dữ liệu vào, KHÔNG mã băm code
        old = ctx.read(f"faithful/pass_{p['id']:02d}.json")
        if old.get("key") == key:
            return old
        r = check_and_fix(ctx, loc, bible, sents, p, keys, raw, prevs[k], scenes, tag="f", fix_role="faithful", model=False)
        r["key"] = key
        ctx.write(f"faithful/pass_{p['id']:02d}.json", r)
        return r
    return ctx.pmap(one, list(range(len(passes)))), pev


def by_scene(lines: list[str], first: int) -> dict[int, list[str]]:
    """Dòng (đã đặt [BEAT]) → {cảnh: [dòng, bỏ [BEAT]]} theo thứ tự. Dòng trước [BEAT] đầu tiên thuộc cảnh `first`."""
    out: dict[int, list[str]] = {}
    cur = first
    for l in lines:
        m = re.match(r"^\[BEAT:(\d+)\]", l)
        if m:
            cur = int(m[1])
            out.setdefault(cur, [])
            continue
        out.setdefault(cur, []).append(l)
    return out


# ---------------- bước 2: viết lại theo cảnh + "truyện đến đây" ----------------
def _plain(lines: list[str]) -> str:
    return "\n".join(speech_text(l) for l in lines if l.startswith(SPEECH))


def sofar_before(ctx: Ctx, sid: int) -> str:
    """"Truyện đến đây" của cảnh liền trước `sid` (từ lần chạy trước, vd. tập 1 khi chạy tập 2) — không có → ""."""
    prev = [x for x in ctx.read("sofar.json", default=[]) or [] if int(x.get("scene", 0)) < sid]
    return prev[-1]["text"] if prev else ""


def rewrite_scene(ctx: Ctx, loc: dict, sents: list[dict], sc: dict, faithful: list[str], sofar: str, tail: str) -> list[str]:
    p = {"lines": [sc["from"], sc["to"]], "scenes": [sc["id"]]}
    prompt = tpl("adapt_rewrite", LOC=loc_for_pass(loc, sents, p, vi_only=True), GENRE=genre_text(loc), STYLE=style_notes(),
                 SOFAR=sofar or "(đầu truyện)", TAIL=tail or "(đầu truyện)", SCENE=str(sc["id"]), FAITHFUL="\n".join(faithful),
                 EMOTIONS=", ".join(ctx.cfg.emotions))
    raw = ctx.llm(prompt, role="rewrite", step=f"rewrite s{sc['id']}")
    lines, _ = split_raw(raw)
    return [l for l in lines if not l.startswith("[BEAT:")]


def sofar_all(ctx: Ctx, scs: list[dict], faithful: dict[int, list[str]], before: str = "") -> dict[int, str]:
    """"Truyện đến đây" cho MỌI cảnh bằng MỘT lượt model rẻ (chủ kênh 04/12/2026, thay một lượt mỗi cảnh): model tóm tắt điều xảy ra
    trong từng cảnh của bản dịch chuẩn; CODE cộng dồn → {cảnh: tóm tắt các cảnh TRƯỚC nó} (cảnh đầu = `before`, từ lần chạy trước)."""
    if not scs:
        return {}
    lo, hi = _T().get("sofar_scene_words", [30, 60])
    ids = [sc["id"] for sc in scs]
    body = "\n\n".join(f"CẢNH {i}:\n{_plain(faithful.get(i, []))}" for i in ids)

    def val(d):
        got = {int(x.get("scene")) for x in d.get("scenes") or [] if str(x.get("scene", "")).isdigit()}
        assert set(ids) <= got, f"thiếu tóm tắt cảnh {sorted(set(ids) - got)[:5]}"
    d = ctx.llm(tpl("adapt_sofar", SOFAR=before or "(đầu truyện)", SCENES=body, WORDS=f"{lo}–{hi}"),
                role="sofar", step="sofar", as_json=True, validate=val)
    each = {int(x["scene"]): nfc(str(x.get("text") or "")).strip() for x in d["scenes"] if str(x.get("scene", "")).isdigit()}
    out, acc = {}, before.strip()
    for i in ids:
        out[i] = acc
        acc = (acc + "\n" if acc else "") + f"Cảnh {i}: {each.get(i, '')}"
    out[-1] = acc            # sau cảnh cuối
    return out


def tail_of(lines: list[str], n: int) -> str:
    """Đoạn nối = `n` câu lời cuối của bản dịch chuẩn cảnh trước."""
    return "\n".join(speech_text(l) for l in [l for l in lines if l.startswith(SPEECH)][-n:])


def step2(ctx: Ctx, loc: dict, sents: list[dict], scs: list[dict], faithful: dict[int, list[str]], bible: dict | None = None,
          keys: dict | None = None, pool: ThreadPoolExecutor | None = None) -> tuple[dict[int, list[str]], str]:
    """Viết lại SONG SONG theo cảnh. "Truyện đến đây" của mọi cảnh dựng trước bằng MỘT lượt (sofar_all, từ bản dịch chuẩn); mỗi việc
    trong bể = viết lại + kiểm code cục bộ (local.scan, ghi báo cáo). Không sửa ở đây: các cảnh viết song song từ bản dịch chuẩn nên
    cảnh sau không đọc bản viết lại của cảnh trước — lỗi code được sửa theo câu MỘT lần ở lượt kiểm nhóm (check_group) cùng lỗi model
    (chủ kênh 04/12/2026, bớt lượt gọi). → ({cảnh: dòng}, "truyện đến đây" sau cảnh cuối)."""
    from .local import scan
    nt = int(_T().get("tail_lines", 4))
    own = pool is None
    pool = pool or ThreadPoolExecutor(max_workers=int(_T().get("parallel_scenes", 3)))
    log(f"Bước 2 — viết lại theo cảnh: {len(scs)} cảnh, song song tối đa {int(_T().get('parallel_scenes', 3))}")
    sofar = sofar_before(ctx, scs[0]["id"]) if scs else ""
    saved = {int(x["scene"]): x for x in ctx.read("sofar.json", default=[]) or []}

    def job(sc, sf, tail):
        t0 = time.time()
        raw = rewrite_scene(ctx, loc, sents, sc, faithful.get(sc["id"], []), sf, tail)
        rec = scan(ctx, loc, bible or {}, raw, f"scene s{sc['id']}")
        ctx.substep(f"3c viết lại + kiểm cảnh {sc['id']}", t0)
        return raw, rec
    t0 = time.time()
    sf = sofar_all(ctx, scs, faithful, sofar)
    ctx.substep("3b truyện đến đây (từ bản dịch chuẩn, một lượt)", t0, f"{len(scs)} cảnh")
    for k, sc in enumerate(scs):
        saved[sc["id"]] = {"scene": sc["id"], "text": sf[scs[k + 1]["id"]] if k + 1 < len(scs) else sf[-1]}
    ctx.write("sofar.json", [saved[k] for k in sorted(saved)])
    futs, prev = {}, None
    for sc in scs:
        futs[sc["id"]] = pool.submit(job, sc, sf[sc["id"]], tail_of(faithful.get(prev, []), nt) if prev is not None else "")
        prev = sc["id"]
    sofar = sf[-1]
    out, recs = {}, []
    for sc in scs:
        out[sc["id"]], rec = futs[sc["id"]].result()
        recs.append({**rec, "scene": sc["id"]})
    ctx.write("scene_checks.json", recs)
    if own:
        pool.shutdown()
    return out, sofar


# ---------------- kiểm bước 2 ----------------
def _fold(s: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", nfc(s).lower())).strip()


def events_llm(ctx: Ctx, faithful: list[str], step: str) -> list:
    """Lượt model rẻ trích sự kiện thô (dự phòng khi lượt dịch chuẩn không trả phần sự kiện)."""
    def val(d):
        assert isinstance(d.get("events"), list), "thiếu events"
    return ctx.llm(tpl("adapt_events", FAITHFUL="\n".join(faithful)), role="events", step=step, as_json=True, validate=val)["events"]


def extract_events(ctx: Ctx, faithful: list[str], step: str) -> list[dict]:
    return clean_events(events_llm(ctx, faithful, step), faithful)


def events_for(raw: list, a: int, b: int) -> list:
    """Sự kiện thô (mọi lượt dịch chuẩn) thuộc khoảng câu nguồn a–b: có số câu trong khoảng, hoặc không số câu (code lọc theo từ khóa)."""
    out = []
    for e in raw or []:
        if not isinstance(e, dict):
            continue
        src = [int(n) for n in (e.get("src") or []) if str(n).isdigit()]
        if src and not any(a <= n <= b for n in src):
            continue
        out.append(e)
    return out


def clean_events(raw: list, faithful: list[str]) -> list[dict]:
    """Sự kiện thô (model) → CODE giữ số câu có thật + từ khóa CỨNG: loại tên riêng / con số / đồ vật
    (`kind`), ngắn (≤ two_step.event_key_max_syl âm tiết), có nguyên văn trong bản dịch chuẩn. Cụm hành động / lời thoại
    ("đã thua cược", "Em đã giết hắn rồi") không làm từ khóa — bản viết lại được kể bằng chữ khác; đủ việc hay không do số câu
    nguồn (code) + lượt kiểm model theo nghĩa (chủ kênh 02/12/2026, sau p002)."""
    kinds, mx = {"ten", "so", "vat"}, int(_T().get("event_key_max_syl", 4))

    def hard(k) -> str:
        t = str(k.get("k") or "") if isinstance(k, dict) else str(k)
        t = t.strip()
        if not t or (isinstance(k, dict) and str(k.get("kind") or "") not in kinds) or syllables(t) > mx:
            return ""
        return t if _fold(t) in ftext else ""
    ftext = _fold(_plain(faithful))
    have = {n for l in faithful for n in marks_of(l)}
    out = []
    for e in raw or []:
        if not isinstance(e, dict):
            continue
        src = [int(n) for n in e.get("src") or [] if str(n).isdigit() and int(n) in have]
        keys = [t for t in (hard(k) for k in e.get("keys") or []) if t]
        if src or keys:
            out.append({"what": str(e.get("what") or "")[:200], "src": src, "keys": keys})
    return out


def event_findings(events: list[dict], lines: list[str]) -> list[dict]:
    """(a) đủ sự kiện — code so: sự kiện thiếu khi không dòng nào mang số câu nguồn của nó, hoặc thiếu từ khóa cứng trong bản viết
    lại của cả lượt kiểm. Thiếu = lỗi chặn, gắn vào dòng gần nhất (để sửa theo câu)."""
    text = _fold(_plain(lines))
    marks = [(i, set(marks_of(l))) for i, l in enumerate(lines, 1) if l.startswith(SPEECH)]
    out = []
    for e in events:
        src = set(e["src"])
        hit = next((i for i, ns in marks if ns & src), None)
        miss_keys = [k for k in e["keys"] if _fold(k) not in text]
        if hit is not None and not miss_keys:
            continue
        anchor = hit or max((i for i, ns in marks if ns and src and max(ns) < min(src)), default=marks[0][0] if marks else 0)
        why = "không dòng nào kể lại" if hit is None else f"thiếu {', '.join(repr(k) for k in miss_keys)}"
        out.append({"check": "thiếu_sự_kiện", "severity": "chặn", "line": anchor, "src_lines": sorted(src),
                    "msg": f"thiếu sự kiện «{e['what']}» ({why})", "fix": f"kể lại đủ: {e['what']}"})
    return out


def confirm_events(E: list[dict], model: list[dict]) -> list[dict]:
    """Thiếu sự kiện (code) CHỈ chặn khi lượt kiểm model cũng báo thiếu ý ở đó (cùng câu nguồn hoặc cùng dòng); thiếu từ khóa / số
    câu đơn thuần = S2 (chủ kênh 02/12/2026 sau p002)."""
    miss = [x for x in model if x.get("check") == "kiểm:thiếu_ý" and x.get("severity") in ("S1", "S2", "S3")]
    for e in E:
        src = set(e.get("src_lines") or [])
        ok = any((src & set(int(n) for n in x.get("src_lines") or [] if str(n).isdigit())) or (x.get("line") and x["line"] == e.get("line"))
                 for x in miss)
        e["severity"], e["confirmed"] = ("chặn" if ok else "S2"), ok
    return E


def copy_findings(lines: list[str], faithful: list[str]) -> tuple[list[dict], float]:
    """(b) không quá giống bản dịch chuẩn: câu viết lại giống ≥ copy_line_ratio câu dịch chuẩn cùng ⟦n⟧ = "gần như chép". Tỉ lệ
    câu chép > copy_max_share → mỗi câu chép là một lỗi (sửa theo câu). → (lỗi, tỉ lệ)."""
    T = _T()
    th, mx, msyl = float(T.get("copy_line_ratio", 0.9)), float(T.get("copy_max_share", 0.35)), int(T.get("copy_min_syl", 6))
    fl = [(set(marks_of(l)), _fold(speech_text(l))) for l in faithful if l.startswith(SPEECH)]
    n, hits = 0, []
    for i, l in enumerate(lines, 1):
        if not l.startswith(SPEECH):
            continue
        t = _fold(speech_text(l))
        if syllables(t) < msyl:
            continue
        n += 1
        ns = set(marks_of(l))
        cands = [u for ms, u in fl if ms & ns]
        if not cands:
            continue
        r = max([difflib.SequenceMatcher(None, t, u).ratio() for u in cands] + [difflib.SequenceMatcher(None, t, " ".join(cands)).ratio()])
        if r >= th:
            hits.append((i, r, sorted(ns)))
    share = len(hits) / n if n else 0.0
    if share <= mx:
        return [], share
    return [{"check": "chép_bản_dịch", "severity": "S2", "line": i, "src_lines": ns,
             "msg": f"gần như chép bản dịch chuẩn ({r:.0%}; cả lượt {share:.0%} câu chép > {mx:.0%})",
             "fix": "kể lại bằng lời của kênh cho tai nghe, giữ đủ ý và ⟦n⟧"} for i, r, ns in hits], share


def dialogue_findings(sents: list[dict], G: list[dict], lines: list[str]) -> tuple[list[dict], list[dict]]:
    """(c) GIỮ THOẠI — từng cảnh: tỉ lệ thoại nguồn = câu nguồn kind "thoại" / mọi câu nguồn của cảnh; tỉ lệ thoại bản viết = câu
    nguồn có ⟦n⟧ nằm trên một dòng THOẠI ([NAM…]/[NỮ…]) / mọi câu nguồn của cảnh. Bản viết thấp hơn nguồn quá
    `two_step.dialogue_drop_max` (điểm %) → S2, mỗi câu thoại nguồn chỉ còn trong lời dẫn là một lỗi (gắn dòng đầu mang ⟦n⟧ đó).
    → (lỗi, [{scene, src, rew}])."""
    mx = float(_T().get("dialogue_drop_max", 0.10))
    dlg: dict[int, bool] = {}
    first: dict[int, int] = {}
    for i, l in enumerate(lines, 1):
        if not l.startswith(SPEECH):
            continue
        for n in marks_of(l):
            dlg[n] = dlg.get(n, False) or not l.startswith("[DẪN]")
            first.setdefault(n, i)
    by = {s["n"]: s for s in sents}
    F, stats = [], []
    for sc in G:
        src = [by[n] for n in range(sc["from"], sc["to"] + 1) if n in by]
        if not src:
            continue
        r_src = sum(1 for x in src if x.get("kind") == "thoại") / len(src)
        r_rew = sum(1 for x in src if dlg.get(x["n"])) / len(src)
        stats.append({"scene": sc["id"], "src": round(r_src, 3), "rew": round(r_rew, 3)})
        if r_src - r_rew <= mx:
            continue
        for x in src:
            if x.get("kind") == "thoại" and not dlg.get(x["n"]) and x["n"] in first:
                F.append({"check": "thoại_thành_kể", "severity": "S2", "line": first[x["n"]], "src_lines": [x["n"]],
                          "msg": f"câu thoại nguồn ⟦{x['n']}⟧ bị chuyển thành lời kể (cảnh {sc['id']}: thoại nguồn {r_src:.0%}, "
                                 f"bản viết {r_rew:.0%})",
                          "fix": "giữ là lời thoại có người nói (tag [NAM:…]/[NỮ:…]), không gộp vào câu dẫn; giữ ⟦n⟧"})
    return F, stats


def group_scenes(scs: list[dict], han: dict[int, int]) -> list[list[dict]]:
    """Gom 1–3 cảnh liền nhau ~two_step.check_group_chars ký tự Hán / lượt kiểm (không cắt cảnh)."""
    lo, hi = _T().get("check_group_chars", [1600, 2200])
    mx = int(acfg()["translate"].get("max_scenes_per_pass", 3))
    out, cur, n = [], [], 0
    for sc in scs:
        h = sum(han.get(i, 0) for i in range(sc["from"], sc["to"] + 1))
        if cur and (n + h > hi or len(cur) >= mx):
            out.append(cur)
            cur, n = [], 0
        cur.append(sc)
        n += h
        if n >= lo:
            out.append(cur)
            cur, n = [], 0
    if cur:
        out.append(cur)
    return out


def check_group(ctx: Ctx, loc: dict, bible: dict, sents: list[dict], keys: dict, k: int, G: list[dict], scenes: list[dict],
                rewritten: dict[int, list[str]], faithful: dict[int, list[str]], merged: dict, prev_text: str,
                start: int, end: int, events: list[dict] | None = None) -> dict:
    a, b = max(G[0]["from"], start), min(G[-1]["to"], end)
    han = sum(han_count(s["zh"]) for s in sents if a <= s["n"] <= b)
    gp = {"id": k, "scenes": [sc["id"] for sc in G], "starts": [sc["id"] for sc in G if start <= sc["from"] <= end], "lines": [a, b],
          "han": han}
    lines = place_beats([l for sc in G for l in rewritten.get(sc["id"], [])], scenes, a, b)
    fl = [l for sc in G for l in faithful.get(sc["id"], [])]
    mg = {n: r for n, r in merged.items() if a <= n <= b}

    def code(ls):
        return code_checks(ctx, loc, bible, gp, parse_lines(ls, mg), prev_text)

    def nblock(ls):
        return [f for f in code(ls)[0] if f["severity"] == "chặn"]
    ckey = text_sha(json.dumps([text_sha(json.dumps(loc, ensure_ascii=False, sort_keys=True)), gp, lines, fl, prev_text, mg],
                               ensure_ascii=False))
    old = ctx.read(f"checks/group_{k:02d}.json")
    if old.get("key") == ckey:          # cùng văn bản vào → dùng lại kết quả (đổi code kiểm không sinh lại văn bản; G2 kiểm lại)
        return old
    t0 = time.time()
    from .local import long_lines
    c0, _ = code(lines)
    c0 += long_lines(ctx, bible, lines)          # câu quá dài: trước sửa ở bước cuốn chiếu, nay sửa chung lượt nhóm
    m0 = model_check(ctx, loc, sents, gp, lines, keys, f"check g{k}")
    ev = events if events is not None else extract_events(ctx, fl, f"events g{k}")
    e0 = confirm_events(event_findings(ev, lines), m0)
    cp0, share0 = copy_findings(lines, fl)
    d0, dst0 = dialogue_findings(sents, G, lines)
    fx = fix_lines(ctx, loc, sents, lines, c0 + m0 + e0 + cp0 + d0, keys, f"fix g{k}", recheck=nblock)
    lines2 = place_beats(fx["lines"], scenes, a, b)
    c1, stats = code(lines2)
    e1 = confirm_events(event_findings(ev, lines2), m0)
    cp1, share1 = copy_findings(lines2, fl)
    d1, dst1 = dialogue_findings(sents, G, lines2)
    parsed = parse_lines(lines2, mg)
    stats.update({"events": len(ev), "events_missing": len(e1), "copy_share": round(share1, 3), "dialogue": dst1,
                  "dialogue_before": dst0, "dialogue_lost": len(d1)})
    log(f"  viết lại · kiểm {k} (cảnh {gp['scenes'][0]}–{gp['scenes'][-1]}): code {sum(1 for f in c0 if f['severity'] == 'chặn')} → "
        f"{sum(1 for f in c1 if f['severity'] == 'chặn')} lỗi chặn; sự kiện thiếu {len(e0)} → {len(e1)}/{len(ev)}; "
        f"câu chép {share0:.0%} → {share1:.0%}; thoại thành kể {len(d0)} → {len(d1)}; model {sum(1 for f in m0 if f['severity'] in ('S1', 'S2', 'S3'))} lỗi; sửa {len(fx['ids'])} câu")
    res = {"pass": gp, "raw": "", "lines": lines2, "merged": mg, "text": parsed["text"], "cover": parsed["cover"], "stats": stats,
           "code_before": c0 + e0 + cp0 + d0, "code": c1, "issues": resolve(m0, fx) + e1 + cp1 + d1,
           "fix": {k2: fx[k2] for k2 in ("applied", "ids", "reason")}, "events": ev, "key": ckey}
    ctx.p("checks").mkdir(exist_ok=True)
    ctx.write(f"checks/group_{k:02d}.json", res)
    ctx.substep(f"3e kiểm bước 2 · nhóm {k}", t0)
    return res


# ---------------- cả hai bước ----------------
def run(ctx: Ctx, end_line: int | None = None, start_line: int = 1) -> dict:
    """→ {"passes": kết quả từng lượt kiểm bước 2, "sents", "loc", "bible", "keys", "faithful": kết quả bước 1, "sofar"}."""
    loc = ctx.read("localization.json")
    if not loc:
        raise TitiError("Chưa có localization.json")
    from .localize import bible_view
    sents, scenes, bible, keys = load_clean(ctx), load_scenes(ctx), bible_view(loc), ent_keys(loc)
    end = end_line or sents[-1]["n"]
    passes = plan_passes({"scenes": scenes}, sents, end, start_line)
    scs = [sc for sc in scenes if sc["to"] >= start_line and sc["from"] <= end]
    ctx.set_passes(len(passes), scenes=len(scs))
    t0 = time.time()
    f_res, pev = step1(ctx, loc, bible, sents, passes, keys, scenes)
    ctx.substep("3a bước 1 dịch chuẩn + kiểm + sửa", t0, f"{len(passes)} lượt")
    flines = [l for r in f_res for l in r["lines"]]
    merged = {int(n): v for r in f_res for n, v in (r.get("merged") or {}).items()}
    write_text(ctx.st.p("script_faithful.txt"), "\n".join(flines) + "\n")
    faithful = by_scene(flines, scs[0]["id"] if scs else 1)
    han = {s["n"]: han_count(s["zh"]) for s in sents}
    groups = group_scenes(scs, han)
    allev = [e for ev in pev for e in ev or []]
    events = [clean_events(events_for(allev, G[0]["from"], G[-1]["to"]), [l for sc in G for l in faithful.get(sc["id"], [])])
              for G in groups]          # sự kiện trích ngay trong lượt dịch chuẩn (không còn lượt trích riêng theo nhóm)
    rewritten, sofar = step2(ctx, loc, sents, scs, faithful, bible, keys)
    prevs, acc = [], ""
    for G in groups:              # đuôi trước mỗi lượt kiểm (lint nối mạch: [SCENE] trước câu nói đầu…)
        prevs.append(acc)
        a, b = max(G[0]["from"], start_line), min(G[-1]["to"], end)
        acc += parse_lines(place_beats([l for sc in G for l in rewritten.get(sc["id"], [])], scenes, a, b))["text"]
    log(f"Kiểm bước 2: {len(groups)} lượt kiểm (song song)")
    res = ctx.pmap(lambda k: check_group(ctx, loc, bible, sents, keys, k + 1, groups[k], scenes, rewritten, faithful, merged,
                                         prevs[k], start_line, end, events=events[k]), list(range(len(groups))))
    return {"passes": res, "sents": sents, "loc": loc, "bible": bible, "keys": keys, "faithful": f_res, "sofar": sofar}
