"""KHO ĐĂNG — giao diện trên máy (chủ kênh 06/12/2026): mở lên biết kho còn bao nhiêu truyện chờ đăng, tự đặt giờ đăng.

    titi kho            # mở trình duyệt http://127.0.0.1:8765 (hoặc nháy đúp kho.bat)

- Hàng chờ: truyện đã DUYỆT 2, chưa đăng · đã hẹn giờ · đã đăng · đăng dở · chưa duyệt 2 (xem trước).
- Giờ đăng video dài mỗi ngày do chủ kênh đặt (lưu data/kho.json). Mỗi truyện một ngày; máy gợi ý ngày trống kế tiếp, đổi được.
- Short của truyện rải từ sau video dài (60 phút) tới trước video dài ngày hôm sau (120 phút), đều nhau; sửa từng giờ được.
- Bấm "Lên lịch đăng" → chạy `titi publish N --at … --shorts-at …` (titi/publish.py), nhật ký hiện ngay trên trang. Đang đăng
  truyện khác thì lệnh vào hàng chờ, truyện trước xong máy tự đăng truyện kế; bỏ khỏi hàng chờ được khi chưa tới lượt.
- Mở kho → tự gắn bù Video liên quan cho Short của các truyện mà video dài ĐÃ công khai (YouTube chỉ cho trỏ tới video
  đã công khai, nên lúc đăng hẹn giờ chưa gắn được). Chạy `titi studio related N --go`, Short nào xong thì thôi.
Chỉ nghe 127.0.0.1. Không tự đăng gì khi chưa bấm.
"""
from __future__ import annotations

import json
import mimetypes
import os
import subprocess
import sys
import threading
import time
import webbrowser
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from .publish import VN, from_iso, missing_steps, parse_at, parse_hhmm, pcfg, spread_shorts
from .project import short_items
from .util import ROOT, TitiError, log, read_json, write_json

KHO = ROOT / "data" / "kho.json"
HTML = Path(__file__).with_name("kho.html")
FMT = "%Y-%m-%d %H:%M"


def settings(cfg) -> dict:
    d = read_json(KHO, default={}) or {}
    d.setdefault("long_time", pcfg(cfg)["long_time"])
    d.setdefault("plan", {})
    return d


def _utc_to_vn(z: str | None) -> str | None:
    t = from_iso(z)
    return t.strftime(FMT) if t else None


def _stories(cfg):
    """(số, mục registry, Story) của mọi truyện trong registry, theo số; bỏ qua mục không mở được."""
    from .project import Registry, Story
    for n, it in sorted(Registry(cfg).data.get("items", {}).items(), key=lambda kv: int(kv[0])):
        try:
            yield n, it, Story(cfg, str(n))
        except TitiError:
            continue


def story_rows(cfg, now: datetime | None = None) -> list[dict]:
    """Mọi truyện thật (không bài tập) đã đóng gói: trạng thái đăng + thông tin hiển thị."""
    now = now or datetime.now(VN)
    rows = []
    for n, it, st in _stories(cfg):
        pub = read_json(st.p("upload", "published.json"), default={}) or {}
        if not (pub.get("long") or {}).get("id") and it.get("youtube_id"):      # đăng tay trước khi có kho (vd Số 1)
            pub = {"long": {"id": it["youtube_id"], "url": f"https://youtu.be/{it['youtube_id']}"}, "shorts": []}
        if st.practice or (not st.done("qa") and not (pub.get("long") or {}).get("id")):
            continue
        meta = read_json(st.p("upload", "metadata.json"), default={}) or {}
        shorts = short_items(cfg, st)
        ps = (read_json(st.p("upload", "publish_state.json"), default={}) or {}).get("items") or {}
        tl = read_json(st.p("timeline.json"), default={}) or {}
        long = pub.get("long") or {}
        long_at = from_iso(long.get("publishAt"))
        long_vn = long_at.strftime(FMT) if long_at else None
        if long.get("id") and (len(pub.get("shorts") or []) >= len(shorts) or not st.done("qa")):
            state = "hen" if long_at and long_at > now else "da_dang"
        elif ps:
            state = "do_dang"
        elif st.done("gate2"):
            state = "san_sang"
        else:
            state = "chua_duyet"
        rows.append({
            "id": st.id, "n": int(n), "ref": st.ref, "title": meta.get("title") or it.get("title") or st.id, "state": state,
            "duration": round(float(tl.get("duration") or 0)), "n_shorts": len(shorts),
            "shorts": [{"k": s["k"], "title": s["title"], "duration": round(float(s.get("duration") or 0))} for s in shorts],
            "ab": len(meta.get("ab") or []), "thumb": "upload/thumbnail.png" if st.p("upload", "thumbnail.png").is_file() else None,
            "published": {"long": {**long, "at": long_vn} if long else None,
                          "shorts": [{**s, "at": _utc_to_vn(s.get("publishAt"))} for s in pub.get("shorts") or []],
                          "manual": pub.get("manual") or [], "missing": missing_steps(cfg, st)},
        })
    return rows


