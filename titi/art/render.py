"""Renderer Python (không trình duyệt): numpy + OpenCV + Pillow vẽ từng khung, đẩy khung thô vào ffmpeg.

Ghép tăng dần (nhanh): giữ một "canvas màu" bền + ảnh trang đã ghép (giấy × mực × nét); mỗi khung chỉ đóng dấu đoạn nét
mới và cập nhật đúng hộp bao bị bẩn vào khung cảnh (đã có vignette). Bút, chữ trôi, thẻ vẽ lên bản sao khung cảnh.
Mỗi khung trang (page window) render trong một tiến trình riêng, song song, rồi nối bằng ffmpeg concat (-c copy).
Lật trang: tờ mới trượt vào đè tờ cũ ~1,2 s; tờ cũ dựng ở trạng thái đã tô xong từ plan (không chạy lại cả khung).
"""
from __future__ import annotations

import math
import os
import subprocess
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import cv2
import numpy as np

from ..util import read_json, sha1
from . import plan as PL
from . import scene as SC
from .conf import settings


def _ease(u: float) -> float:
    u = min(1.0, max(0.0, u))
    return u * u * (3 - 2 * u)


def _ease_out(u: float) -> float:
    u = min(1.0, max(0.0, u))
    return 1 - (1 - u) ** 3


