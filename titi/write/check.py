"""Kiểm DÀN bằng code (docs/RULES.md §2.8 bước 3) — hàm thuần, không gọi model.

Dàn = write/outline.json (schema: prompts/write_outline.md). Mỗi lỗi: {"check", "severity": "chặn"|"S2", "msg", "where"}.
- gia phả + xưng hô: titi/kinship.py trên cây dựng từ dàn (một bố một mẹ, họ, tuổi bố mẹ ≥ con + 16…; cặp ngoài gia đình đối xứng)
- tuổi: số năm khai (`years`: bắt đầu lúc mấy tuổi + bao nhiêu năm) không vượt tuổi
- mốc thời gian: ngày cảnh đi tới (trừ cảnh hồi tưởng), ngày hợp lệ
- ai biết gì từ cảnh nào: điều nhân vật dùng ở cảnh / bước phải biết từ cảnh trước (hoặc chính cảnh đó), lúc biết có mặt hoặc
  nghe qua điện thoại / tin nhắn
- nhân vật có mặt: người làm ở bước phải có mặt trong cảnh; người kể ngôi thứ nhất có mặt mọi cảnh (truyện bằng mắt người kể)
- phép tính tiền: mỗi khoản có phép tính, code bấm lại phải ra đúng số; đơn vị chỉ đồng / chỉ / cây vàng / đô la
- dấu dàn: kiểu mở, kiểu mạch, mưu xương sống, kiểu nhân vật chính không trùng 3 truyện gần nhất (data/write/outlines.json)
- câu trend: có trong config/trends.yaml, còn hạn, hợp kiểu nhân vật (tuổi, giới, vai)
"""
from __future__ import annotations

import ast
import operator
import re
from datetime import date

from ..util import nfc

UNITS = ("đồng", "chỉ", "cây", "đô")
REMOTE_HOW = ("điện thoại", "tin nhắn", "nhắn tin", "gọi", "video", "email", "thư", "mạng", "camera", "ghi âm")
SIGNATURE_KEYS = ("open_type", "plot_type", "scheme_spine", "protagonist_type")
SIGNATURE_LABEL = {"open_type": "kiểu mở", "plot_type": "kiểu mạch", "scheme_spine": "mưu xương sống",
                   "protagonist_type": "kiểu nhân vật chính"}


def _f(check: str, msg: str, where: str = "", severity: str = "chặn") -> dict:
    return {"check": check, "severity": severity, "msg": msg, "where": where}


def _date(s) -> date | None:
    try:
        return date.fromisoformat(str(s or "").strip()[:10])
    except ValueError:
        return None


def ids(O: dict) -> set[str]:
    return {str(p.get("id")) for p in O.get("persons") or []}


# ---------------- cấu trúc ----------------
def structure(O: dict) -> list[dict]:
    """Trường bắt buộc + tham chiếu id hợp lệ (người, cảnh, điều biết, khoản tiền)."""
    F = []
    for k in ("persons", "scenes", "steps", "knowledge", "money", "truth", "schemes", "signature", "appeal"):
        if not O.get(k) and k not in ("money",):
            F.append(_f("thiếu_mục", f"dàn thiếu mục «{k}»", k))
    P = ids(O)
    narr = [p for p in O.get("persons") or [] if p.get("narrator")]
    if len(narr) != 1:
        F.append(_f("người_kể", f"dàn phải có đúng một người kể (narrator: true), đang có {len(narr)}", "persons"))
    S = {int(s.get("n") or 0) for s in O.get("scenes") or []}
    if sorted(S) != list(range(1, len(S) + 1)):
        F.append(_f("cảnh", f"cảnh phải đánh số liền 1..{len(S)}, đang có {sorted(S)}", "scenes"))
    for s in O.get("scenes") or []:
        F += duel(s)
        for x in s.get("present") or []:
            if str(x) not in P:
                F.append(_f("người_lạ", f"cảnh {s.get('n')}: người '{x}' không có trong bảng nhân vật", f"scenes.{s.get('n')}"))
    for st in O.get("steps") or []:
        if int(st.get("scene") or 0) not in S:
            F.append(_f("cảnh", f"bước {st.get('n')}: cảnh {st.get('scene')} không có", f"steps.{st.get('n')}"))
        if str(st.get("actor") or "") not in P:
            F.append(_f("người_lạ", f"bước {st.get('n')}: người làm '{st.get('actor')}' không có trong bảng", f"steps.{st.get('n')}"))
    for p in O.get("persons") or []:
        try:
            a = int(p.get("age"))
        except (TypeError, ValueError):
            F.append(_f("tuổi", f"{p.get('id')}: thiếu tuổi", f"persons.{p.get('id')}"))
            continue
        if not 0 < a <= 100:
            F.append(_f("tuổi", f"{p.get('id')}: tuổi {a} không hợp lệ", f"persons.{p.get('id')}"))
        if p.get("gender") not in ("nam", "nữ"):
            F.append(_f("giới", f"{p.get('id')}: giới phải là nam / nữ", f"persons.{p.get('id')}"))
    return F


