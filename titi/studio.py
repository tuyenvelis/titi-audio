"""YouTube Studio tự động (Playwright, hồ sơ Chrome đăng nhập sẵn) cho 2 việc API không làm được:

    titi studio login [--profile titi]                       # mở Chrome để chủ kênh đăng nhập MỘT lần (agent không đăng nhập thay)
    titi studio abtest N [--video ID] [--go] [--headed]      # A/B "Title and thumbnail": ô 1 = gói đang chạy, ô 2–3 = gói 2–3
    titi studio related N [--video ID] [--short k=ID …] [--go] [--force] [--headed]   # "Video liên quan" của từng Short → video dài

Mặc định CHẠY THỬ: điền xong, chụp màn hình review/studio/, đóng KHÔNG lưu. `--go` mới bấm lưu và đọc lại để xác nhận.
Không xoá/sửa tiêu đề, mô tả, thumbnail chính; không đụng video khác.

Selector rút từ creator_v2/webauto (github.com/nguyent0810/vietneu-tts, PR #600/#601/#603: studio_abtest.py, studio_related.py),
đo trên Studio thật 11–12/2026, giao diện Anh và Việt. Studio đổi giao diện → lỗi kèm ảnh + HTML ở review/studio/, không bấm mò.

Nguồn mã video: `--video`/`--short` > upload/published.json (do `titi publish` ghi) > registry `youtube_id` (video dài).
Kết quả ghi upload/studio.json.
"""
from __future__ import annotations

import re
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

from .util import ROOT, TitiError, log, read_json, write_json

PROFILES = Path.home() / ".titi_studio"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/143.0.0.0 Safari/537.36")          # UA "HeadlessChrome" → Studio không dựng giao diện
VIDEO_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")
PROFILE = re.compile(r"^[A-Za-z0-9_-]+$")
MAX_THUMB = 2 * 1024 * 1024                       # YouTube từ chối thumbnail > 2 MB

# --- A/B (studio_abtest.py) ---
DIALOG = re.compile(r"Test and compare|Thử nghiệm và so sánh|A/B [Tt]est")
CHIP_BOTH = re.compile(r"^(Title and thumbnail|Tiêu đề và hình thu nhỏ)$")
ADD = re.compile(r"^(Add thumbnail|Thêm hình thu nhỏ)$")
RUNNING = re.compile(r"Test running|Thử nghiệm đang chạy|Test hasn't started|Test not started|Thử nghiệm chưa bắt đầu")
NEW_TEST = re.compile(r"^(New test|Thử nghiệm mới)$")
CONFIRM_NEW = re.compile(r"^(Continue|Tiếp tục)$")
AB_LIMIT = re.compile(r"giới hạn hằng ngày cho việc thử nghiệm|daily limit[^.]{0,40}(test|experiment)", re.I)
DELETED = re.compile(r"Đã xoá thử nghiệm|Đã xóa thử nghiệm|(Test|Experiment) deleted")
CANCEL = re.compile(r"^(Cancel|Huỷ|Hủy)$")
PENDING = re.compile(r"Start a new experiment\?|Bắt đầu thử nghiệm mới\?")
KIND_AB = re.compile(r"^(Thử nghiệm A/B|A/B [Tt]esting|A/B [Tt]est)$")   # bảng chọn kiểu thử (Studio 12/2026)
PICK = re.compile(r"^(Chọn|Select|Choose)$")
CLOSE = '[aria-label="Close"], [aria-label="Đóng"]'

# --- Video liên quan (studio_related.py) ---
LINK = "#linked-video-editor-link"   # ô "Related video" / "Video có liên quan"
SEARCH = "#search-yours"             # ô tìm "Search your videos" trong hộp chọn
CARD = "ytcp-entity-card"            # thẻ video trong hộp chọn
SAVE = "#save button, #save"
UNDO = "#discard"                    # "Undo changes": bỏ thay đổi dở trước khi rời trang (tránh hộp "Leave site?")


