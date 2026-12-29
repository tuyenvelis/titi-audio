"""Gói đăng, hai bước:
- seo.plan (ngay sau G2, trước voice) — ĐÓNG BĂNG chữ: tiêu đề, từ khóa, mô tả ngắn, chữ thumbnail, nhãn sổ, hashtag, tag →
  upload/plan.json (kèm băm đầu vào). Tiêu đề = câu móc (titi hook); từ khóa phải hợp truyện.
- seo.pack (sau audio) — chương, phụ đề .srt (tải lên, không đốt vào hình), mốc quảng cáo, mô tả đủ → upload/metadata.{md,json}.
Mọi thứ ra stories/<id>/upload/."""
from __future__ import annotations

import re
import unicodedata

from .config import Config
from .project import Registry, Story
from .util import TitiError, log, mmss, nfc, read_json, srt_time, write_json, write_text

STOP = set("của và là thì mà cho với một những các có không được bị đã sẽ đang tôi cô anh em bà ông nó họ ta này đó khi rồi lại".split())


def check_title(cfg: Config, title: str, n: int, label: str | None = None) -> list[str]:
    """label: nhãn cuối tiêu đề (mặc định "| Ti Ti Audio Số n"; truyện bài tập: seo.title_label)."""
    T = cfg.channel["title"]
    label = label or T["label_format"].format(n=n)
    errs = []
    t = nfc(title).strip()
    if len(t) > T["max_chars"]:
        errs.append(f"dài {len(t)} ký tự (> {T['max_chars']})")
    if not t.endswith(label):
        errs.append(f"phải kết thúc bằng '{label}'")
    pre = T.get("prefix") or ""
    if pre and not t.startswith(pre):
        errs.append(f"phải bắt đầu bằng '{pre}'")
    hook = t[: -len(label)].strip() if t.endswith(label) else t
    hook = hook[len(pre):].strip() if pre and hook.startswith(pre) else hook
    if len(hook) < 15:
        errs.append("phần móc quá ngắn")
    if t.isupper():
        errs.append("không viết hoa toàn bộ")
    return errs


def ascii_fold(s: str) -> str:
    """Bỏ dấu tiếng Việt (đ → d)."""
    s = unicodedata.normalize("NFD", nfc(s).replace("đ", "d").replace("Đ", "D"))
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


def norm_hashtag(h: str) -> str:
    """'#truyện hào môn' / 'mẹ_chồng nàng-dâu' → '#TruyenHaoMon' / '#MeChongNangDau'. Đã ghép sẵn ('#TiTiAudio') thì giữ chữ hoa bên trong."""
    raw = ascii_fold(h.strip().lstrip("#"))
    parts = [w for w in re.split(r"[^0-9A-Za-z]+", raw) if w]
    if not parts:
        return ""
    return "#" + "".join(w[0].upper() + w[1:] for w in parts)


def build_hashtags(cfg: Config, draft_tags: list[str], motifs: list[str], keywords: list[str] | None = None) -> list[str]:
    """Cố định (#TiTiAudio #TruyenAudio) đứng đầu + 1–3 theo motif (bảng hashtags_by_motif, rồi hashtag LLM đề xuất)."""
    ch = cfg.channel
    fixed = [norm_hashtag(h) for h in ch.get("hashtags_fixed", ["#TiTiAudio", "#TruyenAudio"])]
    table = {ascii_fold(k).lower().replace(" ", "_"): v for k, v in (ch.get("hashtags_by_motif") or {}).items()}
    found: list[str] = []
    for m in list(motifs) + list(keywords or []):
        key = ascii_fold(m).lower().replace(" ", "_").replace("-", "_")
        for pat, tag in table.items():
            if pat in key:
                found.append(norm_hashtag(tag))
    found += [norm_hashtag(h) for h in draft_tags or []]
    seen = {x.lower() for x in fixed}
    extra = []
    for h in found:
        if h and h.lower() not in seen:
            seen.add(h.lower())
            extra.append(h)
    return (fixed + extra)[: int(ch.get("hashtags_max", 5))]


def strip_banned(text: str, banned: list[str]) -> tuple[str, list[str]]:
    """Bỏ câu kiểu hướng dẫn kênh ('tìm số truyện', 'kênh này sẽ…') khỏi đoạn mô tả. Trả (đoạn sạch, câu đã bỏ)."""
    sents = re.split(r"(?<=[.!?…])\s+", text.strip())
    keep, drop = [], []
    for x in sents:
        (drop if any(b.lower() in nfc(x).lower() for b in banned) else keep).append(x)
    return " ".join(keep).strip(), drop


def description_line1(hook: str, line1: str = "") -> str:
    """Dòng 1 mô tả: MỘT câu tự nhiên (seo_draft viết), không gạch nối thêm / lặp từ khóa (chủ kênh 02/12/2026), không lặp nguyên
    văn tiêu đề. Thiếu thì dùng câu móc."""
    if line1 and nfc(line1).strip().lower() != nfc(hook).strip().lower():
        return line1.strip()
    return hook.rstrip(" .") + "."


def _script_for_check(st: Story) -> str:
    out = []
    for l in st.p("script.txt").read_text(encoding="utf-8").splitlines():
        if l.startswith("[BEAT:"):
            out.append(l.split("]")[0] + "]")
        elif l.startswith(("[DẪN]", "[NAM", "[NỮ")):
            out.append(re.sub(r"^\[[^\]]*\]\s*", "", l))
    return "\n".join(out)


