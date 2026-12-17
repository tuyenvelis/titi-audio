"""Dùng chung cho titi/adapt: đường dẫn, cấu hình config/adapt.yaml, gọi LLM có cache + sổ lượt gọi, băm, mẫu prompt."""
from __future__ import annotations

import hashlib
import json
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path

from ..config import Config
from ..util import ROOT, TitiError, log, nfc, read_json, read_yaml, write_json, write_text

HAN = re.compile(r"[㐀-䶿一-鿿豈-﫿]")
ZH_PUNCT = re.compile(r"[，。！？、；：“”‘’（）《》【】…—·「」『』,.!?;:\"'()\s]")
STAGES = ["G0", "G1", "G2"]


@lru_cache(maxsize=1)
def acfg() -> dict:
    return read_yaml(ROOT / "config" / "adapt.yaml")


@lru_cache(maxsize=1)
def vn_context() -> dict:
    return read_yaml(ROOT / "config" / "vn_context.yaml")


@lru_cache(maxsize=1)
def names_cfg() -> dict:
    return read_yaml(ROOT / "config" / "names.yaml")


def han_count(s: str) -> int:
    return len(HAN.findall(s or ""))


def file_sha(p: Path) -> str:
    """Mã băm cả file (sha1 hex đầy đủ) — dùng cho verdict.script_sha (titi/content_gate.py so cùng cách)."""
    p = Path(p)
    return hashlib.sha1(p.read_bytes()).hexdigest() if p.exists() else ""


def text_sha(s: str) -> str:
    return hashlib.sha1(s.encode("utf-8")).hexdigest()


def tpl(name: str, **kv) -> str:
    t = (ROOT / "prompts" / f"{name}.md").read_text(encoding="utf-8")
    for k, v in kv.items():
        t = t.replace("{{" + k + "}}", v if isinstance(v, str) else json.dumps(v, ensure_ascii=False))
    left = re.findall(r"\{\{[A-Z_]+\}\}", t)
    if left:
        raise TitiError(f"prompt {name}: chưa điền {left}")
    return t


_RUN_CALLS: dict[str, int] = {}     # lượt gọi THẬT trong LẦN CHẠY này (tiến trình), theo bước — trần ở adapt.yaml → budget
_RUN_EXTRA: dict[str, int] = {}


def run_cap(group: str) -> int:
    """Trần lượt gọi của một bước trong lần chạy này: số (hook, seo) hoặc {base, per_pass} (adapt: + per_pass × số lượt dịch)."""
    B = (acfg().get("budget") or {}).get(group)
    if isinstance(B, dict):
        return int(B.get("base", 0)) + _RUN_EXTRA.get(group, 0)
    return int(B or 0)


