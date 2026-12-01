"""Chạy thử TOÀN pipeline (voice → audio → visual → shorts → seo → thumb → qa) trên một kịch bản mẫu ngắn, đo thời gian.

    python tools/e2e_smoke.py --engine dummy            # tiếng giả, không cần GPU cho giọng
    python tools/e2e_smoke.py --engine vieneu           # VieNeu thật (+ kiểm tra Whisper nếu tts.asr_check)
    python tools/e2e_smoke.py --engine vieneu --no-comfy --no-asr

Không đụng số Ti Ti Audio thật hay thư viện thật: truyện, registry, thư viện âm/hình nằm trong .cache/e2e/<engine>/.
- Âm: chép file thật từ assets/sfx cho các mã kịch bản dùng; mã nào thư viện chưa có thì sinh âm giả (ghi rõ).
- Hình: nền trơn tạm thời (hướng ảnh theo [SHOT] đã bỏ); thumbnail sinh bằng ComfyUI (Z-Image), --no-comfy thì nền trơn.
Không gọi LLM: bible/kịch bản/seo_draft viết sẵn dưới đây (bước remake + DUYỆT 1 được đánh dấu tay).
"""
from __future__ import annotations

import argparse
import copy
import json
import shutil
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from titi import audio as A  # noqa: E402
from titi import config as C  # noqa: E402
from titi.project import Story  # noqa: E402
from titi.script import parse  # noqa: E402
from titi.util import ROOT, ffmpeg, log, read_text, write_json, write_text  # noqa: E402

SCRIPT = """[PART:1]
[BEAT:1]
[SCENE:family_feast]
[NL:CAO]
[DẪN] Giữa mâm cỗ giỗ đông kín họ hàng, bà Hồng ném chiếc phong bì xuống trước mặt con dâu.
[NỮ:Hồng|lạnh_lùng] Năm trăm triệu. Cầm lấy rồi ra khỏi nhà này ngay tối nay.
[SFX:table_slam]
[DẪN] Lan không nhặt phong bì. Cô chỉ lặng lẽ nhìn sang chồng mình.
[DẪN] Không ai ngờ, chỉ ba tháng sau, chính bà Hồng phải đứng chờ trước cổng nhà cô.
[LOOP_OPEN:L0]
[BEAT:2]
[NL:VỪA]
[DẪN] Mọi chuyện bắt đầu từ buổi sáng hôm ấy, khi Lan dậy từ bốn giờ để chuẩn bị mâm cỗ.
[NỮ:Lan|bình_thường] Mẹ ơi, con nấu xong nồi canh măng rồi, mẹ nếm thử giúp con.
[NỮ:Hồng|mỉa_mai] Canh nhà quê thì để nhà quê ăn. Họ hàng tôi không quen.
[DẪN] Khang đứng ngay cạnh đó, mắt vẫn dán vào điện thoại.
[NAM:Khang|bình_thường] Em cứ để đấy. Mẹ nói gì thì em nghe là được.
[BEAT:3]
[SCENE:party_wedding]
[NL:TĂNG]
[REHOOK]
[SHORT_START:1]
[DẪN] Nhưng điều bà Hồng không biết, chiếc phong bì kia không chỉ có tiền.
[DẪN] Bên trong còn một tờ giấy, viết bằng nét chữ của ông nội Khang.
[SFX:sting]
[NAM:Khang|sợ] Mẹ, tờ giấy này là gì vậy mẹ?
[NỮ:Hồng|giận] Không phải việc của con! Đưa đây cho mẹ!
[NGẮT:1]
[NỮ:Lan|thì_thầm] Di chúc. Ông để lại căn nhà này cho cháu dâu trưởng.
[SHORT_END:1]
[SFX:reveal_boom]
[NL:CAO]
[NỮ:Hồng|khóc] Không thể nào. Ông ấy không thể làm vậy với tôi.
[BEAT:4]
[SCENE:family_feast]
[NL:TRẦM]
[DẪN] Ba tháng sau, bà Hồng đứng trước cổng nhà Lan, đúng như lời đồn trong họ.
[LOOP_CLOSE:L0]
[NỮ:Lan|vui] Mẹ vào nhà đi. Con vẫn để phần canh măng cho mẹ.
[DẪN] Có những người phải mất đi tất cả mới hiểu thứ gì đáng giữ.
[DẪN] Còn bạn, nếu là Lan, bạn có mở cửa cho bà Hồng không? Hãy để lại bình luận nhé.
[DẪN] Đây là Ti Ti Audio, truyện số một.
"""