TITLE_IDS = re.compile(r"^(title|ab\d+|short\w+)$")      # chữ kiểu tiêu đề: chỉ sửa đúng cụm lệch bằng code
QUOTES = "\"“”«»'‘’"


def split_sentences(text: str) -> list[str]:
    return [x.strip() for x in re.split(r"(?<=[.!?…])\s+", nfc(text or "").strip()) if x.strip()]


def desc_rules(cfg: Config) -> dict:
    return cfg.channel.get("description_rules") or {}


def title_roles(cfg: Config, st: Story, title: str) -> list[str]:
    """Tên / vai trong tiêu đề gói mặc định (docs/SEO: mô tả phải gọi đúng như vậy). Từ điển: vai quen (config/title.yaml
    rank.familiar_roles) + channel.yaml description_rules.role_words + tên đã Việt hóa (cả tên, tên bỏ họ). Lấy cụm dài nhất."""
    from .iq.common import contains_phrase
    from .iq.title_kb import tcfg
    loc = read_json(st.p("adapt", "localization.json"), default={}) or {}
    vocab = [*((tcfg().get("rank") or {}).get("familiar_roles") or []), *(desc_rules(cfg).get("role_words") or [])]
    for pz in loc.get("persons") or []:
        nm = str(pz.get("name") or "").split()
        if nm:
            vocab += [" ".join(nm)] + ([" ".join(nm[1:])] if len(nm) > 2 else [])
    found = sorted({nfc(v).lower() for v in vocab if v and contains_phrase(title, v)}, key=len, reverse=True)
    return [f for f in found if not any(f != g and contains_phrase(g, f) for g in found)]


def code_problems(cfg: Config, items: dict[str, str], *, roles: list[str], primary: str) -> dict[str, str]:
    """Luật đo được bằng code (chủ kênh 02/12/2026): tên chương 3–8 chữ, không câu hỏi / trích thoại / bỏ lửng; mô tả gọi đúng
    tên/vai của tiêu đề gói mặc định; từ khóa chính trong `keyword_chars` ký tự đầu. → {id: lỗi} (gắn vào đúng câu cần sửa)."""
    from .iq.common import contains_phrase
    R = desc_rules(cfg)
    lo, hi = (int(x) for x in R.get("chapter_words") or [3, 8])
    out: dict[str, str] = {}
    for k, v in items.items():
        if k.startswith("ch"):
            n = len(v.split())
            why = []
            if not lo <= n <= hi:
                why.append(f"{n} chữ (cần {lo}–{hi})")
            if any(q in v for q in QUOTES) or re.search(r"[?!…]|\.\.\.", v):
                why.append("có dấu hỏi / chấm than / bỏ lửng / ngoặc kép (câu móc, trích thoại)")
            if why:
                out[k] = "tên chương: " + "; ".join(why)
    desc_ids = ["line1"] + sorted((k for k in items if re.fullmatch(r"sum\d+", k)), key=lambda k: int(k[3:]))
    desc_ids = [k for k in desc_ids if k in items]
    if not desc_ids:
        return out
    full = " ".join(items[k] for k in desc_ids)
    miss = [r for r in roles if not contains_phrase(full, r)]
    if miss:
        loc_terms = [*((__import__("titi.iq.title_kb", fromlist=["tcfg"]).tcfg().get("rank") or {}).get("familiar_roles") or []),
                     *(R.get("role_words") or [])]
        at = next((k for k in desc_ids if any(contains_phrase(items[k], t) for t in loc_terms)), desc_ids[0])
        out[at] = (out.get(at, "") + "; " if at in out else "") + \
            f"gọi nhân vật như tiêu đề gói mặc định: thiếu {', '.join('«' + m + '»' for m in miss)}"
    n_kw = int(R.get("keyword_chars", 200))
    if primary and not contains_phrase(full[:n_kw], primary):
        k0 = desc_ids[0]
        out[k0] = (out.get(k0, "") + "; " if k0 in out else "") + f"thiếu từ khóa chính «{primary}» trong {n_kw} ký tự đầu mô tả"
    return out