# ----------------------------------------------------------------- phần thuần (không trình duyệt, có test)

def check_profile_name(profile: str) -> str:
    if not PROFILE.fullmatch(profile or ""):
        raise TitiError(f"tên hồ sơ không hợp lệ: {profile!r}")
    return profile


def check_vid(vid: str, what: str = "video") -> str:
    if not VIDEO_ID.fullmatch(vid or ""):
        raise TitiError(f"mã {what} không hợp lệ: {vid!r}")
    return vid


def title_key(title: str) -> str:
    """40 ký tự đầu của tiêu đề video dài: thẻ trong hộp chọn và ô Related video đều chứa tiêu đề đầy đủ."""
    return " ".join(str(title or "").split())[:40].rstrip()


def published(st) -> dict:
    """upload/published.json chuẩn hoá về {"long": id|None, "shorts": {k: id}} (chấp nhận vài dạng ghi)."""
    d = read_json(st.p("upload", "published.json"), default={}) or {}
    lo = d.get("long")
    if isinstance(lo, dict):
        lo = lo.get("id")
    lo = lo or d.get("long_id") or d.get("video_id")
    sh = {}
    raw = d.get("shorts") or []
    if isinstance(raw, dict):
        raw = [{"k": k, **(v if isinstance(v, dict) else {"id": v})} for k, v in raw.items()]
    for it in raw:
        if isinstance(it, dict) and it.get("id"):
            sh[int(it.get("k") or len(sh) + 1)] = it["id"]
    return {"long": lo, "shorts": sh}


def registry_youtube_id(cfg, st):
    try:
        from .project import Registry
        it = Registry(cfg).data.get("items", {}).get(str(getattr(st, "index", "") or ""), {})
        return it.get("youtube_id")
    except Exception:
        return None


def long_video(cfg, st, override: str | None = None) -> str:
    vid = override or published(st)["long"] or registry_youtube_id(cfg, st)
    if not vid:
        raise TitiError(f"{st.id}: chưa biết mã video dài — truyền --video <ID> (hoặc chạy titi publish trước)")
    return check_vid(vid, "video dài")


def parse_short_args(items) -> dict:
    out = {}
    for s in items or []:
        m = re.fullmatch(r"(\d+)=([A-Za-z0-9_-]{11})", s.strip())
        if not m:
            raise TitiError(f"--short phải dạng k=ID (vd 1=abcdEFGhijk): {s!r}")
        out[int(m.group(1))] = m.group(2)
    return out


def ab_packs(st) -> list[dict]:
    """3 gói A/B từ upload/metadata.json (ab: [{n, title}], gói đầu = mặc định đang chạy) + upload/ab/goi_N/thumbnail.png.
    Gói không có tiêu đề hoặc ảnh → lỗi (không ghép chéo, không bỏ qua im lặng)."""
    meta = read_json(st.p("upload", "metadata.json"), default={}) or {}
    packs = meta.get("ab") or []
    if len(packs) < 2:
        raise TitiError(f"{st.id}: metadata.json có {len(packs)} gói A/B — cần ≥ 2")
    out = []
    for p in packs[:3]:
        n, title = int(p["n"]), " ".join(str(p.get("title") or "").split())
        img = st.p("upload", "ab", f"goi_{n}", "thumbnail.png")
        if not title or len(title) > 100 or "<" in title or ">" in title:
            raise TitiError(f"gói {n}: tiêu đề rỗng / > 100 ký tự / có < >: {title!r}")
        if not img.is_file() or img.stat().st_size == 0:
            raise TitiError(f"gói {n}: thiếu ảnh {img}")
        out.append({"n": n, "title": title, "thumb": img})
    if len({p["title"] for p in out}) != len(out):
        raise TitiError("hai gói A/B trùng tiêu đề")
    if len({p["thumb"].read_bytes() for p in out}) != len(out):
        raise TitiError("hai gói A/B trùng ảnh")
    return out


