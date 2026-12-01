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
    allowed_fx = set(sfx_allowed(cfg))
    for e in ev:
        if e.kind == "SCENE" and e.value not in cfg.scene_codes:
            rep.add("error", "mã_cảnh", f"SCENE '{e.value}' không có trong config/scenes.yaml", e)
        elif e.kind == "ENV" and R.get("env_allowed", False) is not True:
            rep.add("error", "mã_env", f"[ENV:{e.value}] đã bỏ (không dùng âm nền) — xóa dòng", e)
        elif e.kind == "ENV" and e.value not in cfg.env_codes:
            rep.add("error", "mã_env", f"ENV '{e.value}' không có trong sfx_manifest", e)
        elif e.kind == "SFX" and e.value not in cfg.fx_codes:
            rep.add("error", "mã_sfx", f"SFX '{e.value}' không có trong sfx_manifest", e)
        elif e.kind == "SFX" and e.value not in allowed_fx:
            rep.add("error", "mã_sfx", f"SFX '{e.value}' không được dùng (không phải âm thật trong cảnh — chỉ dùng mã trong rules.sfx_allowed / "
                    "danh sách SFX của R2)", e)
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
    cues = sfx_cues(cfg)
    for i, e in enumerate(ev):   # SFX phải là âm của một việc CÓ THẬT trong câu liền trước/liền sau (cửa mở, điện thoại rung…)
        if e.kind != "SFX" or e.value not in allowed_fx or not cues.get(e.value):
            continue
        near = [x for x in ev[max(0, i - 3):i] if x.is_speech][-1:] + [x for x in ev[i + 1:i + 4] if x.is_speech][:1]
        txt = nfc(" ".join(x.text for x in near)).lower()
        if not any(re.search(_wb(nfc(c).lower()), txt) for c in cues[e.value]):
            rep.add("error", "sfx_nghĩa", f"SFX '{e.value}' không gắn với việc có thật trong câu liền kề (cần một trong: "
                    f"{', '.join(cues[e.value][:6])}) — bỏ, hoặc viết rõ hành động trong câu", e)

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
    for k in sorted(starts):   # cùng số k hai lần → timeline chỉ giữ đoạn sau, đoạn đầu mất im lặng
        n = sum(1 for e in ev if e.kind == "SHORT_START" and e.value == k)
        if n > 1:
            rep.add("error", "short", f"SHORT {k} trùng số ({n} lần [SHORT_START:{k}]) — mỗi đoạn Shorts một số riêng")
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

    # ---- Việt hóa phần mô tả cho thumbnail (config/vn_guard.yaml): appearance trong bible ----
    vn_check(rep, bible or {})

    # ---- gia phả + danh xưng (chỉ khi bible có family) ----
    kin_check(rep, script, bible or {}, cfg)

    # ---- giới thiệu nhân vật lần đầu, sổ tiền, xưng hô ngoài gia đình (chỉ khi bible có intro / money / family.ties) ----
    intro_check(rep, script, bible or {}, cfg)
    money_check(rep, script, bible or {}, cfg)
    address_check(rep, script, bible or {}, cfg)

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


# ---------------- Việt hóa (mô tả cho ảnh thumbnail) ----------------
def _wb(term: str) -> str:
    return rf"(?<!\w){re.escape(term)}(?!\w)"


def find_terms(text: str, terms) -> list[str]:
    """Các từ trong `terms` xuất hiện trong text (chữ thường, NFC, theo ranh giới từ)."""
    low = nfc(text or "").lower()
    return [w for w in terms if w and re.search(_wb(nfc(str(w)).lower()), low)]


def char_names(bible: dict) -> dict[str, set[str]]:
    """Tên gọi (viết hoa, như trong mô tả) → các key nhân vật mang tên đó; biến thể tuổi mang tên của nhân vật gốc."""
    from .vnguard import guard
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


