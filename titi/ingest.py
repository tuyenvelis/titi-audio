"""Lấy truyện gốc: link Bilibili (tải audio bằng yt-dlp, nhận diện tiếng Trung bằng faster-whisper) hoặc file text."""
from __future__ import annotations

import shutil
from pathlib import Path

from .config import Config
from .project import Story
from .util import TitiError, cuda_dlls, log, nfc, run, whisper_model, write_json, write_text


def ingest(cfg: Config, st: Story, source: str) -> None:
    out = st.p("source.txt")
    if Path(source).exists():
        write_text(out, nfc(Path(source).read_text(encoding="utf-8")))
        st.state["source"] = {"type": "file", "ref": str(Path(source).resolve())}
    elif "bilibili.com" in source or "b23.tv" in source or source.startswith(("BV", "av")):
        _from_bilibili(cfg, st, source, out)
    elif source.startswith("http"):
        audio = _download(cfg, st, source)
        segs = _asr_zh(cfg, audio)
        write_json(st.p("source_asr.json"), segs)
        write_text(out, "\n".join(s["text"] for s in segs))
        st.state["source"] = {"type": "url", "ref": source}
    else:
        raise TitiError("Nguồn phải là link (http…) hoặc đường dẫn file .txt")
    n = len(out.read_text(encoding="utf-8"))
    log(f"✔ source.txt · {n} ký tự")
    st.mark("ingest", chars=n)


def _from_bilibili(cfg: Config, st: Story, source: str, out: Path) -> None:
    """Ưu tiên phụ đề (CC hoặc AI) — nhanh, không cần GPU. P nào không có phụ đề thì tải audio P đó và nhận diện bằng Whisper."""
    from . import bilibili as B

    cli = B.Client(cfg)
    ref = B.parse_ref(source)
    v = B.fetch_info(cli, ref, with_channel=not st.p("scout.json").exists())
    if not st.p("scout.json").exists():
        write_json(st.p("scout.json"), {"bvid": v.bvid, "title": v.title, **B.score(cfg, v)})
    pages = [ref["p"]] if ref.get("p") else None
    sub = B.fetch_subtitles(cfg, cli, v, pages)
    text_by_page: dict[int, str] = dict(sub["by_page"])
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
    write_json(st.p("source_subtitles.json"), {k: v for k, v in sub.items() if k != "by_page"})
    st.state["source"] = {"type": "bilibili", "ref": f"https://www.bilibili.com/video/{v.bvid}", "title_zh": v.title,
                          "subtitle_pages": sub["pages"], "asr_pages": sub["missing"]}
    log(f"  phụ đề: {len(sub['pages'])} P · nhận diện: {len(sub['missing'])} P")


def _download(cfg: Config, st: Story, url: str, name: str = "audio") -> Path:
    if not shutil.which("yt-dlp"):
        raise TitiError("Thiếu yt-dlp (pip install yt-dlp)")
    d = st.p("source")
    d.mkdir(exist_ok=True)
    cmd = ["yt-dlp", "--no-playlist", "-f", "bestaudio", "-x", "--audio-format", "wav", "-o", str(d / f"{name}.%(ext)s"), url]
    if cfg.pipeline["ingest"].get("ytdlp_cookies"):
        cmd[1:1] = ["--cookies", cfg.pipeline["ingest"]["ytdlp_cookies"]]
    elif cfg.pipeline.get("bilibili", {}).get("browser_for_cookies"):
        cmd[1:1] = ["--cookies-from-browser", cfg.pipeline["bilibili"]["browser_for_cookies"]]
    log("Tải audio …")
    run(cmd)
    wav = d / f"{name}.wav"
    if not wav.exists():
        raise TitiError("yt-dlp không tạo được audio.wav")
    return wav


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