DUEL_KEYS = ("muon", "can", "lat", "cau_chot")
DUEL_LABEL = {"muon": "ai muốn gì từ ai", "can": "ai / cái gì cản", "lat": "điểm lật cuối cảnh", "cau_chot": "câu chốt"}
MOVES = (3, 6)


def duel(s: dict) -> list[dict]:
    """RULES 2.3 "Cảnh = màn đối đầu": mỗi cảnh đủ muon / can / nuoc (3–5, tối đa 6) / lat / cau_chot — phần sẽ diễn bằng thoại."""
    n, F = s.get("n"), []
    miss = [DUEL_LABEL[k] for k in DUEL_KEYS if not str(s.get(k) or "").strip()]
    if miss:
        F.append(_f("màn_đối_đầu", f"cảnh {n}: thiếu {', '.join(miss)}", f"scenes.{n}"))
    k = len([x for x in s.get("nuoc") or [] if str(x).strip()])
    if not MOVES[0] <= k <= MOVES[1]:
        F.append(_f("màn_đối_đầu", f"cảnh {n}: {k} nước qua lại (cần {MOVES[0]}–5) — ít quá thì không có màn để diễn bằng thoại, "
                    "nhiều quá là đang gộp nhiều cuộc đối đầu, tách cảnh", f"scenes.{n}"))
    return F


# ---------------- tuổi ----------------
def ages(O: dict) -> list[dict]:
    """years: [{"what", "from_age", "n"}] — bắt đầu lúc from_age tuổi, kéo dài n năm → from_age + n ≤ tuổi hiện tại."""
    F = []
    for p in O.get("persons") or []:
        try:
            age = int(p.get("age"))
        except (TypeError, ValueError):
            continue
        for y in p.get("years") or []:
            try:
                a0, n = int(y.get("from_age")), int(y.get("n"))
            except (TypeError, ValueError):
                F.append(_f("tuổi", f"{p.get('id')}: «{y.get('what')}» thiếu from_age / n", f"persons.{p.get('id')}"))
                continue
            if a0 < 0 or n < 0 or a0 + n > age:
                F.append(_f("tuổi", f"{p.get('id')} {age} tuổi: «{y.get('what')}» từ {a0} tuổi được {n} năm = {a0 + n} tuổi > {age}",
                            f"persons.{p.get('id')}"))
    return F


# ---------------- thời gian ----------------
def timeline(O: dict) -> list[dict]:
    F = []
    today = _date(O.get("today"))
    if today is None:
        F.append(_f("mốc_thời_gian", "thiếu / sai ngày mở truyện (today: YYYY-MM-DD)", "today"))
    last = None
    for s in sorted(O.get("scenes") or [], key=lambda s: int(s.get("n") or 0)):
        d = _date(s.get("date"))
        if d is None:
            F.append(_f("mốc_thời_gian", f"cảnh {s.get('n')}: thiếu / sai ngày (YYYY-MM-DD)", f"scenes.{s.get('n')}"))
            continue
        if s.get("flashback"):
            if last and d > last:
                F.append(_f("mốc_thời_gian", f"cảnh {s.get('n')} hồi tưởng nhưng ngày {d} sau cảnh trước {last}", f"scenes.{s.get('n')}"))
            continue
        if last and d < last:
            F.append(_f("mốc_thời_gian", f"cảnh {s.get('n')} ({d}) lùi về trước cảnh trước ({last}) mà không khai hồi tưởng — "
                        "đi theo dòng thời gian", f"scenes.{s.get('n')}"))
        last = d
    for i, t in enumerate(O.get("truth") or [], 1):
        if _date(t.get("t")) is None:
            F.append(_f("mốc_thời_gian", f"hồ sơ sự thật mục {i}: thiếu / sai ngày «{str(t.get('what'))[:60]}»", f"truth.{i}"))
    steps = [int(st.get("scene") or 0) for st in O.get("steps") or []]
    if steps != sorted(steps):
        F.append(_f("mốc_thời_gian", "chuỗi bước không đi theo thứ tự cảnh", "steps"))
    return F