def vn_check(rep: Report, bible: dict) -> None:
    """Mô tả tiếng Anh trong bible (characters[].appearance, scenes[].look nếu có) — dùng để sinh ảnh thumbnail: từ cấm
    (Trung/Nhật/cổ trang) → lỗi; từ dễ ra ảnh u ám/chữ giả → cảnh báo; bàn thờ thiếu ảnh thờ → cảnh báo."""
    from .vnguard import guard
    G = guard()
    ban = [*G.get("banned", {}).get("vi", []), *G.get("banned", {}).get("en", [])]
    soft = [*G.get("warn", {}).get("vi", []), *G.get("warn", {}).get("en", [])]
    altar, altar_ok = G.get("altar", []), G.get("altar_ok", [])

    def scan(text: str, where: str) -> None:
        bad = find_terms(text, ban)
        if bad:
            rep.add("error", "việt_hóa", f"{where} có chi tiết Trung/Nhật/cổ trang: {', '.join(bad)} — viết lại bằng chi tiết Việt Nam hiện đại")
        w = find_terms(text, soft)
        if w:
            rep.add("warn", "việt_hóa", f"{where} có chi tiết dễ ra ảnh u ám/chữ giả: {', '.join(w)}")
        if find_terms(text, altar) and not find_terms(text, altar_ok):
            rep.add("warn", "việt_hóa", f"{where} nhắc bàn thờ mà không ghi ảnh thờ")

    for s in bible.get("scenes", []) or []:
        if isinstance(s, dict) and s.get("look"):
            scan(str(s.get("look", "")), f"look cảnh '{s.get('code')}'")
    for c in bible.get("characters", []) or []:
        if isinstance(c, dict):
            scan(str(c.get("appearance", "")), f"appearance '{c.get('key')}'")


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
                elif not any((r := fam.relation(x, y)) and addr_ok(r, term) for y in fam.persons) and not any(
                        (a := fam.address(x, y)) and base(term) in (a.get("calls") or []) + (a.get("narr") or [])
                        for y in fam.persons):     # ngoài gia đình: "chú Tân" theo bảng xưng hô (family.ties) là hợp lệ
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


# ---------------- âm thanh: chỉ SFX là âm thật trong cảnh ----------------
# Mã không phải âm có thật trong cảnh (nốt nhấn, boom, whoosh, nhịp tim minh họa) — không dùng. rules.sfx_allowed ghi đè cả danh sách.
SFX_NON_DIEGETIC = ("sting", "reveal_boom", "whoosh_soft", "heartbeat")
# Mã → từ phải có trong câu liền trước/liền sau (việc có thật). rules.sfx_cues ghi đè/thêm. Mã không có ở đây: không kiểm từ.
SFX_CUES = {
    "door_slam": ["cửa", "sập", "đóng sầm"], "door_knock": ["gõ cửa", "gõ"], "door_open": ["cửa"],
    "steps_heels": ["bước", "giày", "gót"], "steps_leather": ["bước", "giày"],
    "phone_ring": ["chuông", "reo", "đổ chuông", "gọi", "điện thoại"], "phone_vibrate": ["rung", "điện thoại"],
    "message_notify": ["tin nhắn", "nhắn", "thông báo", "tin"], "hang_up": ["cúp máy", "tắt máy", "dập máy", "cúp"],
    "slap": ["tát"], "glass_break": ["vỡ", "ly", "cốc", "kính"], "table_slam": ["đập", "bàn"],
    "papers_throw": ["ném", "giấy", "hồ sơ", "xấp", "tập"], "paper_tear": ["xé"], "pen_sign": ["ký", "bút"],
    "champagne_pop": ["sâm panh", "champagne", "rượu", "khui"], "glass_clink": ["cụng ly", "chạm ly", "ly", "nâng ly"],
    "car_arrive": ["xe"], "car_door": ["cửa xe", "xe"], "suitcase_roll": ["vali", "va li"], "thunder": ["sấm", "sét"],
    "rain_window": ["mưa"], "heart_monitor": ["máy đo", "nhịp tim", "máy theo dõi", "monitor"],
    "crowd_gasp": ["ồ lên", "sững", "xôn xao", "im bặt", "khách", "mọi người", "cả phòng", "hội trường", "đám đông"],
    "crowd_murmur": ["xì xào", "bàn tán", "rì rầm", "xôn xao"], "clock_tick": ["đồng hồ", "tích tắc"],
    "cry_sob": ["khóc", "nấc"], "bell_temple": ["chuông chùa", "chuông"], "envelope_open": ["phong bì"],
    "cash_count": ["đếm tiền", "tiền", "cọc tiền"], "door_close": ["cửa", "đóng"], "car_brake": ["phanh", "thắng", "xe"],
    "car_engine": ["xe", "nổ máy", "động cơ", "máy xe"], "keyboard_type": ["gõ phím", "bàn phím", "gõ"],
    "table_knock": ["gõ", "bàn"], "tea_pour": ["rót", "trà", "nước"],
}


