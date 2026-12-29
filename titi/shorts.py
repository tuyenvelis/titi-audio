"""Dựng Shorts / TikTok (MỘT bản dùng chung) theo shorts/plan.json — Short là MỘT KHÚC TRUYỆN LIỀN, chọn sau giọng ở
`titi.shorts_plan` (docs/RULES.md §7, chủ kênh 02/12/2026).

- Âm thanh: ghép đúng file giọng từng câu theo đúng thứ tự kịch bản, nghỉ giữa câu theo plan (`gap`), tăng tốc đều cả Short giữ cao
  độ khi cần (atempo, `speed` ≤ ×1,3), master cùng độ lớn video dài. Không đọc lại giọng, không đổi script.txt.
- Hình: khung dọc 9:16, cùng bộ dựng tranh tô màu (titi/art). MỖI Short có TRANG TÔ RIÊNG chọn qua sổ chống trùng (không dùng chung
  giữa các Short, không lấy trang của video dài), số trang theo thời lượng đúng luật video dài (`art.story.prepare`); nhãn sổ hiện
  TRỌN tên truyện (viết thường kiểu câu, xuống dòng theo luật thumbnail) + chữ trôi chống reup.
- KHÔNG phụ đề, KHÔNG chữ móc. Kết ngang, không kêu gọi.
- Bìa: 5 khung đầu = ảnh bìa 9:16 cùng mẫu thumbnail, chữ = tiêu đề Short (`thumb.short_cover`, chủ kênh 03/12/2026).
"""
from __future__ import annotations

import re
from pathlib import Path

import numpy as np

from .config import Config
from .project import Story
from .util import ffmpeg, log, read_json, sha1, write_json, write_text
from .adapt.common import file_sha
from .visual import _art_code_hash, audio_bitrate, label_of, mux


def proper_names(st: Story) -> list[str]:
    """Tên riêng theo bảng Việt hóa (người: họ tên / tên / họ; công ty; địa danh; tổ chức) + tên kênh — giữ viết hoa khi viết thường."""
    loc = read_json(st.p("adapt", "localization.json"), default={}) or {}
    out = ["Ti Ti Audio"]
    for pz in loc.get("persons") or []:
        out += [str(pz.get(k) or "") for k in ("name", "given", "surname")]
    for key in ("companies", "places", "orgs"):
        for e in loc.get(key) or []:
            for part in re.split(r"[,/()]", str(e.get("vn") or e.get("name") or "")):
                part = re.sub(r"^(nhà họ|tập đoàn nhà họ|công ty)\s+", "", part.strip(), flags=re.I)
                if part and part[0].isupper():
                    out.append(part)
    return [x for x in dict.fromkeys(out) if x]


def label_names(st: Story, name: str) -> list[str]:
    """Tên riêng được viết hoa trên nhãn. Tên MỘT chữ dễ trùng chữ thường ("Tài" ↔ "nữ tổng tài") nên chỉ giữ khi lượt viết tiêu đề
    khai câu đó có nhắc tên người ấy (hooks.json → candidates[].names). Số 16, 29/12/2026: "vợ tổng Tài", "mua Máu"."""
    hk = read_json(st.p("upload", "hooks.json"), default={}) or {}
    used = {str(x) for c in hk.get("candidates") or [] if str(c.get("text") or "").casefold() == name.casefold() for x in c.get("names") or []}
    return [n for n in proper_names(st) if len(n.split()) > 1 or n in used]


def short_label(cfg: Config, st: Story) -> dict:
    """Nhãn trên Short: tên truyện hiện TRỌN, VIẾT THƯỜNG kiểu câu (chỉ hoa đầu câu + tên riêng), xuống dòng theo LUẬT NGẮT DÒNG
    CỦA THUMBNAIL — ở ranh giới cụm nghĩa mà thumbnail đã cắt cho chính câu móc này (upload/ab/*/spec.json), không thì cắt cụm theo
    bảng `compounds` (thumb.fallback_phrases). Chủ kênh 02/12/2026."""
    from .textnorm import sentence_case
    from .util import nfc
    lab = dict(label_of(st))
    name = " ".join(str(lab.get("title") or "").split("|")[0].split())
    units = None
    for f in [*sorted(st.p("upload", "ab").glob("*/spec.json")), st.p("upload", "thumb_spec.json")]:
        d = read_json(f, default={}) or {}
        if d.get("phrases") and nfc(str(d.get("hook") or "")).split() == nfc(name.upper()).split():
            units = list(d["phrases"])
            break
    if not units:
        from .thumb import fallback_phrases, settings as thumb_settings
        units = fallback_phrases(name.upper(), thumb_settings(cfg))
    lab.update(title=sentence_case(name, label_names(st, name)), full=True, units=units)
    return lab