def verify_text(cfg: Config, st: Story, items: dict[str, str], *, roles: list[str] | None = None, primary: str = "",
                secondary: list[str] | None = None, title: str = "") -> dict:
    """Kiểm chữ đăng (docs/RULES.md §6) — tiêu đề các gói, tiêu đề Shorts, dòng đầu + từng câu tóm tắt, tên chương:
    1. code đo luật đo được (code_problems); 2. MỘT lượt model đối chiếu kịch bản đến từng chi tiết (vật, ai làm/ai chịu, số lượng,
    quan hệ) + kiểu tên chương + mô tả không nhập hai nhân vật làm một.
    Sửa MỘT vòng, chỉ các id trượt (SAI CÂU NÀO SỬA CÂU ĐÓ): chữ kiểu tiêu đề → code thay đúng cụm lệch (hooks.swap_phrase), không
    viết lại; câu mô tả / tên chương → seo_fix chỉ trả đúng các id lỗi (trả id khác = hủy lần sửa). Rồi kiểm lại một lượt; lỗi
    còn lại ghi cảnh báo, không dừng. Lượt model lỗi mãi → bỏ kiểm phần đó, ghi cảnh báo. → {items, check, fix, warnings}."""
    from . import resilience
    from .adapt.common import Ctx, tpl
    from .adapt.review import scene_lines
    from .hooks import fact_items, swap_phrase
    ctx = Ctx(cfg, st, practice=st.practice, group="seo")
    loc = read_json(st.p("adapt", "localization.json"), default={}) or {}
    people = "; ".join(f"{p.get('name')} · {p.get('role_short')} · {p.get('gender')}" for p in loc.get("persons") or [])
    script = _script_for_check(st)
    roles, secondary = list(roles or []), list(secondary or [])
    items = {k: re.sub(r"\s+", " ", str(v)).strip() for k, v in items.items() if str(v or "").strip()}

    def kind(k):
        return "tiêu đề" if TITLE_IDS.match(k) else "chương" if k.startswith("ch") else "mô tả"

    def run_check(its, step):
        rows = "\n".join(f"{k} · [{kind(k)}] {v}" for k, v in its.items())

        def val(d):
            got = {str(x.get("id")) for x in d.get("items") or []}
            assert set(its) <= got, f"thiếu id {sorted(set(its) - got)}"
        return resilience.optional(f"{step} (khớp kịch bản)", lambda: ctx.llm(
            tpl("seo_check", ITEMS=rows, PEOPLE=people, SCRIPT=script, TITLE=title or "(không có)",
                ROLES=", ".join(roles) or "(không có)"), role="check", step=step, as_json=True, validate=val))

    from .adapt.viet import era_hits
    era = str(loc.get("era") or "hiện_đại")

    def failures(its, v):
        bad = {k: w for k, w in code_problems(cfg, its, roles=roles, primary=primary).items()}
        for k, t in its.items():          # chữ đăng theo đúng thời đại đã chọn (chủ kênh 03/12/2026 sau p004)
            hits = era_hits(t, era)
            if hits:
                bad[k] = (bad[k] + "; " if k in bad else "") + f"lệch thời đại ({era.replace('_', ' ')}): {', '.join(hits[:3])}"
        swaps = {}
        for x in (v or {}).get("items") or []:
            k = str(x.get("id"))
            if k not in its or x.get("ok"):
                continue
            txt, sw = fact_items(x.get("sai") or ([{"cum": x.get("cum"), "dung": x.get("dung"), "ke": x.get("wrong")}]
                                                 if x.get("cum") else []))
            w = str(x.get("wrong") or "").strip() or "; ".join(txt)
            bad[k] = (bad[k] + "; " if k in bad else "") + w
            if sw:
                swaps[k] = sw
        return bad, swaps

    v = run_check(items, "seo.check")
    warns = []
    if v is None:
        resilience.note("bỏ kiểm", "chữ đăng chưa được đối chiếu kịch bản (model lỗi mãi)")
        warns.append("chữ đăng chưa được đối chiếu kịch bản (model lỗi mãi) — chỉ kiểm phần đo bằng code")
    bad, swaps = failures(items, v)
    log("  kiểm chữ đăng: " + ("đạt" if not bad else "trượt " + ", ".join(bad)))
    for k, w in bad.items():
        log(f"    ✗ {k} «{items[k]}»: {w}")
    fix = {"from": {}, "to": {}, "because": dict(bad), "changed": ""}
    new: dict[str, str] = {}
    for k in [k for k in bad if TITLE_IDS.match(k)]:            # tiêu đề: thay đúng cụm lệch, không viết lại câu
        t = items[k]
        for w_, r_ in swaps.get(k) or []:
            t = swap_phrase(t, w_, r_) or t
        if t != items[k]:
            new[k] = t
    fixable = {k: w for k, w in bad.items() if not TITLE_IDS.match(k)}
    if fixable:
        beats = "\n".join(f"{sid} · {next((re.sub(r'^\[[^\]]*\]\s*', '', l) for _, l in ls if l.startswith(('[DẪN]', '[NAM', '[NỮ'))), '')[:90]}"
                           for sid, ls in scene_lines(st.p("script.txt").read_text(encoding="utf-8")).items())
        probs = "\n".join(f"{k} · [{kind(k)}] {items[k]} · {w}" for k, w in fixable.items())
        ctxt = "\n".join(f"{k} · {items[k]}" for k in items if kind(k) == "mô tả")

        def val_fix(d):
            got = {k for k in d if k != "changed"}
            assert got == set(fixable), f"chỉ trả đúng các id lỗi {sorted(fixable)} (nhận {sorted(got)})"
            assert all(str(d.get(k) or "").strip() for k in fixable), "thiếu mục đã sửa"
            # luật đo bằng code áp ngay lên bản sửa (sai định dạng → model trả lại trong CÙNG lượt sửa, không thêm vòng)
            trial = {**items, **{k: re.sub(r"\s+", " ", str(d[k])).strip() for k in fixable}}
            left = {k: w for k, w in code_problems(cfg, trial, roles=roles, primary=primary).items() if k in fixable}
            assert not left, "bản sửa còn sai luật: " + "; ".join(f"{k}: {w}" for k, w in left.items())
        fx = resilience.optional("seo.fix (sửa đúng câu lỗi)", lambda: ctx.llm(
            # SCRIPT: cả kịch bản như lượt kiểm (p001 05/12/2026: chỉ có câu đầu mỗi cảnh → bản sửa chèn "cậu ấm" kèm tình tiết bịa)
            tpl("seo_fix", PROBLEMS=probs, PEOPLE=people, BEATS=beats, SCRIPT=script, TITLE=title or "(không có)", ROLES=", ".join(roles) or "(không có)",
                PRIMARY=primary or "(không có)", SECONDARY=", ".join(secondary) or "(không có)", DESC=ctxt or "(không có)"),
            role="seo", step="seo.fix", as_json=True, validate=val_fix))
        if fx:
            new |= {k: re.sub(r"\s+", " ", str(fx[k])).strip() for k in fixable}
            fix["changed"] = str(fx.get("changed") or "")
        else:
            warns.append("chưa sửa được câu chữ đăng (model lỗi mãi)")
    if new:
        fix["from"], fix["to"] = {k: items[k] for k in new}, dict(new)
        for k in new:
            log(f"  sửa {k}: «{items[k]}» → «{new[k]}»")
        items = {**items, **new}
        v2 = run_check(new, "seo.recheck") if v is not None else None
        still, _ = failures(items, None)                         # luật code: đo lại trên toàn bộ
        if v2 is not None:
            still2, _ = failures(new, v2)
            still = {**still, **{k: w for k, w in still2.items() if k in new}}
        bad = {**{k: w for k, w in bad.items() if k not in new}, **{k: w for k, w in still.items()}}
    warns += [f"{k} chưa đạt: {w}" for k, w in bad.items()]
    for w in warns:
        log(f"  ⚠ {w}")
    return {"items": items, "check": {"failed": bad, "raw": v} if v is not None else None, "fix": fix if new else None,
            "warnings": warns}