class PageCanvas:
    """Trang đang tô ở độ phân giải hiển thị. Mật độ mực D: mỗi lượt zigzag (một đoạn thẳng) phủ tối đa 1 (lấy max trong lượt),
    hết lượt thì cộng dồn → chỗ hai lượt chồng nhau đậm hơn như bút dạ. Màu chỉ đặt ở pixel thuộc đúng vùng (cắt theo bản đồ vùng)."""

    def __init__(self, page, plan: dict, s: float, paper_page: np.ndarray, A: dict):
        ph, pw = paper_page.shape[:2]
        self.s = s
        self.rm = cv2.resize(page.filled, (pw, ph), interpolation=cv2.INTER_NEAREST).astype(np.int32)
        self.la = (cv2.resize(page.alpha, (pw, ph), interpolation=cv2.INTER_AREA).astype(np.float32) / 255)[..., None]
        self.line = np.asarray(A["pages"]["line_rgb"], np.float32)
        self.hl = np.asarray(A["color"]["highlight_rgb"], np.float32)
        self.paper = paper_page.astype(np.float32)
        self.lut = np.ones((page.N + 1, 3), np.float32)
        for o in plan["order"]:
            self.lut[o["r"]] = np.asarray(o["rgb"], np.float32) / 255
        self.base = np.zeros((ph, pw), np.float32)
        self.cur = np.zeros((ph, pw), np.uint8)
        self.dots = np.zeros((ph, pw), np.uint8)
        rng = np.random.default_rng(page.seed)
        n = cv2.resize(rng.normal(size=(max(2, ph // 3), max(2, pw // 3))).astype(np.float32), (pw, ph), interpolation=cv2.INTER_LINEAR)
        self.tex = (1 - 0.035 * n)[..., None]
        self.k = float(A["color"]["overlap_darken"])
        self.mw = max(2, int(round(plan["marker_w"] * s)))
        self.plan = plan
        self.paths = [np.asarray(o["pts"], np.float32) * s for o in plan["order"]]
        self.cum = [np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))] if len(p) > 1 else np.zeros(1) for p in self.paths]
        self.active = 0
        self.pass_box = None
        self.page_rgb = self.paper * (1 - self.la) + self.line * self.la
        self.dirty = None

    # ---- hộp bẩn
    def _mark(self, x0, y0, x1, y1):
        H, W = self.rm.shape
        b = (max(0, int(x0)), max(0, int(y0)), min(W, int(math.ceil(x1))), min(H, int(math.ceil(y1))))
        if b[2] <= b[0] or b[3] <= b[1]:
            return None
        self.dirty = b if self.dirty is None else (min(self.dirty[0], b[0]), min(self.dirty[1], b[1]), max(self.dirty[2], b[2]), max(self.dirty[3], b[3]))
        return b

    def _stamp(self, p0, p1):
        r = self.mw / 2 + 2
        cv2.line(self.cur, (int(round(p0[0] * 4)), int(round(p0[1] * 4))), (int(round(p1[0] * 4)), int(round(p1[1] * 4))), 255, self.mw, cv2.LINE_AA, 2)
        b = self._mark(min(p0[0], p1[0]) - r, min(p0[1], p1[1]) - r, max(p0[0], p1[0]) + r, max(p0[1], p1[1]) + r)
        if b:
            pb = self.pass_box
            self.pass_box = b if pb is None else (min(pb[0], b[0]), min(pb[1], b[1]), max(pb[2], b[2]), max(pb[3], b[3]))

    def _commit(self):
        if self.pass_box is None:
            return
        x0, y0, x1, y1 = self.pass_box
        sl = (slice(y0, y1), slice(x0, x1))
        m = self.rm[sl] == self.active
        self.base[sl] += self.cur[sl].astype(np.float32) / 255 * m
        self.cur[sl] = 0
        self._mark(x0, y0, x1, y1)
        self.pass_box = None

    def draw_range(self, i: int, s0: float, s1: float) -> None:
        """Tô đường của vùng thứ i trong plan từ độ dài s0 tới s1 (px). Mỗi đoạn zigzag là một lượt."""
        r = self.plan["order"][i]["r"]
        if r != self.active:
            self._commit()
            self.active = r
        P, C = self.paths[i], self.cum[i]
        if len(P) == 1:
            self._stamp(P[0], P[0])
            self._commit()
            return
        for j in range(len(P) - 1):
            a, b = C[j], C[j + 1]
            if (b <= s0 and s0 > 0) or a > s1 or (a >= s1 and s1 > 0 and a > 0):
                continue
            L = max(b - a, 1e-6)
            u0, u1 = max(0.0, (s0 - a) / L), min(1.0, (s1 - a) / L)
            p0 = P[j] + (P[j + 1] - P[j]) * u0
            p1 = P[j] + (P[j + 1] - P[j]) * u1
            self._stamp(p0, p1)
            if s1 >= b - 1e-6:
                self._commit()

    def dot(self, x: float, y: float, rad: float) -> None:
        self._commit()
        rr = max(2, int(round(rad * self.s)))
        cv2.circle(self.dots, (int(round(x * 4)), int(round(y * 4))), rr * 4, 235, -1, cv2.LINE_AA, 2)
        self._mark(x - rr - 2, y - rr - 2, x + rr + 2, y + rr + 2)

    def compose(self):
        """Cập nhật page_rgb trong hộp bẩn; trả hộp (x0, y0, x1, y1) hoặc None."""
        b = self.dirty
        self.dirty = None
        if b is None:
            return None
        x0, y0, x1, y1 = b
        sl = (slice(y0, y1), slice(x0, x1))
        rm = self.rm[sl]
        D = self.base[sl] + self.cur[sl].astype(np.float32) / 255 * (rm == self.active)
        col = self.lut[rm]
        m = np.minimum(D, 1)[..., None]
        ex = np.clip(D - 1, 0, 2)[..., None]
        ink = (1 - m * (1 - col)) * np.power(col, self.k * ex)
        ink = np.where(m > 0, ink * self.tex[sl], 1.0)
        rgb = self.paper[sl] * ink
        d = self.dots[sl].astype(np.float32)[..., None] / 255
        rgb = rgb * (1 - d) + self.hl * d
        la = self.la[sl]
        self.page_rgb[sl] = rgb * (1 - la) + self.line * la
        return b

    def run_all(self, events: list[dict]) -> None:
        """Áp toàn bộ sự kiện (trạng thái cuối khung) — dùng cho tờ cũ khi lật trang, ảnh gallery."""
        for e in events:
            if e["k"] == "draw":
                self.draw_range(e["i"], 0, self.cum[e["i"]][-1] + 1)
            elif e["k"] == "dot":
                d = self.plan["dots"][e["j"]]
                self.dot(d["x"] * self.s, d["y"] * self.s, d["rad"])
        self._commit()
        self.dirty = (0, 0, self.rm.shape[1], self.rm.shape[0])
        self.compose()


class Driver:
    """Đi theo lịch: đóng dấu nét tới thời điểm t, và cho tư thế bút (vị trí, độ nhấc, màu)."""

    def __init__(self, events: list[dict], canvas: PageCanvas, plan: dict, t_off: float = 0.0):
        self.t_off = t_off
        self.ev = events
        self.cv = canvas
        self.plan = plan
        self.ei = 0
        self.s_done = 0.0
        self.dot_done = set()
        # độ nhấc đầu/cuối mỗi sự kiện (để nối liền)
        prev = 1.0
        for k, e in enumerate(events):
            e["_l0"] = prev
            nxt = events[k + 1]["k"] if k + 1 < len(events) else "idle"
            if e["k"] in ("draw", "trace"):
                end = 0.0 if e["k"] == "draw" else 0.08
            elif e["k"] == "dot":
                end = 0.15
            elif e["k"] == "move":
                end = 0.0 if nxt == "draw" else (0.15 if nxt == "dot" else (0.08 if nxt == "trace" else 1.0))
            else:
                end = e.get("lift", 1.0)
            e["_l1"] = end
            prev = end

    def advance(self, t: float) -> None:
        cv = self.cv
        while self.ei < len(self.ev):
            e = self.ev[self.ei]
            if e["t0"] > t:
                break
            if e["k"] == "draw":
                L = cv.cum[e["i"]][-1]
                u = 1.0 if e["t1"] <= e["t0"] else min(1.0, (t - e["t0"]) / (e["t1"] - e["t0"]))
                s = L * u
                if s > self.s_done or (u >= 1 and self.s_done == 0):
                    cv.draw_range(e["i"], self.s_done, s if u < 1 else L + 1)
                    self.s_done = s
            elif e["k"] == "dot" and self.ei not in self.dot_done and t >= (e["t0"] + e["t1"]) / 2:
                d = self.plan["dots"][e["j"]]
                cv.dot(d["x"] * cv.s, d["y"] * cv.s, d["rad"])
                self.dot_done.add(self.ei)
            if t >= e["t1"]:
                if e["k"] == "draw":
                    cv._commit()
                self.ei += 1
                self.s_done = 0.0
            else:
                break

    def pose(self, t: float) -> dict:
        """Tư thế bút tại t (đơn vị trang): x, y, lift, c_a, c_b, mix."""
        e = self.ev[min(self.ei, len(self.ev) - 1)]
        if t > e["t1"]:
            e = self.ev[-1]
        u = 0.0 if e["t1"] <= e["t0"] else min(1.0, max(0.0, (t - e["t0"]) / (e["t1"] - e["t0"])))
        k = e["k"]
        lift = e["_l0"] + (e["_l1"] - e["_l0"]) * _ease(u)
        c_a, c_b, mix = e.get("c", -1), None, 0.0
        if k in ("idle",):
            x, y = e["p"]
            ta = t + self.t_off                      # trôi nhẹ theo giây TUYỆT ĐỐI → nối khung trang liền mạch
            x += 4 * math.sin(ta * 0.9) + 2 * math.sin(ta * 2.3)
            y += 3 * math.sin(ta * 0.7 + 1)
        elif k == "switch":
            x, y = e["p"]
            x += 3 * math.sin((t + self.t_off) * 1.1)
            lift = max(lift, math.sin(math.pi * u) ** 0.5)
            c_a, c_b, mix = e["a"], e["b"], _ease((u - 0.3) / 0.4)
        elif k == "move":
            a, b = np.asarray(e["a"], float), np.asarray(e["b"], float)
            p = a + (b - a) * _ease(u)
            x, y = p
            peak = 0.7 if e.get("lift", 1.0) < 1 else 1.0
            lift = max(lift, peak * math.sin(math.pi * u) ** 0.6)
        elif k == "draw":
            P, C = self.cv.paths[e["i"]], self.cv.cum[e["i"]]
            s = C[-1] * u
            j = int(np.clip(np.searchsorted(C, s) - 1, 0, max(0, len(P) - 2)))
            if len(P) == 1:
                q = P[0]
            else:
                w = (s - C[j]) / max(1e-6, C[j + 1] - C[j])
                q = P[j] + (P[j + 1] - P[j]) * min(1.0, max(0.0, w))
            x, y = q[0] / self.cv.s, q[1] / self.cv.s
            lift = 0.0
        elif k == "dot":
            x, y = e["p"]
            lift = 0.25 * (1 - math.sin(math.pi * u))
            c_a = -1
        elif k == "trace":
            P = np.asarray(e["pts"], float)
            C = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
            s = C[-1] * u
            x = float(np.interp(s, C, P[:, 0]))
            y = float(np.interp(s, C, P[:, 1]))
            lift = 0.08
            c_a = -1
        else:
            x, y = e.get("p", (0, 0))
        ta = t + self.t_off
        jx = 0.5 * math.sin(ta * 9.1) + 0.35 * math.sin(ta * 13.7 + 1)
        jy = 0.5 * math.sin(ta * 8.3 + 2) + 0.35 * math.sin(ta * 11.9)
        return {"x": x + jx / max(self.cv.s, 1e-6) * 0.8, "y": y + jy / max(self.cv.s, 1e-6) * 0.8, "lift": lift, "c_a": c_a, "c_b": c_b, "mix": mix}


# ------------------------------------------------------------------ ffmpeg
def _encoder_args(A: dict, threads: int) -> list[str]:
    R = A["render"]
    if R.get("encoder") == "h264_nvenc":
        return ["-c:v", "h264_nvenc", "-preset", "p4", "-cq", str(int(R.get("crf", 20)) + 3), "-pix_fmt", "yuv420p"]
    return ["-c:v", "libx264", "-preset", str(R.get("preset", "veryfast")), "-tune", "animation", "-crf", str(R.get("crf", 20)),
            "-pix_fmt", "yuv420p", "-threads", str(max(1, threads))]


def _open_ffmpeg(out: Path, w: int, h: int, fps: int, A: dict, threads: int) -> subprocess.Popen:
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", str(fps),
           "-i", "-", *_encoder_args(A, threads), "-movflags", "+faststart", str(out)]
    return subprocess.Popen(cmd, stdin=subprocess.PIPE)


