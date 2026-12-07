"""Lấy truyện gốc: link Bilibili (tải audio bằng yt-dlp, nhận diện tiếng Trung bằng faster-whisper) hoặc file text."""
from __future__ import annotations

from pathlib import Path

from .config import Config
from .discover_store import record_used_safe as _record_used
from .project import Story
from .util import TitiError, cuda_dlls, log, nfc, whisper_model, write_json, write_text


def _used(st: Story, **kw) -> None:
    """data/discover/used.json — truyện bài tập không ghi (không chiếm nguồn của truyện thật)."""
    if not (getattr(st, "state", None) or {}).get("practice"):
        _record_used(**kw)


def ingest(cfg: Config, st: Story, source: str) -> None:
    out = st.p("source.txt")
    _mark_used(st, source)   # sổ đã dùng ghi NGAY (kể cả truyện bỏ dở) → titi discover không đề xuất lại truyện này
    if Path(source).exists():
        write_text(out, nfc(Path(source).read_text(encoding="utf-8")))
        st.state["source"] = {"type": "file", "ref": str(Path(source).resolve())}
        _used(st, story=st.id, title=Path(source).stem, text=out.read_text(encoding="utf-8"))
    elif "bilibili.com" in source or "b23.tv" in source or source.startswith(("BV", "av")):
        _from_bilibili(cfg, st, source, out)
    elif _is_reddit(source):
        _from_reddit(cfg, st, source, out)
    elif source.startswith("http"):
        audio = _download(cfg, st, source)
        segs = _asr_zh(cfg, audio)
        write_json(st.p("source_asr.json"), segs)
        write_text(out, "\n".join(s["text"] for s in segs))
        st.state["source"] = {"type": "url", "ref": source}
    else:
        raise TitiError("Nguồn phải là link (Bilibili / Reddit / http…) hoặc đường dẫn file .txt")
    n = len(out.read_text(encoding="utf-8"))
    log(f"✔ source.txt · {n} ký tự")
    st.mark("ingest", chars=n)


def _mark_used(st: Story, source: str) -> None:
    """data/discover/used.json: id truyện + bvid (nếu link có; bài Reddit → 'rd_<id>') + ngày — trước mọi bước mạng."""
    import re
    m = re.search(r"BV[0-9A-Za-z]{10}", source)
    key = m.group(0) if m else ""
    if not key and _is_reddit(source):
        from .discover_reddit import PREFIX, post_id
        key = PREFIX + post_id(source)
    _used(st, story=st.id, bvid=key, source="ingest")


def _is_reddit(source: str) -> bool:
    from .discover_reddit import is_reddit
    return is_reddit(source)


def _from_reddit(cfg: Config, st: Story, source: str, out: Path) -> None:
    """Bài chữ Reddit (titi discover reddit): tiêu đề + nội dung bài → source.txt (tiếng Anh, giữ nguyên đoạn)."""
    from .discover_reddit import PREFIX, fetch_post
    it = fetch_post(source, cfg)
    write_text(out, nfc(it["title"].strip() + "\n\n" + it["text"].strip()) + "\n")
    st.state["source"] = {"type": "reddit", "ref": it["link"], "title_en": it["title"], "sub": it["sub"], "author": it["author"],
                          "lang": "en", "words": it["words"]}
    _used(st, story=st.id, bvid=PREFIX + it["id"], title=it["title"], text=it["text"])


def _from_bilibili(cfg: Config, st: Story, source: str, out: Path) -> None:
    """Ưu tiên phụ đề (CC hoặc AI) — nhanh, không cần GPU. P nào không có phụ đề thì tải audio P đó và nhận diện bằng Whisper."""
    from . import bilibili as B

    cli = B.Client(cfg)
    ref = B.parse_ref(source)
    v = B.fetch_info(cli, ref, with_channel=False)
    _used(st, story=st.id, bvid=v.bvid, title=v.title, author=v.owner)
    if not st.p("scout.json").exists():
        write_json(st.p("scout.json"), {"bvid": v.bvid, "title": v.title, "owner": v.owner})
    pages = [ref["p"]] if ref.get("p") else None
    sub = B.fetch_subtitles(cfg, cli, v, pages)
    text_by_page: dict[int, str] = dict(sub["by_page"])
    if text_by_page:   # dấu vân tay phụ đề (~40 dòng đầu) ngay, trước khi tải audio/nhận diện
        _used(st, story=st.id, text=text_by_page[min(text_by_page)])
    if sub["missing"]:
        if not cfg.pipeline["ingest"].get("asr_fallback", True):
            raise TitiError(f"P {sub['missing']} không có phụ đề (bật ingest.asr_fallback để nhận diện bằng Whisper)")
        log(f"P không có phụ đề: {sub['missing']} → tải audio và nhận diện")
        for n in sub["missing"]:
            url = f"https://www.bilibili.com/video/{v.bvid}?p={n}"
            audio = _download(cfg, st, url, name=f"p{n}")
            segs = _asr_zh(cfg, audio)
            text_by_page[n] = (f"【第{n}P】\n" if len(v.pages) > 1 else "") + "\n".join(x["text"] for x in segs)
    if not text_by_page:
        raise TitiError("Không lấy được nội dung truyện (không phụ đề, không nhận diện được)")
    write_text(out, "\n".join(text_by_page[k] for k in sorted(text_by_page)))
    _used(st, story=st.id, text=out.read_text(encoding="utf-8"))
    write_json(st.p("source_subtitles.json"), {k: v for k, v in sub.items() if k != "by_page"})
    st.state["source"] = {"type": "bilibili", "ref": f"https://www.bilibili.com/video/{v.bvid}", "title_zh": v.title,
                          "subtitle_pages": sub["pages"], "asr_pages": sub["missing"]}
    log(f"  phụ đề: {len(sub['pages'])} P · nhận diện: {len(sub['missing'])} P")