def words(s: str) -> set[str]:
    return {w for w in re.findall(r"\w+", nfc(s).lower()) if w not in STOP and len(w) > 1}


def title_core(title: str) -> str:
    """Phần câu móc của tiêu đề: bỏ tiền tố [..] đầu và nhãn "| Ti Ti Audio …" cuối."""
    t = re.sub(r"\|\s*ti\s*ti\s*audio.*$", "", nfc(title), flags=re.I).strip()
    return re.sub(r"^\s*\[[^\]]*\]\s*", "", t).strip()


def full_title(cfg: Config, core: str, label: str) -> str:
    """'CÂU MÓC | Ti Ti Audio Số N' (tiền tố title.prefix nếu có) — thumbnail dùng CÙNG câu móc (thumb.hook_of)."""
    pre = cfg.channel["title"].get("prefix") or ""
    return " ".join(x for x in (pre, core, label) if x)


def chapters(tl: dict, draft: dict) -> list[dict]:
    beat_at = {str(b["n"]): b["at"] for b in tl["beats"]}
    rows = []
    for c in draft.get("chapters") or []:
        at = beat_at.get(str(c.get("beat")))
        if at is not None:
            rows.append({"at": at, "label": c["label"].strip()})
    rows.sort(key=lambda r: r["at"])
    if rows:
        rows[0]["at"] = 0.0
    clean = []
    for r in rows:  # YouTube: chương đầu 0:00, mỗi chương ≥ 10 s
        if clean and r["at"] - clean[-1]["at"] < 10:
            continue
        clean.append(r)
    return clean


def ab_md(packs: list[dict]) -> list[str]:
    """Mục metadata.md: 3 gói A/B + hướng dẫn đặt thử trên YouTube Studio bản máy tính (video dài; Shorts không có A/B)."""
    if len(packs) < 2:
        return []
    L = ["", "## Thử A/B tiêu đề + thumbnail (YouTube Studio bản máy tính; chỉ video dài, Shorts không có)", "",
         f"Gói MẶC ĐỊNH (xếp hạng cao nhất) = gói {packs[0]['n']}: đăng video với tiêu đề và `upload/thumbnail.png` của gói này.", "",
         "| Gói | Tiêu đề (upload/ab/goi_N/title.txt) | Thumbnail |", "|---|---|---|"]
    L += [f"| {p['n']}{' (mặc định)' if k == 0 else ''} | {p['title'].replace('|', chr(92) + '|')} | `upload/ab/goi_{p['n']}/thumbnail.png` |"
          for k, p in enumerate(packs)]
    L += ["", "Cách đặt thử (chủ kênh tự làm trên máy tính):",
          "1. YouTube Studio trên **máy tính** → Nội dung → chọn video → Chi tiết.",
          "2. Ở phần tiêu đề / hình thu nhỏ chọn tính năng thử nghiệm (Test & compare / Thử nghiệm và so sánh), chọn thử **cả tiêu đề "
          "lẫn hình thu nhỏ**.",
          "3. Thêm đủ các gói trên: mỗi gói = tiêu đề trong `title.txt` + `thumbnail.png` CÙNG thư mục (không ghép chéo).",
          "4. Bắt đầu thử. **Không đổi tiêu đề, thumbnail hay mô tả khi đang thử** (làm hỏng kết quả).",
          "5. Có gói thắng → ghi lại để kho tiêu đề học: `titi iq ab <video_id|số truyện> <số gói thắng>`."]
    return L


def disclosure_lines(cfg: Config) -> list[str]:
    """Mục "Khai báo" của metadata.md: nhắc trả lời đúng câu hỏi nội dung đã thay đổi/tổng hợp của YouTube Studio."""
    return ["- YouTube Studio → Chi tiết → \"Nội dung đã thay đổi hoặc tổng hợp\": trả lời đúng thực tế — giọng đọc là giọng AI; "
            "hình là tranh minh họa do code vẽ, không chân thật, không phải người/cảnh thật.",
            "- Mô tả đã có dòng \"Giọng đọc được tạo bằng AI.\""]


def searchable(motif: str) -> bool:
    """Motif dùng được làm từ khóa / tag: cụm ngắn. Câu ghi chú của dàn ("âm thanh: tiếng gõ… (c2, c9)") thì không (Số 33, 29/12/2026)."""
    return not re.search(r"[:(;,]", motif) and 0 < len(motif.replace("_", " ").split()) <= 6


