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


class Ctx:
    """Một lần chạy adapt cho một truyện: thư mục adapt/, chế độ practice, sổ lượt gọi."""

    def __init__(self, cfg: Config, st, practice: bool = False):
        self.cfg, self.st, self.practice = cfg, st, practice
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

    def model(self, role: str) -> str:
        m = (acfg().get("models") or {}).get(role) or ""
        if not m and role == "check":
            m = self.cfg.pipeline["llm"].get("model_check") or ""
        return m or self.cfg.pipeline["llm"].get("model") or ""

    # ---- LLM ----
    def llm(self, prompt: str, *, role: str, step: str, system: str = "", as_json: bool = False, validate=None,
            tries: int = 2):
        """Gọi LLM (cache theo băm prompt + model). Ghi mỗi lượt gọi thật vào adapt/calls.jsonl (bước, model, giây)."""
        from .. import llm as L
        model = self.model(role)
        key = text_sha(f"{model}\x00{system}\x00{prompt}")[:24]
        cf = self.p("cache", f"{key}.txt")
        last = ""
        for attempt in range(tries + 1):
            if cf.exists() and attempt == 0:
                txt = cf.read_text(encoding="utf-8")
                cached = True
                log(f"  · {step}: dùng cache")
            else:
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


def write_md(p: Path, s: str) -> None:
    write_text(p, s)


def clip(s: str, n: int) -> str:
    s = str(s or "")
    return s if len(s) <= n else s[: n - 1] + "…"