def sfx_allowed(cfg: Config) -> list[str]:
    """Mã SFX được viết vào kịch bản: rules.sfx_allowed nếu có; không thì mọi mã fx trong sfx_manifest trừ mã không phải âm thật
    (SFX_NON_DIEGETIC, hoặc manifest ghi diegetic: false)."""
    R = cfg.pipeline.get("rules") or {}
    if R.get("sfx_allowed"):
        return [c for c in R["sfx_allowed"] if c in cfg.fx_codes]
    try:   # danh sách chung với bước mix (config/sfx_whitelist.yaml, agent âm thanh giữ)
        from .sfxlib import whitelist
        wl = whitelist(cfg)
    except Exception:  # noqa: BLE001
        wl = {}
    if wl:
        return [c for c in wl if c in cfg.fx_codes]
    codes = cfg.sfx.get("codes") or {}
    return [c for c in cfg.fx_codes if c not in SFX_NON_DIEGETIC and (codes.get(c) or {}).get("diegetic", True) is not False]


def sfx_cues(cfg: Config) -> dict[str, list[str]]:
    R = cfg.pipeline.get("rules") or {}
    return {**SFX_CUES, **(R.get("sfx_cues") or {})}


# ---------------- giới thiệu nhân vật lần đầu ----------------
def _name_compounds() -> set[str]:
    from .vnguard import guard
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


def intro_terms(bible: dict, key: str, fam=None) -> list[str]:
    """Cụm chỉ vai/quan hệ phải đi cùng tên ở câu giới thiệu: role_short, + quan hệ với người kể ngôi thứ nhất ("ba tôi")."""
    c = next((x for x in bible.get("characters", []) if isinstance(x, dict) and x.get("key") == key), {})
    out = []
    rs = nfc(str(c.get("role_short") or "")).strip().lower()
    if rs:
        out.append(rs)
    if c.get("role"):     # vai đầy đủ (bảng Việt hóa: role_vn) — 2–3 chữ đầu ("trợ lý riêng", "tổng giám đốc")
        w = nfc(str(c["role"])).lower().replace(",", " ").split()
        out.append(" ".join(w[:3]))
    if fam is not None and fam.pov and key != fam.pov:
        r = fam.relation(fam.pov, key)
        if r:
            out += [f"{r.address} tôi", f"{r.label} tôi", f"{r.address} của tôi"]
    return [x for x in dict.fromkeys(out) if x]