def build_tags(cfg: Config, n: int, motifs: list[str], keywords: list[str], seo_keywords: list[str] | None = None,
               label_variants: bool = True) -> list[str]:
    """Tag: biến thể nhãn số (bắt lỗi gõ) + cụm từ khóa thật của titi iq (chính + phụ, có dấu + không dấu)
    + từ khóa search intent của tiêu đề + motif của truyện + tag chung. ≤ 480 ký tự (bỏ từ cuối)."""
    tags = [t.format(n=n) for t in cfg.channel["label_tag_variants"]] if label_variants else []   # bài tập: không tag "số N"
    for k in seo_keywords or []:
        k = nfc(k).strip().lower()
        if k:
            tags += [k, ascii_fold(k)]
    tags += [k.strip().lower() for k in keywords if k.strip()]
    tags += [m.replace("_", " ").strip().lower() for m in motifs if m.strip()]
    tags += list(cfg.channel.get("tags_base") or [])
    tags = list(dict.fromkeys(tags))
    while len(", ".join(tags)) > 480:
        tags.pop()
    return tags


def story_corpus_of(st: Story, draft: dict) -> dict:
    """Vốn từ truyện cho titi iq (chọn từ khóa hợp truyện): bible (logline, motif, nhân vật, nhịp…), kịch bản, tiêu đề/tóm tắt R3."""
    from .iq.titles import story_corpus
    b = st.bible() if st.p("bible.json").exists() else {}
    texts = [b.get("logline", ""), b.get("title_seed", ""), " ".join(map(str, b.get("motif_tags") or [])),
             " ".join(map(str, b.get("five_lines") or [])), " ".join(map(str, b.get("twenty_lines") or [])),
             json_text(b.get("hook")), *[f"{c.get('name', '')} {c.get('role', '')}" for c in b.get("characters") or []],
             *[f"{x.get('event', '')} {x.get('function', '')}" for x in b.get("beats") or [] if isinstance(x, dict)],
             draft.get("summary", "")]
    sp = st.p("script.txt")
    if sp.exists():
        texts.append(re.sub(r"\[[^\]]*\]", " ", sp.read_text(encoding="utf-8")))
    return story_corpus([t for t in texts if t], b.get("family"))


def json_text(x) -> str:
    if isinstance(x, dict):
        return " ".join(json_text(v) for v in x.values())
    if isinstance(x, list):
        return " ".join(json_text(v) for v in x)
    return str(x) if isinstance(x, str) else ""


def shorts_md(shorts: list[dict]) -> list[str]:
    """Mục Shorts của metadata.md (titi shorts ghi lại mục này sau khi cắt — seo chạy trước visual/shorts)."""
    return (["## Shorts / TikTok", "",
             "Một bản dùng chung YouTube Shorts + TikTok. Khi đăng Short lên YouTube: gắn **Video liên quan** trỏ về video dài + "
             "bình luận ghim dẫn về video dài (Short kết ngang, không kêu gọi trong video).", ""]
            + [f"- `{s['file']}` ({s['duration']}s): {s['title']}" for s in shorts])


def frozen(st: Story) -> dict:
    """Bản chữ ĐÃ ĐÓNG BĂNG của truyện (upload/plan.json, sau `titi seo` / seo.plan): title, keyword, description_line1, summary,
    thumb_texts [{text, warnings}], label {num, title}, hashtags, tags. Chưa có → {}."""
    return read_json(st.p("upload", "plan.json"), default={}) or {}


def _sha1(p) -> str:
    import hashlib
    return hashlib.sha1(p.read_bytes()).hexdigest() if p.exists() else ""


FROZEN_KEYS = ["title", "keyword", "description_line1", "summary", "thumb_texts", "label", "hashtags", "tags", "ab", "shorts_hooks"]
# mục đóng băng đổi → bước phải làm lại
AFFECTS = {"title": ["seo_pack", "thumb", "qa"], "label": ["visual", "shorts", "qa"], "thumb_texts": ["thumb", "qa"],
           "keyword": ["seo_pack", "qa"], "description_line1": ["seo_pack", "qa"], "summary": ["seo_pack", "qa"],
           "hashtags": ["seo_pack", "qa"], "tags": ["seo_pack", "qa"], "ab": ["seo_pack", "thumb", "qa"],
           "shorts_hooks": ["shorts", "qa"]}
HEAVY = {"visual", "shorts"}   # bước dựng lại nặng → mới cần chủ kênh xác nhận ở terminal


def rebuild_estimate(cfg: Config, st: Story, steps: list[str]) -> dict:
    """Ước lượng phút làm lại từng bước (dựng hình ~150 khung/s trên máy 20 luồng; thumbnail ~3 phút với ComfyUI)."""
    tl = read_json(st.p("timeline.json"), default={}) or {}
    dur = float(tl.get("duration") or 0)
    fps = int((cfg.pipeline.get("visual") or {}).get("fps", 15))
    P = (read_json(st.p("shorts", "plan.json"), default={}) or {}).get("shorts") or []
    sh = sum(float(x.get("est_s", 45)) for x in P) or 45.0 * 3
    est = {"visual": dur * fps / 150 / 60 + 0.5, "shorts": sh * fps / 60 / 60 + 0.3 * max(1, len(P)),
           "thumb": 3.0, "seo_pack": 0.1, "qa": 0.5 + dur / 3600}
    return {s: round(est.get(s, 0.5), 1) for s in steps}