class Ctx:
    """Một lần chạy adapt cho một truyện: thư mục adapt/, chế độ practice, sổ lượt gọi. group = bước tính trần lượt gọi
    (adapt | hook | seo)."""

    def __init__(self, cfg: Config, st, practice: bool = False, group: str = "adapt"):
        self.cfg, self.st, self.practice, self.group = cfg, st, practice, group
        self.dir = st.p("adapt")
        self.dir.mkdir(parents=True, exist_ok=True)
        (self.dir / "cache").mkdir(exist_ok=True)
        self._lock = threading.Lock()
        self.t0 = time.time()

    def p(self, *parts: str) -> Path:
        return self.dir.joinpath(*parts)

    def read(self, name: str, default=None):
        return read_json(self.p(name), default=default if default is not None else {})

    def write(self, name: str, data) -> None:
        write_json(self.p(name), data)

    def substep(self, name: str, t0: float, note: str = "") -> None:
        """Thời gian đồng hồ của một bước con → adapt/steps.jsonl (report.md in bảng, so với truyện mốc)."""
        with self._lock, open(self.p("steps.jsonl"), "a", encoding="utf-8") as fh:
            fh.write(json.dumps({"step": name, "s": round(time.time() - t0, 1), "at": time.strftime("%H:%M:%S"), "t": round(time.time(), 1), "sub": True,
                                 **({"note": note} if note else {})}, ensure_ascii=False) + "\n")

    def model(self, role: str) -> str:
        m = (acfg().get("models") or {}).get(role) or ""
        if not m and role == "check":
            m = self.cfg.pipeline["llm"].get("model_check") or ""
        return m or self.cfg.pipeline["llm"].get("model") or ""

    # ---- LLM ----
    def llm(self, prompt: str, *, role: str, step: str, system: str = "", as_json: bool = False, validate=None,
            tries: int = 2, model: str | None = None):
        """Gọi LLM (cache theo băm prompt + model). Ghi mỗi lượt gọi thật vào adapt/calls.jsonl (bước, model, giây)."""
        from .. import llm as L
        model = model or self.model(role)        # model riêng (vd. lượt chấm rẻ của docs/TITLE.md) hoặc theo vai
        key = text_sha(f"{model}\x00{system}\x00{prompt}")[:24]
        cf = self.p("cache", f"{key}.txt")
        last = ""
        for attempt in range(tries + 1):
            if cf.exists() and attempt == 0:
                txt = cf.read_text(encoding="utf-8")
                cached = True
                log(f"  · {step}: dùng cache")
            else:
                cap = run_cap(self.group)
                with self._lock:
                    used = _RUN_CALLS.get(self.group, 0)
                    if cap and used >= cap:
                        raise TitiError(f"[{step}] chạm trần {cap} lượt gọi của bước «{self.group}» trong lần chạy này "
                                        f"(config/adapt.yaml → budget.{self.group}) — dừng")
                    _RUN_CALLS[self.group] = used + 1
                t0 = time.time()
                p = prompt if attempt == 0 else prompt + f"\n\nLẦN TRƯỚC LỖI: {last}. Làm lại, đúng định dạng yêu cầu."
                log(f"  · {step}: gọi {model or 'model mặc định'} ({len(p):,} ký tự vào)…")
                txt = _complete(self.cfg, p, system, model)
                log(f"    ✓ {step}: {time.time() - t0:.0f}s")
                cached = False
                with self._lock:
                    with open(self.p("calls.jsonl"), "a", encoding="utf-8") as fh:
                        fh.write(json.dumps({"step": step, "role": role, "model": model, "s": round(time.time() - t0, 1),
                                             "in": len(p), "out": len(txt), "at": time.strftime("%H:%M:%S")},
                                            ensure_ascii=False) + "\n")
            if not as_json:
                try:
                    if validate:
                        validate(txt)
                    write_text(cf, txt)
                    return txt
                except (ValueError, AssertionError, KeyError, TypeError) as e:
                    last = str(e)[:300]
                    log(f"  [{step}] kết quả chưa hợp lệ ({last}), gọi lại")
                    continue
            try:
                data = L.extract_json(txt)
                if validate:
                    validate(data)
                write_text(cf, txt)
                return data
            except (ValueError, AssertionError, KeyError, TypeError) as e:
                last = str(e)[:300]
                if cached:
                    cf.unlink(missing_ok=True)
                log(f"  [{step}] JSON chưa hợp lệ ({last}), gọi lại")
        raise TitiError(f"[{step}] LLM không trả kết quả hợp lệ sau {tries + 1} lần: {last}")

    def set_passes(self, n: int, scenes: int = 0, rounds: int = 0) -> None:
        """Trần bước = base + per_pass × số lượt dịch (+ per_scene × số cảnh viết lại / lượt viết cảnh) (+ per_outline_round × số
        vòng sửa / dựng lại dàn của luồng sáng tác)."""
        B = (acfg().get("budget") or {}).get(self.group)
        if isinstance(B, dict):
            _RUN_EXTRA[self.group] = (int(B.get("per_pass", 0)) * int(n) + int(B.get("per_scene", 0)) * int(scenes)
                                      + int(B.get("per_outline_round", 0)) * int(rounds))

    def calls(self) -> list[dict]:
        f = self.p("calls.jsonl")
        if not f.exists():
            return []
        return [json.loads(x) for x in f.read_text(encoding="utf-8").splitlines() if x.strip()]

    def pmap(self, fn, items: list) -> list:
        n = int(acfg().get("parallel", 4) or 1)
        if n <= 1 or len(items) <= 1:
            return [fn(x) for x in items]
        with ThreadPoolExecutor(max_workers=n) as ex:
            return list(ex.map(fn, items))


def _complete(cfg: Config, prompt: str, system: str, model: str) -> str:
    from .. import llm as L
    if cfg.pipeline["llm"]["provider"] == "claude_code":
        return L._claude_code(cfg, prompt, system, model=model)
    return L.complete(cfg, prompt, system=system)


def quote_in(quote: str, text: str) -> bool:
    """Trích dẫn có đúng nguyên văn trong text không (bỏ qua khác biệt khoảng trắng / dấu câu đầu cuối, NFC)."""
    q = re.sub(r"\s+", " ", nfc(str(quote or ""))).strip(" .,!?…\"'“”")
    if len(q) < 2:
        return False
    t = re.sub(r"\s+", " ", nfc(text))
    return q in t or q.lower() in t.lower()