def suggest(cfg, rows: list[dict], sett: dict, now: datetime | None = None) -> dict:
    """Ngày đăng cho từng truyện SẴN SÀNG chưa có kế hoạch: ngày trống kế tiếp (một video dài một ngày). Hôm nay chỉ tính khi
    giờ đăng còn cách ≥ 30 phút. Kế hoạch chủ kênh đã chọn (data/kho.json → plan) giữ nguyên."""
    now = now or datetime.now(VN)
    h, m = parse_hhmm(sett["long_time"])
    taken = set()
    for r in rows:
        at = ((r["published"] or {}).get("long") or {}).get("at")
        if at:
            taken.add(at[:10])
    plan = dict(sett.get("plan") or {})
    for sid, p in plan.items():
        taken.add(p["date"])
    out = {}
    for r in rows:
        if r["state"] not in ("san_sang", "do_dang"):
            continue
        p = plan.get(r["id"])
        if not p:
            d = now.replace(hour=h, minute=m, second=0, microsecond=0)
            if d < now + timedelta(minutes=30):
                d += timedelta(days=1)
            while d.strftime("%Y-%m-%d") in taken:
                d += timedelta(days=1)
            taken.add(d.strftime("%Y-%m-%d"))
            p = {"date": d.strftime("%Y-%m-%d"), "time": sett["long_time"], "auto": True}
        out[r["id"]] = p
    return out


def short_times(cfg, date: str, time_: str, n: int) -> list[str]:
    P = pcfg(cfg)
    long_at = parse_at(f"{date} {time_}")
    return [t.strftime(FMT) for t in spread_shorts(long_at, n, int(P["short_first_after_min"]), int(P["short_last_before_min"]))]


def calendar(cfg, rows, plans, days: int = 10, now: datetime | None = None) -> list[dict]:
    """10 ngày tới: mỗi ngày video dài nào lúc mấy giờ, Short nào lúc mấy giờ (đã hẹn trên YouTube + kế hoạch chưa đăng)."""
    now = now or datetime.now(VN)
    ev = []
    by = {r["id"]: r for r in rows}
    for r in rows:
        pub = r["published"] or {}
        if (pub.get("long") or {}).get("at"):
            ev.append({"at": pub["long"]["at"], "kind": "dai", "n": r["n"], "title": r["title"], "planned": False})
            for s in pub.get("shorts") or []:
                if s.get("at"):
                    ev.append({"at": s["at"], "kind": "ngan", "n": r["n"], "k": s.get("k"), "title": s.get("title", ""), "planned": False})
    for sid, p in plans.items():
        r = by.get(sid)
        if not r or r["state"] not in ("san_sang", "do_dang"):
            continue
        ev.append({"at": f"{p['date']} {p['time']}", "kind": "dai", "n": r["n"], "title": r["title"], "planned": True})
        sts = p.get("shorts") or short_times(cfg, p["date"], p["time"], r["n_shorts"])
        for s, at in zip(r["shorts"], sts):
            ev.append({"at": at, "kind": "ngan", "n": r["n"], "k": s["k"], "title": s["title"], "planned": True})
    out = []
    for i in range(days):
        d = (now + timedelta(days=i)).strftime("%Y-%m-%d")
        out.append({"date": d, "items": sorted([e for e in ev if e["at"].startswith(d)], key=lambda e: e["at"])})
    return out


