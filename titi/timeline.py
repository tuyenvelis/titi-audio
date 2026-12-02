"""Dựng timeline thật từ kịch bản + độ dài từng câu đã đọc. Mọi bước sau (trộn âm, hình, Shorts, SEO) chỉ đọc timeline.json."""
from __future__ import annotations

import re

from .config import Config
from .project import Story
from .script import parse
from .util import TitiError, read_json, read_text, write_json

TIME_CARD = r"^(?:(?:một|hai|ba|bốn|năm|sáu|bảy|tám|chín|mười|mấy|vài|nửa)(?:\s+\w+)?\s+(?:năm|tháng|tuần|ngày|giờ)\s+(?:sau|trước)(?:\s+nữa)?)"


def pause_after(text: str, *, dialogue: bool, next_text: str | None, P: dict, twist_words: list[str], rng) -> float:
    """Khoảng nghỉ thêm sau một lượt đọc (cộng vào gaps.line): theo dấu câu cuối, câu thoại, trước câu cú lật, jitter theo seed
    (timeline.pause, chủ kênh 02/12/2026)."""
    t = text.rstrip()
    add = 0.0
    for mark, v in sorted((P.get("end") or {}).items(), key=lambda kv: -len(kv[0])):   # "..." trước "."
        if t.endswith(mark):
            add += float(v)
            break
    if dialogue:
        add += float(P.get("dialogue", 0))
    if next_text and any(re.match(rf"{re.escape(w)}(?!\w)", next_text.strip().lower()) for w in twist_words):
        add += float(P.get("before_twist", 0))
    j = float(P.get("jitter", 0))
    return add + (rng.uniform(-j, j) if j else 0.0)


def build(cfg: Config, st: Story) -> dict:
    sc = parse(read_text(st.p("script.txt")))
    lines = {l["i"]: l for l in read_json(st.p("voice", "lines.json"))["lines"]}
    G = cfg.pipeline["timeline"]["gaps"]
    P = cfg.pipeline["timeline"].get("pause") or {}
    twist = list((cfg.pipeline.get("voice_group") or {}).get("emphasis_words") or [])
    import random
    from .util import sha1
    speech = [i for i, e in enumerate(sc.events) if e.is_speech]
    nxt = {a: b for a, b in zip(speech, speech[1:])}
    scenes_cfg = cfg.scenes["scenes"]

    t = 0.0
    prev_spk = None
    energy = "VỪA"
    cur_scene: dict | None = None
    out: dict = {"lines": [], "scenes": [], "silences": [], "rehooks": [],
                 "pauses": [], "loops": [], "ad_breaks": [], "shorts": {}, "beats": [], "parts": [], "energy": [],
                 "time_cards": []}

    def close_scene(at: float) -> None:
        if cur_scene is not None:
            cur_scene["end"] = round(at, 3)
            out["scenes"].append(cur_scene)

    for i, e in enumerate(sc.events):
        k = e.kind
        if e.is_speech:
            l = lines.get(i)
            if not l:
                raise TitiError(f"Câu dòng {e.lineno} chưa có giọng — chạy lại `titi voice {st.index}`")
            spk = e.key or e.speaker
            if prev_spk is not None and spk != prev_spk:
                t += G["speaker_change"]
            out["lines"].append({"i": i, "start": round(t, 3), "end": round(t + l["duration"], 3), "speaker": e.speaker, "key": e.key,
                                 "emotion": e.emotion, "text": e.text, "file": l["file"], "flag": l.get("flag", False)})
            if e.speaker == "DẪN" and re.match(TIME_CARD, e.text.strip().lower()):
                phrase = re.match(TIME_CARD, e.text.strip().lower()).group(0)
                out["time_cards"].append({"at": round(t, 3), "text": phrase[:1].upper() + phrase[1:]})
            if l.get("joined"):                    # câu trong cùng đoạn gom: nghỉ đã nằm trong audio
                t += l["duration"]
            else:
                nt = sc.events[nxt[i]].text if i in nxt else None
                rng = random.Random(int(sha1(st.id, "pause", i)[:8], 16))
                gap = G["line"] + pause_after(e.text, dialogue=e.speaker != "DẪN", next_text=nt, P=P, twist_words=twist, rng=rng)
                t += l["duration"] + max(float(P.get("min", 0.0)), gap)
            prev_spk = spk
        elif k == "SCENE":
            if e.value not in scenes_cfg:
                raise TitiError(f"Mã cảnh lạ '{e.value}' (dòng {e.lineno})")
            if cur_scene is None:
                boundary = 0.0
            else:
                boundary = t + G["scene"] / 2
                close_scene(boundary)
                t += G["scene"]
            cur_scene = {"code": e.value, "start": round(boundary, 3), "energy": energy}
            # đổi cảnh không kéo theo âm nền/tiếng động — chỉ là khoảng nghỉ G["scene"]
        elif k in ("ENV", "SFX"):
            pass                                   # âm nền + SFX đã bỏ hẳn (chủ kênh 11–12/2026); tag cũ bị bỏ qua, không chừa nghỉ
        elif k == "NL":
            energy = e.value
            out["energy"].append({"at": round(t, 3), "level": e.value})
        elif k == "NGẮT":
            out["pauses"].append({"start": round(t, 3), "dur": e.num()})
            t += e.num()
        elif k == "IM_LẶNG":
            out["silences"].append({"start": round(t - G["line"], 3), "end": round(t + e.num(), 3)})
            t += e.num()
        elif k == "REHOOK":
            out["rehooks"].append(round(t, 3))
        elif k in ("LOOP_OPEN", "LOOP_CLOSE"):
            out["loops"].append({"at": round(t, 3), "id": e.value, "op": "open" if k == "LOOP_OPEN" else "close"})
        elif k == "AD_BREAK":
            t += G["ad_break"]
            out["ad_breaks"].append(round(t - G["ad_break"] / 2, 3))
        elif k == "SHORT_START":
            out["shorts"].setdefault(e.value, {})["start"] = round(max(0, t - 0.05), 3)
        elif k == "SHORT_END":
            out["shorts"].setdefault(e.value, {})["end"] = round(t - G["line"] + 0.05, 3)
        elif k == "BEAT":
            out["beats"].append({"n": int(e.value) if e.value.isdigit() else e.value, "at": round(t, 3)})
        elif k == "PART":
            if out["lines"]:
                t += G["part"]
            out["parts"].append({"n": e.value, "at": round(t, 3)})

    total = round(t - G["line"] + cfg.pipeline["timeline"]["tail"], 3)
    close_scene(total)
    for s in out["scenes"]:
        lv = [x["level"] for x in out["energy"] if x["at"] <= s["start"] + G["scene"] + 0.5]  # tag NL ngay sau SCENE thuộc về cảnh đó
        s["energy"] = lv[-1] if lv else "VỪA"
    out["shorts"] = [{"k": k, **v} for k, v in sorted(out["shorts"].items()) if "start" in v and "end" in v]
    out["duration"] = total
    write_json(st.p("timeline.json"), out)
    # tương thích tools/yt/yt-report.mjs (tra điểm rơi giữ chân → câu thoại)
    write_json(st.p("transcript.json"), {"chunks": [{"i": n, "start": l["start"], "end": l["end"], "text": l["text"]} for n, l in enumerate(out["lines"])]})
    return out
