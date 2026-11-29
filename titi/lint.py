"""Kiểm tra tự động kịch bản trước DUYỆT 1 (docs/RULES.md §Kịch bản). Không gọi LLM.

Thời gian ước tính từ số âm tiết; sau khi có giọng thật, truyền `times` (giây bắt đầu từng sự kiện) để đo chính xác.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from .config import Config
from .script import Event, Script
from .textnorm import syllables
from .util import mmss, nfc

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

    def to_dict(self) -> dict:
        return {"ok": self.ok, "stats": self.stats, "issues": [i.__dict__ for i in self.issues]}

    def text(self) -> str:
        head = "ĐẠT" if self.ok else f"CHƯA ĐẠT ({len(self.errors)} lỗi)"
        st = ", ".join(f"{k}={v}" for k, v in self.stats.items())
        return "\n".join([f"Lint: {head} · {st}", *map(str, self.issues)])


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
        elif e.kind == "SFX":
            t += gaps["sfx"]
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
        elif e.kind == "ENV" and e.value not in cfg.env_codes:
            rep.add("error", "mã_env", f"ENV '{e.value}' không có trong sfx_manifest", e)
        elif e.kind == "SFX" and e.value not in cfg.fx_codes:
            rep.add("error", "mã_sfx", f"SFX '{e.value}' không có trong sfx_manifest", e)
        elif e.is_speech and e.speaker != "DẪN":
            if chars and e.key not in chars:
                rep.add("error", "nhân_vật", f"'{e.key}' không có trong bible.characters", e)
            if e.emotion not in emotions:
                rep.add("error", "cảm_xúc", f"cảm xúc '{e.emotion}' không hợp lệ ({', '.join(sorted(emotions))})", e)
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

    # ---- vòng lặp mở ----
    open_: dict[str, tuple[float, Event]] = {}
    max_open, seen = 0, set()
    for i, e in enumerate(ev):
        if e.kind == "LOOP_OPEN":
            if e.value in open_ or e.value in seen:
                rep.add("error", "vòng_lặp", f"{e.value} mở hai lần", e, times[i])
            open_[e.value] = (times[i], e)
            seen.add(e.value)
            if len([k for k in open_ if k != "L0"]) > R["max_open_loops"]:
                rep.add("error", "vòng_lặp", f"Hơn {R['max_open_loops']} vòng mở cùng lúc (không tính L0): {', '.join(open_)}", e, times[i])
            max_open = max(max_open, len(open_))
        elif e.kind == "LOOP_CLOSE":
            if e.value not in open_:
                rep.add("error", "vòng_lặp", f"Đóng {e.value} khi chưa mở", e, times[i])
                continue
            t0, e0 = open_.pop(e.value)
            if e.value != "L0" and times[i] - t0 > R["loop_close_within_min"] * 60:
                rep.add("warn", "vòng_lặp", f"{e.value} treo {mmss(times[i] - t0)} (> {R['loop_close_within_min']} phút)", e0, t0)
    for k, (t0, e0) in open_.items():
        rep.add("error", "vòng_lặp", f"{k} mở mà không đóng", e0, t0)
    if "L0" not in seen:
        rep.add("warn", "vòng_lặp", "Không có vòng lớn L0 (mở ở hook, đóng ở cuối)")

    # ---- re-hook ----
    marks = [0.0] + [times[i] for i, e in enumerate(ev) if e.kind in ("REHOOK", "LOOP_OPEN")] + [total]
    for a, b in zip(marks, marks[1:]):
        if b - a > R["rehook_max_gap_min"] * 60 and b < total - 60:
            rep.add("warn", "re-hook", f"{mmss(b - a)} không có điểm móc (từ ~{mmss(a)})", at=a)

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
    for i, e in sp:
        n = syllables(e.text)
        lim = R["max_syllables_narration"] if e.speaker == "DẪN" else R["max_syllables_dialogue"]
        if n > lim:
            rep.add("warn", "câu_dài", f"{n} âm tiết (> {lim}): {e.text[:60]}…", e, times[i])
        if DIGIT.search(e.text):
            rep.add("warn", "chữ_số", f"Có chữ số, nên viết bằng chữ: {e.text[:60]}", e, times[i])
        low = nfc(e.text).lower()
        for b in cfg.banned:
            if b.lower() in low:
                rep.add("warn", "sáo_ngữ", f"'{b}'", e, times[i])

    # ---- SFX ----
    sfx_t = [(times[i], e) for i, e in enumerate(ev) if e.kind == "SFX"]
    for (a, ea), (b, eb) in zip(sfx_t, sfx_t[1:]):
        if b - a < R["sfx_min_gap_s"]:
            rep.add("warn", "sfx_dày", f"{ea.value} → {eb.value} chỉ cách {b - a:.0f}s", eb, b)

    # ---- quảng cáo ----
    ads = [times[i] for i, e in enumerate(ev) if e.kind == "AD_BREAK"]
    if total > 8 * 60 and not ads:
        rep.add("warn", "ad_break", "Video trên 8 phút nhưng không có [AD_BREAK]")
    for a, b in zip([0.0] + ads, ads):
        if b - a < R["ad_break_min_gap_min"] * 60:
            rep.add("warn", "ad_break", f"Hai điểm quảng cáo cách {mmss(b - a)} (< {R['ad_break_min_gap_min']} phút)", at=b)

    # ---- Shorts ----
    starts = {e.value: times[i] for i, e in enumerate(ev) if e.kind == "SHORT_START"}
    ends = {e.value: times[i] for i, e in enumerate(ev) if e.kind == "SHORT_END"}
    for k in sorted(set(starts) | set(ends)):
        if k not in starts or k not in ends:
            rep.add("error", "short", f"SHORT {k} thiếu START hoặc END")
            continue
        d = ends[k] - starts[k]
        ok = any(a <= d <= b for a, b in R["short_lengths_s"])
        if not ok:
            rep.add("warn", "short", f"SHORT {k} dài ~{d:.0f}s (mục tiêu {R['short_lengths_s']})", at=starts[k])
    if len(starts) < R["shorts_min"]:
        rep.add("warn", "short", f"Chỉ có {len(starts)} đoạn Shorts (cần ≥ {R['shorts_min']})")

    # ---- đoạn kết ----
    label = cfg.channel["label"]
    tail = " ".join(e.text for _, e in sp[-6:]).lower()
    if label.lower() not in tail or "truyện số" not in tail:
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

    # ---- SHOT (hình theo diễn biến) ----
    from .script import parse_shot
    shots = [(times[i], e) for i, e in enumerate(ev) if e.kind == "SHOT"]
    rep.stats["shots"] = len(shots)
    beat_has: dict[str, bool] = {}
    cur_beat = None
    for e in ev:
        if e.kind == "BEAT":
            cur_beat = e
            beat_has[e.value] = False
        elif e.kind == "SHOT" and cur_beat is not None:
            beat_has[cur_beat.value] = True
    for e in ev:
        if e.kind == "BEAT" and not beat_has.get(e.value):
            rep.add("error", "shot", f"BEAT {e.value} chưa có [SHOT: …] nào", e)
    known = set(chars) | {c.get("name", "") for c in chars.values()}
    for t, e in shots:
        for k in parse_shot(e.value)["chars"]:
            if chars and k not in known:
                rep.add("error", "shot", f"SHOT có nhân vật '{k}' không có trong bible", e, t)
    gap_max, gap_min = R.get("shot_max_gap_s", 90), R.get("shot_min_gap_s", 8)
    marks = [t for t, _ in shots]
    if marks:
        for a, b in zip([0.0] + marks, marks + [total]):
            if b - a > gap_max:
                rep.add("warn", "shot", f"{b - a:.0f}s không có SHOT (từ ~{mmss(a)}) — chèn SHOT theo diễn biến nhỏ", at=a)
        for (a, ea), (b, eb) in zip(shots, shots[1:]):
            if b - a < gap_min:
                rep.add("warn", "shot", f"Hai SHOT cách nhau {b - a:.1f}s (< {gap_min}s) — gộp lại", eb, b)

    # ---- tỉ lệ cận cảnh: quá nhiều mặt cận → hình đơn điệu (xen toàn cảnh, đồ vật, bàn tay, bóng lưng) ----
    close = [(t, e) for t, e in shots if parse_shot(e.value)["angle"] == "cận"]
    rep.stats["cận"] = f"{len(close)}/{len(shots)}"
    cmax = float(R.get("max_closeup_ratio", 0.35))
    if len(shots) >= int(R.get("closeup_min_shots", 8)) and len(close) > cmax * len(shots):
        rep.add("error", "cận_cảnh", f"{len(close)}/{len(shots)} SHOT là cận ({len(close) / len(shots):.0%} > {cmax:.0%}) — "
                f"đổi bớt sang trung/toàn, xen đồ vật, bàn tay, bóng lưng (tối đa {int(cmax * len(shots))} cận)")

    # ---- Việt hóa phần hình (config/vn_guard.yaml): SHOT, look, appearance; nhân vật trong SHOT ----
    vn_check(rep, shots, bible or {})

    # ---- gia phả + danh xưng (chỉ khi bible có family) ----
    kin_check(rep, script, bible or {}, cfg)

    # ---- thời lượng: lệch > rules.duration_tolerance (20%) là LỖI chặn ----
    tgt = (bible or {}).get("target_minutes")
    tol = float(R.get("duration_tolerance", 0.2))
    if tgt and not (1 - tol) * tgt * 60 <= total <= (1 + tol) * tgt * 60:
        rep.add("error", "thời_lượng", f"Ước tính {mmss(total)}, mục tiêu {tgt} phút (lệch {total / (tgt * 60) - 1:+.0%}, cho phép ±{tol:.0%})")

    rep.stats = {**rep.stats, **{
        "thời_lượng": mmss(total),
        "câu": len(sp),
        "thoại": f"{ratio:.0%}",
        "vòng_lặp": len(seen),
        "rehook": len(script.of("REHOOK")),
        "sfx": len(sfx_t),
        "shorts": len(starts),
        "ad_break": len(ads),
    }}
    return rep


# ---------------- Việt hóa phần hình ----------------
def _wb(term: str) -> str:
    return rf"(?<!\w){re.escape(term)}(?!\w)"


def find_terms(text: str, terms) -> list[str]:
    """Các từ trong `terms` xuất hiện trong text (chữ thường, NFC, theo ranh giới từ)."""
    low = nfc(text or "").lower()
    return [w for w in terms if w and re.search(_wb(nfc(str(w)).lower()), low)]


def char_names(bible: dict) -> dict[str, set[str]]:
    """Tên gọi (viết hoa, như trong mô tả) → các key nhân vật mang tên đó; biến thể tuổi mang tên của nhân vật gốc."""
    from .shots import guard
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


def is_child(c: dict, child_max: int) -> bool:
    try:
        return 0 < int(c.get("age") or 0) <= child_max
    except (TypeError, ValueError):
        return False


def vn_check(rep: Report, shots: list, bible: dict) -> None:
    """Tầng 1 Việt hóa: từ cấm (Trung/Nhật/cổ trang) trong SHOT/look/appearance → lỗi; từ dễ ra ảnh "ma quỷ"/chữ giả → cảnh báo;
    bàn thờ thiếu ảnh thờ → cảnh báo. Nhân vật: SHOT tả trẻ em mà gắn người lớn → lỗi (dùng biến thể tuổi); SHOT "-" mà tả người
    → lỗi; nhân vật (bible) hoặc "Danh xưng + Tên" được tả mà không có trong cột nhân vật / không có trong bible → lỗi."""
    from .script import parse_shot
    from .shots import guard
    G = guard()
    ban = [*G.get("banned", {}).get("vi", []), *G.get("banned", {}).get("en", [])]
    soft = [*G.get("warn", {}).get("vi", []), *G.get("warn", {}).get("en", [])]
    altar, altar_ok = G.get("altar", []), G.get("altar_ok", [])

    def scan(text: str, where: str, ev=None, at=None) -> None:
        bad = find_terms(text, ban)
        if bad:
            rep.add("error", "việt_hóa", f"{where} có chi tiết Trung/Nhật/cổ trang: {', '.join(bad)} — viết lại bằng chi tiết Việt Nam hiện đại", ev, at)
        w = find_terms(text, soft)
        if w:
            rep.add("warn", "việt_hóa", f"{where} có chi tiết dễ ra ảnh u ám/chữ giả: {', '.join(w)}", ev, at)
        if find_terms(text, altar) and not find_terms(text, altar_ok):
            rep.add("warn", "việt_hóa", f"{where} nhắc bàn thờ mà không ghi ảnh thờ — ghi rõ \"bàn thờ gia tiên có ảnh thờ, hương, hoa quả, không chữ Hán\"", ev, at)

    for s in bible.get("scenes", []) or []:
        scan(str(s.get("look", "")), f"look cảnh '{s.get('code')}'")
    for c in bible.get("characters", []) or []:
        scan(str(c.get("appearance", "")), f"appearance '{c.get('key')}'")

    chars = {c["key"]: c for c in bible.get("characters", []) if isinstance(c, dict) and c.get("key")}
    if not chars:
        for t, e in shots:
            scan(e.value, "SHOT", e, t)
        return
    child_max = int(G.get("child_age_max", 15))
    names = char_names(bible)
    hon = "|".join(re.escape(h) for h in sorted(G.get("honorifics", []), key=len, reverse=True))
    hon_rx = re.compile(rf"(?<!\w)(?i:{hon})\s+(\w+)")
    no_people = re.compile(r"(?<!\w)(?:không|vắng)(?: có)?(?: một)?(?: bóng)? người", re.I)
    for t, e in shots:
        scan(e.value, "SHOT", e, t)
        sh = parse_shot(e.value)
        if not sh["structured"]:
            continue
        desc = nfc(sh["desc"])
        tagged = [k for k in sh["chars"] if k in chars]
        covered = set(tagged) | {str(chars[k]["variant_of"]) for k in tagged if chars[k].get("variant_of")}
        covered |= {k for k, c in chars.items() if c.get("variant_of") and str(c["variant_of"]) in covered}
        # trẻ em
        kids = find_terms(desc, G.get("child_words", []))
        if kids and tagged and not any(is_child(chars[k], child_max) for k in tagged):
            rep.add("error", "shot_tuổi", f"SHOT tả trẻ em ({', '.join(kids)}) nhưng gắn nhân vật người lớn ({', '.join(tagged)}) — "
                    f"thêm biến thể tuổi vào bible (vd \"{tagged[0]}_10tuoi\", variant_of \"{tagged[0]}\", appearance riêng) và gắn biến thể", e, t)
        # nhân vật được tả ↔ cột nhân vật
        named: list[str] = []
        for m in hon_rx.finditer(desc):
            nm = m.group(1)
            if not nm[:1].isupper():
                continue
            if nm not in names:
                rep.add("error", "shot_nhân_vật", f"SHOT tả \"{m.group(0)}\" — nhân vật không có trong bible (thêm vào bible kèm appearance, "
                        "hoặc bỏ khỏi mô tả)", e, t)
            named.append(nm)
        for nm, keys in names.items():
            if re.search(rf"(?<!\w){re.escape(nm)}(?!\w)", desc):
                named.append(nm)
        missing = sorted({nm for nm in named if nm in names and not (names[nm] & covered)})
        if missing:
            rep.add("error", "shot_nhân_vật", f"SHOT tả {', '.join(missing)} nhưng cột nhân vật không gắn "
                    f"({', '.join(sh['chars']) or '-'}) — thêm key vào cột nhân vật", e, t)
        if tagged:
            extra = find_terms(desc, G.get("extra_people_warn", []))
            if extra:
                rep.add("warn", "shot_nhân_vật", f"SHOT tả thêm người cụ thể ({', '.join(extra)}) không gắn trong cột nhân vật — "
                        "nếu là nhân vật, thêm vào bible kèm appearance và gắn", e, t)
        if not sh["chars"]:
            ppl = find_terms(no_people.sub(" ", desc), G.get("person_words", []))
            if ppl or named:
                rep.add("error", "shot_nhân_vật", f"SHOT ghi không có người (\"-\") nhưng mô tả có người ({', '.join(dict.fromkeys(ppl + named))}) — "
                        "gắn nhân vật hoặc bỏ người khỏi mô tả", e, t)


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
        for m in rx.finditer(text):
            term = m.group(1)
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
                    ok = [k for k, p in fam.persons.items() if p["thu"] == w and (r := fam.relation(x, k)) and addr_ok(r, term)]
                    if not ok:
                        rel = [(k, fam.relation(x, k)) for k, p in fam.persons.items() if p["thu"] == w and fam.relation(x, k)]
                        hint = "; ".join(f"{k} là {r.label} của {x} → \"{r.address} {w}\"" for k, r in rel) or "không ai trong cây khớp"
                        rep.add("error", "danh_xưng", f"\"{shown}\": {x} không có {term.lower()} thứ {w} ({hint})", e)
                elif not any(p["thu"] == w and anyone_calls(k, term) for k, p in fam.persons.items()):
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
                elif not any((r := fam.relation(x, y)) and addr_ok(r, term) for y in fam.persons):
                    rep.add("error", "danh_xưng", f"lời dẫn (ngôi thứ nhất: {x}) gọi \"{term}\" nhưng {x} không có {term.lower()} trong cây", e)
                continue
            if not e.listener:
                rep.add("error", "danh_xưng", f"câu có danh xưng \"{term}\" không kèm tên — thêm người nghe vào tag, "
                        f"dạng [{e.speaker}:{e.key}|{e.emotion} @key]", e)
                continue
            r = fam.relation(x, e.listener)
            if r and not addr_ok(r, term) and (r.self_term or "").lower() != base(term):
                rep.add("error", "danh_xưng", f"{x} gọi {fam.key(e.listener)} là \"{r.address}\" ({fam.key(e.listener)} là {r.label} "
                        f"của {x}), xưng \"{r.self_term}\" — câu dùng \"{term}\"", e)


def _num_words(n: int) -> str:
    from .textnorm import read_int

    return read_int(n)


def gate_errors(cfg: Config, st) -> list[Issue]:
    """Lỗi chặn của lint trên script.txt hiện tại (DUYỆT 1 / `titi run` không cho đi tiếp khi còn)."""
    from .script import parse
    from .util import read_json, read_text
    if not st.p("script.txt").exists():
        return [Issue("error", "rỗng", "Chưa có script.txt")]
    bible = read_json(st.p("bible.json"), default={}) or None
    return lint(parse(read_text(st.p("script.txt"))), cfg, bible, index=st.index).errors


def format_errors(errs: list[Issue], limit: int = 30) -> str:
    lines = [f"  - {i}" for i in errs[:limit]]
    if len(errs) > limit:
        lines.append(f"  … và {len(errs) - limit} lỗi nữa (xem lint.json)")
    return "\n".join(lines)