from .shorts_plan import PRE_S, TAIL_S   # lặng đầu / cuối Short — cùng số với ước lượng trần độ dài


def layout(sh: dict, durs: dict[int, float]) -> tuple[list[dict], float]:
    """Mốc từng lượt đọc TRƯỚC khi tăng tốc: [{id, start, end}], tổng (giây)."""
    t, seq = PRE_S, []
    order = sh["order"]
    for j, i in enumerate(order):
        seq.append({"id": i, "start": round(t, 3), "end": round(t + durs[i], 3)})
        t += durs[i] + (float(sh["gap"]) if j + 1 < len(order) else 0.0)
    return seq, round(t + TAIL_S, 3)


def _scene_mode(st: Story) -> bool:
    return (read_json(st.p("voice", "lines.json"), default={}) or {}).get("mode") == "scene"


def _scene_audio(cfg: Config, st: Story, sh: dict, out: Path) -> tuple[list[dict], float]:
    """Đọc theo khúc: Short = phần LIỀN của từng file khúc từ mốc câu đầu tới mốc câu cuối (mốc đã đặt ở chỗ lặng), các khúc nối
    với nghỉ như video dài. Không chuẩn mức từng câu, không tăng tốc."""
    from . import audio as A
    L = {int(l["lineno"]): l for l in read_json(st.p("voice", "lines.json"))["lines"]}
    runs: list[list[dict]] = []
    for i in sh["order"]:
        l = L[i]
        if runs and runs[-1][-1]["file"] == l["file"]:
            runs[-1].append(l)
        else:
            runs.append([l])
    G = (cfg.pipeline.get("timeline") or {}).get("gaps") or {}
    parts, seq, t = [np.zeros(int(PRE_S * A.SR), np.float32)], [], PRE_S
    for n, r in enumerate(runs):
        x = A.load(st.p("voice", r[0]["file"]), A.SR, 1)
        a, b = float(r[0]["offset"]), float(r[-1]["offset"]) + float(r[-1]["duration"])
        seg = x[int(a * A.SR):int(b * A.SR)]
        for l in r:
            s0 = t + float(l["offset"]) - a
            seq.append({"id": int(l["lineno"]), "start": round(s0, 3), "end": round(s0 + float(l["duration"]), 3)})
        parts.append(seg)
        t += len(seg) / A.SR
        if n + 1 < len(runs):            # khúc kế cùng cảnh: nghỉ như video dài (gaps.line); đổi cảnh: gaps.scene
            gap = float(G.get("line", 0.28) if runs[n + 1][0].get("scene") == r[-1].get("scene") else G.get("scene", 1.0))
            parts.append(np.zeros(int(gap * A.SR), np.float32))
            t += gap
    parts.append(np.zeros(int(TAIL_S * A.SR), np.float32))
    raw = out.with_suffix(".raw.wav")
    A.save_wav(raw, np.concatenate(parts))
    M = cfg.pipeline.get("mix") or {}
    A.master(raw, out, float(M.get("master_lufs", -14)), float(M.get("master_tp", -1.5)))
    raw.unlink(missing_ok=True)
    return seq, round(t + TAIL_S, 3)