def stage_ge(a: str | None, b: str) -> bool:
    return a in STAGES and STAGES.index(a) >= STAGES.index(b)


def nice_round(v: float, sig: int = 2) -> int:
    """Làm tròn còn `sig` chữ số có nghĩa (tiền Việt nói cho tự nhiên: 82.500.000 → 82.000.000 khi sig=2)."""
    if v <= 0:
        return 0
    import math
    d = int(math.floor(math.log10(v))) - sig + 1
    q = 10 ** max(d, 0)
    return int(round(v / q) * q)


def clip(s: str, n: int) -> str:
    s = str(s or "")
    return s if len(s) <= n else s[: n - 1] + "…"


# ---------------- số tiền Trung + tra bảng (chuyển từ srcmap/ledger cũ — legacy/titi_adapt) ----------------
_ZH_NUM = {"零": 0, "一": 1, "二": 2, "两": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}


def zh_amount(s: str) -> int | None:
    """'66万' → 660000, '20万' → 200000, '3000块' → 3000, '1.5亿' → 150000000, '八千' → 8000. Không đọc được → None."""
    s = nfc(s or "")
    m = re.search(r"(\d+(?:\.\d+)?)\s*(亿|万|千|百)?", s)
    if m:
        v = float(m[1])
        mult = {"亿": 10 ** 8, "万": 10 ** 4, "千": 10 ** 3, "百": 100}.get(m[2] or "", 1)
        if m[2] == "万" and "千万" in s:
            mult = 10 ** 7
        return int(round(v * mult))
    m = re.search(r"([零一二两三四五六七八九十百千]+)(亿|万)?", s)
    if not m:
        return None
    total, cur = 0, 0
    for ch in m[1]:
        if ch in _ZH_NUM:
            cur = _ZH_NUM[ch]
        elif ch in "十百千":
            total += (cur or 1) * {"十": 10, "百": 100, "千": 1000}[ch]
            cur = 0
    total += cur
    mult = {"亿": 10 ** 8, "万": 10 ** 4}.get(m[2] or "", 1)
    return total * mult if total else None


MONEY_RE = re.compile(r"(?:\d+(?:\.\d+)?|[零一二两三四五六七八九十百千]+)\s*(?:亿|万|千)*\s*(?:块钱|块|元|万|亿)")


_NUMZ = r"\d+(?:\.\d+)?(?:万\d?|千)?|[零一二三四五六七八九十百千万]+"
_METAL = r"白银|银子|银两|黄金|金子|银|金"
ANCIENT_RE = re.compile(rf"(?P<a>{_NUMZ})\s*两\s*(?P<ma>{_METAL})?|(?P<mb>白银|银子|黄金|金子)\s*(?P<b>{_NUMZ})\s*两?"
                        rf"|(?P<c>{_NUMZ})\s*(?P<mc>黄金|金子|白银|银子)|(?P<d>{_NUMZ})\s*锭\s*(?P<md>金|银)?")


def _zh_num(s: str) -> int | None:
    """'1万2' → 12000, '百' → 100, '万' → 10000, '一万二千' → 12000, '12' → 12."""
    s = s.strip()
    m = re.fullmatch(r"(\d+(?:\.\d+)?)(万|千)?(\d)?", s)
    if m:
        v = float(m[1]) * {"万": 10 ** 4, "千": 10 ** 3}.get(m[2] or "", 1)
        if m[2] == "万" and m[3]:
            v += int(m[3]) * 1000
        return int(round(v))
    total, sec, cur = 0, 0, 0
    for ch in s:
        if ch in _ZH_NUM:
            cur = _ZH_NUM[ch]
        elif ch in "十百千":
            sec += (cur or 1) * {"十": 10, "百": 100, "千": 1000}[ch]
            cur = 0
        elif ch == "万":
            total += (sec + cur or 1) * 10 ** 4
            sec, cur = 0, 0
    v = total + sec + cur
    return v or None