# ---------------- ai biết gì, có mặt ----------------
def knowledge(O: dict) -> list[dict]:
    F = []
    K = {str(k.get("id")): k for k in O.get("knowledge") or []}
    S = {int(s.get("n") or 0): s for s in O.get("scenes") or []}

    def present(n: int) -> set[str]:
        return {str(x) for x in (S.get(n) or {}).get("present") or []}

    def remote(n: int) -> set[str]:
        return {str(x) for x in (S.get(n) or {}).get("remote") or []}
    for kid, k in K.items():
        n, who = int(k.get("scene") or 0), str(k.get("who") or "")
        if n not in S:
            F.append(_f("biết_từ_đâu", f"điều biết {kid}: cảnh {k.get('scene')} không có", f"knowledge.{kid}"))
            continue
        how = nfc(str(k.get("how") or "")).lower()
        far = any(w in how for w in REMOTE_HOW) or who in remote(n)
        if who not in present(n) and not far:
            F.append(_f("có_mặt", f"điều biết {kid}: {who} biết ở cảnh {n} nhưng không có mặt (và không qua điện thoại / tin nhắn)",
                        f"knowledge.{kid}"))
        src = str(k.get("from") or "")
        if src and src in ids(O) and src not in present(n) and src not in remote(n) and not far:
            F.append(_f("có_mặt", f"điều biết {kid}: người nói {src} không có mặt ở cảnh {n}", f"knowledge.{kid}"))
    for s in S.values():
        n = int(s.get("n") or 0)
        for kid in s.get("knows_used") or []:
            k = K.get(str(kid))
            if not k:
                F.append(_f("biết_từ_đâu", f"cảnh {n}: dùng điều biết '{kid}' không có trong knowledge", f"scenes.{n}"))
            elif int(k.get("scene") or 0) > n:
                F.append(_f("biết_sớm", f"cảnh {n}: {k.get('who')} dùng «{str(k.get('fact'))[:60]}» nhưng tới cảnh {k.get('scene')} mới biết",
                            f"scenes.{n}"))
    for st in O.get("steps") or []:
        n, actor = int(st.get("scene") or 0), str(st.get("actor") or "")
        if n in S and actor not in present(n) and actor not in remote(n):
            F.append(_f("có_mặt", f"bước {st.get('n')}: {actor} làm ở cảnh {n} nhưng không có mặt", f"steps.{st.get('n')}"))
        for kid in st.get("knows") or []:
            k = K.get(str(kid))
            if not k:
                F.append(_f("biết_từ_đâu", f"bước {st.get('n')}: điều biết '{kid}' không có trong knowledge", f"steps.{st.get('n')}"))
                continue
            if str(k.get("who")) != actor:
                F.append(_f("biết_từ_đâu", f"bước {st.get('n')}: {actor} dùng điều biết {kid} của {k.get('who')} — {actor} biết từ đâu?",
                            f"steps.{st.get('n')}"))
            elif int(k.get("scene") or 0) > n:
                F.append(_f("biết_sớm", f"bước {st.get('n')} (cảnh {n}): {actor} dùng «{str(k.get('fact'))[:60]}» trước khi biết "
                            f"(cảnh {k.get('scene')})", f"steps.{st.get('n')}"))
    narr = next((str(p.get("id")) for p in O.get("persons") or [] if p.get("narrator")), "")
    if narr and str(O.get("pov") or "ngôi thứ nhất") != "ngôi thứ ba":
        for n, s in S.items():
            if narr not in present(n) and narr not in remote(n):
                F.append(_f("có_mặt", f"cảnh {n}: người kể {narr} không có mặt — cảnh viết bằng mắt người kể (RULES 2.5)", f"scenes.{n}"))
    return F