# ------------------------------------------------------------------ một khung trang
def _page_and_plan(spec: dict, A: dict, plan_path=None):
    from .families import build_page
    pg = build_page(spec["family"], int(spec["seed"]), spec["aspect"], A, spec["palette"])
    pl = PL.load_or_build(pg, A, Path(plan_path) if plan_path else None)
    return pg, pl


def _book(L: SC.Layout, pg, pl: dict, seed: int, A: dict, label: np.ndarray | None):
    """Tờ giấy của trang (vân giấy riêng, nhãn in) + canvas trang dùng CHUNG vân giấy (không lộ mép vùng tranh)."""
    nb = SC.Notebook(L, A["render"]["paper_rgb"], 0)
    sheet = nb.sheet(seed, label)
    cv = PageCanvas(pg, pl, L.s, nb.page_view(sheet).copy(), A)
    return nb, sheet, cv


def label_for(L: SC.Layout, A: dict, job: dict) -> np.ndarray | None:
    lab = job.get("label")
    if lab is None:
        return None
    from .text import label_ink
    return label_ink(L.label[2], L.label[3], L.f, A, num_text=lab.get("num", ""), title=lab.get("title", ""), seed=int(job.get("seed", 0)))


def render_window(job: dict) -> dict:
    """Render một khung trang ra mp4. job: out, fmt, size, fps, a, b (giây tuyệt đối), page {family, seed, aspect, palette},
    plan_path, prev (None | {page, plan_path, a, b, has_prev}), overlay (None | dict), label (None | {num, title}), desk (chỉ số),
    seed (int), threads, A (tuỳ chọn). Sổ cố định: cùng khổ giấy, cùng vị trí cho mọi trang; lật trang = tờ cũ gập lên qua gáy."""
    t_start = time.time()
    A = job.get("A") or settings()
    fps = int(job["fps"])
    size = tuple(job["size"])
    fmt = job["fmt"]
    n0, n1 = int(round(job["a"] * fps)), int(round(job["b"] * fps))
    nfr = n1 - n0
    T = nfr / fps
    turn = float(A["render"]["page_turn_s"]) if job.get("prev") else 0.0
    pg, pl = _page_and_plan(job["page"], A, job.get("plan_path"))
    L = SC.layout(fmt, size, pg.W, pg.H)
    rest_u = L.to_units(*L.rest)
    ev = PL.schedule(pl, T, A, intro=turn, rest=rest_u, seed=int(job["page"]["seed"]))
    desk_tone = A["render"]["desks"][int(job.get("desk", 0)) % len(A["render"]["desks"])]
    desk = SC.desk(L, desk_tone, int(job.get("seed", 0)))
    vig = SC.vignette(L, float(A["render"]["vignette"]))
    label = label_for(L, A, job)
    nb, sheet, cv = _book(L, pg, pl, int(job["page"]["seed"]), A, label)
    nb.set_page(sheet, cv.page_rgb)
    static = desk.copy()
    nb.composite(static, sheet)
    scene = np.clip(static * vig, 0, 255).astype(np.uint8)
    old_sheet = None
    if job.get("prev"):
        pv = job["prev"]
        pg0, pl0 = _page_and_plan(pv["page"], A, pv.get("plan_path"))
        L0 = SC.layout(fmt, size, pg0.W, pg0.H)
        T0 = (int(round(pv["b"] * fps)) - int(round(pv["a"] * fps))) / fps
        ev0 = PL.schedule(pl0, T0, A, intro=float(A["render"]["page_turn_s"]) if pv.get("has_prev") else 0.0,
                          rest=L0.to_units(*L0.rest), seed=int(pv["page"]["seed"]))
        nb0, old_sheet, cv0 = _book(L0, pg0, pl0, int(pv["page"]["seed"]), A, label)
        cv0.run_all(ev0)
        nb0.set_page(old_sheet, cv0.page_rgb)
    drv = Driver(ev, cv, pl, t_off=n0 / fps)
    mk = SC.Marker(L, A)
    colors = {-1: tuple(pl["pen"]), **{i: tuple(c) for i, c in enumerate(pl["markers"])}}
    ovr = None
    if job.get("overlay"):
        from .text import OverlayRenderer
        ovr = OverlayRenderer(job["overlay"], L.f, A)
    proc = _open_ffmpeg(Path(job["out"]), L.w, L.h, fps, A, int(job.get("threads", 4)))
    px, py = L.page[0], L.page[1]
    try:
        for i in range(nfr):
            t = i / fps
            drv.advance(t)
            b = cv.compose()
            if old_sheet is not None and t < turn:
                fr = desk.copy()
                nb.flip(fr, sheet, old_sheet, t / turn)
                out = np.clip(fr * vig, 0, 255).astype(np.uint8)
            else:
                if b is not None:
                    x0, y0, x1, y1 = b
                    fs = (slice(py + y0, py + y1), slice(px + x0, px + x1))
                    scene[fs] = np.clip(cv.page_rgb[y0:y1, x0:x1] * vig[fs], 0, 255).astype(np.uint8)
                out = scene.copy()
            p = drv.pose(t)
            mx, my = px + p["x"] * L.s, py + p["y"] * L.s
            mk.draw(out, mx, my, p["lift"], p["c_a"], colors[p["c_a"]], p["c_b"], colors.get(p["c_b"]) if p["c_b"] is not None else None, p["mix"])
            if ovr is not None:
                ovr.draw(out, job["a"] + t if not job.get("overlay_rel") else t)
            proc.stdin.write(out.tobytes())
        proc.stdin.close()
        rc = proc.wait()
    except BaseException:
        proc.kill()
        raise
    if rc != 0:
        raise RuntimeError(f"ffmpeg lỗi ({rc}) khi render {job['out']}")
    dt = time.time() - t_start
    return {"out": str(job["out"]), "frames": nfr, "seconds": round(dt, 2), "fps": round(nfr / max(dt, 1e-6), 1), "regions": pg.N}


