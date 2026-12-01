"""Chọn mức nền ENV cho kênh: render CÙNG một đoạn kịch bản ở 3 mức (nho / vua / ro — mix.env_levels) → mp3 để nghe so.

    python tools/mix_levels.py                                   # đoạn tự chọn ~75 s có hành động, giọng narrator
    python tools/mix_levels.py --script stories/012-x/script.txt --lines 105:150 --voice "preset:Ngọc Huyền"
    python tools/mix_levels.py --choose vua                      # ghi mix.env_level vào config/pipeline.yaml (mọi truyện)

- Giọng: mặc định narrator trong config/voices.yaml (giọng clone khi đã có); --voice ghi đè (preset:Tên hoặc clip WAV).
- Đọc giọng bằng titi.tts.synth (giữ gpu_lock như bước giọng thật), câu đã đọc được giữ ở .cache/mix_levels/voice_cache.
- Trộn bằng titi.mix.render với env_level ghi đè, KHÔNG ghi sổ biến thể assets/sfx/usage_log.json, không cấp số truyện thật
  (truyện + registry tạm ở .cache/mix_levels/work).
- Đầu ra: .cache/mix_levels/<truyện>_L<a>-<b>_<mức>.mp3 + levels.json (mức dB, lớp nền, SFX, kiểm chuyển cảnh).
"""
from __future__ import annotations

import argparse
import copy
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from titi import config as C  # noqa: E402
from titi.util import ROOT, TitiError, ffmpeg, log, read_text, write_json, write_text  # noqa: E402

OUT = ROOT / ".cache" / "mix_levels"
DEFAULT_SCRIPT = ROOT / ".cache" / "practice" / "stories" / "001-thu-that" / "script.txt"
PIPELINE = ROOT / "config" / "pipeline.yaml"


def choose(level: str, path: Path = PIPELINE) -> None:
    """Ghi mix.env_level = level (giữ nguyên chú thích của file)."""
    cfg = C.load()
    levels = (cfg.pipeline.get("mix") or {}).get("env_levels") or {}
    if level not in levels:
        raise TitiError(f"Mức '{level}' không có trong mix.env_levels ({', '.join(levels)})")
    txt = path.read_text(encoding="utf-8")
    m = re.search(r"(?m)^mix:\s*$", txt)
    if not m:
        raise TitiError("pipeline.yaml không có khối mix:")
    end = re.search(r"(?m)^\S", txt[m.end():])
    block_end = m.end() + (end.start() if end else len(txt) - m.end())
    block = txt[m.end():block_end]
    new, n = re.subn(r"(?m)^(  env_level:\s*)([A-Za-z_]+)", lambda k: k.group(1) + level, block, count=1)
    if not n:
        new = block.rstrip("\n") + f"\n  env_level: {level}\n"
    path.write_text(txt[:m.end()] + new + txt[block_end:], encoding="utf-8")
    log(f"✔ mix.env_level = {level} ({levels[level]:+} dB so với giọng) — áp cho mọi truyện từ lần trộn sau")


def pick_excerpt(text: str, cfg, target_s: float) -> tuple[int, int]:
    """Đoạn ~target_s giây bắt đầu ở một [SCENE], có SFX (hành động) + đổi nền ENV nhiều nhất. Trả (dòng đầu, dòng cuối) 1-based."""
    from titi.lint import estimate_times
    from titi.script import parse
    from titi.sfxlib import whitelist
    sc = parse(text)
    ev = sc.events
    times = estimate_times(sc, cfg.pipeline["tts"]["syllables_per_minute"], cfg.pipeline["timeline"]["gaps"])
    wl = whitelist(cfg)
    n_lines = len(text.splitlines())
    best = None
    for i, e in enumerate(ev):
        if e.kind != "SCENE":
            continue
        j = next((k for k in range(i, len(ev)) if times[k] - times[i] >= target_s), len(ev))
        win = ev[i:j]
        envs = [(cfg.scenes["scenes"].get(x.value) or {}).get("env") for x in win if x.kind == "SCENE"]
        changes = sum(1 for p, q in zip(envs, envs[1:]) if p != q)       # đổi nền thật (nghe được crossfade)
        score = 2 * min(changes, 3) + min(sum(1 for x in win if x.kind == "SFX" and x.value in wl), 3)
        if best is None or score > best[0]:
            last = ev[j].lineno - 1 if j < len(ev) else n_lines
            best = (score, e.lineno, last)
    if best is None:
        raise TitiError("Kịch bản không có [SCENE] — chỉ định --lines a:b")
    return best[1], best[2]