def fit_thumb(path: Path, tmpdir: Path) -> Path:
    """Ảnh > 2 MB → JPEG cùng kích thước (chất lượng giảm dần tới khi ≤ 2 MB). Không đổi nội dung ảnh."""
    if path.stat().st_size <= MAX_THUMB:
        return path
    from PIL import Image
    im = Image.open(path).convert("RGB")
    out = tmpdir / f"{path.parent.name}_{path.stem}.jpg"
    for q in (95, 92, 90, 87, 84, 80, 75):
        im.save(out, "JPEG", quality=q, optimize=True)
        if out.stat().st_size <= MAX_THUMB:
            return out
    raise TitiError(f"không nén được {path} xuống ≤ 2 MB")


def shorts_plan(st, overrides: dict | None = None) -> list[dict]:
    """[{k, id, title}] các Short cần gắn: mã từ --short > published.json; tiêu đề từ shorts/shorts.json (để ghi sổ/báo cáo)."""
    ids = dict(published(st)["shorts"])
    ids.update(overrides or {})
    titles = {int(s.get("k", i + 1)): s.get("title", "")
              for i, s in enumerate(read_json(st.p("shorts", "shorts.json"), default=[]) or [])}
    rows = [{"k": k, "id": check_vid(v, f"Short {k}"), "title": titles.get(k, "")} for k, v in sorted(ids.items())]
    if not rows:
        raise TitiError(f"{st.id}: chưa có mã Short — truyền --short k=ID (hoặc chạy titi publish trước)")
    return rows


def long_title(st) -> str:
    meta = read_json(st.p("upload", "metadata.json"), default={}) or {}
    t = (meta.get("ab") or [{}])[0].get("title") or meta.get("title") or ""
    if not t:
        raise TitiError(f"{st.id}: metadata.json chưa có tiêu đề video dài")
    return t


def linked_empty(text: str) -> bool:
    """Ô Video liên quan còn trống? Chữ đọc được có kèm nhãn ô ("Video có liên quan Không có", "Related video None")."""
    t = re.sub(r"^(Video có liên quan|Video liên quan|Related video)\s*", "", " ".join((text or "").split()), flags=re.I)
    return not t or bool(re.match(r"(None|Không có|Thêm|Add)\b", t, flags=re.I))


def record(st, kind: str, key: str, state: str, extra: dict | None = None) -> None:
    f = st.p("upload", "studio.json")
    d = read_json(f, default={}) or {}
    d.setdefault(kind, {})[key] = {"state": state, "at": datetime.now(timezone.utc).isoformat(timespec="seconds"), **(extra or {})}
    write_json(f, d)


# ----------------------------------------------------------------- trình duyệt

def _shots_dir() -> Path:
    d = ROOT / "review" / "studio"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _wait(cond, timeout=20.0, step=0.5) -> bool:
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        try:
            if cond():
                return True
        except Exception:
            pass
        time.sleep(step)
    try:
        return bool(cond())
    except Exception:
        return False


def _select_all() -> str:
    return "Meta+A" if sys.platform == "darwin" else "Control+A"