def build_audio(cfg: Config, st: Story, sh: dict, files: dict[int, str], out: Path) -> tuple[list[dict], float]:
    from . import audio as A
    T = cfg.pipeline["tts"]
    lv = (float(T.get("line_target_rms_db", -20)), float(T.get("line_peak_db", -1.0)))
    if _scene_mode(st):                  # đọc cả cảnh (chủ kênh 18/12/2026): khúc liền của file cảnh
        return _scene_audio(cfg, st, sh, out)
    segs = {i: (A.load(st.p("voice", files[i])) if T.get("raw") else A.level_line(A.load(st.p("voice", files[i])), *lv)[0])
            for i in set(sh["order"])}   # mọi câu cùng mức như video dài; đọc thô: giữ nguyên câu
    durs = {i: len(a) / A.SR for i, a in segs.items()}
    seq, total = layout(sh, durs)
    buf = np.zeros(int(round(total * A.SR)) + 1, np.float32)
    for x in seq:
        a = segs[x["id"]]
        s = int(round(x["start"] * A.SR))
        buf[s:s + len(a)] += a[:len(buf) - s]
    raw, fast = out.with_suffix(".raw.wav"), out.with_suffix(".fast.wav")
    A.save_wav(raw, buf)
    chain = A.stretch_chain(float(sh["speed"]))
    if chain:
        ffmpeg("-i", str(raw), "-af", chain, "-ar", str(A.SR), "-c:a", "pcm_s24le", str(fast))
    else:
        raw.replace(fast)
    M = cfg.pipeline.get("mix") or {}
    A.master(fast, out, float(M.get("master_lufs", -14)), float(M.get("master_tp", -1.5)))
    raw.unlink(missing_ok=True)
    fast.unlink(missing_ok=True)
    return seq, round(total / float(sh["speed"]), 3)


def short_pages(cfg: Config, st: Story, k: int, dur: float, A: dict) -> list[dict]:
    """Trang tô RIÊNG của Short k: chọn qua sổ chống trùng (bài tập: sổ riêng trong thư mục truyện, như video dài), số trang theo
    thời lượng đúng luật video dài. Plan cache ở shorts/art/<k>/."""
    from .art import story as ART
    ledger = None
    if st.practice:
        from .art.ledger import Ledger
        ledger = Ledger(A=A)
        ledger.path = st.p("visual", "used_art_practice.json")
    return ART.prepare(f"{st.id}|short{k}", dur, out_dir=st.p("shorts", "art", str(k)), A=A, ledger=ledger)


def stamp_cover(video: Path, cover: Path, out: Path, *, frames: int, A: dict) -> Path:
    """Bìa Short đè lên `frames` khung ĐẦU (không chèn thêm, không lệch tiếng); từ khung frames+1 giữ nguyên hình đã dựng.
    TikTok / YouTube Shorts lấy khung đầu làm ảnh bìa (chủ kênh 03/12/2026)."""
    from .art.render import _encoder_args
    ffmpeg("-i", str(video), "-i", str(cover), "-filter_complex",
           f"[1:v][0:v]scale2ref[c][v];[v][c]overlay=0:0:enable='lt(n,{int(frames)})'[o]", "-map", "[o]",
           *_encoder_args(A, 4), "-movflags", "+faststart", str(out))
    return out


