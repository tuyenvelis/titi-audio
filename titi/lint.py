"""Kiểm tra tự động kịch bản trước DUYỆT 1 (docs/RULES.md §Kịch bản). Không gọi LLM.

Thời gian ước tính từ số âm tiết; sau khi có giọng thật, truyền `times` (giây bắt đầu từng sự kiện) để đo chính xác.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from .config import Config
from .script import Event, Script
from .textnorm import syllables
from .util import ROOT, mmss, nfc, read_yaml

GREETING = re.compile(r"\b(xin chào|chào mừng|chào các bạn|chào cả nhà)\b", re.I)
DIGIT = re.compile(r"\d")


@dataclass
class Issue:
    level: str          # error | warn
    rule: str
    message: str
    lineno: int = 0
    at: float | None = None

    def __str__(self) -> str:
        where = f"dòng {self.lineno}" if self.lineno else ""
        when = f"~{mmss(self.at)}" if self.at is not None else ""
        loc = " · ".join(x for x in (where, when) if x)
        return f"[{self.level.upper()}] {self.rule}: {self.message}" + (f" ({loc})" if loc else "")


@dataclass
class Report:
    issues: list[Issue] = field(default_factory=list)
    stats: dict = field(default_factory=dict)

    def add(self, level: str, rule: str, msg: str, ev: Event | None = None, at: float | None = None) -> None:
        self.issues.append(Issue(level, rule, msg, ev.lineno if ev else 0, at))

    @property
    def errors(self) -> list[Issue]:
        return [i for i in self.issues if i.level == "error"]

    @property
    def ok(self) -> bool:
        return not self.errors

    def text(self) -> str:
        head = "ĐẠT" if self.ok else f"CHƯA ĐẠT ({len(self.errors)} lỗi)"
        st = ", ".join(f"{k}={v}" for k, v in self.stats.items())
        return "\n".join([f"Lint: {head} · {st}", *map(str, self.issues)])


BANNED_CUE_RE = re.compile(r"\[\s*(cười|thở dài)\s*\]", re.I)   # chủ kênh 02/12/2026: bỏ thẻ phi ngôn ngữ khi đọc

def estimate_times(script: Script, spm: float, gaps: dict) -> list[float]:
    """Mốc bắt đầu (giây) của từng sự kiện, theo cùng quy tắc khoảng nghỉ mà timeline.py dùng."""
    t, out, prev_spk = 0.0, [], None
    for e in script.events:
        out.append(t)
        if e.is_speech:
            spk = e.key or e.speaker
            if prev_spk is not None and spk != prev_spk:
                t += gaps["speaker_change"]
            t += syllables(e.text) / (spm / 60.0) + gaps["line"]
            prev_spk = spk
        elif e.kind in ("NGẮT", "IM_LẶNG"):
            t += e.num()
        elif e.kind == "SCENE":
            t += gaps["scene"]
        elif e.kind == "AD_BREAK":
            t += gaps["ad_break"]
        elif e.kind == "PART":
            t += gaps["part"]
    out.append(t)  # tổng thời lượng ở phần tử cuối
    return out


def lint(script: Script, cfg: Config, bible: dict | None = None, times: list[float] | None = None, index: int | None = None) -> Report:
    R = cfg.pipeline["rules"]
    rep = Report()
    for pe in script.errors:
        rep.issues.append(Issue("error", "cú_pháp", f"{pe.message}: {pe.line[:80]}", pe.lineno))
    ev = script.events
    if not ev:
        rep.add("error", "rỗng", "Kịch bản không có sự kiện nào")
        return rep
    times = times or estimate_times(script, cfg.pipeline["tts"]["syllables_per_minute"], cfg.pipeline["timeline"]["gaps"])
    total = times[-1]

    # ---- mã hợp lệ ----
    chars = {c["key"]: c for c in (bible or {}).get("characters", [])}
    emotions = set(cfg.emotions)
    for e in ev:
        if e.kind == "SCENE" and e.value not in cfg.scene_codes:
            rep.add("error", "mã_cảnh", f"SCENE '{e.value}' không có trong config/scenes.yaml", e)
        elif e.kind == "ENV":
            rep.add("error", "mã_env", f"[ENV:{e.value}] đã bỏ (không dùng âm nền ở mọi ngữ cảnh) — xóa dòng", e)
        elif e.kind == "SFX":
            rep.add("error", "mã_sfx", f"[SFX:{e.value}] đã bỏ (kênh không dùng SFX — chỉ giọng) — xóa dòng", e)
        elif e.is_speech and e.speaker != "DẪN":
            if chars and e.key not in chars:
                rep.add("error", "nhân_vật", f"'{e.key}' không có trong bible.characters", e)
            if e.emotion not in emotions:
                rep.add("error", "cảm_xúc", f"cảm xúc '{e.emotion}' không hợp lệ ({', '.join(sorted(emotions))})", e)
        if e.is_speech and BANNED_CUE_RE.search(e.text or ""):
            rep.add("error", "thẻ_cảm_xúc", "thẻ [cười]/[thở dài] đã bỏ (làm méo giọng — cảm xúc ghi ở tag thoại) — xóa thẻ", e)
    # ---- [BEAT] rỗng (không câu lời nào tới [BEAT] kế) hoặc trùng số ----
    seen_beat: dict[str, int] = {}
    for i, e in enumerate(ev):
        if e.kind != "BEAT":
            continue
        if e.value in seen_beat:
            rep.add("error", "beat", f"[BEAT:{e.value}] trùng số (đã có ở dòng {seen_beat[e.value]})", e)
        seen_beat.setdefault(e.value, e.lineno)
        nxt = next((j for j in range(i + 1, len(ev)) if ev[j].kind == "BEAT"), len(ev))
        if not any(x.is_speech for x in ev[i + 1:nxt]):
            rep.add("error", "beat", f"[BEAT:{e.value}] rỗng — không có câu lời nào trước nhịp kế", e)
    if not script.of("SCENE") or ev[0].kind not in ("PART", "BEAT", "SCENE", "NL"):
        if not script.of("SCENE"):
            rep.add("error", "mã_cảnh", "Kịch bản không có [SCENE:...] nào")
    first_speech = next((i for i, e in enumerate(ev) if e.is_speech), None)
    first_scene = next((i for i, e in enumerate(ev) if e.kind == "SCENE"), None)
    if first_speech is not None and (first_scene is None or first_scene > first_speech):
        rep.add("error", "mã_cảnh", "Phải có [SCENE:...] trước câu nói đầu tiên", ev[first_speech])

    # ---- hook: không chào hỏi trong 40 giây đầu ----
    for i, e in enumerate(ev):
        if times[i] > 40:
            break
        if e.is_speech and GREETING.search(e.text):
            rep.add("error", "hook", "Không mở đầu bằng lời chào / giới thiệu kênh", e, times[i])

    # ---- năng lượng ----
    nl = [(times[i], e.value, e) for i, e in enumerate(ev) if e.kind == "NL"]
    if not nl:
        rep.add("warn", "năng_lượng", "Không có tag [NL:...] nào")
    for (t0, v0, e0), (t1, _, _) in zip(nl, nl[1:] + [(total, "", None)]):
        if t1 - t0 > R["energy_plateau_max_min"] * 60:
            rep.add("warn", "năng_lượng", f"[NL:{v0}] kéo dài {mmss(t1 - t0)}", e0, t0)
    flat_run, last_val, run_start = 0, None, 0.0
    for t0, v, e0 in nl:  # cùng mức liên tiếp qua nhiều tag
        if v == last_val and t0 - run_start > R["energy_plateau_max_min"] * 60:
            rep.add("warn", "năng_lượng", f"Liên tiếp mức {v} từ ~{mmss(run_start)}", e0, t0)
        if v != last_val:
            last_val, run_start = v, t0

    # ---- lời gọi tên đứng một mình ("Tú,", "Võ Đức Tú,") → phải gộp vào câu ngay sau của cùng người nói ----
    if bible:
        for e in ev:
            if e.is_speech and e.speaker != "DẪN" and lone_vocative(e.text, bible):
                rep.add("error", "gọi_tên_lẻ", f"dòng thoại chỉ có lời gọi «{_plain(e.text)}» — gộp vào câu ngay sau của cùng người "
                        "nói thành một dòng", e)

    # ---- thoại / dẫn ----
    sp = [(i, e) for i, e in enumerate(ev) if e.is_speech]
    syl_total = sum(syllables(e.text) for _, e in sp) or 1
    syl_dialog = sum(syllables(e.text) for _, e in sp if e.speaker != "DẪN")
    ratio = syl_dialog / syl_total
    lo, hi = R["dialogue_ratio"]
    if not lo <= ratio <= hi:
        rep.add("warn", "tỉ_lệ_thoại", f"Thoại chiếm {ratio:.0%} (mục tiêu {lo:.0%}–{hi:.0%})")
    run0 = None
    for i, e in sp + [(len(ev) - 1, None)]:
        if e is not None and e.speaker == "DẪN":
            run0 = times[i] if run0 is None else run0
        else:
            if run0 is not None and times[i] - run0 > R["narration_run_max_s"]:
                rep.add("warn", "dẫn_dài", f"Lời dẫn liền {times[i] - run0:.0f}s không có thoại", at=run0)
            run0 = None

    # ---- câu ----
    closing = nfc(str(cfg.channel.get("closing") or "")).strip()     # câu kết cố định (channel.yaml) — chữ của kênh, không kiểm độ dài
    for i, e in sp:
        n = syllables(e.text)
        lim = R["max_syllables_narration"] if e.speaker == "DẪN" else R["max_syllables_dialogue"]
        if n > lim and not (closing and nfc(e.text).strip() == closing):
            rep.add("warn", "câu_dài", f"{n} âm tiết (> {lim}): {e.text[:60]}…", e, times[i])
        if DIGIT.search(e.text):
            rep.add("warn", "chữ_số", f"Có chữ số, nên viết bằng chữ: {e.text[:60]}", e, times[i])
        low = nfc(e.text).lower()
        for b in cfg.banned:
            if b.lower() in low:
                rep.add("warn", "sáo_ngữ", f"'{b}'", e, times[i])

    # ---- quảng cáo ----
    ads = [times[i] for i, e in enumerate(ev) if e.kind == "AD_BREAK"]
    if total > 8 * 60 and not ads:
        rep.add("warn", "ad_break", "Video trên 8 phút nhưng không có [AD_BREAK]")
    for a, b in zip([0.0] + ads, ads):
        if b - a < R["ad_break_min_gap_min"] * 60:
            rep.add("warn", "ad_break", f"Hai điểm quảng cáo cách {mmss(b - a)} (< {R['ad_break_min_gap_min']} phút)", at=b)

    # ---- đoạn kết ----
    label = cfg.channel["label"]
    tail = " ".join(e.text for _, e in sp[-6:]).lower()
    if label.lower() not in tail or not ("truyện số" in tail or "bài tập luyện chuyển thể" in tail):   # bài tập: titi/adapt/review.finalize
        rep.add("warn", "kết", f"Thiếu câu nhãn 'Đây là {label}, truyện số …' ở cuối")
    elif index is not None and str(index) not in tail and syllables(str(index)) and _num_words(index) not in tail:
        rep.add("warn", "kết", f"Câu nhãn cuối không nói đúng số {index}")

    # ---- nhắc tên kênh giữa video (chống reup) ----
    spm = cfg.pipeline["tts"]["syllables_per_minute"]
    lab = label.lower()
    tail_idx = {id(e) for _, e in sp[-6:]}
    mids = [(times[i], e) for i, e in enumerate(ev) if e.is_speech and lab in e.text.lower() and id(e) not in tail_idx]
    rep.stats["nhắc_kênh"] = len(mids) + (1 if lab in tail else 0)
    min_at = float(R.get("channel_mention_after_min", 8)) * 60
    win = float(R.get("channel_mention_window_s", 90))
    max_s = float(R.get("channel_mention_max_s", 5))
    ad0 = next((times[i] for i, e in enumerate(ev) if e.kind == "AD_BREAK"), None)
    if total >= min_at + 60:
        if not mids:
            rep.add("error", "nhắc_kênh", f"Thiếu câu nhắc tên kênh giữa video (sau phút {min_at / 60:.0f}, gần AD_BREAK đầu, ≤ {max_s:.0f}s), "
                    f"vd \"Bạn đang nghe {label}.\"")
        for t, e in mids:
            if t < min_at:
                rep.add("warn", "nhắc_kênh", f"Câu nhắc tên kênh ở {mmss(t)} — nên sau phút {min_at / 60:.0f}", e, t)
            if ad0 is not None and abs(t - ad0) > win:
                rep.add("warn", "nhắc_kênh", f"Câu nhắc tên kênh cách AD_BREAK đầu {abs(t - ad0):.0f}s (> {win:.0f}s)", e, t)
            if syllables(e.text) / (spm / 60.0) > max_s:
                rep.add("warn", "nhắc_kênh", f"Câu nhắc tên kênh dài ~{syllables(e.text) / (spm / 60.0):.1f}s (> {max_s:.0f}s)", e, t)
        if len(mids) > 1:
            rep.add("warn", "nhắc_kênh", f"Nhắc tên kênh {len(mids)} lần giữa video — chỉ cần 1", mids[1][1], mids[1][0])

    # ---- gia phả + danh xưng (chỉ khi bible có family) ----
    kin_check(rep, script, bible or {}, cfg)

    # ---- sổ tiền, xưng hô ngoài gia đình (chỉ khi bible có money / family.ties). Luật "giới thiệu nhân vật lần đầu" đã bỏ 12/2026:
    # nhân vật được biết qua hành động / lời nói (prompts/adapt_translate.md); chỗ nghe không rõ ai do lượt kiểm model bắt. ----
    address_check(rep, script, bible or {}, cfg)
    foster_check(rep, script, bible or {}, cfg)     # mẹ nuôi chỉ khi cây có nhận nuôi; vợ của bố không "bà <tên>"

    rep.stats = {**rep.stats, **{
        "thời_lượng": mmss(total),
        "câu": len(sp),
        "thoại": f"{ratio:.0%}",
        "ad_break": len(ads),
    }}
    return rep


# ---------------- Việt hóa (mô tả cho ảnh thumbnail) ----------------
def _wb(term: str) -> str:
    return rf"(?<!\w){re.escape(term)}(?!\w)"


def find_terms(text: str, terms) -> list[str]:
    """Các từ trong `terms` xuất hiện trong text (chữ thường, NFC, theo ranh giới từ)."""
    low = nfc(text or "").lower()
    return [w for w in terms if w and re.search(_wb(nfc(str(w)).lower()), low)]


def char_names(bible: dict) -> dict[str, set[str]]:
    """Tên gọi (viết hoa, như trong mô tả) → các key nhân vật mang tên đó; biến thể tuổi mang tên của nhân vật gốc."""
    hon = {h.lower() for h in guard().get("honorifics", [])}
    chars = {c["key"]: c for c in bible.get("characters", []) if isinstance(c, dict) and c.get("key")}
    out: dict[str, set[str]] = {}
    for k, c in chars.items():
        base = chars.get(str(c.get("variant_of") or ""), {})
        names = set()
        for src in (k, base.get("key", "")):   # "bà_Lan" → "Lan"; "Minh_Anh" → "Minh Anh" (tên ghép giữ nguyên, tránh khớp "Anh")
            parts = [x for x in re.split(r"[_\s]+", src) if x and x.lower() not in hon and not re.search(r"\d", x)]
            parts = [x for x in parts if x[:1].isupper()]
            if parts:
                names.add(" ".join(parts))
        for src in (c.get("name"), base.get("name")):
            if src:
                w = str(src).split()
                names.add(" ".join(w[-2:]) if len(w) >= 2 and w[-1].lower() in hon else w[-1])
        for n in names:
            out.setdefault(nfc(n), set()).add(k)
    return out


VOCATIVE_EXTRA = {"ơi", "này", "à", "sếp", "giám", "đốc", "trưởng", "phòng", "tổng", "mọi", "người"}


def _plain(text: str) -> str:
    return re.sub(r"⟦[^⟧]*⟧", "", nfc(text)).strip()


def lone_vocative(text: str, bible: dict) -> bool:
    """Câu thoại CHỈ có tên / xưng hô + dấu phẩy (vd. "Tú,", "Võ Đức Tú,", "Chị Giang ơi,")."""
    t = _plain(text)
    if not t.endswith(",") or len(t) > 40:
        return False
    words = [w.lower() for w in _TOK.findall(t[:-1])]
    if not words:
        return False
    names = {w.lower() for c in bible.get("characters") or [] if isinstance(c, dict)
             for w in _TOK.findall(" ".join(str(c.get(k) or "") for k in ("name", "key")).replace("_", " "))}
    ok = names | {h.lower() for h in guard().get("honorifics", [])} | VOCATIVE_EXTRA
    return all(w in ok for w in words)


# ---------------- gia phả / danh xưng (titi/kinship.py, config/kinship.yaml) ----------------
_TOK = re.compile(r"\w+")


def kin_check(rep: Report, script: Script, bible: dict, cfg: Config) -> None:
    """Lỗi chặn: cây gia phả sai (cấu trúc, họ, tuổi, thứ, nội-ngoại kép, nhân vật ngoài cây); danh xưng sai quan hệ khi đi kèm
    tên/thứ hoặc câu có người nghe; câu có danh xưng trần thiếu @người_nghe; lời dẫn ngôi thứ ba dùng danh xưng trần."""
    from .kinship import Family, terms_cfg
    fam = Family.from_bible(bible)
    if fam is None:
        return
    KR = (cfg.pipeline.get("rules") or {}).get("kinship") or {}
    if KR.get("enabled") is False:
        return
    chars = [c["key"] for c in bible.get("characters", []) if isinstance(c, dict) and c.get("key")]
    for msg in fam.check(KR, chars):
        rep.add("error", "gia_phả", msg)
    T = terms_cfg()
    thim = T["regions"][fam.region]["thim"]
    terms = sorted(T["lint_terms"], key=len, reverse=True)
    rx = re.compile(r"(?<!\w)(" + "|".join(re.escape(x) for x in terms) + r")(?!\w)", re.I)
    after_no = {nfc(x).lower() for x in T.get("not_kin_after", [])}
    before_no = {nfc(x).lower() for x in T.get("not_kin_before", [])}
    thus = set(T["order_names"]) | {T.get("youngest", "Út")}

    def base(term: str) -> str:
        t = term.lower()
        if t in ("thiếm", "thím"):
            return thim
        return t.split()[0] if t.split()[0] in ("bác",) else t

    def addr_ok(r, term: str) -> bool:
        t = term.lower()
        if t.startswith(("ông ", "bà ")):          # ông nội / bà ngoại…
            return r.label == t
        a = "thím" if r.address in ("thím", "thiếm") else r.address
        return a == ("thím" if base(t) in ("thím", "thiếm") else base(t))

    def has_thu(k: str, w: str) -> bool:
        """k mang thứ w: thứ của chính k, hoặc thứ của vợ / chồng (thím Ba là vợ chú Ba, mợ Hai là vợ cậu Hai, dượng Tư là chồng dì Tư)."""
        return fam.persons[k]["thu"] == w or any(fam.persons.get(s, {}).get("thu") == w for s in fam.spouses.get(k, ()))

    def calls_ok(x: str, k: str, term: str) -> bool:
        """x gọi k bằng `term` đúng cây — trực tiếp, hoặc GỌI THEO CON (miền Nam phổ biến: vợ gọi em chồng "chú Ba", anh gọi em
        trai "chú Ba" theo cách con mình gọi; chủ kênh 18/12/2026)."""
        if (r := fam.relation(x, k)) and addr_ok(r, term):
            return True
        if (a := fam.address(x, k)) and base(term) in (a.get("calls") or []) + (a.get("narr") or []):
            return True              # ngoài gia đình theo family.ties: "chú Tư" gọi ông bán mít có thứ Tư (Số 2, 27/12)
        return any((r := fam.relation(c, k)) and addr_ok(r, term) for c in fam.children(x) if c != k)

    def anyone_calls(y: str, term: str) -> bool:
        return any((r := fam.relation(a, y)) and addr_ok(r, term) for a in fam.persons)

    for e in script.events:
        if not e.is_speech:
            continue
        if e.listener and fam.key(e.listener) not in fam.persons and e.listener not in chars:
            rep.add("error", "danh_xưng", f"người nghe '@{e.listener}' không có trong bible/cây gia phả", e)
        if e.speaker == "DẪN":
            x = fam.pov or None
        else:
            x = fam.key(e.key)
        text = nfc(e.text)
        seen = set()
        quoted = [q.span() for q in re.finditer(r'"[^"]*"|“[^”]*”', text)]   # lời người khác được trích nguyên văn
        third: set[str] = set()      # danh xưng đã dùng trong câu để nhắc người thứ ba ("Chú Ba lo…, chú đi hỏi…")
        for m in rx.finditer(text):
            term = m.group(1)
            if any(a <= m.start() < b for a, b in quoted):
                continue             # "Để chú lo" ba đọc lại tin nhắn của chú: danh xưng của người viết, không của người nói
            prev = _TOK.findall(text[:m.start()])
            nxt = _TOK.findall(text[m.end():])
            mm = re.match(r"[ \t]+(\w+)", text[m.end():])       # chỉ từ liền sau (không qua dấu câu)
            w = mm.group(1) if mm else ""
            if prev and prev[-1].lower() in before_no:
                continue
            key = (term.lower(), w)
            if key in seen:
                continue
            seen.add(key)
            shown = f"{term} {w}".strip()
            if w in thus:                                             # "cậu Hai", "dì Út"
                if x:
                    ok = [k for k in fam.persons if has_thu(k, w) and calls_ok(x, k, term)]
                    if any(k != fam.key(e.listener or "") for k in ok):
                        third.add(base(term))
                    if not ok:
                        rel = [(k, fam.relation(x, k)) for k in fam.persons if has_thu(k, w) and fam.relation(x, k)]
                        hint = "; ".join(f"{k} là {r.label} của {x} → \"{r.address} {w}\"" for k, r in rel) or "không ai trong cây khớp"
                        rep.add("error", "danh_xưng", f"\"{shown}\": {x} không có {term.lower()} thứ {w} ({hint})", e)
                elif not any(has_thu(k, w) and anyone_calls(k, term) for k in fam.persons):
                    rep.add("error", "danh_xưng", f"\"{shown}\": không ai trong cây là {term.lower()} có thứ {w}", e)
                continue
            if w[:1].isupper():                                          # danh xưng + tên (viết hoa)
                ys = fam.by_given(w)
                if not ys:
                    rep.add("error", "danh_xưng", f"\"{shown}\": '{w}' không có trong cây gia phả (người ngoài cây)", e)
                    continue
                if x:
                    rels = [(y, fam.relation(x, y)) for y in ys]
                    kin = [(y, r) for y, r in rels if r]
                    if kin and not any(addr_ok(r, term) for _, r in kin):
                        y, r = kin[0]
                        rep.add("error", "danh_xưng", f"\"{shown}\": {y} là {r.label} của {x} → gọi \"{r.address} {w}\", "
                                f"không phải \"{term.lower()}\"", e)
                elif not any(anyone_calls(y, term) for y in ys):
                    rep.add("error", "danh_xưng", f"\"{shown}\": {w} không là {term.lower()} của ai trong cây", e)
                continue
            if w.lower() == T.get("of_word", "của") and len(nxt) > 1:   # "cậu của Bảo"
                zs = fam.by_given(nxt[1])
                if not any(fam.relation(z, y) and addr_ok(fam.relation(z, y), term) for z in zs for y in fam.persons):
                    rep.add("error", "danh_xưng", f"\"{term} của {nxt[1]}\": {nxt[1]} không có ai là {term.lower()} trong cây", e)
                continue
            if w.lower() in after_no:
                continue
            # danh xưng trần
            if e.speaker == "DẪN":
                if not x:
                    rep.add("error", "danh_xưng", f"lời dẫn ngôi thứ ba dùng danh xưng trần \"{term}\" — kèm tên hoặc \"{term.lower()} của <tên>\"", e)
                elif not any((r := fam.relation(x, y)) and addr_ok(r, term) for y in fam.persons) and not any(
                        (a := fam.address(x, y)) and base(term) in (a.get("calls") or []) + (a.get("narr") or [])
                        for y in fam.persons):     # ngoài gia đình: "chú Tân" theo bảng xưng hô (family.ties) là hợp lệ
                    rep.add("error", "danh_xưng", f"lời dẫn (ngôi thứ nhất: {x}) gọi \"{term}\" nhưng {x} không có {term.lower()} trong cây", e)
                continue
            if base(term) in third and w.lower() != "ơi":
                continue             # nhắc lại người thứ ba vừa gọi đủ trong câu
            if not e.listener:
                rep.add("error", "danh_xưng", f"câu có danh xưng \"{term}\" không kèm tên — thêm người nghe vào tag, "
                        f"dạng [{e.speaker}:{e.key}|{e.emotion} @key]", e)
                continue
            r = fam.relation(x, e.listener)
            lk = fam.key(e.listener)
            vocative = not prev or re.search(r"[.!?…,:;]\s*$", text[:m.start()]) or w.lower() == "ơi"
            if not vocative and any(y != lk and ((q := fam.relation(lk, y)) and addr_ok(q, term) or calls_ok(x, y, term))
                                    for y in fam.persons):
                continue          # nhắc người thứ ba theo vai người nghe: bố nói với con "về thăm bà nội" (bà nội của người nghe);
                                  # hoặc theo vai người nói: con nói với ba "ba để chú rút" (chú của người nói);
                                  # lời gọi (đầu câu / sau dấu câu / "… ơi") vẫn phải đúng quan hệ người nói – người nghe
            if r and not addr_ok(r, term) and (r.self_term or "").lower() != base(term):
                rep.add("error", "danh_xưng", f"{x} gọi {fam.key(e.listener)} là \"{r.address}\" ({fam.key(e.listener)} là {r.label} "
                        f"của {x}), xưng \"{r.self_term}\" — câu dùng \"{term}\"", e)


_GUARD: dict | None = None


def guard() -> dict:
    """config/vn_guard.yaml (đọc một lần): danh xưng, từ ghép trùng chữ đầu tên…"""
    global _GUARD
    if _GUARD is None:
        _GUARD = read_yaml(ROOT / "config" / "vn_guard.yaml")
    return _GUARD


# ---------------- tên nhân vật trong lời ----------------
def _name_compounds() -> set[str]:
    return {nfc(x).lower() for x in guard().get("name_compounds", [])}


def name_index(bible: dict) -> list[tuple[str, str]]:
    """[(tên viết hoa như trong câu, key gốc)] — dài trước; tên ngắn trùng giữa hai người khác nhau thì bỏ (chỉ khớp tên dài)."""
    chars = {c["key"]: c for c in bible.get("characters", []) if isinstance(c, dict) and c.get("key")}
    base = {k: (c.get("variant_of") or k) for k, c in chars.items()}
    pairs: dict[str, set] = {}
    for nm, ks in char_names(bible).items():
        pairs.setdefault(nm, set()).update(base.get(k, k) for k in ks)
    for k, c in chars.items():
        full = nfc(str(c.get("name") or "")).strip()
        if full and len(full.split()) >= 2:
            pairs.setdefault(full, set()).add(base[k])
            pairs.setdefault(" ".join(full.split()[-2:]), set()).add(base[k])
    out = [(nm, next(iter(ks))) for nm, ks in pairs.items() if len(ks) == 1 and nm[:1].isupper()]
    return sorted(out, key=lambda x: -len(x[0]))


def role_index(bible: dict) -> list[tuple[str, str]]:
    """[(cách gọi vai, key)] — bible.characters[].role_short ≥ 2 chữ, chỉ một người mang ("bà chủ tịch" → Thảo). Lời dẫn gọi bằng
    vai cũng là nhắc tới người đó (đại từ "… ấy" ở câu sau chỉ người này)."""
    by: dict[str, set] = {}
    for c in bible.get("characters", []):
        if isinstance(c, dict) and c.get("key") and not c.get("variant_of"):
            r = nfc(str(c.get("role_short") or "")).strip().lower()
            if len(r.split()) >= 2:
                by.setdefault(r, set()).add(c["key"])
    return sorted(((r, next(iter(ks))) for r, ks in by.items() if len(ks) == 1), key=lambda x: -len(x[0]))


def role_mentions(text: str, roles: list[tuple[str, str]]) -> list[str]:
    low = nfc(text).lower()
    return [k for r, k in roles if re.search(rf"(?<!\w){re.escape(r)}(?!\w)", low)]


def mentions(text: str, idx: list[tuple[str, str]], compounds: set[str] | None = None) -> list[tuple[int, str, str]]:
    """Tên nhân vật trong câu → [(vị trí, tên, key)] (phân biệt hoa thường, theo ranh giới từ, bỏ từ ghép như "Bảo vệ")."""
    t = nfc(text)
    taken: list[tuple[int, int]] = []
    out = []
    comp = compounds if compounds is not None else _name_compounds()
    for nm, k in idx:
        for m in re.finditer(rf"(?<!\w){re.escape(nm)}(?!\w)", t):
            a, b = m.start(), m.end()
            if any(a < y and x < b for x, y in taken):
                continue
            nxt = re.match(r"[ \t]+(\w+)", t[b:])
            if nxt and f"{nm} {nxt.group(1)}".lower() in comp:
                continue
            taken.append((a, b))
            out.append((a, nm, k))
    return sorted(out)


# ---------------- xưng hô ngoài gia đình (family.ties) ----------------
_SKIP_BEFORE = {"các", "chúng", "những", "mấy", "mọi", "anh", "chị", "em", "cô", "chú", "bác", "ông", "bà", "thầy", "cậu", "dì", "mợ",
                "hai", "ba", "bốn", "năm"}
_NARR_PRO = ("anh", "chị", "em", "cô", "cậu", "ông", "bà", "chú", "bác", "dì", "mợ", "dượng", "thím")
_MALE_PRO, _FEMALE_PRO = {"anh", "cậu", "ông", "chú", "bác", "hắn", "gã", "dượng"}, {"chị", "cô", "bà", "dì", "mợ", "thím"}
# người mới nêu trong câu (không phải họ hàng trong cây) — "<đại từ> ấy" sau đó chỉ người này, không đoán theo câu trước
_NEW_REF = re.compile(r"\b(?:người yêu|bạn gái|bạn trai|người tình|vợ sắp cưới|chồng sắp cưới|người phụ nữ|người đàn ông|cô gái|chàng trai)\b",
                      re.I)
_KIN_NARR = {"cô", "cậu", "ông", "bà", "chú", "bác", "dì", "mợ", "dượng", "thím"}   # danh xưng họ hàng dùng làm đại từ lời dẫn


def _bare_tokens(text: str, words, skip_after: set) -> list[tuple[int, str, str]]:
    """Đại từ trần trong câu → [(vị trí, từ như viết, từ liền sau)]. Bỏ khi đứng sau "các/chúng/anh…" hoặc trước "ấy/ta/gái/trai…"
    hoặc trước tên riêng (viết hoa)."""
    t = nfc(text)
    out = []
    for m in re.finditer(r"\w+", t):
        w = m.group(0)
        lw = w.lower()
        if lw not in words:
            continue
        prev = re.findall(r"\w+", t[:m.start()])
        if prev and prev[-1].lower() in (_SKIP_BEFORE if lw != "tôi" else {"chúng"}) and not re.search(r"[,.;:!?]\s*$", t[:m.start()]):
            continue
        nx = re.match(r"[ \t]+(\w+)", t[m.end():])
        n = nx.group(1) if nx else ""
        out.append((m.start(), w, n))
    return out


def display_name(bible: dict, fam, key: str) -> str:
    """Tên gọi trong lời kể: phần tên của key ("Khải_Minh" → "Khải Minh", "Vũ_Bảo" → "Bảo" vì Vũ là họ)."""
    hon = {h.lower() for h in guard().get("honorifics", [])}
    parts = [x for x in re.split(r"[_\s]+", key) if x and x.lower() not in hon and x[:1].isupper()]
    sur = (fam.persons.get(key) or {}).get("surname", "") if fam else ""
    if len(parts) >= 2 and parts[0] == sur:
        parts = parts[1:]
    return " ".join(parts) or ((fam.persons.get(key) or {}).get("given", key) if fam else key)


DIALOG_PRO = ("tôi", "tao", "tớ", "mày", "em", "anh", "chị", "cô", "cậu")   # "bác/chú/ông/bà/cháu" hay chỉ người thứ ba → không bắt
RECENT_LINES = 3      # lời dẫn: người được nhắc trong chừng này câu gần nhất của nhịp mới coi là người "anh ấy/cậu ấy" chỉ tới


def address_check(rep: Report, script: Script, bible: dict, cfg: Config) -> None:
    """Xưng hô giữa người KHÔNG là họ hàng (family.ties, code tính theo tuổi + quan hệ): câu thoại X → Y chỉ dùng đại từ trong bảng
    (người nghe: @tag, gọi tên đầu câu, hoặc nhịp chỉ có 2 người nói); lời dẫn ngôi thứ nhất không mở câu bằng "Anh/Chị/Em" trần
    và gọi người vừa được nhắc đúng "<x> ấy" theo bảng."""
    from .kinship import Family, terms_cfg
    fam = Family.from_bible(bible)
    if fam is None or not (fam.raw_ties or fam.pov):     # không ties vẫn kiểm lời dẫn ngôi thứ nhất nhắc họ hàng
        return
    R = (cfg.pipeline.get("rules") or {}).get("address") or {}
    if R.get("enabled") is False:
        return
    chars = [c["key"] for c in bible.get("characters", []) if isinstance(c, dict) and c.get("key") and not c.get("variant_of")]
    kin_only = not fam.raw_ties          # bible không khai ties: chỉ kiểm lời dẫn nhắc họ hàng (luật ties không áp)
    for msg in [] if kin_only else fam.check_ties(chars):
        rep.add("error", "xưng_hô", msg)
    T = terms_cfg()
    after_no = {nfc(x).lower() for x in T.get("not_kin_after", [])} | {"ấy", "ta", "kia", "này", "nọ", "đó", "ơi", "à"}
    idx = name_index(bible)
    comp = _name_compounds()
    shown = {k: display_name(bible, fam, k) for k in fam.persons}
    beat, beat_speakers, cur = {}, {}, None
    for e in script.events:
        if e.kind == "BEAT":
            cur = e.value
        beat[e.lineno] = cur
        if e.is_speech and e.speaker != "DẪN" and e.key:
            beat_speakers.setdefault(cur, set()).add(fam.key(e.key))
    by_thu: dict[str, list[str]] = {}
    for k, q in fam.persons.items():
        if q.get("thu"):
            by_thu.setdefault(q["thu"], []).append(k)

    def thu_mentions(text: str) -> list[str]:
        """"Chú Tư", "cô Út" → người mang thứ đó (duy nhất) cũng là người vừa được nhắc (Số 2, 27/12: "Chú Tư nhìn theo… Tôi
        không hiểu chú ấy…" bị bắt nhầm là chồng)."""
        out = []
        for m in _THU_REF.finditer(nfc(text)):
            male = m.group(0).split()[0].lower() in ("anh", "chú", "cậu", "bác", "ông", "dượng")
            c = [k for k in by_thu.get(m.group(1), []) if fam.male(k) == male]
            if len(c) == 1:
                out.append(c[0])
        return out
    recent: list[list[str]] = []
    last_beat = object()
    roles = role_index(bible)
    role_title = {k: r.split()[0] for r, k in roles}    # "bà chủ tịch" → lời dẫn được gọi "bà ấy" (cách gọi vai trong bảng)
    for e in script.events:
        if not e.is_speech:
            continue
        b = beat[e.lineno]
        if b != last_beat:
            recent, last_beat = [], b
        names_here = [k for _, _, k in mentions(e.text, idx, comp)] + role_mentions(e.text, roles) + thu_mentions(e.text)
        if e.speaker == "DẪN":
            if fam.pov:
                window = [k for ks in recent[-RECENT_LINES:] for k in ks] + names_here
                _narr_check(rep, e, fam, shown, after_no, window, role_title, beat_speakers.get(b, set()), kin_only)
        else:
            x = fam.key(e.key)
            y = fam.key(e.listener) if e.listener else None
            how = "@"
            if not y:
                m = re.match(r"^\s*(?:(\w+)\s+)?([A-ZĐÀ-Ỹ]\w*(?:\s[A-ZĐÀ-Ỹ]\w*)?)\s*[,!?]", nfc(e.text))
                if m:
                    ks = [k for _, nm, k in mentions(m.group(2), idx, comp)]
                    y = ks[0] if ks else None
                    how = "gọi tên"
            if not y:
                sps = beat_speakers.get(b, set())
                turns = {k for ks in recent[-RECENT_LINES:] for k in ks}
                if len(sps) == 2 and x in sps and (sps - {x}) <= turns:   # chỉ đoán khi người kia VỪA có mặt trong lượt lời
                    y = next(iter(sps - {x}))                             # gần đây (đang nói với luật sư/bảo vệ… thì không đoán)
                    how = "nhịp hai người"
            if y and y != x and not fam.relation(x, y):
                a = fam.address(x, y)
                if a:
                    allowed = set(a["calls"]) | set(a["self"])
                    if how == "nhịp hai người":   # người nghe đoán: có thể đang nói trước đông người → "tôi" không bắt
                        allowed.add("tôi")
                    for pos, w, n in _bare_tokens(e.text, DIALOG_PRO, after_no):
                        lw = w.lower()
                        if n[:1].isupper():
                            vk = [k for _, _, k in mentions(n, idx, comp)]
                            if vk and vk[0] == y and lw not in a["calls"]:
                                rep.add("error", "xưng_hô", f"{x} nói với {y}: \"{w} {n}\" lệch bảng xưng hô — {x} gọi {y} "
                                        f"\"{'/'.join(a['calls'])}\", xưng \"{'/'.join(a['self'])}\"", e)
                            continue
                        if n.lower() in after_no and lw != "tôi":
                            continue
                        if lw not in allowed:
                            rep.add("error", "xưng_hô", f"{x} nói với {y}: \"{w}\" lệch bảng xưng hô — {x} gọi {y} "
                                    f"\"{'/'.join(a['calls'])}\", xưng \"{'/'.join(a['self'])}\" (người nghe theo {how})", e)
                            break
        recent.append(names_here + ([fam.key(e.key)] if e.speaker != "DẪN" and e.key else []))


_THU_REF = re.compile(r"(?<!\w)(?:[Aa]nh|[Cc]hị|[Cc]hú|[Cc]ô|[Cc]ậu|[Dd]ì|[Bb]ác|[Ôô]ng|[Bb]à|[Tt]hím|[Mm]ợ|[Dd]ượng)\s+"
                     r"(Cả|Hai|Ba|Tư|Năm|Sáu|Bảy|Tám|Chín|Mười|Út)(?!\w)")
STEP_LABELS = {"mẹ kế", "cha dượng", "vợ của bố", "chồng của mẹ"}
_FOSTER = re.compile(r"\b(mẹ|bố|ba|má|cha) nuôi\b(?!\s+(?:con|nó|em|cháu|mình|chúng|các|anh|chị)\b)"   # "bố nuôi con …" = động từ
                     r"(?!\s+tôi\s+(?:lớn|khôn|ăn|từ|bao|ngần|suốt|mấy|đến|tới|được|bằng)\b)", re.I)


def foster_check(rep: Report, script: Script, bible: dict, cfg: Config) -> None:
    """"mẹ nuôi" / "bố nuôi" (lời dẫn hoặc thoại) khi cây KHÔNG có quan hệ nhận nuôi → lỗi chặn (Số 1: con ngoài giá thú của bố gọi
    vợ của bố là "dì", nguồn kể 养母 nhưng không phải nhận nuôi — chủ kênh 06/12/2026). Lời dẫn của người kể nhắc vợ/chồng của
    bố mẹ bằng "bà/ông <tên>" → lỗi (theo cây: "dì <tên>")."""
    from .kinship import Family
    fam = Family.from_bible(bible)
    if fam is None:
        return
    for e in script.events:
        if not e.is_speech:
            continue
        m = _FOSTER.search(nfc(e.text))
        if m and not fam.adopt:
            rep.add("error", "xưng_hô", f"\"{m.group(0)}\" nhưng cây không có quan hệ nhận nuôi — gọi theo cây (vợ của bố / mẹ kế: "
                    f"\"dì\", \"dì <tên>\"; nguồn kể 养母 với con ruột của chồng không phải nhận nuôi)", e)
        if e.speaker == "DẪN" and fam.pov:
            for y in fam.persons:
                r = fam.relation(fam.pov, y)
                if not r or r.label not in STEP_LABELS:
                    continue
                g = fam.persons[y]["given"]
                m = re.search(rf"\b(bà|ông) {re.escape(g)}\b", nfc(e.text))
                if m:
                    rep.add("error", "xưng_hô", f"lời dẫn của {fam.pov} nhắc {y} ({r.label}) là \"{m.group(0)}\" — theo cây: "
                            f"\"{r.address} {g}\" hoặc \"{r.address}\"", e)


def _narr_check(rep: Report, e: Event, fam, shown: dict, after_no: set, window: list, role_title: dict | None = None,
                beat_people: set | None = None, kin_only: bool = False) -> None:
    pov = fam.pov
    others = [k for k in dict.fromkeys(reversed(window)) if k != pov and k in fam.persons]

    def ref(sex: str | None) -> str | None:
        c = [k for k in others if sex is None or (fam.male(k) == (sex == "nam"))]
        return c[0] if len(c) == 1 else None

    def kin_bad(y: str, lw: str) -> str | None:
        """Người kể nhắc họ hàng y bằng đại từ lw: chỉ danh xưng của cây (dì, bố…) hoặc "ông/bà" với bề trên. Sai → gợi ý."""
        r = fam.relation(pov, y)
        if not r:
            return None

        def ok(z, q):    # vợ/chồng của bố mẹ (mẹ kế, vợ của bố…): chỉ danh xưng cây ("dì"), không "bà"/"ông" (chủ kênh 06/12/2026)
            sw = fam.switch_of(pov, z)
            w = {q.address.split()[0]} | ({sw["goi"].split()[0]} if sw else set()) | (
                {"ông" if fam.male(z) else "bà"} if q.gen >= 1 and q.label not in STEP_LABELS else set())
            return w | {"thím", "thiếm"} if w & {"thím", "thiếm"} else w     # thím ~ thiếm (cùng phép so với danh_xưng)
        # người được chỉ đoán theo giới trong vài câu gần nhất (danh xưng "bố/mẹ" không vào cửa sổ) → chỉ bắt khi đại từ không hợp
        # với BẤT KỲ họ hàng cùng giới nào của người kể ("cô" khi người kể không có cô ruột), tránh bắt oan "ông" = bố
        if any(lw in ok(z, q) for z in fam.persons if z != pov and fam.male(z) == fam.male(y) and (q := fam.relation(pov, z))):
            return None
        return f"lời dẫn ngôi thứ nhất gọi {y} ({r.label} của {pov}) là \"{lw}\" — theo cây: \"{r.address}\"" + \
            (f" hoặc \"{'ông' if fam.male(y) else 'bà'}\"" if r.gen >= 1 else "")

    t = nfc(e.text)
    for pos, w, n in _bare_tokens(t, _NARR_PRO, set()):
        lw, ln = w.lower(), n.lower()
        if n[:1].isupper():
            continue
        if lw in _KIN_NARR and ln not in after_no and ln not in ("nội", "ngoại"):   # "cô vẫn lạnh tanh" (cô = dì Nhàn) — Số 1
            sex = "nam" if lw in _MALE_PRO else "nữ"
            y = ref(sex)
            if not y:          # không ai cùng giới trong vài câu gần: người nói duy nhất cùng giới trong nhịp
                c = [k for k in beat_people or () if k != pov and k in fam.persons and fam.male(k) == (sex == "nam")]
                y = c[0] if len(c) == 1 else None
            msg = kin_bad(y, lw) if y else None
            if msg:
                rep.add("error", "xưng_hô", msg, e)
            continue
        head = not t[:pos].strip() or re.search(r"[.!?…:;]\s*$", t[:pos])
        if kin_only:
            continue
        if lw in ("anh", "chị", "em") and ln not in after_no:
            if not head:          # "tin anh", "đòi anh viết ra": tân ngữ chung chung — không bắt
                continue
            if ":" in t[:pos]:    # [DẪN] X hỏi tôi: Anh chắc chứ? — lời thuật của người khác (vai không tên), không phải lời dẫn
                continue
            y = ref("nam" if lw == "anh" else "nữ" if lw == "chị" else None)
            rep.add("error", "xưng_hô", f"lời dẫn ngôi thứ nhất mở câu bằng đại từ trần \"{w}\" — gọi tên hoặc \"<đại từ> ấy\" theo bảng"
                    + (f" (chỉ {y}: \"{shown.get(y, y)}\")" if y else ""), e)
            continue
        if ln == "ấy":
            if _NEW_REF.search(t[:pos].rsplit(".", 1)[-1]):   # "Người yêu của anh Tuấn quý tôi, tôi cũng quý chị ấy": chỉ người vừa nêu
                continue
            sex = "nam" if lw in _MALE_PRO else "nữ" if lw in _FEMALE_PRO else None
            y = ref(sex)
            if y and (r := fam.relation(pov, y)):
                if r.label == "vợ" and lw == "cô":   # chồng kể về vợ "cô ấy" ngang với vợ kể về chồng "anh ấy" (Số 16, 28/12/2026)
                    continue
                msg = kin_bad(y, lw)
                if msg:
                    rep.add("error", "xưng_hô", msg, e)
                continue
            if not y:
                continue
            a = fam.address(pov, y)
            if a and a["narr"] and lw not in a["narr"] and lw != (role_title or {}).get(y):
                good = [x for x in a["narr"] if x not in ("hắn", "gã", "nó")] or a["narr"]
                rep.add("error", "xưng_hô", f"lời dẫn ngôi thứ nhất gọi {y} là \"{w} {n}\" — theo bảng: tên \"{shown.get(y, y)}\" "
                        f"hoặc \"{good[0]} ấy\"", e)


def _num_words(n: int) -> str:
    from .textnorm import read_int

    return read_int(n)
