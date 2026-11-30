"""Sửa TẤT ĐỊNH các lỗi chặn của lint (không gọi LLM) — chạy trước khi vòng sửa remake nhờ LLM, và sau mỗi bản LLM viết lại.

Mỗi bộ sửa đề xuất thay đổi theo dòng (sửa / xóa / chèn). Thay đổi chỉ được nhận khi số lỗi chặn GIẢM; cả lô không giảm thì thử
từng thay đổi một. Không bao giờ làm tăng lỗi. Lỗi không sửa tất định được thì để LLM (titi/remake.py → run_fix).

Bộ sửa:
- Tag đã bỏ (vd [SHOT: …] của hướng hình cũ) → xóa dòng.
- Lời thoại gắn key lạ trùng tên nhân vật → đổi key; cảm xúc lạ → cảm xúc hợp lệ gần nhất (mặc định bình_thường).
- SFX/ENV mã lạ → bỏ dòng; SCENE mã lạ → mã cảnh của nhịp trong bible.
- Vòng lặp: đóng khi chưa mở → mở bù theo bible (nếu không vượt số vòng mở) hoặc bỏ dòng đóng; mở hai lần → bỏ lần sau;
  mở mà không đóng → đóng ở cuối nhịp gần phút đóng trong bible (L0: trước đoạn bài học/câu nhãn).
- SHORT thiếu START/END → bỏ tag mồ côi.
- Thiếu câu nhắc tên kênh giữa video → chèn "Bạn đang nghe <kênh>." sau AD_BREAK đầu (hoặc đầu nhịp sau phút quy định).
- Danh xưng: "chú Dũng" sai bảng → đổi đúng danh xưng code tính; lời dẫn dùng danh xưng trần → thêm tên người được nhắc gần nhất
  bằng chính danh xưng đó; thoại có danh xưng trần thiếu @người_nghe → gắn người nghe khi chỉ MỘT người hợp bảng.
- [ENV], SFX ngoài danh sách được dùng, SFX không có việc trong câu liền kề → xóa dòng.
- Nhân vật xuất hiện lần đầu chưa được giới thiệu → chèn câu `characters[].intro` ngay trước.
- Xưng hô ngoài gia đình: xưng "tôi" sai bảng (bảng chỉ có một cách xưng) → đổi; lời dẫn mở câu bằng "Anh/Chị/Em" trần chỉ một
  người → tên người đó; "<x> ấy" sai bảng → đổi <x>.
"""
from __future__ import annotations

import re

from .config import Config
from .lint import Issue, char_names, estimate_times, find_terms, lint
from .script import REMOVED_TAGS, parse
from .util import nfc

Edit = tuple  # (lineno 1-based, op: set|del|ins_after|ins_before, payload: str)


def blocking(cfg: Config, bible: dict | None, text: str, index: int | None = None) -> list[Issue]:
    return lint(parse(text), cfg, bible, index=index).errors


def apply(lines: list[str], edits: list[Edit]) -> list[str]:
    out = list(lines)
    # từ dưới lên: số dòng của các thay đổi phía trên vẫn đúng
    for ln, op, payload in sorted(edits, key=lambda e: (e[0], {"ins_after": 0, "set": 1, "del": 2, "ins_before": 3}[e[1]]),
                                  reverse=True):
        i = ln - 1
        if not 0 <= i < len(out) + (1 if op == "ins_after" else 0):
            continue
        if op == "set":
            out[i] = payload
        elif op == "del":
            del out[i]
        elif op == "ins_after":
            out[i + 1:i + 1] = payload.split("\n")
        elif op == "ins_before":
            out[i:i] = payload.split("\n")
    return out