class Studio:
    """Một phiên Chrome hồ sơ riêng (~/.titi_studio/<profile>)."""

    def __init__(self, profile: str = "titi", headless: bool = True, authuser: int | None = None):
        self.profile = check_profile_name(profile)
        self.headless = headless
        self.q = f"?authuser={authuser}" if authuser is not None else ""
        self._pw = self.ctx = self.page = None

    def __enter__(self):
        d = PROFILES / self.profile
        if not d.is_dir():
            raise TitiError(f"chưa có hồ sơ {d}: chạy `titi studio login` trước (chủ kênh tự đăng nhập)")
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            raise TitiError("thiếu playwright: pip install playwright (dùng Chrome có sẵn trên máy, không cần playwright install)")
        self._pw = sync_playwright().start()
        self.ctx = self._pw.chromium.launch_persistent_context(
            str(d), channel="chrome", headless=self.headless, user_agent=UA, viewport={"width": 1400, "height": 950},
            args=["--disable-blink-features=AutomationControlled"])
        self.page = self.ctx.pages[0] if self.ctx.pages else self.ctx.new_page()
        return self

    def __exit__(self, *exc):
        try:
            if self.ctx:
                self.ctx.close()
        finally:
            if self._pw:
                self._pw.stop()

    def shot(self, tag: str) -> Path:
        f = _shots_dir() / f"{tag}.png"
        self.page.screenshot(path=str(f))
        return f

    def dump(self, tag: str) -> str:
        """Ảnh + HTML khi lỗi giao diện, để sửa selector chứ không bấm mò."""
        try:
            self.shot(tag)
            (_shots_dir() / f"{tag}.html").write_text(self.page.content(), encoding="utf-8")
        except Exception:
            pass
        return str(_shots_dir() / tag)

    def open_edit(self, vid: str) -> None:
        self.page.goto(f"https://studio.youtube.com/video/{vid}/edit{self.q}", wait_until="domcontentloaded")

    def vis(self, loc):
        return loc.locator("visible=true").first

    def shown(self, pattern, timeout=6.0) -> bool:
        loc = self.page.get_by_text(pattern).locator("visible=true")
        return _wait(lambda: loc.count() > 0, timeout)

    def close_dialog(self) -> None:
        btn = self.page.locator(CLOSE).locator("visible=true")
        if btn.count():
            btn.first.click()
        else:
            self.page.keyboard.press("Escape")

    # ---------------- A/B tiêu đề + thumbnail
    def clear_test(self, vid: str) -> str:
        """Xóa thử nghiệm A/B đang đặt (YouTube không cho đổi tiêu đề khi còn thử nghiệm). Studio xóa NGAY khi bấm Tiếp tục,
        không cần Lưu. Trả "cleared" hoặc "none" (không có thử nghiệm)."""
        pg = self.page
        self.open_edit(vid)
        ab = pg.locator("#ab-test-button button").first
        ab.wait_for(timeout=45000)
        time.sleep(3)
        ab.click()
        time.sleep(4)
        new = pg.get_by_role("button", name=NEW_TEST).locator("visible=true")
        if not new.count():
            return "none"
        new.first.click()
        time.sleep(3)
        self.vis(pg.get_by_role("button", name=CONFIRM_NEW)).click()
        if not self.shown(DELETED, 20):
            raise TitiError("bấm Tiếp tục rồi nhưng Studio không báo đã xóa thử nghiệm")
        self.shot(f"{vid}_abtest_cleared")
        return "cleared"

    def abtest(self, vid: str, packs: list[dict], go: bool) -> str:
        """Ô 1 = gói đang chạy (tiêu đề + thumbnail chính của video, KHÔNG đổi); ô 2–3 = gói 2–3, mỗi ô một cặp tiêu đề + ảnh.
        Trả "running" (đã có thử nghiệm), "limit" (hết lượt thử trong ngày của kênh), "old-test" (có báo cáo cũ, chạy thử không xoá), "dry" hoặc "set"."""
        pg, extra = self.page, packs[1:3]
        self.open_edit(vid)
        ab = pg.locator("#ab-test-button button").first
        ab.wait_for(timeout=45000)
        time.sleep(3)
        ab.click()
        time.sleep(4)
        if self.shown(RUNNING):
            self.shot(f"{vid}_abtest_already")
            return "running"
        if self.shown(PENDING, 3):
            self.vis(pg.get_by_role("button", name=CANCEL)).click()
            self.shot(f"{vid}_abtest_already")
            return "running"
        new = pg.get_by_role("button", name=NEW_TEST).locator("visible=true")
        if new.count():
            new.first.click()
            time.sleep(3)
            ok = pg.get_by_role("button", name=CONFIRM_NEW).locator("visible=true")
            if ok.count():
                self.shot(f"{vid}_abtest_confirm_new")
                if not go:
                    self.vis(pg.get_by_role("button", name=CANCEL)).click()
                    return "old-test"
                ok.first.click()
                time.sleep(3)
        kind = pg.get_by_text(KIND_AB).locator("visible=true")
        if kind.count():                       # Studio mới: "Thử nghiệm" mở bảng chọn (thumbnail thích ứng / A/B) → chọn A/B
            row = pg.locator("*", has=kind.first).filter(has=pg.get_by_role("button", name=PICK)).last
            row.get_by_role("button", name=PICK).first.click()
            time.sleep(3)
        self.vis(pg.get_by_text(DIALOG)).wait_for(timeout=20000)
        self.vis(pg.get_by_text(CHIP_BOTH)).click()
        adds = pg.get_by_text(ADD).locator("visible=true")
        if not _wait(lambda: adds.count() > 0, 10) and AB_LIMIT.search(pg.content()):   # nút mờ, bấm không đổi sang tab có ảnh
            self.shot(f"{vid}_abtest_limit")
            self.close_dialog()
            return "limit"
        for i, p in enumerate(extra):
            n = i + 2
            box = self.vis(pg.locator(f'[contenteditable=true][aria-label="Add title {n}"], '
                                      f'[contenteditable=true][aria-label="Thêm tiêu đề {n}"]'))
            box.wait_for(timeout=15000)
            box.click()
            pg.keyboard.press(_select_all())
            pg.keyboard.press("Backspace")
            pg.keyboard.type(p["title"], delay=5)
            if not _wait(lambda: " ".join(box.inner_text().split()) == p["title"], 10):
                raise TitiError(f"ô tiêu đề {n} không khớp: {box.inner_text().strip()!r}")
        with tempfile.TemporaryDirectory() as td:
            for p in extra:
                before = adds.count()
                if before == 0:
                    raise TitiError("không còn ô 'Add thumbnail' trống")
                with pg.expect_file_chooser(timeout=15000) as fc:
                    adds.first.click()
                fc.value.set_files(str(fit_thumb(p["thumb"], Path(td))))
                if not _wait(lambda: adds.count() < before, 30):          # chờ ô nhận ảnh rồi mới tải ảnh kế
                    raise TitiError(f"ô thumbnail chưa nhận ảnh gói {p['n']} sau 30 s")
        self.shot(f"{vid}_abtest_filled")
        set_test = self.vis(pg.locator("#set-test-button button"))
        if not _wait(set_test.is_enabled, 90):                             # nút chỉ bật khi ảnh tải xong
            raise TitiError("nút đặt thử nghiệm vẫn khoá sau khi tải thumbnail")
        if not go:
            self.close_dialog()
            return "dry"
        set_test.click()
        time.sleep(4)
        save = pg.locator("#save button").first
        if not save.is_enabled():
            raise TitiError("đặt thử nghiệm xong nhưng nút Lưu không bật")
        save.click()                                                       # PHẢI Lưu, không thì thử nghiệm mất khi rời trang
        if not _wait(lambda: not save.is_enabled(), 30):
            raise TitiError("Lưu chưa xong sau 30 s")
        time.sleep(2)
        pg.reload()
        ab = pg.locator("#ab-test-button button").first
        ab.wait_for(timeout=45000)
        time.sleep(4)
        ab.click()
        time.sleep(5)
        self.shot(f"{vid}_abtest_verify")
        if not (self.shown(RUNNING, 15) or self.shown(PENDING, 3)):
            raise TitiError("đã Lưu nhưng mở lại không thấy thử nghiệm (xem ảnh verify)")
        if self.shown(PENDING, 1):
            self.vis(pg.get_by_role("button", name=CANCEL)).click()
        return "set"

    # ---------------- Video liên quan
    def linked_text(self, want: str | None = None, wait: int = 15) -> str:
        pg = self.page
        pg.locator(LINK).first.wait_for(state="attached", timeout=15000)
        text = ""
        for _ in range(wait if want else 1):
            text = " ".join(pg.locator(LINK).first.inner_text().split())
            if not want or want in text:
                break
            time.sleep(1)
        return text

    def related(self, short: str, long_title_: str, go: bool, force: bool = False) -> str:
        """Trả "already" (đã trỏ đúng), "other" (đang trỏ video khác, không có --force), "dry" hoặc "saved"."""
        pg, key = self.page, title_key(long_title_)
        self.open_edit(short)
        time.sleep(2)
        cur = self.linked_text(key, wait=5)
        self.last_linked = cur
        if key in cur:
            return "already"
        if not linked_empty(cur) and not force:
            self.shot(f"{short}_related_other")
            return "other"
        try:
            pg.locator(LINK).first.click()
            pg.locator(SEARCH).first.wait_for(timeout=15000)
            pg.locator(SEARCH).first.fill(key)
            pg.keyboard.press("Enter")
            card = pg.locator(CARD).filter(has_text=key).first
            card.wait_for(timeout=15000)
            time.sleep(1)
            card.click()
            if key not in self.linked_text(key, wait=8):
                raise TitiError(f"ô Video liên quan chưa đổi sang «{key}»")
            self.shot(f"{short}_related_filled")
            if not go:
                self._undo()
                return "dry"
            pg.locator(SAVE).first.click()
            time.sleep(5)
            pg.reload()
            time.sleep(3)
            if key not in self.linked_text(key, wait=15):
                raise TitiError("Lưu xong nhưng tải lại không thấy Video liên quan")
            return "saved"
        except Exception:
            self._undo()
            raise

    def _undo(self) -> None:
        for loc in (self.page.locator(UNDO), self.page.get_by_role("button", name=re.compile(r"Undo changes|Hủy thay đổi|Huỷ thay đổi"))):
            try:
                if loc.count():
                    loc.first.click()
                    return
            except Exception:
                pass