# ----------------------------------------------------------------- đăng (một việc một lúc, lệnh sau xếp hàng)

class Job:
    """Một việc chạy một lúc. Lệnh đăng bấm khi máy đang bận thì vào hàng chờ, việc trước xong (kể cả lỗi) máy tự chạy lệnh kế
    (chủ kênh 28/12/2026). Hàng chờ nằm trong bộ nhớ: tắt kho thì mất, truyện vẫn ở "Chờ đăng" với giờ đã lưu."""
    lock = threading.RLock()
    cur: dict | None = None
    queue: list[dict] = []
    failed: list[dict] = []         # lần đăng lỗi: giữ nhật ký, vì lệnh kế chạy là nhật ký chính bị thay

    @classmethod
    def start(cls, story_ref: str, at: str, shorts: list[str]) -> dict:
        cmd = [_py(), "-m", "titi.cli", "publish", story_ref, "--at", at]
        if shorts:
            cmd += ["--shorts-at", ",".join(shorts)]
        with cls.lock:
            if cls.busy_with(story_ref):
                raise TitiError(f"Số {story_ref} đang đăng hoặc đã ở trong hàng chờ")
            cls.failed = [f for f in cls.failed if f["story"] != story_ref]
            if cls.cur and cls.cur["running"]:
                cls.queue.append({"story": story_ref, "at": at, "cmd": cmd})
            else:
                cls._run(story_ref, cmd, "publish")
            return cls.view()

    @classmethod
    def busy_with(cls, story_ref: str) -> bool:
        """Truyện đang đăng hoặc đang chờ tới lượt đăng."""
        with cls.lock:
            c = cls.cur
            return bool(c and c["running"] and c["kind"] == "publish" and c["story"] == story_ref) or any(
                q["story"] == story_ref for q in cls.queue)

    @classmethod
    def unqueue(cls, story_ref: str) -> None:
        with cls.lock:
            n = len(cls.queue)
            cls.queue = [q for q in cls.queue if q["story"] != story_ref]
            if len(cls.queue) == n:
                raise TitiError(f"Số {story_ref} không còn trong hàng chờ (có thể vừa tới lượt đăng)")

    @classmethod
    def view(cls) -> dict:
        with cls.lock:
            return {**(cls.cur or {}), "queue": [{"story": q["story"], "at": q["at"]} for q in cls.queue], "failed": list(cls.failed)}

    @classmethod
    def launch(cls, story_ref: str, cmd: list[str], kind: str) -> dict:
        """Chạy ngay, bận thì báo lỗi — cho việc làm bù (bìa Short, Video liên quan), không xếp hàng."""
        with cls.lock:
            if cls.cur and cls.cur["running"]:
                what = {"related": "gắn Video liên quan cho", "thumbs": "đặt bìa Short cho", "finish": "làm bù phần đăng của"}.get(cls.cur.get("kind"), "đăng")
                raise TitiError(f"đang {what} Số {cls.cur['story']} — chờ xong")
            return cls._run(story_ref, cmd, kind)

    @classmethod
    def _run(cls, story_ref: str, cmd: list[str], kind: str) -> dict:
        job = cls.cur = {"story": story_ref, "kind": kind, "cmd": cmd, "lines": [], "running": True, "code": None,
                         "started": datetime.now(VN).strftime("%H:%M:%S")}
        env = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUNBUFFERED": "1"}

        def run():
            try:
                p = subprocess.Popen(cmd, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8",
                                     errors="replace", env=env, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                for line in p.stdout:
                    job["lines"].append(line.rstrip("\n"))
                job["code"] = p.wait()
            except Exception as e:  # noqa: BLE001
                job["lines"].append(f"✘ {e}")
                job["code"] = -1
            finally:
                with cls.lock:                       # tắt việc cũ và mở việc kế trong một khóa: không ai chen vào giữa
                    job["running"] = False
                    if kind == "publish" and job["code"] != 0:
                        cls.failed.append({"story": story_ref, "lines": job["lines"][-40:]})
                    if cls.queue:
                        q = cls.queue.pop(0)
                        cls._run(q["story"], q["cmd"], "publish")

        threading.Thread(target=run, daemon=True).start()
        return job


# ----------------------------------------------------------------- gắn bù Video liên quan

RELATED_DONE = ("saved", "already")     # "other" (ô đang trỏ video khác) vẫn thử lại mỗi lần mở kho: related không ghi đè, chỉ báo


def _py() -> str:
    """python.exe cạnh pythonw.exe (bản ứng dụng chạy bằng pythonw) — tiến trình con cần stdout."""
    exe = Path(sys.executable)
    alt = exe.with_name("python.exe")
    return str(alt) if exe.name.lower() == "pythonw.exe" and alt.is_file() else sys.executable


def pending_related(cfg, now: datetime | None = None) -> list[dict]:
    """Truyện có video dài đã công khai (hết giờ hẹn) mà còn Short chưa gắn Video liên quan."""
    now = now or datetime.now(VN)
    out = []
    for _n, _it, st in _stories(cfg):
        if st.practice:
            continue
        pub = read_json(st.p("upload", "published.json"), default={}) or {}
        long = pub.get("long") or {}
        if not long.get("id") or not pub.get("shorts"):
            continue
        at = from_iso(long.get("publishAt"))
        if at and at > now:
            continue                                   # video dài còn hẹn giờ — chưa gắn được
        done = (read_json(st.p("upload", "studio.json"), default={}) or {}).get("related") or {}
        miss = [s for s in pub["shorts"] if s.get("id") and (done.get(s["id"]) or {}).get("state") not in RELATED_DONE]
        if miss:
            out.append({"story": str(st.index), "id": st.id, "shorts": [f"{s['k']}={s['id']}" for s in miss if s.get("k") is not None]})
    return out


FINISH_EVERY = 2 * 3600                 # giây: YouTube chặn ảnh bìa vài giờ, A/B 24 giờ → kho đang mở thì 2 giờ thử lại một lượt


def auto_related(cfg) -> None:
    """Chạy lúc mở kho: lần lượt gắn bù từng truyện (một việc một lúc, nhường nếu chủ kênh đang bấm đăng); phần đăng còn thiếu thì
    thử lại đều tới khi xong."""
    first = True
    while True:
        Alive.related_busy = True
        try:
            if first:
                _auto_related(cfg)
            auto_finish(cfg)
        except Exception as e:  # noqa: BLE001
            log(f"  ✘ làm bù phần đăng: {e}")
        finally:
            Alive.related_busy = False
        first = False
        time.sleep(FINISH_EVERY)


def auto_finish(cfg) -> None:
    """Làm bù bước đăng còn thiếu (ảnh bìa, phụ đề, playlist, thử A/B) bằng `titi publish N` — chạy tiếp chỗ dở, không đăng trùng.
    Bước nào YouTube vừa chặn thì các truyện kẹt ở đúng bước đó chờ lượt sau."""
    blocked: set[str] = set()
    for _n, _it, st in _stories(cfg):
        miss = [] if st.practice else missing_steps(cfg, st)
        if not miss or miss[0] in blocked:
            continue
        log(f"Làm bù Số {st.index}: {', '.join(miss)}")
        try:
            job = Job.launch(str(st.index), [_py(), "-m", "titi.cli", "publish", str(st.index)], "finish")
        except TitiError as e:
            log(f"  · để lượt sau: {e}")
            return
        while job["running"]:
            time.sleep(1)
        left = missing_steps(cfg, st)
        blocked.update(left[:1])
        log(f"  {'✔ xong' if not left else '· còn thiếu: ' + ', '.join(left)}")


def _auto_related(cfg) -> None:
    from .publish import pending_short_thumbs
    try:
        thumbs = [str(st.index) for _n, _it, st in _stories(cfg) if not st.practice and pending_short_thumbs(st)]
        todo = pending_related(cfg)
    except Exception as e:  # noqa: BLE001
        log(f"  ✘ kiểm bìa Short / Video liên quan: {e}")
        return
    jobs = [(n, [_py(), "-m", "titi.cli", "publish", n, "--short-thumbs"], "thumbs", "bìa Short") for n in thumbs]
    for t in todo:
        cmd = [_py(), "-m", "titi.cli", "studio", "related", t["story"], "--go"]
        for k in t["shorts"]:
            cmd += ["--short", str(k)]
        jobs.append((t["story"], cmd, "related", "Video liên quan (Short " + ", ".join(x.split("=")[0] for x in t["shorts"]) + ")"))
    for story, cmd, kind, what in jobs:
        try:
            job = Job.launch(story, cmd, kind)
        except TitiError as e:
            log(f"  · bỏ qua {what} Số {story}: {e}")
            continue
        log(f"Làm bù {what} Số {story}")
        while job["running"]:
            threading.Event().wait(2)


# ----------------------------------------------------------------- máy chủ

def make_handler(cfg):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):  # im lặng
            pass

        def _send(self, code, body, ctype="application/json; charset=utf-8"):
            b = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("content-type", ctype)
            self.send_header("cache-control", "no-store")
            self.end_headers()
            self.wfile.write(b)

        def _body(self) -> dict:
            n = int(self.headers.get("content-length") or 0)
            return json.loads(self.rfile.read(n) or b"{}")

        def do_GET(self):
            u = urlparse(self.path)
            q = parse_qs(u.query)
            try:
                if u.path == "/":
                    return self._send(200, HTML.read_bytes(), "text/html; charset=utf-8")
                if u.path == "/api/state":
                    return self._send(200, state(cfg))
                if u.path == "/api/ping":
                    Alive.last = time.monotonic()
                    return self._send(200, {"ok": True})
                if u.path == "/api/job":
                    return self._send(200, Job.view())
                if u.path == "/img":
                    return self._img(q.get("s", [""])[0], q.get("f", [""])[0])
                if u.path == "/api/shorts":
                    return self._send(200, short_times(cfg, q["date"][0], q["time"][0], int(q["n"][0])))
                return self._send(404, {"error": "không có"})
            except (TitiError, KeyError, ValueError) as e:
                return self._send(400, {"error": str(e)})

        def _img(self, sid, rel):
            from .project import Story
            if rel not in ("upload/thumbnail.png",) and not (rel.startswith("shorts/cover_") and rel.endswith(".png")):
                return self._send(403, {"error": "không cho"})
            st = Story(cfg, sid)
            f = st.p(*rel.split("/")).resolve()
            if st.dir.resolve() not in f.parents or not f.is_file():
                return self._send(404, {"error": "không có ảnh"})
            return self._send(200, f.read_bytes(), mimetypes.guess_type(f.name)[0] or "image/png")

        def do_POST(self):
            u = urlparse(self.path)
            try:
                b = self._body()
                sett = settings(cfg)
                if u.path == "/api/settings":
                    parse_hhmm(b["long_time"])
                    sett["long_time"] = b["long_time"]
                    sent = {r["id"] for r in story_rows(cfg) if Job.busy_with(r["ref"])}
                    for sid, p in sett["plan"].items():   # kế hoạch chưa bấm đăng đổi theo giờ mới
                        if sid in sent:
                            continue
                        p["time"] = b["long_time"]
                        p.pop("shorts", None)
                    write_json(KHO, sett)
                    return self._send(200, state(cfg))
                if u.path == "/api/plan":
                    parse_at(f"{b['date']} {b['time']}")
                    if any(r["id"] == b["id"] and Job.busy_with(r["ref"]) for r in story_rows(cfg)):
                        raise TitiError("truyện đã bấm đăng — bỏ khỏi hàng chờ rồi mới đổi giờ")
                    shorts = [s for s in (b.get("shorts") or []) if s]
                    for s in shorts:
                        parse_at(s)
                    sett["plan"][b["id"]] = {"date": b["date"], "time": b["time"], **({"shorts": shorts} if shorts else {})}
                    write_json(KHO, sett)
                    return self._send(200, state(cfg))
                if u.path == "/api/unplan":
                    sett["plan"].pop(b["id"], None)
                    write_json(KHO, sett)
                    return self._send(200, state(cfg))
                if u.path == "/api/publish":
                    rows = {r["id"]: r for r in story_rows(cfg)}
                    r = rows.get(b["id"])
                    if not r or r["state"] not in ("san_sang", "do_dang"):
                        raise TitiError("truyện này không ở trạng thái chờ đăng")
                    at = f"{b['date']} {b['time']}"
                    parse_at(at)
                    shorts = b.get("shorts") or short_times(cfg, b["date"], b["time"], r["n_shorts"])
                    for s in shorts:
                        parse_at(s)
                    job = Job.start(r["ref"], at, shorts)
                    sett["plan"][b["id"]] = {"date": b["date"], "time": b["time"], "shorts": shorts}
                    write_json(KHO, sett)
                    return self._send(200, job)
                if u.path == "/api/unqueue":
                    Job.unqueue(str(b["story"]))
                    return self._send(200, state(cfg))
                return self._send(404, {"error": "không có"})
            except (TitiError, KeyError, ValueError) as e:
                return self._send(400, {"error": str(e)})

    return H