def confirm(st: Story, msg: str) -> bool:
    """Xác nhận ở terminal: gõ lại số truyện. Truyện bài tập: chỉ ghi log. Không có TTY → từ chối (TitiError)."""
    import sys
    if st.practice:
        log(f"  (bài tập) {msg} — tự đồng ý")
        return True
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        raise TitiError(f"{msg}\nCần xác nhận ở terminal (gõ lại số truyện) — chạy lại lệnh này trong cửa sổ dòng lệnh.")
    ans = input(f"{msg}\nGõ lại số truyện ({st.index}) để đồng ý, Enter để hủy: ").strip()
    if ans != str(st.index):
        raise TitiError("Đã hủy — giữ bản chữ đóng băng cũ.")
    return True


def story_corpus_full(st: Story, draft: dict) -> dict:
    """story_corpus_of + adapt/content_facts.json (sau G2): nhân vật, quan hệ, motif, nơi chốn, tiền, cao trào."""
    from .iq.titles import fold_words, story_corpus
    cf = read_json(st.p("adapt", "content_facts.json"), default={}) or {}
    base = story_corpus_of(st, draft)
    if not cf:
        return base
    extra = story_corpus([json_text(cf)])
    rels = " ".join(str(r.get("label", "")) for r in cf.get("relations") or [])
    married = base["married"]
    if cf.get("relations") is not None:
        w = set(fold_words(rels))
        married = bool(w & {"vo", "chong", "dau", "re", "thong"})
    return {"words": base["words"] | extra["words"], "bigrams": base["bigrams"] | extra["bigrams"],
            "awords": base.get("awords", set()) | extra["awords"], "abigrams": base.get("abigrams", set()) | extra["abigrams"],
            "married": married}


def title_label(cfg: Config, st: Story) -> str:
    """Nhãn cuối tiêu đề: "| Ti Ti Audio Số N"; nguồn chia nhiều tập (Story.episode) thêm " · Tập k" (các tập CHUNG câu móc).
    Truyện bài tập: ĐÚNG định dạng thật với số giả (Số 0) — dấu bài tập chỉ ở metadata + tên thư mục, không ở tiêu đề / thumbnail
    (chủ kênh 02/12/2026)."""
    out = cfg.channel["title"]["label_format"].format(n=0 if st.practice else st.index)
    ep = st.episode
    if int(ep.get("total") or 1) > 1:
        out += cfg.channel["title"].get("episode_format", " · Tập {k}").format(k=int(ep["n"]))
    return out