# ----------------------------------------------------------------- lệnh

def login(profile: str = "titi") -> None:
    check_profile_name(profile)
    d = PROFILES / profile
    d.mkdir(parents=True, exist_ok=True)
    from playwright.sync_api import sync_playwright
    log(f"Mở Chrome hồ sơ {d}. Chủ kênh tự đăng nhập YouTube Studio đúng kênh Ti Ti Audio, rồi ĐÓNG cửa sổ để lưu.")
    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(str(d), channel="chrome", headless=False, user_agent=UA,
                                                   viewport={"width": 1400, "height": 950},
                                                   args=["--disable-blink-features=AutomationControlled"])
        try:
            page = ctx.pages[0] if ctx.pages else ctx.new_page()
            page.goto("https://studio.youtube.com/")
            page.wait_for_event("close", timeout=0)
        finally:
            ctx.close()


def run_abtest(cfg, st, video=None, go=False, headless=True, profile="titi", authuser=None) -> str:
    vid = long_video(cfg, st, video)
    packs = ab_packs(st)
    log(f"A/B {st.id} video {vid}: ô 1 = gói {packs[0]['n']} (đang chạy, không đổi); "
        + "; ".join(f"ô {i + 2} = gói {p['n']} «{p['title']}»" for i, p in enumerate(packs[1:3])))
    with Studio(profile, headless, authuser) as s:
        try:
            state = s.abtest(vid, packs, go)
        except Exception as e:
            where = s.dump(f"{vid}_abtest_fail")
            raise TitiError(f"A/B lỗi: {e} — ảnh/HTML: {where}.png/.html")
    record(st, "abtest", vid, state, {"packs": [p["n"] for p in packs]})
    log({"running": f"✔ {vid}: đã có thử nghiệm — không đụng",
         "old-test": f"⚠ {vid}: có báo cáo thử nghiệm cũ — chạy thử không xoá; --go sẽ xoá báo cáo cũ để đặt thử mới",
         "dry": f"✔ {vid}: chạy thử xong (đã điền, KHÔNG lưu) — ảnh review/studio/{vid}_abtest_filled.png; thêm --go để đặt thật",
         "limit": f"⚠ {vid}: YouTube hết lượt thử A/B trong ngày của kênh — đặt lại sau 24 giờ (kho đang mở thì máy tự làm bù)",
         "set": f"✔ {vid}: đã đặt thử nghiệm A/B tiêu đề + thumbnail"}[state])
    return state


