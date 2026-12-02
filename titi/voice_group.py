"""Gom câu thành đoạn đọc (docs/VOICE.md §Gom đoạn, chủ kênh 02/12/2026) — hàm thuần, không GPU.

- group_runs(): chia các câu nói thành ĐOẠN: câu liền nhau, cùng người nói, cùng cảm xúc, không tag nào xen giữa ([NGẮT], đổi cảnh,
  [AD_BREAK], ranh giới Shorts…), tối đa `voice_group.max_lines` câu / `max_seconds` giây. Câu nhấn mạnh đọc riêng. Câu cụt luôn
  được gom vào câu bên cạnh cùng người nói.
- align_cuts(): mốc cắt giữa các câu của một đoạn từ mốc từ Whisper; không xác định được → None (đoạn lùi về đọc từng câu).
"""
from __future__ import annotations

import difflib
import re

from .textnorm import syllables


def _spk(e) -> str:
    return e.key or e.speaker


def is_emphasis(text: str, G: dict) -> bool:
    """Câu cần nhấn mạnh (đọc riêng): kết bằng "!" hoặc mở bằng từ cú lật / nhấn (voice_group.emphasis_words)."""
    t = text.strip().lower()
    if t.endswith("!") and not t.endswith("?!"):
        return True
    return any(re.match(rf"{re.escape(w)}(?!\w)", t) for w in G.get("emphasis_words") or [])


def est_seconds(text: str, spm: float, speed: float = 1.0) -> float:
    return syllables(text) / max(spm, 1.0) * 60.0 / max(speed, 0.1)


def group_runs(events: list, G: dict, *, spm: float, max_syl: int, speed: float = 1.0) -> list[list[int]]:
    """→ danh sách đoạn (chỉ số event). Mọi câu nói có mặt đúng một lần; đoạn một câu = đọc riêng."""
    short = int(G.get("short_syllables", 4))
    max_lines, max_s = int(G.get("max_lines", 3)), float(G.get("max_seconds", 12))
    hard_s = max_s * float(G.get("short_overflow", 1.5))     # câu cụt được vượt trần chút ít
    runs, cur = [], []
    for i, e in enumerate(events):          # dãy câu nói liền nhau không tag xen giữa
        if e.is_speech:
            cur.append(i)
        else:
            if cur:
                runs.append(cur)
            cur = []
    if cur:
        runs.append(cur)

    def txt(i):
        return events[i].text

    def is_short(i):
        return syllables(txt(i)) <= short

    def solo(i):                            # câu phải đọc riêng (trừ khi là câu cụt)
        return syllables(txt(i)) > max_syl or (is_emphasis(txt(i), G) and not is_short(i))

    def secs(g):
        return sum(est_seconds(txt(i), spm, speed) for i in g)

    out: list[list[int]] = []
    for run in runs:
        groups: list[list[int]] = []
        for i in run:
            g = groups[-1] if groups else None
            if g and not solo(i) and not solo(g[-1]) and _spk(events[i]) == _spk(events[g[-1]]) \
                    and events[i].emotion == events[g[-1]].emotion and len(g) < max_lines and secs(g + [i]) <= max_s:
                g.append(i)
            else:
                groups.append([i])
        # câu cụt đứng một mình → gom vào đoạn bên cạnh cùng người nói (ưu tiên đoạn trước)
        k = 0
        while k < len(groups):
            g = groups[k]
            if len(g) == 1 and is_short(g[0]) and syllables(txt(g[0])) <= max_syl:
                for j in (k - 1, k + 1):
                    if 0 <= j < len(groups) and _spk(events[groups[j][0]]) == _spk(events[g[0]]) \
                            and all(syllables(txt(x)) <= max_syl for x in groups[j]) and secs(groups[j] + g) <= hard_s:
                        groups[j] = groups[j] + g if j < k else g + groups[j]
                        del groups[k]
                        k -= 1
                        break
            k += 1
        out += groups
    return out


def _fold_chars(text: str, fold) -> str:
    return fold(text).replace(" ", "")


def align_cuts(lines: list[str], words: list[tuple[float, float, str]], fold, *, tol: int = 3) -> list[float] | None:
    """lines: chữ chuẩn hóa của từng câu trong đoạn; words: (bắt đầu, kết thúc, chữ) Whisper trên file đoạn; fold: hàm quy đổi
    so khớp (asr_fold). → mốc cắt (giây) giữa câu k và k+1 (len(lines) − 1 mốc), hoặc None khi không xác định được."""
    if len(lines) < 2:
        return []
    E, bounds = "", []
    for t in lines:
        E += _fold_chars(t, fold)
        bounds.append(len(E))
    H, spans = "", []
    for _, _, w in words:
        c = _fold_chars(w, fold)
        spans.append((len(H), len(H) + len(c)))
        H += c
    if not E or not H:
        return None
    blocks = difflib.SequenceMatcher(None, E, H, autojunk=False).get_matching_blocks()

    def h_of(p: int) -> int | None:                 # vị trí ký tự p của E → vị trí trong H (gần nhất trong tol)
        for d in range(tol + 1):
            for q in (p - d, p + d):
                for b in blocks:
                    if b.size and b.a <= q < b.a + b.size:
                        return b.b + (q - b.a)
        return None

    def word_at(h: int) -> int | None:
        for k, (a, b) in enumerate(spans):
            if a <= h < b:
                return k
        return None
    cuts, last_w = [], -1
    for b in bounds[:-1]:
        ha, hb = h_of(b - 1), h_of(b)
        if ha is None or hb is None:
            return None
        wi, wj = word_at(ha), word_at(hb)
        if wi is None or wj is None or wj != wi + 1 or wi <= last_w:
            return None
        cuts.append(round((words[wi][1] + words[wj][0]) / 2, 3))
        last_w = wi
    return cuts


def plausible(cuts: list[float], total: float, lines: list[str], *, lo: float = 0.33, hi: float = 3.0, min_s: float = 0.2) -> bool:
    """Độ dài từng câu sau khi cắt hợp với tỉ lệ âm tiết (lệch quá → coi là không xác định được)."""
    edges = [0.0, *cuts, total]
    syl = [max(1, syllables(t)) for t in lines]
    share = [s / sum(syl) for s in syl]
    for k in range(len(lines)):
        dur = edges[k + 1] - edges[k]
        if dur < min_s:
            return False
        r = (dur / total) / share[k] if total > 0 else 0
        if not lo <= r <= hi:
            return False
    return True