def plan(cfg: Config, st: Story) -> dict:
    """ĐÓNG BĂNG CHỮ ngay sau G2 (trước voice): tiêu đề, từ khóa, mô tả ngắn, chữ thumbnail, nhãn sổ, hashtag → upload/plan.json.
    Tiêu đề = câu móc đã chọn (titi hook) + nhãn, do code ghép. Từ khóa phải hợp truyện (iq.titles.relevant). Chạy lại mà mục
    đóng băng đổi → báo bước phải làm lại + phút ước tính, cần xác nhận (TTY; bài tập: chỉ log), rồi đánh dấu các bước đó ↻."""
    st.require("seo_plan")
    draft = read_json(st.p("seo_draft.json"), default={})
    n = st.index
    label = title_label(cfg, st)
    from .hooks import chosen as hook_chosen
    picked = hook_chosen(st)   # câu móc = dịch tiêu đề nguồn (titi hook) — luôn là tiêu đề
    if not picked:
        raise TitiError(f"Chưa có câu móc (upload/hooks.json) — chạy `titi hook {st.ref}`")
    title = full_title(cfg, title_core(picked), label)   # tiền tố + nhãn do code ghép
    errors = check_title(cfg, title, n, label=label)
    if errors:  # quá dài → cắt phần câu móc ở ranh giới chữ
        core = title_core(title)
        room = cfg.channel["title"]["max_chars"] - len(full_title(cfg, "", label)) - 1
        if len(core) > room:
            core = core[:room].rsplit(" ", 1)[0].rstrip(" ,")
        title = full_title(cfg, core, label)
        errors = check_title(cfg, title, n, label=label)
    motifs = [str(m) for m in (st.bible().get("motif_tags") or [])] if st.p("bible.json").exists() else []
    cf = read_json(st.p("adapt", "content_facts.json"), default={}) or {}
    motifs += [str(m) for m in cf.get("motifs") or [] if str(m) not in motifs]
    motifs = [m for m in motifs if searchable(m)]
    corpus = story_corpus_full(st, draft)
    from .iq.titles import relevant
    draft_kw = str(draft.get("keyword") or "")
    keywords = [draft_kw] if draft_kw and relevant(draft_kw, corpus)[0] else []
    iq = None
    try:
        from .iq import seo_iq
        iq = seo_iq.analyze(cfg, [draft_kw], motifs, corpus=corpus)
    except Exception as e:  # noqa: BLE001 — iq chỉ là phần thêm
        log(f"  ⚠ titi iq không chọn được từ khóa: {str(e)[:120]}")
    seo_kw = [k for k in ([iq["primary"]] + iq["secondary"] if iq else []) if k]
    primary = iq["primary"] if iq and iq["primary"] else (keywords[0] if keywords else "")
    hashtags = build_hashtags(cfg, draft.get("hashtags") or [], motifs, keywords + seo_kw)
    hook = title_core(title)
    banned = cfg.channel.get("description_banned") or []
    summary, dropped = strip_banned(draft.get("summary", ""), banned)
    line1, dropped1 = strip_banned(description_line1(hook, draft.get("description_line1", "")), banned)
    if dropped or dropped1:
        log(f"  bỏ {len(dropped) + len(dropped1)} câu kiểu hướng dẫn kênh khỏi mô tả")
    chs = {f"ch{c['beat']}": str(c.get("label") or "") for c in draft.get("chapters") or [] if c.get("beat") is not None}
    hk = read_json(st.p("upload", "hooks.json"), default={}) or {}
    packs = [p for p in hk.get("packages") or [] if p.get("text")]
    abx = {f"ab{p['n']}": title_core(p["text"]) for p in packs if title_core(p["text"]) != hook}
    sh = {f"short{x.get('k')}": str(x.get("hook") or "") for x in draft.get("shorts") or []}
    sums = {f"sum{i}": t for i, t in enumerate(split_sentences(summary), 1)}
    roles = title_roles(cfg, st, hook)
    V = verify_text(cfg, st, {"title": hook, **abx, **sh, "line1": line1, **sums, **chs}, roles=roles, primary=primary,
                    secondary=iq["secondary"] if iq else [], title=hook)
    VI = V["items"]
    line1 = VI.get("line1", line1)
    summary = " ".join(VI[k] for k in sorted((k for k in VI if re.fullmatch(r"sum\d+", k)), key=lambda k: int(k[3:]))) or summary
    chapter_rows = [{"beat": k[2:], "label": t} for k, t in VI.items() if k.startswith("ch")]
    shorts_hooks = {k[5:]: t for k, t in VI.items() if k.startswith("short")}
    if VI.get("title", hook) != hook:                              # cụm lệch chi tiết đã thay: tiêu đề mới phải còn hợp lệ
        t2 = full_title(cfg, VI["title"], label)
        if check_title(cfg, t2, n, label=label):
            log(f"  ⚠ tiêu đề sau khi sửa cụm lệch không hợp lệ ({'; '.join(check_title(cfg, t2, n, label=label))}) — giữ bản cũ")
        else:
            title, hook = t2, VI["title"]
    desc_warn: list[str] = list(V["warnings"])
    if iq and primary:
        from .iq.titles import check_description
        desc_warn += check_description(line1, summary, primary, iq["secondary"])
    for w in desc_warn[len(V["warnings"]):]:
        log(f"  ⚠ {w}")
    tags = build_tags(cfg, n, motifs, keywords, seo_kw, label_variants=not st.practice)
    from .thumb import hook_of   # chữ thumbnail = phần móc của tiêu đề đã chọn; đọc 168×94 trượt → ứng viên đạt ngắn hơn (docs/TITLE.md §7)
    thumb_texts = [{"text": hook_of(title), "warnings": []}]
    ab = []                                                         # gói A/B (chủ kênh 02/12/2026); gói mặc định = tiêu đề đã sửa
    for p in packs:
        core = hook if title_core(p["text"]) == title_core(hk.get("chosen") or "") or p["n"] == 1 else VI.get(f"ab{p['n']}", title_core(p["text"]))
        if len(full_title(cfg, core, label)) <= cfg.channel["title"]["max_chars"]:
            ab.append({"n": p["n"], "hook": core, "title": full_title(cfg, core, label)})
    from .visual import label_from_title
    new = {"title": title, "title_errors": errors, "keyword": {"primary": primary, "secondary": iq["secondary"] if iq else []},
           "description_line1": line1, "summary": summary, "thumb_texts": thumb_texts, "label": label_from_title(st, title),
           "hashtags": hashtags, "tags": tags, "practice": st.practice, "chapters": chapter_rows, "ab": ab,
           "shorts_hooks": shorts_hooks, "roles": roles,
           "text_check": {"failed": (V["check"] or {}).get("failed"), "fix": V["fix"], "checked": V["check"] is not None},
           "inputs": {"script.txt": _sha1(st.p("script.txt")), "bible.json": _sha1(st.p("bible.json")),
                      "seo_draft.json": _sha1(st.p("seo_draft.json")), "content_facts.json": _sha1(st.p("adapt", "content_facts.json"))}}
    if iq:
        new |= {"iq": {"primary": iq["primary"], "secondary": iq["secondary"], "rejected": iq.get("rejected", [])[:12],
                       "post_windows": iq["post_windows"], "post_note": iq.get("post_note", ""), "store_size": iq.get("store_size", 0),
                       "has_rivals": iq.get("has_rivals", False), "candidates": iq.get("candidates", [])[:10]}}
    new["description_warnings"] = desc_warn
    old = frozen(st)
    changed = [k for k in FROZEN_KEYS if old and old.get(k) != new.get(k)]
    if changed:
        steps = sorted({s for k in changed for s in AFFECTS[k] if st.done(s)}, key=lambda s: __import__("titi.project", fromlist=["STEPS"]).STEPS.index(s))
        if steps:
            est = rebuild_estimate(cfg, st, steps)
            msg = (f"Bản chữ đóng băng ĐỔI ({', '.join(changed)}): phải làm lại " + ", ".join(f"{s} ~{est[s]} phút" for s in steps)
                   + f" (tổng ~{round(sum(est.values()), 1)} phút).")
            if set(steps) & HEAVY:        # chỉ hỏi khi phải dựng lại video/Shorts; thumbnail/mô tả/qa thì tự làm (chủ kênh 06/12/2026)
                confirm(st, msg)
            else:
                log(f"  {msg} — tự làm lại (không đụng video/Shorts)")
            for s in steps:
                st.state["steps"][s]["status"] = "stale"
            st.save()
            new["rebuild"] = {"changed": changed, "steps": steps, "minutes": est}
    up = st.p("upload")
    up.mkdir(exist_ok=True)
    write_json(up / "plan.json", new)
    if not st.practice:
        Registry(cfg).set(n, title=title, status="planned")
    log(f"✔ upload/plan.json (đóng băng chữ) · {title}")
    st.mark("seo_plan", title=title)
    return new