def intro_check(rep: Report, script: Script, bible: dict, cfg: Config) -> None:
    """Lần đầu một nhân vật được nhắc tên hoặc lên tiếng, câu đó hoặc câu ngay trước phải giới thiệu: tên + vai/quan hệ
    (characters[].intro, role_short). Người kể ngôi thứ nhất: câu giới thiệu ở bất kỳ đâu trước lần đầu được gọi tên/lên tiếng."""
    chars = [c for c in bible.get("characters", []) if isinstance(c, dict) and c.get("key")]
    if not any(c.get("intro") for c in chars):
        return
    R = (cfg.pipeline.get("rules") or {}).get("intro") or {}
    if R.get("enabled") is False:
        return
    from .kinship import Family
    fam = Family.from_bible(bible)
    pov = fam.pov if fam else ""
    idx = name_index(bible)
    comp = _name_compounds()
    base = {c["key"]: (c.get("variant_of") or c["key"]) for c in chars}
    by_key = {c["key"]: c for c in chars}
    sp = list(script.speech())
    first: dict[str, int] = {}          # key → chỉ số câu (trong sp) lần đầu xuất hiện
    named: dict[int, set] = {}
    for i, e in enumerate(sp):
        ks = {k for _, _, k in mentions(e.text, idx, comp)}
        named[i] = ks
        if e.speaker != "DẪN" and e.key:
            ks = ks | {base.get(e.key, e.key)}
        for k in ks:
            first.setdefault(k, i)
    for k, i in sorted(first.items(), key=lambda x: x[1]):
        if k not in by_key or by_key[k].get("variant_of"):
            continue
        terms = intro_terms(bible, k, fam)
        lo = 0 if k == pov else max(0, i - 1)
        ok = any(sp[j].speaker == "DẪN" and k in named[j] and any(t in nfc(sp[j].text).lower() for t in terms)
                 for j in range(lo, i + 1))
        if not ok:
            intro = by_key[k].get("intro") or ""
            rep.add("error", "giới_thiệu", f"'{k}' xuất hiện lần đầu mà người nghe chưa biết là ai — lời dẫn ở câu này hoặc câu "
                    f"ngay trước phải nói tên + vai ({' / '.join(terms[:2]) or 'vai'}), vd: \"{intro}\"", sp[i])


# ---------------- sổ tiền ----------------
def money_check(rep: Report, script: Script, bible: dict, cfg: Config) -> None:
    """Mọi số tiền trong kịch bản (viết bằng chữ) phải có trong bible.money; sổ sai số học (số dư âm, chữ ≠ số) cũng là lỗi."""
    if not isinstance(bible.get("money"), dict):
        return
    R = (cfg.pipeline.get("rules") or {}).get("money") or {}
    if R.get("enabled") is False:
        return
    from .money import check, find_amounts, fmt, ledger_amounts
    led = ledger_amounts(bible)
    for msg in check(bible, R):
        rep.add("error", "sổ_tiền", msg)
    for e in script.speech():
        for phrase, v in find_amounts(e.text):
            if v in led:
                continue
            near = sorted(led, key=lambda x: abs(x - v))[:3]
            hint = "; ".join(f"{fmt(x)} = {led[x][0]}" for x in near)
            rep.add("error", "tiền", f"\"{phrase}\" ({fmt(v)}) không có trong sổ tiền bible.money — chỉ dùng số trong sổ (gần nhất: {hint})", e)


# ---------------- xưng hô ngoài gia đình (family.ties) ----------------
_SKIP_BEFORE = {"các", "chúng", "những", "mấy", "mọi", "anh", "chị", "em", "cô", "chú", "bác", "ông", "bà", "thầy", "cậu", "dì", "mợ",
                "hai", "ba", "bốn", "năm"}
_NARR_PRO = ("anh", "chị", "em", "cô", "cậu", "ông", "bà", "chú", "bác")
_MALE_PRO, _FEMALE_PRO = {"anh", "cậu", "ông", "chú", "bác", "hắn", "gã"}, {"chị", "cô", "bà"}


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
    from .vnguard import guard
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
    if fam is None or not fam.raw_ties:
        return
    R = (cfg.pipeline.get("rules") or {}).get("address") or {}
    if R.get("enabled") is False:
        return
    chars = [c["key"] for c in bible.get("characters", []) if isinstance(c, dict) and c.get("key") and not c.get("variant_of")]
    for msg in fam.check_ties(chars):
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
    recent: list[list[str]] = []
    last_beat = object()
    for e in script.events:
        if not e.is_speech:
            continue
        b = beat[e.lineno]
        if b != last_beat:
            recent, last_beat = [], b
        names_here = [k for _, _, k in mentions(e.text, idx, comp)]
        if e.speaker == "DẪN":
            if fam.pov:
                window = [k for ks in recent[-RECENT_LINES:] for k in ks] + names_here
                _narr_check(rep, e, fam, shown, after_no, window)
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
                if len(sps) == 2 and x in sps:
                    y = next(iter(sps - {x}))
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