def state(cfg) -> dict:
    sett = settings(cfg)
    rows = story_rows(cfg)
    plans = suggest(cfg, rows, sett)
    for r in rows:
        p = plans.get(r["id"])
        if p:
            r["plan"] = {**p, "shorts": p.get("shorts") or short_times(cfg, p["date"], p["time"], r["n_shorts"])}
    count = {k: sum(1 for r in rows if r["state"] == k) for k in ("san_sang", "do_dang", "hen", "da_dang", "chua_duyet")}
    return {"long_time": sett["long_time"], "rows": rows, "count": count, "calendar": calendar(cfg, rows, plans),
            "now": datetime.now(VN).strftime(FMT), "job": Job.view()}


class Alive:
    """Trang kho gọi /api/ping mỗi 20 giây. Bản ứng dụng (idle_exit): đóng cửa sổ kho quá 2 phút và không còn việc chạy → tự tắt."""
    last = time.monotonic()
    related_busy = False


def _idle_watch(srv, grace: int = 120) -> None:
    while True:
        time.sleep(10)
        busy = (Job.cur or {}).get("running") or Alive.related_busy
        if not busy and time.monotonic() - Alive.last > grace:
            log("Không còn cửa sổ kho nào mở, không còn việc chạy — tắt kho.")
            srv.shutdown()
            return