# ---------------- tiền ----------------
_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv, ast.USub: operator.neg,
        ast.UAdd: operator.pos}


def calc(expr: str, env: dict[str, float]) -> float:
    """Bấm máy một phép tính: số, + - * / ( ), mã khoản khác (m1, m2…). Dấu chấm / phẩy ngăn nghìn được bỏ."""
    e = re.sub(r"(?<=\d)[.,](?=\d{3}(\D|$))", "", str(expr or "")).replace("×", "*").replace("x", "*").replace(":", "/")

    def ev(n):
        if isinstance(n, ast.Expression):
            return ev(n.body)
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
            return float(n.value)
        if isinstance(n, ast.BinOp) and type(n.op) in _OPS:
            return _OPS[type(n.op)](ev(n.left), ev(n.right))
        if isinstance(n, ast.UnaryOp) and type(n.op) in _OPS:
            return _OPS[type(n.op)](ev(n.operand))
        if isinstance(n, ast.Name) and n.id in env:
            return float(env[n.id])
        raise ValueError(f"không bấm được «{ast.unparse(n) if hasattr(ast, 'unparse') else n}»")
    return ev(ast.parse(e, mode="eval"))


def money(O: dict) -> list[dict]:
    F, env = [], {}
    M = O.get("money") or []
    for m in M:                                   # các khoản tham chiếu nhau: tính theo thứ tự khai
        mid = str(m.get("id") or "")
        unit = nfc(str(m.get("unit") or "đồng")).strip().lower()
        if unit not in UNITS:
            F.append(_f("tiền", f"khoản {mid}: đơn vị «{unit}» — chỉ đồng / chỉ / cây vàng / đô la (RULES 2.6)", f"money.{mid}"))
        try:
            v = float(m.get("value"))
        except (TypeError, ValueError):
            F.append(_f("tiền", f"khoản {mid}: thiếu số (value)", f"money.{mid}"))
            continue
        if not str(m.get("calc") or "").strip():
            F.append(_f("tiền", f"khoản {mid} «{str(m.get('what'))[:50]}»: chưa có phép tính (calc) — mọi con số bấm máy ghi vào dàn",
                        f"money.{mid}"))
        else:
            try:
                got = calc(str(m["calc"]), env)
                if abs(got - v) > max(1.0, abs(v) * 1e-9):
                    F.append(_f("tiền", f"khoản {mid} «{str(m.get('what'))[:50]}»: {m['calc']} = {got:,.0f}, dàn ghi {v:,.0f}", f"money.{mid}"))
            except (ValueError, SyntaxError, ZeroDivisionError, TypeError) as e:
                F.append(_f("tiền", f"khoản {mid}: phép tính «{m.get('calc')}» lỗi ({e})", f"money.{mid}"))
        if mid:
            env[mid] = v
    return F


# ---------------- dấu dàn ----------------
def _norm(s) -> str:
    return re.sub(r"[\s_\-]+", " ", nfc(str(s or "")).lower()).strip()


def signature(O: dict, recent: list[dict], n: int = 3) -> list[dict]:
    """recent: data/write/outlines.json → items (mới nhất cuối). Trùng một trong 4 dấu với 3 truyện gần nhất = lỗi chặn."""
    F = []
    sig = O.get("signature") or {}
    for k in SIGNATURE_KEYS:
        if not _norm(sig.get(k)):
            F.append(_f("dấu_dàn", f"thiếu {SIGNATURE_LABEL[k]} (signature.{k})", "signature"))
    for r in recent[-n:]:
        rs = r.get("signature") or {}
        for k in SIGNATURE_KEYS:
            if _norm(sig.get(k)) and _norm(sig.get(k)) == _norm(rs.get(k)):
                F.append(_f("dấu_dàn", f"{SIGNATURE_LABEL[k]} «{sig.get(k)}» trùng truyện {r.get('story')} — đổi (RULES 2.1)", "signature"))
    return F


# ---------------- câu trend ----------------
def _plain(s) -> str:
    """So câu trend: bỏ dấu câu, gộp khoảng trắng, chữ thường."""
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", nfc(str(s or "")).lower())).strip()


