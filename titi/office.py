"""VĂN PHÒNG ẢO — `titi office` (docs/TOCHUC.md §9). Xem các agent đang làm gì, giao việc, dừng việc; chạy trên máy (127.0.0.1).

Nguồn dữ liệu duy nhất: sổ sự kiện `data/office/events.jsonl` — mỗi dòng một sự kiện do agent / điều phối / công cụ ghi bằng
`emit(...)`. Văn phòng chỉ ĐỌC sổ này và vẽ lại; không suy luận, không chấm đạt.

Giao việc: chỉ các lệnh trong `ALLOWED` (không có approve, publish, xóa — duyệt vẫn làm trong chat hoặc terminal, CLAUDE.md).
Hàng việc chạy TUẦN TỰ từng lệnh một (CLAUDE.md §VẬN HÀNH 7), nút DỪNG dừng lệnh đang chạy và xóa hàng chờ (§VẬN HÀNH 4).
`--demo`: phát sự kiện giả theo luồng một truyện để xem văn phòng chạy khi agent chưa có.
"""
from __future__ import annotations

import json
import os
import random
import shlex
import subprocess
import sys
import threading
import time
import webbrowser
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from .util import ROOT, TitiError, log

VN = timezone(timedelta(hours=7))
DIR = ROOT / "data" / "office"
EVENTS = DIR / "events.jsonl"
TASKS = DIR / "tasks.json"
HTML = Path(__file__).with_name("office.html")
DEFAULT_PORT = 8770

# Vai theo docs/TOCHUC.md (bản gọn). "CK" = CEO, tức chủ kênh (chỉ hiện điểm chờ duyệt), "CC" = công cụ code.
AGENTS = {
    "CK": "CEO",
    "A0": "Điều phối",
    "A1": "Dữ liệu",
    "A2": "Biên kịch",
    "A3": "Kiểm dàn",
    "A4": "Nhà văn",
    "A5": "Đọc độc lập",
    "A6": "Phát hành",
    "CC": "Công cụ (giọng · âm · hình · QA)",
}
STATES = {"idle", "working", "waiting", "blocked", "error", "done"}
ROOMS = {"meeting"}

# Lệnh được giao từ văn phòng → (mẫu lệnh titi, agent chính làm việc đó). {arg} = ô nhập thêm.
ALLOWED = {
    "discover": (["discover"], "A1"),
    "discover_reddit": (["discover", "reddit"], "A1"),
    "iq_daily": (["iq", "daily"], "A1"),
    "go_practice": (["go", "{arg}", "--practice"], "A0"),
    "run": (["run", "{arg}"], "A0"),
    "status": (["status"], "A0"),
    "lint": (["lint", "{arg}"], "CC"),
    "doctor": (["doctor"], "A0"),
}
NEEDS_ARG = {"run", "lint"}          # go_practice: không link = truyện điểm cao nhất của báo cáo discover


def now() -> str:
    return datetime.now(VN).isoformat(timespec="seconds")


_lock = threading.Lock()


def emit(agent: str, state: str, msg: str = "", *, story: str = "", step: str = "", calls: int | None = None,
         to: str = "", room: str = "") -> dict:
    """Ghi một sự kiện vào sổ văn phòng. Agent / điều phối / công cụ gọi hàm này ở đầu và cuối mỗi việc.
    to = agent nhận việc / bàn giao: nếu người giao là A0 (Điều phối), người nhận đi tới bàn Điều phối nhận việc rồi về bàn;
    giữa hai chuyên viên thì vẽ tập hồ sơ bay. room = "meeting" khi agent đang họp (đi sang phòng họp; sự kiện kế không có
    room thì về bàn)."""
    if agent not in AGENTS:
        raise TitiError(f"office.emit: agent lạ {agent!r} (có: {', '.join(AGENTS)})")
    if state not in STATES:
        raise TitiError(f"office.emit: trạng thái lạ {state!r} (có: {', '.join(sorted(STATES))})")
    ev = {"ts": now(), "agent": agent, "state": state, "msg": msg[:300]}
    if room and room not in ROOMS:
        raise TitiError(f"office.emit: phòng lạ {room!r} (có: {', '.join(ROOMS)})")
    for k, v in (("story", story), ("step", step), ("to", to), ("room", room)):
        if v:
            ev[k] = v
    if calls is not None:
        ev["calls"] = int(calls)
    DIR.mkdir(parents=True, exist_ok=True)
    with _lock, open(EVENTS, "a", encoding="utf-8") as f:
        f.write(json.dumps(ev, ensure_ascii=False) + "\n")
    return ev