def run_related(cfg, st, video=None, shorts=None, go=False, force=False, headless=True, profile="titi", authuser=None) -> dict:
    long_id = long_video(cfg, st, video)
    title = long_title(st)
    rows = shorts_plan(st, parse_short_args(shorts))
    out, fails = {}, 0
    with Studio(profile, headless, authuser) as s:
        for r in rows:
            try:
                state = s.related(r["id"], title, go, force)
                fails = 0
            except Exception as e:
                fails += 1
                where = s.dump(f"{r['id']}_related_fail")
                log(f"  ✘ Short {r['k']} ({r['id']}): {e} — ảnh/HTML: {where}.png/.html")
                out[r["k"]] = "error"
                if fails >= 3:
                    raise TitiError("3 lỗi liên tiếp — dừng. Kiểm cửa sổ Chrome / giao diện Studio.")
                continue
            out[r["k"]] = state
            record(st, "related", r["id"], state, {"k": r["k"], "long": long_id})
            log({"already": f"  ✔ Short {r['k']} ({r['id']}): đã trỏ đúng video dài",
                 "other": f"  ⚠ Short {r['k']} ({r['id']}): ô Video liên quan đang là «{getattr(s, 'last_linked', '')}» — không đổi (đúng là ô trống thì báo để sửa nhận diện; thay thật: --force)",
                 "dry": f"  ✔ Short {r['k']} ({r['id']}): chạy thử xong (chọn đúng, KHÔNG lưu)",
                 "saved": f"  ✔ Short {r['k']} ({r['id']}): đã gắn Video liên quan → {long_id}"}[state])
    return out