def trend_entry(trends: list[dict], phrase: str) -> dict | None:
    p = _plain(phrase)
    return next((t for t in trends if _plain(t.get("phrase")) == p), None)


def trend_fit(t: dict, person: dict, today: date) -> str:
    """'' = hợp; khác = lý do không hợp (hết hạn, sai tuổi / giới / vai)."""
    exp = _date(t.get("expires"))
    if exp is None or exp < today:
        return f"câu trend «{t.get('phrase')}» hết hạn ({t.get('expires')})"
    fits = t.get("fits") or {}
    try:
        age = int(person.get("age"))
    except (TypeError, ValueError):
        age = None
    lo, hi = (fits.get("age") or [0, 200])[:2]
    if age is not None and not int(lo) <= age <= int(hi):
        return f"câu trend «{t.get('phrase')}» hợp tuổi {lo}–{hi}, người nói {age} tuổi"
    if fits.get("gender") and person.get("gender") and person["gender"] not in fits["gender"]:
        return f"câu trend «{t.get('phrase')}» hợp giới {fits['gender']}, người nói {person['gender']}"
    roles = [_norm(r) for r in fits.get("roles") or []]
    if roles:
        me = _norm(f"{person.get('role_vn', '')} {person.get('role_short', '')} {person.get('job', '')}")
        if not any(r in me for r in roles):
            return f"câu trend «{t.get('phrase')}» hợp vai {fits['roles']}, người nói là {person.get('role_vn') or person.get('job')}"
    return ""


def trends_in_outline(O: dict, trends: list[dict], today: date) -> list[dict]:
    F = []
    P = {str(p.get("id")): p for p in O.get("persons") or []}
    S = {int(s.get("n") or 0): s for s in O.get("scenes") or []}
    for x in O.get("trends") or []:
        t = trend_entry(trends, x.get("phrase"))
        if t is None:
            F.append(_f("trend", f"câu trend «{x.get('phrase')}» không có trong config/trends.yaml", "trends"))
            continue
        who = P.get(str(x.get("speaker")))
        if who is None:
            F.append(_f("trend", f"câu trend «{x.get('phrase')}»: người nói '{x.get('speaker')}' không có", "trends"))
            continue
        why = trend_fit(t, who, today)
        if why:
            F.append(_f("trend", why, "trends"))
        n = int(x.get("scene") or 0)
        if n and n in S and str(x.get("speaker")) not in {str(p) for p in S[n].get("present") or []}:
            F.append(_f("trend", f"câu trend «{x.get('phrase')}»: {x.get('speaker')} không có mặt ở cảnh {n}", "trends"))
    return F


def trends_in_script(lines: list[tuple[int, str]], bible: dict, trends: list[dict], today: date) -> list[dict]:
    """Kịch bản: câu trend (trong config/trends.yaml) nói bởi người không hợp / đã hết hạn → lỗi chặn theo dòng."""
    chars = {c["key"]: c for c in (bible or {}).get("characters") or []}
    narr_key = str(((bible or {}).get("family") or {}).get("goc_nhin") or "").split(":")[-1]
    out = []
    for n, l in lines:
        m = re.match(r"^\[(DẪN|NAM|NỮ)(?::([^|\]@]+))?[^\]]*\]\s*(.*)$", l)
        if not m:
            continue
        low = f" {_plain(m[3])} "
        for t in trends:
            if _plain(t.get("phrase")) and f" {_plain(t.get('phrase'))} " in low:
                who = chars.get((m[2] or "").strip()) if m[1] != "DẪN" else chars.get(narr_key)
                why = trend_fit(t, {**(who or {}), "role_vn": (who or {}).get("role", "")}, today) if who else ""
                if why:
                    out.append({"check": "trend", "severity": "chặn", "msg": why, "line": n, "quote": m[3][:80]})
    return out


# ---------------- gom ----------------
def code_checks(O: dict, *, recent: list[dict], trends: list[dict], today: date | None = None) -> list[dict]:
    """Mọi kiểm code của dàn trừ gia phả / xưng hô (cần tên đã bốc — titi/write/outline.family_checks)."""
    today = today or _date(O.get("today")) or date.today()
    return (structure(O) + ages(O) + timeline(O) + knowledge(O) + money(O) + signature(O, recent)
            + trends_in_outline(O, trends, today))