class Ctx:
    def __init__(self, cfg: Config, bible: dict, text: str, errs: list[Issue], index: int | None):
        self.cfg, self.bible, self.text, self.errs, self.index = cfg, bible or {}, text, errs, index
        self.lines = text.splitlines()
        self.script = parse(text)
        self.chars = {c["key"]: c for c in self.bible.get("characters", []) if isinstance(c, dict) and c.get("key")}
        self.by_line = {e.lineno: e for e in self.script.events}

    def errs_of(self, *rules: str) -> list[Issue]:
        return [i for i in self.errs if i.rule in rules]

    def beat_of(self, lineno: int) -> int | None:
        cur = None
        for i, line in enumerate(self.lines, 1):
            m = re.match(r"^\[BEAT:(\d+)\]\s*$", line.strip())
            if m:
                cur = int(m[1])
            if i == lineno:
                return cur
        return cur

    def beat_range(self, n: int) -> tuple[int, int] | None:
        """(dòng đầu, dòng cuối) của khối [BEAT:n] (1-based, gồm cả dòng BEAT)."""
        start = None
        for i, line in enumerate(self.lines, 1):
            m = re.match(r"^\[BEAT:(\d+)\]\s*$", line.strip())
            if m:
                if start is not None:
                    return start, i - 1
                if int(m[1]) == n:
                    start = i
        return (start, len(self.lines)) if start is not None else None

    def times(self) -> tuple[dict[int, float], float]:
        sc = self.script
        t = estimate_times(sc, self.cfg.pipeline["tts"]["syllables_per_minute"], self.cfg.pipeline["timeline"]["gaps"])
        return {e.lineno: t[i] for i, e in enumerate(sc.events)}, t[-1]


# ---------------- nhân vật (lời thoại) ----------------
def _name_to_key(ctx: Ctx, name: str, desc: str = "") -> str | None:
    if name in ctx.chars:
        return name
    u = name.replace(" ", "_")
    if u in ctx.chars:
        return u
    keys = char_names(ctx.bible).get(nfc(name)) or set()
    return _pick(ctx, keys, desc)


def _pick(ctx: Ctx, keys: set[str], desc: str) -> str | None:
    if not keys:
        return None
    if len(keys) == 1:
        return next(iter(keys))
    from .vnguard import guard
    G = guard()
    kid = bool(find_terms(desc, G.get("child_words", [])))
    child_max = int(G.get("child_age_max", 15))
    from .lint import is_child
    pool = [k for k in keys if is_child(ctx.chars.get(k, {}), child_max) == kid] or list(keys)
    base = [k for k in pool if not ctx.chars.get(k, {}).get("variant_of")]
    return sorted(base or pool)[0]


def fix_removed_tags(ctx: Ctx) -> list[Edit]:
    """Dòng tag đã bỏ ([SHOT: …] của kịch bản cũ) → xóa."""
    rx = re.compile(r"^\[(?:" + "|".join(sorted(REMOVED_TAGS)) + r")(?![A-ZÀ-Ỹ_])")
    return [(i.lineno, "del", "") for i in ctx.errs_of("cú_pháp")
            if i.lineno and 0 < i.lineno <= len(ctx.lines) and rx.match(ctx.lines[i.lineno - 1].strip())]


def fix_speech(ctx: Ctx) -> list[Edit]:
    emos = list(ctx.cfg.emotions)
    edits = []
    for i in ctx.errs_of("nhân_vật", "cảm_xúc"):
        e = ctx.by_line.get(i.lineno)
        if not e or not e.is_speech or e.speaker == "DẪN":
            continue
        key, emo = e.key, e.emotion
        if i.rule == "nhân_vật":
            key = _name_to_key(ctx, e.key) or key
        if emo not in emos:
            emo = next((x for x in emos if x in emo or emo in x), "bình_thường")
        if (key, emo) != (e.key, e.emotion):
            to = f" @{e.listener}" if e.listener else ""
            edits.append((e.lineno, "set", f"[{e.speaker}:{key}|{emo}{to}] {e.text}"))
    return edits


