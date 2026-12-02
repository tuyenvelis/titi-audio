"""Dựng Shorts / TikTok (MỘT bản dùng chung) theo shorts/plan.json — chọn đoạn sau giọng ở `titi.shorts_plan` (docs/RULES.md §7).

- Âm thanh: ghép đúng file giọng từng câu (voice/lines/…wav) theo thứ tự đọc của plan (câu kéo lên đầu = lặp đúng audio câu đó),
  nghỉ giữa câu theo plan (`gap`), tăng tốc đều cả Short giữ cao độ (atempo, `speed` ≤ ×1,3), master cùng độ lớn video dài
  (mix.master_lufs / master_tp). Không đọc lại giọng, không đổi script.txt.
- Hình: khung dọc 9:16, cùng bộ dựng tranh tô màu (titi/art) — tô trọn trang của khung trang chứa câu đầu đoạn trong đúng thời
  lượng Short; nhãn sổ + chữ trôi chống reup như cũ.
- Chữ: phụ đề chữ lớn theo lời đọc (mốc từng câu, chia theo tốc độ đã tăng; câu dài chia cụm), câu móc (= tiêu đề Short) chữ lớn
  2 giây đầu; chữ trên màn hình lách từ nhạy cảm (`shorts.screen_mask`: giết → g.iết …), lời đọc giữ nguyên. Kết ngang, không
  kêu gọi. Video dài vẫn không phụ đề.
"""
from __future__ import annotations

import re
from pathlib import Path

import numpy as np

from .config import Config
from .project import Story
from .util import ffmpeg, log, read_json, sha1, write_json, write_text
from .visual import audio_bitrate, label_of, mux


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
    lab.update(title=sentence_case(name, proper_names(st)), full=True, units=units)
    return lab

PRE_S, TAIL_S = 0.12, 0.25          # lặng đầu / cuối Short (kết ngang: dừng ngay sau câu cuối)


def mask(text: str, M: dict) -> str:
    """Lách từ nhạy cảm trên CHỮ hiện màn hình (không đổi lời đọc): giết → g.iết, giữ chữ hoa đầu từ."""
    for w, r in M.items():
        def rep(m, r=r):
            s = m.group(0)
            return r[0].upper() + r[1:] if s[:1].isupper() else r
        text = re.sub(rf"(?<!\w){re.escape(w)}(?!\w)", rep, text, flags=re.IGNORECASE)
    return text


def chunks(text: str, max_words: int = 9) -> list[str]:
    """Câu dài → cụm phụ đề ≤ max_words từ, ưu tiên cắt sau dấu câu."""
    words = text.split()
    if len(words) <= max_words:
        return [text]
    out, cur = [], []
    for w in words:
        cur.append(w)
        if len(cur) >= max_words or (len(cur) >= max_words * 0.5 and re.search(r"[,.;:!?…]$", w)):
            out.append(" ".join(cur))
            cur = []
    if cur:
        if out and len(cur) <= 2:
            out[-1] += " " + " ".join(cur)
        else:
            out.append(" ".join(cur))
    return out


def layout(sh: dict, durs: dict[int, float]) -> tuple[list[dict], float]:
    """Mốc từng lượt đọc TRƯỚC khi tăng tốc: [{id, start, end}], tổng (giây)."""
    t, seq = PRE_S, []
    order = sh["order"]
    for j, i in enumerate(order):
        seq.append({"id": i, "start": round(t, 3), "end": round(t + durs[i], 3)})
        t += durs[i] + (float(sh["gap"]) if j + 1 < len(order) else 0.0)
    return seq, round(t + TAIL_S, 3)


def subs(sh: dict, seq: list[dict], texts: dict[int, str], M: dict) -> list[dict]:
    """Phụ đề theo mốc đã chia tốc độ: mỗi câu chia cụm, thời gian mỗi cụm theo số ký tự."""
    sp = float(sh["speed"])
    out = []
    for x in seq:
        a, b = x["start"] / sp, x["end"] / sp
        cs = chunks(mask(texts[x["id"]], M))
        n = sum(len(c) for c in cs) or 1
        t = a
        for c in cs:
            d = (b - a) * len(c) / n
            out.append({"at": round(t, 3), "end": round(t + d, 3), "text": c})
            t += d
    for k in range(len(out) - 1):              # giữ phụ đề tới cụm sau (không nháy trống trong khoảng nghỉ ngắn)
        if out[k + 1]["at"] - out[k]["end"] < 0.6:
            out[k]["end"] = out[k + 1]["at"]
    return out