def read_events(limit: int = 400) -> list[dict]:
    if not EVENTS.exists():
        return []
    with open(EVENTS, encoding="utf-8") as f:
        lines = f.readlines()[-limit:]
    out = []
    for ln in lines:
        try:
            out.append(json.loads(ln))
        except json.JSONDecodeError:
            continue
    return out


def agent_board(events: list[dict]) -> dict[str, dict]:
    """Trạng thái hiện tại của từng bàn = sự kiện cuối của agent đó (+ tổng lượt gọi trong ngày)."""
    today = datetime.now(VN).date().isoformat()
    board = {k: {"name": v, "state": "idle", "msg": "", "story": "", "step": "", "since": "", "calls_today": 0}
             for k, v in AGENTS.items()}
    for ev in events:
        b = board.get(ev.get("agent"))
        if not b:
            continue
        b.update(state=ev.get("state", "idle"), msg=ev.get("msg", ""), story=ev.get("story", ""),
                 step=ev.get("step", ""), since=ev.get("ts", ""))
        if ev.get("calls") and str(ev.get("ts", "")).startswith(today):
            b["calls_today"] += int(ev["calls"])
    return board


# ---------------- hàng việc (tuần tự) ----------------
class Queue:
    lock = threading.Lock()
    proc: subprocess.Popen | None = None
    cur: dict | None = None

    @staticmethod
    def load() -> list[dict]:
        try:
            return json.loads(TASKS.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return []

    @staticmethod
    def save(tasks: list[dict]) -> None:
        DIR.mkdir(parents=True, exist_ok=True)
        TASKS.write_text(json.dumps(tasks[-200:], ensure_ascii=False, indent=1), encoding="utf-8")


def build_cmd(kind: str, arg: str) -> tuple[list[str], str]:
    if kind not in ALLOWED:
        raise TitiError(f"Lệnh {kind!r} không được giao từ văn phòng (duyệt / đăng / xóa làm trong chat hoặc terminal)")
    tpl, agent = ALLOWED[kind]
    arg = (arg or "").strip()
    if kind in NEEDS_ARG and not arg:
        raise TitiError(f"Lệnh {kind} cần số truyện")
    if arg and (len(arg) > 300 or any(c in arg for c in "&|;<>`$\n\r")):
        raise TitiError("Ô nhập có ký tự không cho phép")
    cmd = []
    for t in tpl:
        if t == "{arg}":
            if arg:
                cmd.extend(shlex.split(arg))
        else:
            cmd.append(t)
    return cmd, agent


def add_task(kind: str, arg: str = "") -> dict:
    cmd, agent = build_cmd(kind, arg)
    with Queue.lock:
        tasks = Queue.load()
        t = {"id": f"t{int(time.time() * 1000)}", "kind": kind, "cmd": "titi " + " ".join(cmd), "argv": cmd,
             "agent": agent, "status": "chờ", "created": now(), "by": "chủ kênh (văn phòng)"}
        tasks.append(t)
        Queue.save(tasks)
    emit("A0", "working", f"Nhận việc: {t['cmd']}", step="giao việc", to=agent)
    return t


def stop_all() -> None:
    """Lệnh DỪNG: dừng lệnh đang chạy, hủy hàng chờ."""
    with Queue.lock:
        tasks = Queue.load()
        for t in tasks:
            if t["status"] == "chờ":
                t["status"] = "hủy"
        Queue.save(tasks)
        p = Queue.proc
    if p and p.poll() is None:
        p.terminate()
        try:
            p.wait(10)
        except subprocess.TimeoutExpired:
            p.kill()
    emit("A0", "idle", "DỪNG theo lệnh chủ kênh: đã dừng việc đang chạy, hủy hàng chờ")


def _runner(demo: bool) -> None:
    while True:
        time.sleep(1)
        with Queue.lock:
            tasks = Queue.load()
            t = next((x for x in tasks if x["status"] == "chờ"), None)
            if not t:
                continue
            t["status"] = "đang chạy"
            t["started"] = now()
            Queue.save(tasks)
        agent = t["agent"]
        emit(agent, "working", f"Bắt đầu: {t['cmd']}", step=t["kind"])
        rc = _run_demo(t) if demo else _run_real(t, agent)
        with Queue.lock:
            tasks = Queue.load()
            for x in tasks:
                if x["id"] == t["id"] and x["status"] == "đang chạy":
                    x["status"] = "xong" if rc == 0 else f"lỗi ({rc})"
                    x["finished"] = now()
            Queue.save(tasks)
        emit(agent, "done" if rc == 0 else "error",
             f"{'Xong' if rc == 0 else 'Lỗi, mã ' + str(rc)}: {t['cmd']}", step=t["kind"])
        emit("A0", "idle", f"Việc {t['cmd']} {'xong' if rc == 0 else 'lỗi'} — chờ việc mới")


def _run_real(t: dict, agent: str) -> int:
    env = dict(os.environ, PYTHONIOENCODING="utf-8", TITI_OFFICE="1")
    p = subprocess.Popen([sys.executable, "-m", "titi", *t["argv"]], cwd=ROOT, env=env, stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", bufsize=1)
    Queue.proc = p
    last = time.monotonic()
    for line in p.stdout:                      # mỗi dòng tiến độ của lệnh → một dòng nhật ký trên bàn agent
        line = line.strip()
        if line and time.monotonic() - last > 0.5:
            emit(agent, "working", line, step=t["kind"])
            last = time.monotonic()
    rc = p.wait()
    Queue.proc = None
    return rc


# ---------------- chế độ demo ----------------
# (agent, trạng thái, việc, bước, lượt gọi, to, room)
DEMO_FLOW = [
    ("A0", "working", "Giao Dữ liệu: săn truyện sáng nay", "giao việc", 0, "A1", ""),
    ("A1", "working", "Săn truyện Bilibili: 214 video, 9 truyện nóng", "discover", 2, "", ""),
    ("A1", "done", "Đề xuất 3 truyện tuần", "discover", 0, "", ""),
    ("CK", "blocked", "Chờ CEO chọn truyện trong 3 đề xuất", "chọn truyện", 0, "", ""),
    ("CK", "done", "CEO chọn truyện p7", "chọn truyện", 0, "", ""),
    ("A0", "working", "Giao Biên kịch: truyện p7", "giao việc", 0, "A2", ""),
    ("A2", "working", "Rút cốt từ nguồn", "cốt", 1, "", ""),
    ("A2", "working", "Hồ sơ sự thật, kế hoạch phản diện, bảng nhân vật", "dàn", 2, "", ""),
    ("A2", "done", "Dàn xong, chuyển Kiểm dàn", "dàn", 0, "A3", ""),
    ("A3", "working", "Kiểm dàn: 2 lỗi nặng (trùng hợp bước 6, tiền lệch 40 triệu)", "kiểm dàn", 1, "", ""),
    ("A0", "working", "Gọi họp soát dàn: Biên kịch + Kiểm dàn", "điều phối", 0, "", ""),
    ("A2", "working", "Họp soát dàn", "họp", 0, "", "meeting"),
    ("A3", "working", "Họp soát dàn", "họp", 0, "", "meeting"),
    ("A2", "working", "Sửa dàn theo 2 lỗi", "dàn", 1, "", ""),
    ("A3", "done", "Kiểm lại: không còn lỗi nặng", "kiểm dàn", 1, "", ""),
    ("A0", "working", "Giao Nhà văn: viết theo dàn", "giao việc", 0, "A4", ""),
    ("A4", "working", "Viết cảnh 1–9, câu móc, lời bình", "viết", 3, "", ""),
    ("A4", "done", "Xong bản viết", "viết", 0, "CC", ""),
    ("CC", "working", "Lint + cổng nội dung: 0 lỗi chặn", "lint", 0, "", ""),
    ("CC", "done", "Chuyển Đọc độc lập", "lint", 0, "A5", ""),
    ("A5", "working", "Đọc độc lập vòng 1: 1 nặng, 4 vừa", "đọc độc lập", 1, "", ""),
    ("A5", "done", "Trả danh sách lỗi", "đọc độc lập", 0, "A4", ""),
    ("A4", "working", "Sửa đúng 5 câu", "sửa câu", 1, "", ""),
    ("A5", "working", "Đọc độc lập vòng 2 (agent mới): 0 nặng", "đọc độc lập", 1, "", ""),
    ("A0", "working", "Giao Phát hành: chữ đăng", "giao việc", 0, "A6", ""),
    ("A6", "working", "Tiêu đề, từ khóa, chữ thumbnail", "seo", 1, "", ""),
    ("A6", "done", "Đóng băng chữ xong", "seo", 0, "", ""),
    ("CK", "blocked", "CHỜ CEO DUYỆT 1 — gõ trong chat: duyệt 1 số p7", "duyệt 1", 0, "", ""),
    ("A0", "idle", "Chờ CEO duyệt 1", "điều phối", 0, "", ""),
]


def _run_demo(t: dict) -> int:
    for agent, state, msg, step, calls, to, room in DEMO_FLOW:
        if Queue.cur == "stop":
            return 130
        emit(agent, state, msg, story="p7", step=step, calls=calls or None, to=to, room=room)
        time.sleep(15.0 if room else random.uniform(5.0, 6.0) if to else random.uniform(2.2, 3.2))
    return 0


# ---------------- máy chủ ----------------
def make_handler(demo: bool):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _send(self, code: int, body: bytes, ctype: str = "application/json; charset=utf-8") -> None:
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _json(self, code: int, obj) -> None:
            self._send(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"))

        def do_GET(self):
            path = urlparse(self.path).path
            if path in ("/", "/index.html"):
                return self._send(200, HTML.read_bytes(), "text/html; charset=utf-8")
            if path == "/api/state":
                ev = read_events()
                return self._json(200, {"now": now(), "demo": demo, "agents": agent_board(ev), "events": ev[-120:],
                                        "tasks": Queue.load()[-30:],
                                        "allowed": {k: {"cmd": "titi " + " ".join(v[0]), "agent": v[1],
                                                        "needs_arg": k in NEEDS_ARG} for k, v in ALLOWED.items()}})
            return self._json(404, {"error": "không có"})

        def do_POST(self):
            path = urlparse(self.path).path
            n = int(self.headers.get("Content-Length") or 0)
            try:
                body = json.loads(self.rfile.read(n) or b"{}")
            except json.JSONDecodeError:
                return self._json(400, {"error": "JSON hỏng"})
            try:
                if path == "/api/task":
                    return self._json(200, add_task(str(body.get("kind", "")), str(body.get("arg", ""))))
                if path == "/api/stop":
                    Queue.cur = "stop" if demo else None
                    stop_all()
                    Queue.cur = None
                    return self._json(200, {"ok": True})
            except TitiError as e:
                return self._json(400, {"error": str(e)})
            return self._json(404, {"error": "không có"})

    return H


def serve(open_browser: bool = True, port: int | None = None, demo: bool = False) -> None:
    port = port or DEFAULT_PORT
    srv = ThreadingHTTPServer(("127.0.0.1", port), make_handler(demo))
    threading.Thread(target=_runner, args=(demo,), daemon=True).start()
    url = f"http://127.0.0.1:{port}"
    log(f"Văn phòng ảo: {url}{'  (DEMO: sự kiện giả)' if demo else ''}  — Ctrl+C để tắt")
    emit("A0", "idle", "Văn phòng mở" + (" (demo)" if demo else ""))
    if open_browser:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


def cmd_office(cfg, a):
    serve(open_browser=not a.no_browser, port=a.port, demo=a.demo)


def add_parser(sp) -> None:
    s = sp.add_parser("office", help="mở VĂN PHÒNG ẢO 3D: xem agent đang làm gì, giao việc, DỪNG (docs/TOCHUC.md §9)")
    s.add_argument("--port", type=int)
    s.add_argument("--no-browser", action="store_true")
    s.add_argument("--demo", action="store_true", help="phát sự kiện giả theo luồng một truyện (khi agent chưa có)")
    s.set_defaults(fn=cmd_office)