# ---------------- mã cảnh / âm ----------------
def fix_codes(ctx: Ctx) -> list[Edit]:
    beat_scene = {x.get("n"): x.get("scene") for x in ctx.bible.get("beats", []) or []}
    edits = []
    for i in ctx.errs_of("mã_sfx", "mã_env", "mã_cảnh", "sfx_nghĩa"):
        e = ctx.by_line.get(i.lineno)
        if not e:
            continue
        if e.kind in ("SFX", "ENV"):
            edits.append((e.lineno, "del", ""))
        elif e.kind == "SCENE":
            sc = beat_scene.get(ctx.beat_of(e.lineno))
            if sc in ctx.cfg.scene_codes:
                edits.append((e.lineno, "set", f"[SCENE:{sc}]"))
    return edits


# ---------------- vòng lặp ----------------
def _loop_close_at(ctx: Ctx, lid: str, after: int) -> int | None:
    """Dòng để chèn [LOOP_CLOSE:lid] (chèn SAU dòng này)."""
    speech = [e for e in ctx.script.events if e.is_speech and e.lineno > after]
    if not speech:
        return None
    if lid == "L0":   # kết: gọi lại hook → đóng L0 → bài học → câu hỏi → câu nhãn: đóng trước 4 câu cuối
        return speech[max(0, len(speech) - 5)].lineno
    loop = next((l for l in ctx.bible.get("loops", []) or [] if l.get("id") == lid), {})
    tm, total = ctx.times()
    tgt = float(ctx.bible.get("target_minutes") or 0) or total / 60
    want = float(loop.get("close_min") or 0) * 60 * (total / (tgt * 60)) if loop.get("close_min") else None
    beat_ends = []
    n0 = ctx.beat_of(after)
    for n in sorted({x for x in (ctx.beat_of(e.lineno) for e in speech) if x is not None}):
        if n == n0:
            continue
        rg = ctx.beat_range(n)
        last = max((e.lineno for e in speech if rg and rg[0] <= e.lineno <= rg[1]), default=None)
        if last:
            beat_ends.append(last)
    if not beat_ends:
        return speech[-1].lineno if len(speech) < 6 else speech[len(speech) // 2].lineno
    if want is None:
        return beat_ends[0]
    return min(beat_ends, key=lambda ln: abs(tm.get(ln, 0) - want))


def fix_loops(ctx: Ctx) -> list[Edit]:
    edits = []
    for i in ctx.errs_of("vòng_lặp"):
        e = ctx.by_line.get(i.lineno)
        m = re.match(r"^(Đóng (\S+) khi chưa mở|(\S+) mở hai lần|(\S+) mở mà không đóng)", i.message)
        if not m or not e:
            continue
        if m[2] and e.kind == "LOOP_CLOSE":          # đóng khi chưa mở → bỏ dòng đóng (bộ "mở mà không đóng" lo phần còn lại)
            edits.append((e.lineno, "del", ""))
        elif m[3] and e.kind == "LOOP_OPEN":         # mở lần hai → bỏ
            edits.append((e.lineno, "del", ""))
        elif m[4] and e.kind == "LOOP_OPEN":
            at = _loop_close_at(ctx, m[4], e.lineno)
            if at:
                edits.append((at, "ins_after", f"[LOOP_CLOSE:{m[4]}]"))
    return edits


def fix_loop_reopen(ctx: Ctx) -> list[Edit]:
    """Đóng một vòng chưa từng mở (bản viết lại làm mất LOOP_OPEN): mở bù ở cuối nhịp trước đó gần phút mở trong bible."""
    edits = []
    opened = {e.value for e in ctx.script.of("LOOP_OPEN")}
    for i in ctx.errs_of("vòng_lặp"):
        m = re.match(r"^Đóng (\S+) khi chưa mở", i.message)
        e = ctx.by_line.get(i.lineno)
        if not m or not e or m[1] in opened:
            continue
        loop = next((l for l in ctx.bible.get("loops", []) or [] if l.get("id") == m[1]), None)
        if not loop:
            continue
        tm, total = ctx.times()
        tgt = float(ctx.bible.get("target_minutes") or 0) or total / 60
        want = float(loop.get("open_min") or 0) * 60 * (total / (tgt * 60))
        cands = [x for x in ctx.script.events if x.is_speech and x.lineno < e.lineno and ctx.beat_of(x.lineno) != ctx.beat_of(e.lineno)]
        if not cands:
            continue
        at = min(cands, key=lambda x: abs(tm.get(x.lineno, 0) - want))
        edits.append((at.lineno, "ins_after", f"[LOOP_OPEN:{m[1]}]"))
    return edits


# ---------------- Shorts / nhắc kênh ----------------
def fix_shorts(ctx: Ctx) -> list[Edit]:
    edits = []
    for i in ctx.errs_of("short"):
        m = re.match(r"^SHORT (\S+) thiếu START hoặc END", i.message)
        if m:
            edits += [(e.lineno, "del", "") for e in ctx.script.events if e.kind in ("SHORT_START", "SHORT_END") and e.value == m[1]]
        m = re.match(r"^SHORT (\S+) trùng số", i.message)
        if m:   # đánh số lại: lần thứ 2 trở đi (START + END kế tiếp cùng số) nhận số chưa dùng
            used = {e.value for e in ctx.script.events if e.kind in ("SHORT_START", "SHORT_END")}
            nxt, seen, cur = 1, 0, None
            for e in ctx.script.events:
                if e.value != m[1] or e.kind not in ("SHORT_START", "SHORT_END"):
                    continue
                if e.kind == "SHORT_START":
                    seen += 1
                    cur = None
                    if seen > 1:
                        while str(nxt) in used:
                            nxt += 1
                        cur = str(nxt)
                        used.add(cur)
                if cur:
                    edits.append((e.lineno, "set", f"[{e.kind}:{cur}]"))
                    if e.kind == "SHORT_END":
                        cur = None
    return edits


def fix_channel(ctx: Ctx) -> list[Edit]:
    if not any(i.message.startswith("Thiếu câu nhắc tên kênh") for i in ctx.errs_of("nhắc_kênh")):
        return []
    R = ctx.cfg.pipeline["rules"]
    label = ctx.cfg.channel["label"]
    min_at = float(R.get("channel_mention_after_min", 8)) * 60
    win = float(R.get("channel_mention_window_s", 90))
    tm, total = ctx.times()
    line = f"[DẪN] Bạn đang nghe {label}."
    ad = next((e for e in ctx.script.events if e.kind == "AD_BREAK"), None)
    if ad and tm.get(ad.lineno, 0) >= min_at - win:
        return [(ad.lineno, "ins_after", line)]
    beat = next((e for e in ctx.script.events if e.kind == "BEAT" and tm.get(e.lineno, 0) >= min_at), None)
    if beat:   # đầu nhịp, sau các tag cảnh/năng lượng
        after = beat.lineno
        for e in ctx.script.events:
            if e.lineno > beat.lineno and e.kind in ("SCENE", "ENV", "NL"):
                after = e.lineno
            elif e.lineno > beat.lineno:
                break
        return [(after, "ins_after", line)]
    return []


# ---------------- danh xưng ----------------
def _family(ctx: Ctx):
    from .kinship import Family
    return Family.from_bible(ctx.bible)


def _case_like(src: str, word: str) -> str:
    return word[:1].upper() + word[1:] if src[:1].isupper() else word


def fix_kin(ctx: Ctx) -> list[Edit]:
    fam = _family(ctx)
    if fam is None:
        return []
    edits: dict[int, str] = {}
    for i in ctx.errs_of("danh_xưng"):
        e = ctx.by_line.get(i.lineno)
        if not e or not e.is_speech:
            continue
        line = edits.get(e.lineno, ctx.lines[e.lineno - 1])
        # 1) "chú Dũng": Dũng là … → gọi "bác Dũng", không phải "chú"
        m = re.match(r'^"(.+?)": \S+ là .+? → gọi "(\S+) (.+?)", không phải', i.message)
        if m:
            shown, addr = m[1], m[2]
            term = shown.split()[0]
            new = line.replace(shown, _case_like(term, addr) + shown[len(term):], 1)
            if new != line:
                edits[e.lineno] = new
            continue
        # 2) lời dẫn dùng danh xưng trần → thêm tên người được gọi bằng danh xưng đó gần nhất phía trên
        m = re.match(r'^lời dẫn .*?(?:danh xưng trần|gọi) "(.+?)"', i.message)
        if m and e.speaker == "DẪN":
            term = m[1]
            rx_named = re.compile(rf"(?<!\w)(?i:{re.escape(term)})[ \t]+(\w+)")
            name = None
            for k in range(e.lineno - 1, max(0, e.lineno - 40), -1):
                for mm in rx_named.finditer(nfc(ctx.lines[k - 1])):
                    if mm[1][:1].isupper() and (fam.by_given(mm[1]) or _name_to_key(ctx, mm[1])):
                        name = mm[1]
                if name:
                    break
            if not name:
                continue
            body_at = line.index("]") + 1
            rx_bare = re.compile(rf"(?<!\w){re.escape(term)}(?!\w)([ \t]+\w+)?")
            mb = next((x for x in rx_bare.finditer(line, body_at) if not (x[1] and x[1].strip()[:1].isupper())), None)
            if mb:
                end = mb.start() + len(term)
                edits[e.lineno] = line[:end] + " " + name + line[end:]
            continue
        # 3) thoại có danh xưng trần mà thiếu @người_nghe → người nghe duy nhất hợp bảng (ưu tiên người có mặt trong nhịp)
        m = re.match(r'^câu có danh xưng "(.+?)" không kèm tên', i.message)
        if m and e.speaker != "DẪN" and not e.listener:
            term = m[1]
            x = fam.key(e.key)
            rg = ctx.beat_range(ctx.beat_of(e.lineno) or -1)
            present = set()
            for ev in ctx.script.events:
                if rg and rg[0] <= ev.lineno <= rg[1]:
                    if ev.is_speech and ev.key:
                        present.add(fam.key(ev.key))
                    if ev.listener:
                        present.add(fam.key(ev.listener))
            cands = [y for y in present if y != x and fam.calls(x, y, term)]
            if not cands:
                cands = [y for y in fam.persons if y != x and fam.calls(x, y, term)]
            if len(cands) == 1:
                edits[e.lineno] = f"[{e.speaker}:{e.key}|{e.emotion} @{cands[0]}] {e.text}"
    return [(ln, "set", s) for ln, s in edits.items()]


# ---------------- giới thiệu nhân vật ----------------
def fix_intro(ctx: Ctx) -> list[Edit]:
    """Nhân vật xuất hiện lần đầu chưa được giới thiệu → chèn câu dẫn `characters[].intro` ngay trước câu đó."""
    by_key = {k: c for k, c in ctx.chars.items()}
    edits = []
    for i in ctx.errs_of("giới_thiệu"):
        m = re.match(r"^'(.+?)' xuất hiện lần đầu", i.message)
        e = ctx.by_line.get(i.lineno)
        if not m or not e:
            continue
        intro = str((by_key.get(m[1]) or {}).get("intro") or "").strip()
        if not intro:
            continue
        if intro[-1] not in ".!?…":
            intro += "."
        edits.append((e.lineno, "ins_before", f"[DẪN] {intro}"))
    return edits


# ---------------- xưng hô ngoài gia đình ----------------
def _replace_word(line: str, word: str, new: str, start: int = 0) -> str:
    body = line.index("]") + 1 if line.startswith("[") else 0
    m = re.compile(rf"(?<!\w){re.escape(word)}(?!\w)").search(line, max(body, start))
    if not m:
        return line
    rep = new[:1].upper() + new[1:] if m.group(0)[:1].isupper() else new
    return line[:m.start()] + rep + line[m.end():]


def fix_address(ctx: Ctx) -> list[Edit]:
    """- thoại X → Y xưng "tôi/tao/tớ" sai bảng mà bảng chỉ có MỘT cách xưng → đổi sang cách xưng đó;
    - lời dẫn ngôi thứ nhất dùng "anh/chị/em" trần mà chỉ một người khớp → đổi thành tên người đó;
    - lời dẫn gọi "<x> ấy" sai bảng → đổi <x> theo bảng."""
    fam = _family(ctx)
    if fam is None:
        return []
    edits: dict[int, str] = {}
    for i in ctx.errs_of("xưng_hô"):
        e = ctx.by_line.get(i.lineno)
        if not e or not e.is_speech:
            continue
        line = edits.get(e.lineno, ctx.lines[e.lineno - 1])
        m = re.match(r'^(\S+) nói với (\S+): "(\w+)" lệch bảng xưng hô — .*? xưng "([^"]+)"', i.message)
        if m and m[3].lower() in ("tôi", "tao", "tớ") and "/" not in m[4]:
            edits[e.lineno] = _replace_word(line, m[3], m[4])
            continue
        m = re.match(r'^lời dẫn ngôi thứ nhất mở câu bằng đại từ trần "(\w+)" .*?\(chỉ \S+: "([^"]+)"\)', i.message)
        if m:
            edits[e.lineno] = _replace_word(line, m[1], m[2])
            continue
        m = re.match(r'^lời dẫn ngôi thứ nhất gọi \S+ là "(\w+)(?: \w+)?" — theo bảng: tên "[^"]+" hoặc "(\w+) ấy"', i.message)
        if m:
            edits[e.lineno] = _replace_word(line, m[1], m[2])
    return [(ln, "set", s) for ln, s in edits.items() if s != ctx.lines[ln - 1]]


FIXERS = [("tag đã bỏ", fix_removed_tags), ("lời thoại", fix_speech), ("mã", fix_codes), ("vòng lặp mở bù", fix_loop_reopen),
          ("vòng lặp", fix_loops), ("shorts", fix_shorts), ("nhắc kênh", fix_channel), ("danh xưng", fix_kin),
          ("giới thiệu", fix_intro), ("xưng hô", fix_address)]


def autofix(cfg: Config, bible: dict | None, text: str, index: int | None = None, only: set | None = None) -> tuple[str, list[str]]:
    """→ (kịch bản đã sửa, nhật ký). Chỉ nhận thay đổi làm GIẢM số lỗi chặn."""
    text = nfc(text)
    errs = blocking(cfg, bible, text, index)
    done: list[str] = []
    for _ in range(4):
        before = len(errs)
        for name, fx in [f for f in FIXERS if only is None or f[0] in only]:
            if not errs:
                break
            edits = fx(Ctx(cfg, bible or {}, text, errs, index))
            if not edits:
                continue
            lines = text.splitlines()
            cand = "\n".join(apply(lines, edits)) + "\n"
            ce = blocking(cfg, bible, cand, index)
            if len(ce) < len(errs):
                done.append(f"{name}: {len(edits)} chỗ ({len(errs)} → {len(ce)} lỗi chặn)")
                text, errs = cand, ce
                continue
            # cả lô không giảm: thử từng chỗ (từ dưới lên để số dòng phía trên còn đúng)
            ok = 0
            for ed in sorted(edits, key=lambda x: x[0], reverse=True):
                cand = "\n".join(apply(text.splitlines(), [ed])) + "\n"
                ce = blocking(cfg, bible, cand, index)
                if len(ce) < len(errs):
                    text, errs, ok = cand, ce, ok + 1
            if ok:
                done.append(f"{name}: {ok}/{len(edits)} chỗ (còn {len(errs)} lỗi chặn)")
        if len(errs) >= before:
            break
    if not text.endswith("\n"):
        text += "\n"
    return text, done