def cmd_studio(cfg, a):
    from .project import Story
    if a.action == "login":
        login(a.profile)
        return
    if not a.id:
        raise TitiError("cần số truyện: titi studio abtest|related N")
    st = Story(cfg, a.id)
    kw = dict(go=a.go, headless=not a.headed, profile=a.profile, authuser=a.authuser)
    if a.action == "abtest":
        run_abtest(cfg, st, a.video, **kw)
    else:
        run_related(cfg, st, a.video, a.short, force=a.force, **kw)


def add_parser(sp) -> None:
    s = sp.add_parser("studio", help="YouTube Studio tự động (Playwright): login | abtest N (A/B tiêu đề+thumbnail) | related N "
                                     "(Video liên quan cho Short); mặc định chạy thử không lưu, --go mới lưu")
    s.add_argument("action", choices=["login", "abtest", "related"])
    s.add_argument("id", nargs="?")
    s.add_argument("--video", help="mã video dài (mặc định: upload/published.json hoặc registry youtube_id)")
    s.add_argument("--short", action="append", metavar="k=ID", help="related: mã Short thứ k (lặp lại được)")
    s.add_argument("--go", action="store_true", help="lưu thật (mặc định chỉ điền + chụp màn hình rồi đóng)")
    s.add_argument("--force", action="store_true", help="related: thay cả Short đang trỏ video khác")
    s.add_argument("--headed", action="store_true", help="hiện cửa sổ Chrome (mặc định headless)")
    s.add_argument("--profile", default="titi", help="hồ sơ Chrome trong ~/.titi_studio (mặc định titi)")
    s.add_argument("--authuser", type=int, help="tài khoản Google thứ mấy trong hồ sơ sở hữu kênh (nếu đăng nhập nhiều tài khoản)")
    s.set_defaults(fn=cmd_studio)