def _download(cfg: Config, st: Story, url: str, name: str = "audio") -> Path:
    """Tải audio bằng yt-dlp (thư viện, trong tiến trình). Cookie Bilibili (bilibili.cookie_file) gửi qua header,
    không ghi ra file/dòng lệnh. Chưa đăng nhập Bilibili chỉ trả một phần video dài → kiểm thời lượng sau khi tải."""
    try:
        import yt_dlp
    except ImportError:
        raise TitiError("Thiếu yt-dlp (pip install yt-dlp)") from None
    d = st.p("source")
    d.mkdir(exist_ok=True)
    I = cfg.pipeline["ingest"]
    opts: dict = {"format": I.get("ytdlp_format", "ba/w"), "outtmpl": str(d / f"{name}.%(ext)s"), "noplaylist": True,
                  "quiet": True, "no_warnings": True, "noprogress": True,
                  "postprocessors": [{"key": "FFmpegExtractAudio", "preferredcodec": "wav"}]}
    if I.get("ytdlp_cookies"):
        opts["cookiefile"] = I["ytdlp_cookies"]
    elif cfg.pipeline.get("bilibili", {}).get("browser_for_cookies"):
        opts["cookiesfrombrowser"] = (cfg.pipeline["bilibili"]["browser_for_cookies"],)
    cookie = ""
    if "cookiefile" not in opts and "cookiesfrombrowser" not in opts and "bilibili.com" in url:
        from .bilibili import Client
        cookie = Client(cfg).cookie
    log("Tải audio …" + (" (đã đăng nhập Bilibili)" if cookie or "cookiefile" in opts else ""))
    try:
        with yt_dlp.YoutubeDL(opts) as y:
            if cookie:  # nạp vào cookiejar trong bộ nhớ (extractor Bilibili kiểm đăng nhập qua jar, không qua header)
                load_cookie_string(y.cookiejar, cookie, ".bilibili.com")
            info = y.extract_info(url, download=True) or {}
    except Exception as e:  # noqa: BLE001
        raise TitiError(f"yt-dlp lỗi: {str(e)[-300:]}") from None
    wav = d / f"{name}.wav"
    if not wav.exists():
        raise TitiError("yt-dlp không tạo được audio.wav")
    check_duration(wav, info.get("duration"), float(I.get("min_duration_ratio", 0.97)))
    return wav


def load_cookie_string(jar, cookie: str, domain: str) -> int:
    """Chuỗi "a=1; b=2" (chép từ trình duyệt) → cookie trong jar (http.cookiejar), chỉ trong bộ nhớ."""
    from http.cookiejar import Cookie
    n = 0
    for part in cookie.split(";"):
        k, sep, v = part.strip().partition("=")
        if not sep or not k:
            continue
        jar.set_cookie(Cookie(0, k.strip(), v.strip(), None, False, domain, True, domain.startswith("."), "/", True,
                              True, None, False, None, None, {}))
        n += 1
    return n


def check_duration(wav: Path, expected: float | None, min_ratio: float = 0.97) -> float:
    """Audio tải về ngắn hơn video gốc (Bilibili cắt bản xem thử khi chưa đăng nhập) → báo lỗi thay vì âm thầm mất truyện."""
    got = _probe_duration(wav)
    if expected and got < expected * min_ratio:
        raise TitiError(f"Audio tải về chỉ {got / 60:.1f}/{expected / 60:.1f} phút — Bilibili cắt bản chưa đăng nhập. "
                        "Kiểm tra cookie (bilibili.cookie_file, `titi doctor`) rồi chạy lại.")
    return got


def _probe_duration(p: Path) -> float:
    import subprocess
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)], capture_output=True, text=True)
    try:
        return float(r.stdout.strip())
    except ValueError:
        return 0.0


def _asr_zh(cfg: Config, audio: Path) -> list[dict]:
    try:
        cuda_dlls()
        from faster_whisper import WhisperModel
    except ImportError:
        raise TitiError("Thiếu faster-whisper (pip install faster-whisper)") from None
    I = cfg.pipeline["ingest"]
    log(f"Nhận diện tiếng Trung ({I['asr_model']}, {I['device']}) …")
    model = WhisperModel(whisper_model(I["asr_model"]), device=I["device"], compute_type=I["compute_type"])
    from . import audio as A  # giải mã bằng ffmpeg: tránh lỗi PyAV mới với faster-whisper (metadata_errors)
    segs, _ = model.transcribe(A.load(audio, 16000, 1), language="zh", vad_filter=True, beam_size=5,
                               initial_prompt="以下是普通话的故事朗读。")  # gợi ý dùng chữ giản thể, có dấu câu
    out = []
    for s in segs:
        out.append({"start": round(s.start, 2), "end": round(s.end, 2), "text": s.text.strip()})
    return out