def pack(cfg: Config, st: Story) -> dict:
    """Sau audio: chương, .srt, mốc quảng cáo, mô tả đủ (có chương), metadata.{md,json} — từ bản chữ đóng băng (plan.json)."""
    st.require("seo_pack")
    P = frozen(st)
    if not P:
        raise TitiError(f"Chưa đóng băng chữ (upload/plan.json) — chạy `titi seo {st.ref}`")
    tl = read_json(st.p("timeline.json"))
    draft = read_json(st.p("seo_draft.json"), default={})
    n = st.index
    title = P["title"]
    hook = re.sub(r"\|\s*ti\s*ti\s*audio.*$", "", title, flags=re.I).strip()
    chs = chapters(tl, {"chapters": P.get("chapters") or draft.get("chapters") or []})   # tên chương đã kiểm khớp kịch bản
    if len(chs) < 3:
        log("  ⚠ ít hơn 3 chương hợp lệ — YouTube sẽ không hiện chapters")
    desc = cfg.channel["description_template"].format(
        label=cfg.channel["label"], n=n if not st.practice else st.num_text, hook=hook, line1=P.get("description_line1") or hook,
        summary=P.get("summary", ""), chapters="\n".join(f"{mmss(c['at'])} {c['label']}" for c in chs), hashtags=" ".join(P["hashtags"]))
    up = st.p("upload")
    up.mkdir(exist_ok=True)
    srt = "\n".join(f"{k}\n{srt_time(l['start'])} --> {srt_time(l['end'])}\n{l['text']}\n" for k, l in enumerate(tl["lines"], 1))
    write_text(up / "captions.srt", srt)
    write_text(up / "chapters.txt", "\n".join(f"{mmss(c['at'])} {c['label']}" for c in chs) + "\n")
    write_text(up / "ad_breaks.txt", "\n".join(mmss(t) for t in tl["ad_breaks"]) + "\n")
    chj = [{"n": i + 1, "title": c["label"], "start": c["at"], "end": (chs[i + 1]["at"] if i + 1 < len(chs) else tl["duration"])} for i, c in enumerate(chs)]
    write_json(st.p("chapters.json"), chj)   # tương thích tools/yt/yt-report.mjs

    iq = P.get("iq")
    from .project import short_items
    shorts = short_items(cfg, st)
    md = [f"# {title}", "", f"Độ dài: {mmss(tl['duration'])} · Nhãn: {title_label(cfg, st).lstrip('| ')}"
          + (" · **BÀI TẬP** (số giả Số 0, không đăng)" if st.practice else ""), "",
          "## Tiêu đề (câu móc — đóng băng ở upload/plan.json)", title]
    if iq:
        from .iq import seo_iq
        md += [""] + seo_iq.md_section({**iq, "post_windows": iq.get("post_windows", [])}, P.get("description_warnings", []))
    elif P.get("description_warnings"):
        md += ["", "## Cảnh báo chữ đăng"] + [f"- ⚠ {w}" for w in P["description_warnings"]]
    md += ["", "## Mô tả", "```", desc.strip(), "```", "", "## Tag", ", ".join(P["tags"]), "", "## Hashtag", " ".join(P["hashtags"]), "",
           "## Chữ thumbnail"] + [f"- {t['text']}" + (f"  ⚠ {'; '.join(t['warnings'])}" if t["warnings"] else "") for t in P["thumb_texts"]]
    md += ab_md(P.get("ab") or [])
    md += ["", "## Mốc quảng cáo giữa video (dán vào YouTube Studio)", *[f"- {mmss(t)}" for t in tl["ad_breaks"]], "",
           "## Khai báo", *disclosure_lines(cfg), "- Tải `captions.srt` làm phụ đề (không đốt vào hình).", ""]
    if shorts:
        md += shorts_md(shorts)
    write_text(up / "metadata.md", "\n".join(md) + "\n")
    pkg = {"title": title, "title_errors": P.get("title_errors", []), "description": desc, "tags": P["tags"], "hashtags": P["hashtags"],
           "chapters": chs, "thumb_texts": P["thumb_texts"], "ab": P.get("ab") or [], "ad_breaks": tl["ad_breaks"], "practice": st.practice,
           "inputs": {"timeline.json": _sha1(st.p("timeline.json")), "plan.json": _sha1(up / "plan.json")}}
    if iq:
        pkg |= {"seo_keywords": P["keyword"],
                "post_windows": iq.get("post_windows", []), "description_warnings": P.get("description_warnings", [])}
    write_json(up / "metadata.json", pkg)
    if not st.practice:
        Registry(cfg).set(n, title=title, status="packaged")
    log(f"✔ upload/metadata.md · {title}")
    st.mark("seo_pack", title=title)
    return pkg


def build(cfg: Config, st: Story) -> dict:
    """Tương thích: plan (đóng băng chữ) + pack (khi đã có audio)."""
    P = plan(cfg, st)
    if st.done("audio"):
        return pack(cfg, st)
    return P