BIBLE = {
    "title": "Chiếc phong bì trong mâm cỗ giỗ",
    "characters": [
        {"key": "Lan", "name": "Nguyễn Ngọc Lan", "age": 27, "role": "con dâu", "archetype": "con_dau_que", "voice": "NỮ_trẻ",
         "appearance": "slender Vietnamese woman, 27, long black hair tied in a low ponytail, plain cream cotton blouse and dark trousers, small silver earrings, gentle tired eyes"},
        {"key": "Hồng", "name": "Trần Thị Hồng", "age": 56, "role": "mẹ chồng", "archetype": "me_chong_quyen_quy", "voice": "NỮ_trung_niên",
         "appearance": "stern Vietnamese woman, 56, short permed black hair with grey streaks, burgundy silk ao dai, jade bangle and pearl necklace, thin pressed lips"},
        {"key": "Khang", "name": "Lê Minh Khang", "age": 30, "role": "chồng", "archetype": "chong_nhu_nhuoc", "voice": "NAM_trẻ",
         "appearance": "Vietnamese man, 30, neat short hair, white office shirt with rolled sleeves, thin silver watch, soft hesitant face"},
    ],
    "loops": [{"id": "L0", "question": "Vì sao bà Hồng phải đứng chờ trước cổng nhà Lan?", "open_min": 0.2, "close_min": 1.3}],
    "beats": [
        {"n": 1, "pos_pct": 0, "function": "hook", "event": "ném phong bì", "energy": "CAO", "scene": "family_feast"},
        {"n": 2, "pos_pct": 25, "function": "bối cảnh", "event": "sáng ngày giỗ", "energy": "VỪA", "scene": "family_feast"},
        {"n": 3, "pos_pct": 50, "function": "lật", "event": "di chúc", "energy": "CAO", "scene": "party_wedding"},
        {"n": 4, "pos_pct": 90, "function": "kết", "event": "ba tháng sau", "energy": "TRẦM", "scene": "family_feast"},
    ],
    "scenes": [
        {"code": "family_feast", "look": "traditional Vietnamese family house in Hanoi on a death-anniversary day, long wooden table laden with dishes, ancestral altar with incense smoke, warm afternoon light through wooden shutters"},
        {"code": "party_wedding", "look": "the same family house at night after the meal, half-cleared wooden table, dim yellow lamp light, relatives standing in the background shadows"}],
    "hook": {"peak_moment_beat": 3},
    "parts": [{"part": 1, "title": "Phong bì", "beats": [1, 2, 3, 4], "target_min": 2}],
    "motif_tags": ["di_chúc", "mẹ_chồng", "nhân_quả"],
}

SEO_DRAFT = {
    "pass": True,
    "summary": "Bị mẹ chồng ném phong bì đuổi khỏi nhà giữa mâm cỗ giỗ, Lan không nói một lời. Nhưng thứ nằm trong phong bì đã đổi ngược mọi thứ.",
    "title_options": [
        {"type": "xung_đột_phản_đòn", "keyword": "mẹ chồng độc ác", "title": "Mẹ Chồng Ném Phong Bì Đuổi Tôi Giữa Mâm Cỗ, Tôi Mở Ra Di Chúc | Ti Ti Audio Số 1"},
        {"type": "kết_quả", "keyword": "con dâu phản công", "title": "Ba Tháng Sau, Mẹ Chồng Phải Đứng Chờ Trước Cổng Nhà Con Dâu | Ti Ti Audio Số 1"},
    ],
    "thumbnail_text_options": ["TỜ GIẤY BÍ MẬT", "BA THÁNG SAU…", "CÁI GIÁ PHẢI TRẢ"],
    "thumbnail_scene": "a stern elderly Vietnamese mother-in-law throwing an envelope on a feast table, a young woman standing silent",
    "chapters": [{"beat": 1, "label": "Phong bì giữa mâm cỗ"}, {"beat": 2, "label": "Buổi sáng ngày giỗ"},
                 {"beat": 3, "label": "Tờ giấy bên trong"}, {"beat": 4, "label": "Ba tháng sau"}],
    "shorts": [{"k": "1", "hook": "Tờ giấy trong phong bì"}],
    "description_line1": "Truyện mẹ chồng độc ác trọn bộ: chiếc phong bì đuổi con dâu giữa mâm cỗ giỗ giấu một bí mật.",
    "hashtags": ["#MeChongNangDau"],
}