def cut(cfg: Config, st: Story, *, plan_only: bool = False) -> list[dict]:
    st.require("shorts")
    from .shorts_plan import ensure_plan
    P = ensure_plan(cfg, st)
    if plan_only:
        return P["shorts"]
    V = {int(l["lineno"]): l for l in read_json(st.p("voice", "lines.json"))["lines"]}
    fmt = cfg.channel.get("short_title_format", "{hook} | Ti Ti Audio {n}")
    d = st.p("shorts")
    d.mkdir(exist_ok=True)
    for f in list(d.glob("short_*.mp4")) + list(d.glob("short_*.art.json")) + list(d.glob("short_*.wav")) + list(d.glob("cover_*.*")):
        if not f.name.endswith((".cover.mp4", ".spec.json")):    # hình đã dựng + phân tích bìa (LLM, cache theo băm) giữ lại
            f.unlink()                                            # Short cũ không lẫn với bản mới
    from .art.conf import settings
    from .art.render import render_pages
    from .art.text import build_overlay
    A = settings()
    Vc = cfg.pipeline.get("visual") or {}
    if Vc.get("gpu_encode"):
        A["render"]["encoder"] = "h264_nvenc"
    fps = int((read_json(st.p("visual", "art.json"), default={}) or {}).get("fps") or A["render"]["fps"])
    label = short_label(cfg, st)
    h = int(sha1("desk", st.id), 16)
    par = int(Vc.get("parallel_renders") or A["render"].get("parallel", 4))
    from .thumb import short_cover
    nframes = int((cfg.pipeline.get("shorts") or {}).get("cover_frames", 5))
    for f in d.glob("cover_*.png"):
        f.unlink()
    out, used = [], set()
    for sh in P["shorts"]:
        k = sh["k"]
        wav = d / f"short_{k}.wav"
        _, dur = build_audio(cfg, st, sh, {i: V[i]["file"] for i in sh["order"]}, wav)
        wins = short_pages(cfg, st, k, dur, A)
        keys = {(w["page"]["family"], w["page"]["seed"]) for w in wins}
        if keys & used:                                           # sổ chống trùng đã chặn; đây chỉ là chốt an toàn
            raise RuntimeError(f"Short {k} dùng lại trang của Short trước: {keys & used}")
        used |= keys
        ov = build_overlay("doc", dur, A, seed=f"{st.id}|short{k}", num_text="" if st.practice else st.num_text,
                           desk=(h + k) % 1_000_000_007)
        write_json(d / f"short_{k}.art.json", {"windows": wins, "duration": dur, "overlay": ov, "label": label})   # titi qa soát
        cover = d / f"cover_{k}.png"
        cmeta = short_cover(cfg, st, k, sh["title"].strip() or st.state.get("title", ""), cover)
        stamped = d / f"short_{k}.cover.mp4"
        # hình Short không phụ thuộc bản thu: cùng trang / độ dài / chữ phủ / bìa / mã dựng → dùng lại, chỉ ghép tiếng mới
        vkey = sha1(wins, dur, ov, label, fps, nframes, file_sha(cover), _art_code_hash())
        kf = d / f"short_{k}.cover.key"
        if stamped.exists() and kf.exists() and kf.read_text(encoding="utf-8").strip() == vkey:
            log(f"  = short_{k}: hình không đổi — chỉ ghép tiếng mới")
        else:
            vid = d / f"short_{k}.video.mp4"
            render_pages(wins, vid, fmt="doc", fps=fps, overlay=ov, desk=(h + k) % 1_000_000_007, seed=(h + k) % 100000,
                         parallel=par, A=A, label=label)
            stamp_cover(vid, cover, stamped, frames=nframes, A=A)
            vid.unlink(missing_ok=True)
            kf.write_text(vkey, encoding="utf-8")
        f = mux(stamped, wav, d / f"short_{k}.mp4", start=0.0, dur=dur, abr=audio_bitrate(cfg))
        title = fmt.replace("Số {n}", "{num}").replace("{n}", "{num}").format(   # bài tập: "Bài tập", không "Số N"
            hook=sh["title"].strip() or st.state.get("title", ""), num=st.num_text)
        out.append({"k": k, "file": f.name, "duration": round(dur, 1), "speed": sh["speed"], "title": title, "ids": sh["ids"],
                    "pages": [f"{w['page']['family']}#{w['page']['seed']}" for w in wins],
                    "cover": {"file": cover.name, "frames": nframes, "lines": cmeta["lines"], "size": cmeta["size"],
                              "mascot": cmeta["mascot"], "below_read_floor": cmeta["below_read_floor"]}})
        log(f"  ✔ {f.name} · dòng {sh['ids'][0]}–{sh['ids'][-1]} · {dur:.0f}s · ×{float(sh['speed']):.2f} · {len(wins)} trang · {title}")
    write_json(d / "shorts.json", out)
    _update_metadata_md(st, out)
    st.mark("shorts", count=len(out))
    return out


def _update_metadata_md(st: Story, shorts: list[dict]) -> None:
    """titi seo chạy TRƯỚC visual/shorts (nhãn sổ in đúng tiêu đề ngay lần dựng đầu) → mục Shorts của metadata.md cập nhật ở đây."""
    from .seo import shorts_md
    p = st.p("upload", "metadata.md")
    if not p.exists():
        return
    text = p.read_text(encoding="utf-8")
    head = text.split("\n## Shorts / TikTok\n")[0].rstrip("\n")
    write_text(p, head + "\n\n" + "\n".join(shorts_md(shorts)) + "\n" if shorts else head + "\n")