def build_audio(cfg: Config, st: Story, sh: dict, files: dict[int, str], out: Path) -> tuple[list[dict], float]:
    from . import audio as A
    segs = {i: A.load(st.p("voice", files[i])) for i in set(sh["order"])}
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


def cut(cfg: Config, st: Story, *, plan_only: bool = False) -> list[dict]:
    st.require("shorts")
    from .shorts_plan import S, ensure_plan
    P = ensure_plan(cfg, st)
    if plan_only:
        return P["shorts"]
    C = S(cfg)
    tl = read_json(st.p("timeline.json"))
    V = {int(l["lineno"]): l for l in read_json(st.p("voice", "lines.json"))["lines"]}
    t_of = {l["i"]: float(l["start"]) for l in tl.get("lines", [])}
    fmt = cfg.channel.get("short_title_format", "{hook} | Ti Ti Audio {n}")
    d = st.p("shorts")
    d.mkdir(exist_ok=True)
    for f in list(d.glob("short_*.mp4")) + list(d.glob("short_*.art.json")) + list(d.glob("short_*.wav")):
        f.unlink()                                                # Short cũ (cắt theo mốc cũ) không lẫn với bản mới
    from .art import story as ART
    from .art.conf import settings
    from .art.render import run_jobs
    from .art.text import build_overlay
    A = settings()
    Vc = cfg.pipeline.get("visual") or {}
    if Vc.get("gpu_encode"):
        A["render"]["encoder"] = "h264_nvenc"
    art = read_json(st.p("visual", "art.json"))          # khung trang của video dài (titi visual)
    wins = art["windows"]
    label = short_label(cfg, st)
    h = int(sha1("desk", st.id), 16)
    jobs, metas = [], []
    for sh in P["shorts"]:
        k = sh["k"]
        wav = d / f"short_{k}.wav"
        files = {i: V[i]["file"] for i in sh["order"]}
        seq, dur = build_audio(cfg, st, sh, files, wav)
        texts = {i: re.sub(r"^\[[^\]]*\]\s*", "", V[i]["text"]).strip() for i in sh["order"]}
        sub = subs(sh, seq, texts, C["screen_mask"])
        a0 = t_of.get(V[sh["ids"][0]]["i"], 0.0)
        w = ART.window_for(wins, a0, a0 + 1.0)
        ov = build_overlay("doc", dur, A, seed=f"{st.id}|short{k}", num_text="" if st.practice else st.num_text,
                           subs=sub, hook=mask(sh["title"], C["screen_mask"]), hook_s=float(C.get("hook_s", 2.0)))
        write_json(d / f"short_{k}.art.json", {"window": w, "duration": dur, "overlay": ov, "label": label})   # titi qa soát vùng an toàn
        vid = d / f"short_{k}.video.mp4"
        jobs.append({"out": str(vid), "fmt": "doc", "size": tuple(A["render"]["short_size"]), "fps": int(art.get("fps", A["render"]["fps"])),
                     "a": 0.0, "b": dur, "page": w["page"], "plan_path": w.get("plan_path"), "prev": None, "overlay": ov, "overlay_rel": True,
                     "label": label, "desk": h % len(A["render"]["desks"]), "seed": h % 100000, "A": A})
        metas.append((sh, dur, vid, wav))
    if jobs:
        par = int(Vc.get("parallel_renders") or A["render"].get("parallel", 4))
        run_jobs(jobs, d / "_parts", parallel=par, A=A)
        import shutil
        shutil.rmtree(d / "_parts", ignore_errors=True)
    out = []
    for sh, dur, vid, wav in metas:
        f = mux(vid, wav, d / f"short_{sh['k']}.mp4", start=0.0, dur=dur, abr=audio_bitrate(cfg))
        vid.unlink(missing_ok=True)
        title = fmt.replace("Số {n}", "{num}").replace("{n}", "{num}").format(   # bài tập: "Bài tập", không "Số N"
            hook=sh["title"].strip() or st.state.get("title", ""), num=st.num_text)
        out.append({"k": sh["k"], "kind": sh["kind"], "file": f.name, "duration": round(dur, 1), "speed": sh["speed"], "title": title,
                    "ids": sh["ids"], "lead": sh.get("lead")})
        log(f"  ✔ {f.name} · {sh['kind']} · {dur:.0f}s · ×{float(sh['speed']):.2f} · {title}")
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