def make_cfg(root: Path, engine: str, no_asr: bool):
    base = C.load()
    pipe = copy.deepcopy(base.pipeline)
    pipe["paths"].update({"stories": str(root / "stories"), "registry": str(root / "registry.json"),
                          "sfx": str(root / "sfx"), "visual": str(root.parent / "visual")})
    pipe["tts"]["engine"] = engine
    if no_asr:
        pipe["tts"]["asr_check"] = False
    return C.Config(channel=base.channel, pipeline=pipe, voices=base.voices, scenes=base.scenes, characters=base.characters,
                    sfx=base.sfx, lexicon=base.lexicon, banned=base.banned)


def prep_sfx(real, cfg, codes: set[str]) -> list[str]:
    """Chép âm thật cho các mã SFX trong whitelist và mã ENV (cảnh + nền dự phòng). KHÔNG sinh âm giả (nhiễu giả từng là
    nguồn tiếng "ầm/đùng" nền trong bản thử): mã thiếu âm thì mix tự bỏ (ENV: nền dự phòng/không nền). Trả mã thiếu."""
    from titi import sfxlib
    allowed = sfxlib.whitelist(real)
    env = {c for c in codes if (real.sfx["codes"].get(c) or {}).get("kind") == "env"}
    missing = []
    for code in sorted(c for c in codes if c in allowed or c in env):
        src = sfxlib.files(real, code)
        if not src:
            missing.append(code)
            continue
        dst = sfxlib.code_dir(cfg, code)
        dst.mkdir(parents=True, exist_ok=True)
        for f in src:
            if not (dst / f.name).exists():
                shutil.copy2(f, dst / f.name)
    return missing


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--engine", choices=["dummy", "vieneu"], default="dummy")
    ap.add_argument("--no-comfy", action="store_true", help="không gọi ComfyUI (thumbnail nền trơn)")
    ap.add_argument("--no-asr", action="store_true", help="bỏ kiểm tra Whisper")
    ap.add_argument("--keep", action="store_true", help="giữ truyện cũ (chỉ chạy lại bước thiếu, dùng cache)")
    ap.add_argument("--source", help="link Bilibili: chạy THẬT ingest + remake (LLM) thay cho kịch bản mẫu")
    ap.add_argument("--minutes", type=float, default=5, help="--source: độ dài mục tiêu của remake (phút)")
    a = ap.parse_args()

    root = ROOT / ".cache" / "e2e" / (a.engine + ("_real" if a.source else ""))
    if root.exists() and not a.keep:
        shutil.rmtree(root)
    root.mkdir(parents=True, exist_ok=True)
    real = C.load()
    cfg = make_cfg(root, a.engine, a.no_asr)
    from titi.art import conf as art_conf
    art_conf._load()["ledger"]["path"] = str(root / "used_art.json")   # sổ chống trùng riêng, không ghi data/visual/used_art.json
    cfg.pipeline["remake"]["target_minutes"] = a.minutes
    times: list[tuple[str, float]] = []

    stories = sorted(cfg.stories.glob("001-*")) if a.keep else []
    st = Story(cfg, str(stories[0])) if stories else Story.create(cfg, "thử thật" if a.source else BIBLE["title"])
    if a.source and not st.done("gate1"):
        from titi.ingest import ingest
        from titi.remake import remake
        for name, fn in (("ingest", lambda: ingest(cfg, st, a.source)), ("remake (LLM)", lambda: remake(cfg, Story(cfg, str(st.dir))))):
            if name == "ingest" and Story(cfg, str(st.dir)).done("ingest"):
                continue
            t = time.time()
            log(f"── {name} ──")
            fn()
            times.append((name, time.time() - t))
        st = Story(cfg, str(st.dir))
        st.mark("gate1", note="e2e: tự duyệt để chạy thử")
    elif not st.done("gate1"):
        write_text(st.p("script.txt"), SCRIPT)
        write_json(st.p("bible.json"), BIBLE)
        write_json(st.p("seo_draft.json"), SEO_DRAFT)
        write_json(st.p("qa_llm.json"), SEO_DRAFT)
        st.mark("ingest", note="e2e")
        st.mark("remake", note="e2e (không gọi LLM)")
        st.mark("gate1", note="e2e")

    t0 = time.time()
    sc = parse(read_text(st.p("script.txt")))
    assert not sc.errors, sc.errors
    bible = st.bible()
    codes = {e.value for e in sc.events if e.kind in ("SFX", "ENV")}
    codes |= {cfg.scenes["scenes"][e.value].get("env") for e in sc.events if e.kind == "SCENE" and e.value in cfg.scenes["scenes"]}
    codes |= {(cfg.pipeline.get("mix") or {}).get("env_fallback")}
    codes = {c for c in codes if c}                           # ENV theo cảnh (docs/AUDIO.md) + SFX whitelist
    fake = prep_sfx(real, cfg, codes)
    notes = ["hình: tranh tô màu (titi/art)"]
    times.append(("chuẩn bị thư viện", time.time() - t0))

    from titi.mix import render as audio_render
    from titi.qa import run_qa
    from titi.seo import build as seo_build
    from titi.shorts import cut as shorts_cut
    from titi.thumb import make as thumb_make
    from titi.tts import synth
    from titi.visual import render as visual_render
    steps = [("voice", lambda s: synth(cfg, s)), ("audio", lambda s: audio_render(cfg, s)), ("visual", lambda s: visual_render(cfg, s)),
             ("shorts", lambda s: shorts_cut(cfg, s)), ("seo", lambda s: seo_build(cfg, s, choose=0)),
             ("thumb", lambda s: thumb_make(cfg, s, use_comfy=not a.no_comfy)), ("qa", lambda s: run_qa(cfg, s))]
    qa = None
    for name, fn in steps:
        st = Story(cfg, str(st.dir))
        t = time.time()
        log(f"── {name} ──")
        r = fn(st)
        times.append((name, time.time() - t))
        if name == "qa":
            qa = r

    final = st.p("final.mp4")
    dur = None
    if final.exists():
        import subprocess
        r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(final)], capture_output=True, text=True)
        dur = round(float(r.stdout.strip() or 0), 2)
    report = {"engine": a.engine, "story": str(st.dir), "final": str(final), "final_exists": final.exists(),
              "times_s": {k: round(v, 1) for k, v in times}, "total_s": round(sum(v for _, v in times), 1),
              "missing_sfx": fake, "visual_sources": notes, "qa": qa, "duration": dur}
    write_json(root / "report.json", report)
    print("\n══ KẾT QUẢ ══")
    for k, v in times:
        print(f"  {k:<18} {v:7.1f} s")
    print(f"  {'tổng':<18} {report['total_s']:7.1f} s")
    print(f"final.mp4: {final} ({dur} s)" if final.exists() else "final.mp4: KHÔNG có")
    if fake:
        print(f"mã SFX chưa có âm (bỏ khi trộn): {', '.join(fake)}")
    for n in notes:
        print(f"  {n}")
    if qa:
        print(f"QA: {'ĐẠT' if qa.get('pass') else 'CHƯA ĐẠT'} · {len(qa.get('errors', []))} lỗi · {len(qa.get('warnings', []))} cảnh báo")
        for e in qa.get("errors", []):
            print("  ✘", e)
        for w in qa.get("warnings", []):
            print("  ⚠", w)


if __name__ == "__main__":
    main()
