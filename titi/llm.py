"""Gọi LLM. Mặc định: Claude Code (`claude -p`, dùng gói Claude đã đăng nhập, không cần API key).
Dự phòng: Anthropic Messages API hoặc API kiểu OpenAI (LLM chạy trên máy: vLLM, Ollama, LM Studio).

Chỉ dùng thư viện chuẩn. Provider API (dự phòng): key lấy từ biến môi trường hoặc file .env ở gốc repo (đã gitignore),
không bao giờ ghi ra file. Hết hạn mức gói Claude → LLMQuotaError (remake đã lưu tiến độ, chạy lại sau là đi tiếp).
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

from .config import Config
from .util import ROOT, TitiError, env_value, log


# thư mục làm việc của `claude -p`: cạnh repo (D:\TI TI AUDIO\.titi-llm) — ngoài repo để không nạp CLAUDE.md, vẫn trong thư mục
# Ti Ti Audio (chủ kênh 27/12/2026: không ghi ra C:\...\Temp)
LLM_CWD = Path(__file__).resolve().parents[2] / ".titi-llm"

def _env(name: str) -> str:
    return env_value(name)


def retry_wait(attempt: int, retry_after: str | None, cap: float = 120.0) -> float:
    """Thời gian chờ trước lần thử lại: tôn trọng header retry-after (giây), không thì 5 → 10 → 20 → 40 → 80 → 120 s."""
    if retry_after:
        try:
            return min(cap, max(1.0, float(retry_after)))
        except ValueError:
            pass
    return min(cap, 5.0 * 2 ** attempt)


def _post(url: str, body: dict, headers: dict, timeout: int = 600, tries: int = 6) -> dict:
    """POST JSON; 429/5xx/529/overloaded → chờ (retry-after hoặc tăng dần) tối đa `tries` lần (~2 phút/lần)."""
    req = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"), headers={"content-type": "application/json", **headers})
    for attempt in range(tries + 1):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            msg = e.read().decode("utf-8", "replace")[:500]
            busy = e.code in (429, 500, 502, 503, 504, 529) or "overloaded" in msg.lower()
            if busy and attempt < tries:
                wait = retry_wait(attempt, e.headers.get("retry-after") if e.headers else None)
                log(f"  LLM bận ({e.code}), thử lại sau {wait:.0f}s ({attempt + 1}/{tries})")
                time.sleep(wait)
                continue
            if busy:
                raise LLMQuotaError(f"LLM vẫn bận sau {tries} lần thử ({e.code}): {msg[:200]}", "vài phút nữa") from None
            raise TitiError(f"LLM lỗi {e.code}: {msg}") from None
        except urllib.error.URLError as e:
            if attempt < tries:
                time.sleep(retry_wait(attempt, None, 30))
                continue
            raise TitiError(f"Không kết nối được LLM: {e}") from None
    raise TitiError("LLM không trả lời")


# ---------------- Claude Code (`claude -p`) ----------------
class LLMQuotaError(TitiError):
    """Hết hạn mức gói Claude (hoặc lỗi tạm thời kéo dài): dừng sạch, tiến độ đã lưu, chạy lại sau."""

    def __init__(self, msg: str, reset_at: str = ""):
        super().__init__(msg)
        self.reset_at = reset_at


CC_SYSTEM = ("Bạn là biên kịch truyện audio tiếng Việt. Chỉ trả lời bằng văn bản theo đúng yêu cầu trong tin nhắn; "
             "không dùng công cụ, không hỏi lại, không giải thích thêm.")
_QUOTA = re.compile(r"usage limit|limit reached|hit your (?:usage |session |weekly )?limit|out of (?:extra )?usage|"
                    r"rate[_ ]limit|quota|credit balance is too low", re.I)
_TRANSIENT = re.compile(r"overloaded|api error: ?5\d\d|internal server error|timed? ?out|connection (?:error|reset)|"
                        r"\b(?:500|502|503|504|529)\b", re.I)
_LOGIN = re.compile(r"not logged in|please run /login|invalid api key|oauth token (?:has )?expired|authentication", re.I)


def claude_bin(cfg: Config) -> str | None:
    """llm.claude_bin (nếu khai) → lệnh `claude` trên PATH (Claude Code CLI bản độc lập).
    Không dùng bản đi kèm app Claude Desktop (đường dẫn đổi theo phiên bản, đăng nhập riêng)."""
    b = (cfg.pipeline["llm"].get("claude_bin") or "").strip()
    if b:
        return b if Path(b).exists() else shutil.which(b)
    return shutil.which("claude")


def quota_reset(text: str) -> str:
    """Giờ hết hạn mức nếu thông báo có ("…|1764412800" hoặc "resets 3pm …")."""
    m = re.search(r"\|(\d{10})\b", text)
    if m:
        return datetime.fromtimestamp(int(m.group(1))).strftime("%H:%M %d/%m")
    m = re.search(r"resets? (?:at )?([^.\n·|]{1,40})", text, re.I)
    return m.group(1).strip() if m else ""


def classify_cc(res: dict | None, stdout: str, stderr: str) -> tuple[str, str]:
    """Kết quả `claude -p --output-format json` → (loại, nội dung). loại: ok | quota | transient | login | error."""
    if res is None:
        blob = (stdout + "\n" + stderr).strip()
        for kind, rx in (("login", _LOGIN), ("quota", _QUOTA), ("transient", _TRANSIENT)):
            if rx.search(blob):
                return kind, blob[-500:]
        return "error", blob[-500:] or "claude không trả gì"
    text = str(res.get("result") or "")
    status = res.get("api_error_status")
    if not res.get("is_error") and res.get("terminal_reason") not in ("api_error",):
        return "ok", text
    if _LOGIN.search(text):
        return "login", text
    if status == 429 or _QUOTA.search(text):
        return "quota", text
    if status in (500, 502, 503, 504, 529) or _TRANSIENT.search(text):
        return "transient", text
    return "error", text or json.dumps(res, ensure_ascii=False)[:500]


class _Transient(TitiError):
    """Quá hạn / lỗi tạm thời sau khi đã thử lại hết với một model → đổi model dự phòng."""


def fallback_chain(cfg: Config, model: str) -> list[str]:
    """Model chính → các model dự phòng (llm.fallback: {opus: [sonnet], sonnet: [haiku], …}), không lặp."""
    L = cfg.pipeline["llm"]
    m = str(model or L.get("model") or "")
    out = [m]
    for x in (L.get("fallback") or {}).get(m, []) or []:
        if x not in out:
            out.append(x)
    return out


def _run_stream(cmd: list[str], data: bytes, cwd: Path, stall_s: float, label: str = "") -> tuple[str, str, bool]:
    """Chạy `claude -p … --output-format stream-json --include-partial-messages`, KHÔNG có thời hạn tổng (chủ kênh 27/12/2026:
    "gỡ giới hạn thời gian, chỉ soát kẹt"): model còn đẩy dữ liệu (chữ / suy nghĩ / trạng thái) là còn chạy; đứng im quá
    `stall_s` giây mới là kẹt → dừng tiến trình. Cứ 2 phút in một dòng tiến độ. → (stdout, stderr, kẹt?)."""
    import queue
    import threading
    pr = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=cwd)
    q: queue.Queue = queue.Queue()
    err: list[bytes] = []
    threading.Thread(target=lambda: [q.put(x) for x in iter(pr.stdout.readline, b"")] + [q.put(None)], daemon=True).start()
    threading.Thread(target=lambda: err.append(pr.stderr.read()), daemon=True).start()
    try:
        pr.stdin.write(data)
        pr.stdin.close()
    except OSError:
        pass
    lines: list[str] = []
    t0 = last = shown = time.time()
    chars = think = 0
    while True:
        try:
            x = q.get(timeout=5)
        except queue.Empty:
            x = b""
        now = time.time()
        if x is None:
            break
        if x:
            last = now
            line = x.decode("utf-8", "replace")
            lines.append(line)
            d = _jl(line)
            if d and d.get("type") == "stream_event":
                dl = (d.get("event") or {}).get("delta") or {}
                chars += len(dl.get("text") or dl.get("thinking") or "")
            elif d and d.get("subtype") == "thinking_tokens":   # opus suy nghĩ: chưa ra chữ nhưng ~1 giây một tín hiệu
                think += 1
        elif now - last > stall_s:
            subprocess.run(["taskkill", "/PID", str(pr.pid), "/T", "/F"], capture_output=True) if os.name == "nt" else pr.kill()
            pr.wait()
            for f in (pr.stdout, pr.stderr):
                try:
                    f.close()
                except OSError:
                    pass
            return "".join(lines), b"".join(err).decode("utf-8", "replace"), True
        if now - shown >= 120:
            shown = now
            log(f"    … {label or 'model'} " + (f"đang viết · {chars:,} ký tự" if chars else f"đang suy nghĩ ({think} tín hiệu)")
                + f" · {now - t0:.0f}s")
    pr.wait()
    return "".join(lines), b"".join(err).decode("utf-8", "replace"), False


def _stream_result(out: str) -> dict | None:
    return next((d for d in (_jl(x) for x in reversed(out.splitlines())) if d and d.get("type") == "result"), None)


def _cc_once(cfg: Config, cmd: list[str], prompt: str, cwd: Path, stall_s: float, label: str = "") -> tuple[str, str]:
    out, err, stalled = _run_stream(cmd, prompt.encode("utf-8"), cwd, stall_s, label)
    if stalled:
        return "transient", f"kẹt: không có dữ liệu mới {stall_s:.0f}s"
    res = _stream_result(out)
    kind, text = classify_cc(res, "" if res else out, err)
    if kind == "ok" and res and res.get("stop_reason") == "max_tokens":
        log("  ⚠ Claude dừng vì chạm giới hạn độ dài; nội dung có thể thiếu")
    return kind, text


def wait_quota(cfg: Config, text: str, waited_s: float) -> float:
    """Hết hạn mức: tự chờ tới giờ có lại (nếu thông báo có giờ) hoặc theo nhịp llm.quota_poll_s, tối đa llm.quota_wait_max_h.
    Trả số giây đã chờ thêm; vượt trần → LLMQuotaError (tiến độ đã lưu theo cache từng bước, chạy lại sẽ đi tiếp)."""
    L = cfg.pipeline["llm"]
    cap = float(L.get("quota_wait_max_h", 6)) * 3600
    when = quota_reset(text)
    if not L.get("quota_wait", True) or waited_s >= cap:
        raise LLMQuotaError(f"Hết hạn mức Claude: {text[:200]}", when)
    m = re.search(r"\|(\d{10})\b", text)
    wait = (int(m.group(1)) - time.time() + 60) if m else float(L.get("quota_poll_s", 600))
    wait = max(60.0, min(wait, cap - waited_s))
    from . import resilience
    resilience.note("chờ hạn mức", f"hết hạn mức Claude{' (có lại ' + when + ')' if when else ''} — tự chờ {wait / 60:.0f} phút rồi chạy tiếp")
    time.sleep(wait)
    return wait


def _claude_code(cfg: Config, prompt: str, system: str, *, model: str = "",
                 tries: int | None = None) -> str:
    """`claude -p`, TẮT mọi công cụ (--tools ""), cwd ngoài repo. Tự xử lý lỗi, không dừng chờ người:
    KHÔNG có thời hạn tổng — chỉ soát kẹt (llm.stall_s giây không có dữ liệu mới); kẹt / lỗi tạm thời → thử lại, chờ tăng dần;
    vẫn lỗi → model dự phòng
    (llm.fallback); hết hạn mức → tự chờ rồi gọi lại. In tiến độ ngay (model, giây)."""
    L = cfg.pipeline["llm"]
    exe = claude_bin(cfg)
    if not exe:
        raise TitiError("Không tìm thấy lệnh `claude` (Claude Code). Cài Claude Code hoặc đặt llm.claude_bin — xem README.")
    cwd = LLM_CWD                                    # ngoài repo: không nạp CLAUDE.md, không đụng file dự án
    cwd.mkdir(exist_ok=True)
    tries = int(L.get("retries", 3)) if tries is None else tries
    stall = float(L.get("stall_s", 300))
    waited = 0.0
    last = ""
    chain = fallback_chain(cfg, model)
    for mi, m in enumerate(chain):
        cmd = [exe, "-p", "--output-format", "stream-json", "--verbose", "--include-partial-messages", "--tools", "", "--strict-mcp-config", "--disable-slash-commands",
               "--no-session-persistence", "--system-prompt", system or CC_SYSTEM] + (["--model", m] if m else [])
        attempt = 0
        while attempt <= tries:
            t0 = time.time()
            kind, text = _cc_once(cfg, cmd, prompt, cwd, stall, m)
            dt = time.time() - t0
            if kind == "ok":
                if attempt or mi:
                    log(f"    ✓ {m or 'model mặc định'} trả lời sau {dt:.0f}s" + (f" (lần thử {attempt + 1})" if attempt else ""))
                return text
            if kind == "login":
                raise TitiError(f"Claude Code chưa đăng nhập ({text[:120]}). Mở terminal, chạy `\"{exe}\"` rồi gõ /login — xem README.")
            if kind == "quota":
                waited += wait_quota(cfg, text, waited)
                continue   # gọi lại đúng lượt này, không tính là một lần thử
            last = text
            attempt += 1
            if attempt > tries:
                break
            wait = min(float(L.get("backoff_max_s", 120)), float(L.get("backoff_s", 10)) * 2 ** (attempt - 1))
            log(f"    ⟳ {m or 'model'} {'lỗi tạm thời' if kind == 'transient' else 'lỗi'} ({text[:80]}) sau {dt:.0f}s — "
                f"thử lại sau {wait:.0f}s ({attempt}/{tries})")
            time.sleep(wait)
        if mi + 1 < len(chain):
            from . import resilience
            resilience.note("đổi model", f"{m} lỗi sau {tries + 1} lần ({last[:80]}) → dùng {chain[mi + 1]}")
    raise LLMQuotaError(f"Claude lỗi kéo dài ({', '.join(x or 'mặc định' for x in chain)}): {last[:200]}", "vài phút nữa")


def see(cfg: Config, prompt: str, images: list, *, model: str = "sonnet") -> str:
    """Hỏi Claude về ẢNH: gửi thẳng ảnh (base64, stream-json) cho `claude -p`, vẫn TẮT mọi công cụ. Chỉ provider claude_code."""
    import base64
    exe = claude_bin(cfg)
    if not exe:
        raise TitiError("Không tìm thấy lệnh `claude` (Claude Code) để đọc ảnh")
    content = [{"type": "image", "source": {"type": "base64", "media_type": "image/png",
                                            "data": base64.b64encode(Path(p).read_bytes()).decode()}} for p in images]
    content.append({"type": "text", "text": prompt})
    msg = json.dumps({"type": "user", "message": {"role": "user", "content": content}}, ensure_ascii=False) + "\n"
    cmd = [exe, "-p", "--input-format", "stream-json", "--output-format", "stream-json", "--verbose", "--tools", "",
           "--strict-mcp-config", "--disable-slash-commands", "--no-session-persistence", "--system-prompt", CC_SYSTEM, "--model", model]
    cwd = LLM_CWD
    cwd.mkdir(exist_ok=True)
    L = cfg.pipeline["llm"]
    tries, last, waited = int(L.get("retries", 3)), "", 0.0
    attempt = 0
    cmd.insert(cmd.index("--verbose") + 1, "--include-partial-messages")
    while attempt <= tries:   # tự thử lại (chờ tăng dần); kẹt = đứng im llm.stall_s; hết hạn mức → tự chờ; vẫn lỗi → TitiError
        t0 = time.time()
        out, err, stalled = _run_stream(cmd, msg.encode("utf-8"), cwd, float(L.get("stall_s", 300)), f"{model} đọc ảnh")
        res = None if stalled else _stream_result(out)
        if res and res.get("subtype") == "success" and not res.get("is_error"):
            return str(res.get("result") or "")
        last = "kẹt: không có dữ liệu mới" if stalled else str((res or {}).get("result") or err[-200:])
        if _QUOTA.search(last):
            waited += wait_quota(cfg, last, waited)
            continue
        attempt += 1
        if attempt <= tries:
            wait = min(float(L.get("backoff_max_s", 120)), float(L.get("backoff_s", 10)) * 2 ** (attempt - 1))
            log(f"    ⟳ đọc ảnh lỗi ({last[:80]}) sau {time.time() - t0:.0f}s — thử lại sau {wait:.0f}s ({attempt}/{tries})")
            time.sleep(wait)
    raise TitiError(f"Claude đọc ảnh lỗi sau {tries + 1} lần: {last[:200]}")


def _jl(line: str):
    try:
        return json.loads(line)
    except json.JSONDecodeError:
        return None


def complete(cfg: Config, prompt: str, *, system: str = "", max_tokens: int | None = None, temperature: float | None = None) -> str:
    L = cfg.pipeline["llm"]
    mt = max_tokens or L.get("max_tokens", 16000)
    temp = L.get("temperature", 0.8) if temperature is None else temperature
    if L["provider"] == "claude_code":  # max_tokens/temperature do Claude Code tự quản
        return _claude_code(cfg, prompt, system)
    if L["provider"] == "anthropic":
        key = _env(L.get("api_key_env") or "ANTHROPIC_API_KEY")
        if not key:
            raise TitiError("Thiếu ANTHROPIC_API_KEY (biến môi trường hoặc file .env)")
        body = {"model": L["model"], "max_tokens": mt, "temperature": temp, "messages": [{"role": "user", "content": prompt}]}
        if system:
            body["system"] = system
        r = _post("https://api.anthropic.com/v1/messages", body, {"x-api-key": key, "anthropic-version": "2023-06-01"})
        if r.get("stop_reason") == "max_tokens":
            log("  ⚠ LLM dừng vì chạm max_tokens; tăng llm.max_tokens nếu thiếu nội dung")
        return "".join(b.get("text", "") for b in r.get("content", []) if b.get("type") == "text")
    if L["provider"] == "openai_compat":
        key = _env(L.get("api_key_env") or "")
        msgs = ([{"role": "system", "content": system}] if system else []) + [{"role": "user", "content": prompt}]
        r = _post(L["base_url"].rstrip("/") + "/chat/completions", {"model": L["model"], "max_tokens": mt, "temperature": temp, "messages": msgs},
                  {"authorization": f"Bearer {key}"} if key else {})
        return r["choices"][0]["message"]["content"]
    raise TitiError(f"llm.provider không hỗ trợ: {L['provider']}")


def extract_json(text: str):
    """Lấy JSON đầu tiên trong câu trả lời (bỏ ```json, lời dẫn thừa)."""
    t = re.sub(r"```(?:json)?", "", text).strip()
    start = min([i for i in (t.find("{"), t.find("[")) if i >= 0], default=-1)
    if start < 0:
        raise ValueError("không thấy JSON")
    depth, instr, esc = 0, False, False
    open_ch = t[start]
    close_ch = "}" if open_ch == "{" else "]"
    for i in range(start, len(t)):
        c = t[i]
        if instr:
            esc = (c == "\\") and not esc
            if c == '"' and not esc:
                instr = False
            continue
        if c == '"':
            instr = True
        elif c == open_ch:
            depth += 1
        elif c == close_ch:
            depth -= 1
            if depth == 0:
                return json.loads(t[start : i + 1])
    raise ValueError("JSON không đóng")


def complete_json(cfg: Config, prompt: str, *, retries: int = 2, validate=None, **kw):
    last = None
    for attempt in range(retries + 1):
        txt = complete(cfg, prompt if attempt == 0 else prompt + f"\n\nLẦN TRƯỚC LỖI: {last}. Chỉ xuất JSON hợp lệ.", **kw)
        try:
            data = extract_json(txt)
            if validate:
                validate(data)
            return data
        except (ValueError, KeyError, TypeError, AssertionError) as e:
            last = str(e)[:300]
            log(f"  JSON chưa hợp lệ ({last}), gọi lại")
    raise TitiError(f"LLM không trả JSON hợp lệ sau {retries + 1} lần: {last}")