def main() -> None:
    ap = argparse.ArgumentParser(prog="python tools/mix_levels.py")
    ap.add_argument("--script", default=str(DEFAULT_SCRIPT), help="kịch bản nguồn (bible.json cùng thư mục được dùng nếu có)")
    ap.add_argument("--lines", default="", help="a:b — dòng (1-based) của đoạn mẫu; trống = tự chọn")
    ap.add_argument("--seconds", type=float, default=75, help="độ dài đoạn tự chọn (ước tính)")
    ap.add_argument("--voice", default="", help='giọng tạm: "preset:Tên" hoặc clip WAV (mặc định narrator trong voices.yaml)')
    ap.add_argument("--choose", default="", help="ghi mức đã chọn (nho|vua|ro) vào mix.env_level rồi thoát")
    a = ap.parse_args()
    if a.choose:
        choose(a.choose)
        return

    from titi import mix
    from titi.project import Story
    from titi.script import parse
    from titi.tts import synth

    real = C.load()
    src = Path(a.script)
    text = read_text(src)
    if a.lines:
        l0, l1 = (int(x) for x in a.lines.split(":"))
    else:
        l0, l1 = pick_excerpt(text, real, a.seconds)
    body = "\n".join(text.splitlines()[l0 - 1 : l1])
    if not body.lstrip().startswith("[SCENE:"):
        log("  ⚠ đoạn không bắt đầu bằng [SCENE] — nền dùng cảnh đầu tiên có trong đoạn")
    excerpt = "[PART:1]\n[BEAT:1]\n" + "\n".join(x for x in body.splitlines()
                                              if not re.match(r"\[(PART|BEAT|SHORT_START|SHORT_END|LOOP_OPEN|LOOP_CLOSE|AD_BREAK|REHOOK)\b", x)) + "\n"
    sc = parse(excerpt)
    if sc.errors:
        raise TitiError(f"Đoạn mẫu lỗi cú pháp: {sc.errors[:3]}")

    work = OUT / "work"
    if work.exists():
        shutil.rmtree(work)
    pipe = copy.deepcopy(real.pipeline)
    pipe["paths"].update({"stories": str(work / "stories"), "registry": str(work / "registry.json")})
    voices = copy.deepcopy(real.voices)
    if a.voice:
        voices["narrator"] = {"voice": a.voice}
    cfg = C.Config(**{**real.__dict__, "pipeline": pipe, "voices": voices})
    st = Story.create(cfg, "mix levels")
    write_text(st.p("script.txt"), excerpt)
    for extra in ("bible.json", "adapt/localization.json"):
        f = src.parent / extra
        if f.exists():
            st.p(extra).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(f, st.p(extra))
    if not st.p("bible.json").exists():
        write_json(st.p("bible.json"), {"characters": []})
    for s in ("ingest", "remake", "gate1"):
        st.mark(s, note="mix_levels")

    cache = OUT / "voice_cache"
    lines_dir = st.p("voice", "lines")
    lines_dir.mkdir(parents=True, exist_ok=True)
    for f in cache.glob("*.wav"):
        shutil.copy2(f, lines_dir / f.name)
    log(f"Đoạn mẫu: {src} dòng {l0}–{l1} · giọng {a.voice or voices['narrator'].get('voice')}")
    synth(cfg, Story(cfg, str(st.dir)))
    cache.mkdir(parents=True, exist_ok=True)
    for f in lines_dir.glob("*.wav"):
        if not (cache / f.name).exists():
            shutil.copy2(f, cache / f.name)

    M = mix.settings(cfg)
    stem = f"{src.parent.name}_L{l0}-{l1}"
    report = {"script": str(src), "lines": [l0, l1], "voice": a.voice or voices["narrator"].get("voice"), "levels": {}}
    outs = []
    for lv in M["env_levels"]:
        info = mix.render(cfg, Story(cfg, str(st.dir)), env_level=lv, save_usage=False)
        mp3 = OUT / f"{stem}_{lv}.mp3"
        ffmpeg("-i", str(st.p("audio", "mix.wav")), "-c:a", "libmp3lame", "-b:a", "192k", str(mp3))
        outs.append(mp3)
        report["levels"][lv] = {"file": str(mp3), "rel_db": info["env"]["rel_db"], "env_peak_db": info["env"]["peak_db"],
                                "beds": info["beds"], "sfx": [s["code"] for s in info["sfx"]], "sfx_dropped": info["sfx_dropped"],
                                "transitions": info["transitions"], "master": info["master"], "duration": info["duration"]}
    write_json(OUT / "levels.json", report)
    print("\n══ 3 bản nghe thử ══")
    for lv, f in zip(M["env_levels"], outs):
        print(f"  {lv:<4} ({M['env_levels'][lv]:+} dB so với giọng): {f}")
    print(f"Chọn: python tools/mix_levels.py --choose <{'|'.join(M['env_levels'])}>  (hiện tại: {M['env_level']})")


if __name__ == "__main__":
    main()
