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


def _claude_code(cfg: Config, prompt: str, system: str, *, model: str = "",
                 timeout_s: int | None = None, tries: int | None = None) -> str:
    """TẮT mọi công cụ (--tools ""), cwd ngoài repo."""
    L = cfg.pipeline["llm"]
    exe = claude_bin(cfg)
    if not exe:
        raise TitiError("Không tìm thấy lệnh `claude` (Claude Code). Cài Claude Code hoặc đặt llm.claude_bin — xem README.")
    cmd = [exe, "-p", "--output-format", "json", "--tools", "", "--strict-mcp-config", "--disable-slash-commands",
           "--no-session-persistence", "--system-prompt", system or CC_SYSTEM]
    if model or L.get("model"):
        cmd += ["--model", str(model or L["model"])]
    cwd = Path(tempfile.gettempdir()) / "titi-llm"   # ngoài repo: không nạp CLAUDE.md, không đụng file dự án
    cwd.mkdir(exist_ok=True)
    tries = int(L.get("retries", 6)) if tries is None else tries
    for attempt in range(tries + 1):
        try:
            r = subprocess.run(cmd, input=prompt.encode("utf-8"), capture_output=True, cwd=cwd,
                               timeout=int(timeout_s or L.get("timeout_s", 1200)))
            out, err = r.stdout.decode("utf-8", "replace"), r.stderr.decode("utf-8", "replace")
        except subprocess.TimeoutExpired:
            out, err = "", "timed out"
        try:
            res = json.loads(out) if out.strip() else None
        except json.JSONDecodeError:
            res = None
        kind, text = classify_cc(res, out, err)
        if kind == "ok":
            if res and res.get("stop_reason") == "max_tokens":
                log("  ⚠ Claude dừng vì chạm giới hạn độ dài; nội dung có thể thiếu")
            return text
        if kind == "login":
            raise TitiError(f"Claude Code chưa đăng nhập ({text[:120]}). Mở terminal, chạy `\"{exe}\"` rồi gõ /login — xem README.")
        if kind == "quota":
            when = quota_reset(text)
            raise LLMQuotaError(f"Hết hạn mức Claude: {text[:200]}", when)
        if kind == "transient" and attempt < tries:
            wait = min(120, 10 * 2 ** attempt)
            log(f"  Claude bận/lỗi tạm thời ({text[:80]}), thử lại sau {wait}s ({attempt + 1}/{tries})")
            time.sleep(wait)
            continue
        if kind == "transient":
            raise LLMQuotaError(f"Claude lỗi tạm thời kéo dài: {text[:200]}", "vài phút nữa")
        raise TitiError(f"Claude Code lỗi: {text[:300]}")
    raise TitiError("Claude Code không trả lời")


def see(cfg: Config, prompt: str, images: list, *, model: str = "sonnet", timeout_s: int = 300) -> str:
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
    cwd = Path(tempfile.gettempdir()) / "titi-llm"
    cwd.mkdir(exist_ok=True)
    try:
        r = subprocess.run(cmd, input=msg.encode("utf-8"), capture_output=True, cwd=cwd, timeout=timeout_s)
    except subprocess.TimeoutExpired as e:
        raise TitiError("Claude đọc ảnh quá thời gian") from e
    for line in r.stdout.decode("utf-8", "replace").splitlines():
        try:
            d = json.loads(line)
        except json.JSONDecodeError:
            continue
        if d.get("type") == "result":
            if d.get("subtype") != "success" or d.get("is_error"):
                raise TitiError(f"Claude đọc ảnh lỗi: {str(d.get('result'))[:200]}")
            return str(d.get("result") or "")
    raise TitiError(f"Claude đọc ảnh không trả lời: {r.stderr.decode('utf-8', 'replace')[-200:]}")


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