def _narr_check(rep: Report, e: Event, fam, shown: dict, after_no: set, window: list) -> None:
    pov = fam.pov
    others = [k for k in dict.fromkeys(reversed(window)) if k != pov and k in fam.persons]

    def ref(sex: str | None) -> str | None:
        c = [k for k in others if sex is None or (fam.male(k) == (sex == "nam"))]
        return c[0] if len(c) == 1 else None

    t = nfc(e.text)
    for pos, w, n in _bare_tokens(t, _NARR_PRO, set()):
        lw, ln = w.lower(), n.lower()
        if n[:1].isupper():
            continue
        head = not t[:pos].strip() or re.search(r"[.!?…:;]\s*$", t[:pos])
        if lw in ("anh", "chị", "em") and ln not in after_no:
            if not head:          # "tin anh", "đòi anh viết ra": tân ngữ chung chung — không bắt
                continue
            y = ref("nam" if lw == "anh" else "nữ" if lw == "chị" else None)
            rep.add("error", "xưng_hô", f"lời dẫn ngôi thứ nhất mở câu bằng đại từ trần \"{w}\" — gọi tên hoặc \"<đại từ> ấy\" theo bảng"
                    + (f" (chỉ {y}: \"{shown.get(y, y)}\")" if y else ""), e)
            continue
        if ln == "ấy":
            sex = "nam" if lw in _MALE_PRO else "nữ" if lw in _FEMALE_PRO else None
            y = ref(sex)
            if not y or fam.relation(pov, y):
                continue
            a = fam.address(pov, y)
            if a and a["narr"] and lw not in a["narr"]:
                good = [x for x in a["narr"] if x not in ("hắn", "gã", "nó")] or a["narr"]
                rep.add("error", "xưng_hô", f"lời dẫn ngôi thứ nhất gọi {y} là \"{w} {n}\" — theo bảng: tên \"{shown.get(y, y)}\" "
                        f"hoặc \"{good[0]} ấy\"", e)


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
    text = read_text(st.p("script.txt"))
    return lint(parse(text), cfg, bible, index=st.index).errors + llm_blocking(cfg, st, text)


def qa_blocking_issues(cfg: Config, qa: dict) -> list[dict]:
    """R3 chưa đạt mà có lỗi mức high ở mục nhân quả/nhân vật (remake.qa_blocking_checks) → chặn như lỗi lint."""
    if not qa or qa.get("pass"):
        return []
    checks = set((cfg.pipeline.get("remake") or {}).get("qa_blocking_checks") or ["causality", "characters"])
    return [i for i in qa.get("issues") or [] if i.get("severity") == "high" and str(i.get("check", "")).lower() in checks]


def logic_blocking_issues(logic: dict) -> list[dict]:
    """Lỗi mức high của vòng kiểm logic (prompts/r3_logic.md) → chặn."""
    return [i for i in (logic or {}).get("issues") or [] if i.get("severity") == "high"]


def llm_blocking(cfg: Config, st, text: str) -> list[Issue]:
    """Lỗi chặn từ hai lần chấm LLM (logic_llm.json, qa_llm.json) — chỉ tính khi được chấm trên ĐÚNG bản script.txt hiện tại
    (khóa script_sha). Chủ kênh sửa tay script sau đó thì kết quả cũ không chặn nữa."""
    from .util import read_json, sha1
    h = sha1(text)
    out = []
    lg = read_json(st.p("logic_llm.json"), default={}) or {}
    if lg.get("script_sha") == h:
        for i in logic_blocking_issues(lg):
            out.append(Issue("error", "logic", f"nhịp {i.get('beat')}: {i.get('problem')}"))
    qa = read_json(st.p("qa_llm.json"), default={}) or {}
    if qa.get("script_sha") == h:
        for i in qa_blocking_issues(cfg, qa):
            out.append(Issue("error", f"qa_{i.get('check')}", f"nhịp {i.get('beat')}: {i.get('problem')}"))
    return out


def format_errors(errs: list[Issue], limit: int = 30) -> str:
    lines = [f"  - {i}" for i in errs[:limit]]
    if len(errs) > limit:
        lines.append(f"  … và {len(errs) - limit} lỗi nữa (xem lint.json)")
    return "\n".join(lines)