# ------------------------------------------------------------------ cả video / Shorts
def render_pages(windows: list[dict], out: Path, *, fmt: str = "ngang", size=None, fps=None, overlay: dict | None = None,
                 desk: int = 0, seed: int = 0, parallel: int | None = None, A: dict | None = None, work: Path | None = None,
                 keep_parts: bool = False, label: dict | None = None) -> dict:
    """windows = [{a, b, page: {family, seed, aspect, palette}, plan_path?}] theo thứ tự. Mỗi khung một tiến trình; nối -c copy."""
    A = A or settings()
    R = A["render"]
    fps = int(fps or R["fps"])
    size = tuple(size or (R["size"] if fmt == "ngang" else R["short_size"]))
    par = max(1, int(parallel or R.get("parallel", 3)))
    out = Path(out)
    work = Path(work or out.parent / (out.stem + ".parts"))
    work.mkdir(parents=True, exist_ok=True)
    threads = max(1, (os.cpu_count() or 4) // min(par, len(windows)))
    jobs = []
    for k, w in enumerate(windows):
        prev = None
        if k > 0:
            pw = windows[k - 1]
            prev = {"page": pw["page"], "plan_path": pw.get("plan_path"), "a": pw["a"], "b": pw["b"], "has_prev": k - 1 > 0}
        jobs.append({"out": str(work / f"part{k:02d}.mp4"), "fmt": fmt, "size": size, "fps": fps, "a": w["a"], "b": w["b"], "page": w["page"],
                     "plan_path": w.get("plan_path"), "prev": prev, "overlay": overlay, "label": label, "desk": desk, "seed": seed, "threads": threads, "A": A})
    t0 = time.time()
    if par == 1 or len(jobs) == 1:
        stats = [render_window(j) for j in jobs]
    else:
        with ProcessPoolExecutor(max_workers=min(par, len(jobs))) as ex:
            stats = list(ex.map(render_window, jobs))
    lst = work / "concat.txt"
    lst.write_text("".join(f"file '{Path(j['out']).resolve().as_posix()}'\n" for j in jobs), encoding="utf-8")
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy",
                    "-movflags", "+faststart", str(out)], check=True)
    dt = time.time() - t0
    if not keep_parts:
        import shutil
        shutil.rmtree(work, ignore_errors=True)
    frames = sum(s["frames"] for s in stats)
    return {"out": str(out), "frames": frames, "wall_s": round(dt, 2), "fps": round(frames / max(dt, 1e-6), 1), "parts": stats}