def _running(port: int) -> bool:
    import socket
    with socket.socket() as s:
        s.settimeout(1)
        return s.connect_ex(("127.0.0.1", port)) == 0


def serve(cfg, open_browser: bool = True, port: int | None = None, idle_exit: bool = False) -> None:
    port = port or int(pcfg(cfg)["kho_port"])
    if _running(port):          # Windows cho hai kho cùng cổng → hai hàng chờ lẫn nhau; đã có kho thì chỉ mở trang
        log(f"Kho đang mở sẵn: http://127.0.0.1:{port} — mở lại trang, không chạy thêm kho thứ hai")
        if open_browser:
            webbrowser.open(f"http://127.0.0.1:{port}")
        return
    srv = ThreadingHTTPServer(("127.0.0.1", port), make_handler(cfg))
    if idle_exit:
        threading.Thread(target=_idle_watch, args=(srv,), daemon=True).start()
    url = f"http://127.0.0.1:{port}"
    log(f"Kho đăng: {url}  (đóng cửa sổ này để tắt)")
    if open_browser:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    threading.Thread(target=auto_related, args=(cfg,), daemon=True).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


def cmd_kho(cfg, a):
    serve(cfg, open_browser=not a.no_browser, port=a.port)


def add_parser(sp) -> None:
    s = sp.add_parser("kho", help="mở KHO ĐĂNG (giao diện): hàng chờ, giờ đăng video dài mỗi ngày, lịch Short, bấm lên lịch đăng")
    s.add_argument("--port", type=int)
    s.add_argument("--no-browser", action="store_true")
    s.set_defaults(fn=cmd_kho)
