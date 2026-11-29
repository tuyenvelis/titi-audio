"""Gọi LLM: Anthropic Messages API hoặc API kiểu OpenAI (LLM chạy trên máy: vLLM, Ollama, LM Studio).

Chỉ dùng thư viện chuẩn (urllib). Key lấy từ biến môi trường hoặc file .env ở gốc repo (đã gitignore), không bao giờ ghi ra file.
"""
from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.request

from .config import Config
from .util import ROOT, TitiError, log


def _env(name: str) -> str:
    if not name:
        return ""
    if os.environ.get(name):
        return os.environ[name]
    envf = ROOT / ".env"
    if envf.exists():
        for line in envf.read_text(encoding="utf-8").splitlines():
            k, _, v = line.partition("=")
            if k.strip() == name:
                return v.strip().strip('"').strip("'")
    return ""


def _post(url: str, body: dict, headers: dict, timeout: int = 600) -> dict:
    req = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"), headers={"content-type": "application/json", **headers})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            msg = e.read().decode("utf-8", "replace")[:500]
            if e.code in (429, 500, 502, 503, 529) and attempt < 3:
                wait = 10 * (attempt + 1)
                log(f"  LLM bận ({e.code}), thử lại sau {wait}s")
                time.sleep(wait)
                continue
            raise TitiError(f"LLM lỗi {e.code}: {msg}") from None
        except urllib.error.URLError as e:
            if attempt < 3:
                time.sleep(5)
                continue
            raise TitiError(f"Không kết nối được LLM: {e}") from None
    raise TitiError("LLM không trả lời")


def complete(cfg: Config, prompt: str, *, system: str = "", max_tokens: int | None = None, temperature: float | None = None) -> str:
    L = cfg.pipeline["llm"]
    mt = max_tokens or L.get("max_tokens", 16000)
    temp = L.get("temperature", 0.8) if temperature is None else temperature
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