def render_short(page: dict, out: Path, duration: float, *, plan_path=None, seed: str = "short", num_text: str = "", fps=None, size=None,
                 desk: int = 0, A: dict | None = None, label: dict | None = None) -> dict:
    """Shorts 9:16: tua nhanh tô TRỌN trang (trang của khung chứa đoạn clip) trong đúng thời lượng Short. Không phụ đề, không thẻ."""
    from .text import build_overlay
    A = A or settings()
    R = A["render"]
    fps = int(fps or R["fps"])
    size = tuple(size or R["short_size"])
    ov = build_overlay("doc", duration, A, seed=seed, num_text=num_text)
    job = {"out": str(out), "fmt": "doc", "size": size, "fps": fps, "a": 0.0, "b": float(duration), "page": page, "plan_path": plan_path,
           "prev": None, "overlay": ov, "label": label, "desk": desk, "seed": int(sha1("short", seed), 16) % 100000, "threads": os.cpu_count() or 8, "A": A}
    return render_window(job)


def finished_page_rgb(page, plan: dict, s: float, A: dict, seed: int = 0) -> np.ndarray:
    """Ảnh trang đã tô xong (giấy kem, không bàn) — gallery/thumbnail."""
    ph, pw = int(round(page.H * s)), int(round(page.W * s))
    cv = PageCanvas(page, plan, s, SC.paper_texture(pw, ph, A["render"]["paper_rgb"], seed), A)
    cv.run_all(PL.schedule(plan, 600.0, A, rest=(page.W * 1.2, page.H * 0.7)))
    return cv.page_rgb


def lineart_rgb(page, s: float, A: dict, seed: int = 0) -> np.ndarray:
    ph, pw = int(round(page.H * s)), int(round(page.W * s))
    paper = SC.paper_texture(pw, ph, A["render"]["paper_rgb"], seed)
    la = (cv2.resize(page.alpha, (pw, ph), interpolation=cv2.INTER_AREA).astype(np.float32) / 255)[..., None]
    return paper * (1 - la) + np.asarray(A["pages"]["line_rgb"], np.float32) * la


def probe_duration(p: Path) -> float:
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_packets", "-show_entries", "stream=nb_read_packets,r_frame_rate",
                        "-of", "json", str(p)], capture_output=True, text=True, check=True)
    import json
    s = json.loads(r.stdout)["streams"][0]
    num, den = map(int, s["r_frame_rate"].split("/"))
    return int(s["nb_read_packets"]) / (num / den)


def load_plan(path) -> dict:
    return read_json(Path(path))
