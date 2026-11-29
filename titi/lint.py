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

    # ---- thời lượng ----
    tgt = (bible or {}).get("target_minutes")
    if tgt and not 0.8 * tgt * 60 <= total <= 1.25 * tgt * 60:
        rep.add("warn", "thời_lượng", f"Ước tính {mmss(total)}, mục tiêu {tgt} phút")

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


def _num_words(n: int) -> str:
    from .textnorm import read_int

    return read_int(n)