def asr_tael(s: str) -> int | None:
    """Phụ đề tự động chép "X百两 / X十两 / X万两" (两 = lạng, cũng đọc như "hai") thành chữ số có số 2 thừa ngay trước kim loại:
    "一百两白银" → "120白银", "五百两" → "520", "六百两" → "620", "五十两" → "52", "一万两黄金" → "1万2黄金". Chỉ áp cho chữ số
    Ả Rập đứng SÁT kim loại (không có 两). p002: 120 + 520 bạc nhận trong một ngày = "620" (100 + 500 = 600, không phải 640), và
    "1万2黄金" = "黄金万两" cùng một khoản → đọc là lạng. Không phải mẫu đó → None."""
    m = re.fullmatch(r"(\d+)万2", s)
    if m:
        return int(m[1]) * 10 ** 4
    if re.fullmatch(r"[1-9]20", s):
        return int(s[0]) * 100
    if re.fullmatch(r"[1-9]2", s):
        return int(s[0]) * 10
    return None


def ancient_amounts(zh: str) -> list[tuple[str, int, str]]:
    """Tiền thời cổ trong một câu nguồn: 两 bạc / 黄金 / 锭 → [(cụm, số lượng (lạng), "bạc"|"vàng")]. "一两句" (một hai câu) không
    tính: 两 không kèm kim loại phải đứng cuối cụm (dấu câu / hết câu)."""
    out = []
    for m in ANCIENT_RE.finditer(zh):
        if m["a"] is not None:
            nxt = zh[m.end():m.end() + 1]
            if not m["ma"] and nxt and not re.match(r"[，。！？、；：”\"'\s…]", nxt):
                continue
            n, metal, unit = _zh_num(m["a"]), m["ma"] or "银", 1
        elif m["mb"] is not None:
            n, metal, unit = _zh_num(m["b"]), m["mb"], 1
        elif m["c"] is not None:
            n, metal, unit = asr_tael(m["c"]) or _zh_num(m["c"]), m["mc"], 1
        else:
            n, metal, unit = _zh_num(m["d"]), m["md"] or "银", int((vn_context().get("money") or {}).get("ingot_taels", 50))
        if n:
            out.append((m.group(0), n * unit, "vàng" if "金" in metal else "bạc"))
    return out


def ancient_cny(zh: str) -> int | None:
    """Cụm tiền thời cổ → số tệ tương đương (sức mua; `vn_context.yaml → money.ancient_cny_per_tael`). Không phải → None."""
    a = ancient_amounts(zh)
    if not a:
        return None
    rate = (vn_context().get("money") or {}).get("ancient_cny_per_tael") or {"bạc": 1000, "vàng": 10000}
    return int(sum(n * float(rate.get(k, 1000)) for _, n, k in a))


def money_cny(zh: str) -> int | None:
    return ancient_cny(zh) or zh_amount(zh)


def money_candidates(sents: list[dict]) -> list[dict]:
    """Ứng viên số tiền trong nguồn (code dò; bước bảng Việt hóa xác nhận khoản nào là tiền và là gì). Gồm cả tiền thời cổ
    (两 bạc / 黄金 / 锭, kind "bạc"/"vàng") — quy ra tệ theo sức mua, rồi ra ĐỒNG như mọi khoản khác (một đơn vị cho cả truyện)."""
    out = []
    for s in sents:
        for m in MONEY_RE.finditer(s["zh"]):
            v = zh_amount(m.group(0))
            if v and v >= 10:
                out.append({"line": s["n"], "zh": m.group(0), "cny": v})
        for zh, _, kind in ancient_amounts(s["zh"]):
            v = ancient_cny(zh)
            if v:
                out.append({"line": s["n"], "zh": zh, "cny": v, "ancient": kind})
    return out


def ent_keys(loc: dict) -> dict[str, str]:
    """id thực thể nguồn (E3) → key/tên Việt trong bảng Việt hóa."""
    out = {p["entity"]: p["key"] for p in loc["persons"]}
    for c in loc.get("companies") or []:
        out[c["entity"]] = c["vn"]
    for p in loc.get("places") or []:
        out[p["entity"]] = p["vn"]
    for o in loc.get("orgs") or []:
        out.setdefault(o["entity"], o["vn"])
    return out


SPEECH = ("[DẪN]", "[NAM", "[NỮ")


def speech_text(line: str) -> str:
    """Lời của một dòng (bỏ tag đầu dòng và dấu phủ ⟦n⟧)."""
    t = re.sub(r"^\[[^\]]*\]\s*", "", line)
    return re.sub(r"\s*⟦[^⟧]*⟧\s*", " ", t).strip()


def bench_thresholds() -> dict:
    """Ngưỡng phong cách đo từ video thắng (data/style/benchmark.json → thresholds). Không có file → {}."""
    try:
        from ..util import read_json as _rj
        return (_rj(ROOT / "data" / "style" / "benchmark.json", default={}) or {}).get("thresholds") or {}
    except Exception:  # noqa: BLE001
        return {}
