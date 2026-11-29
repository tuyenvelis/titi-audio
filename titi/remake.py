"""REMAKE 3 giai đoạn (prompts/r1_bible.md, r2_write.md, r3_qa.md) và vòng tự sửa trước DUYỆT 1.

Chạy tiếp được: bible.json, từng phần R2 (remake/part_XX.txt), kết quả R3 (qa_llm.json + remake/progress.json) được lưu
ngay sau mỗi lần gọi LLM. Hết hạn mức giữa chừng → chạy lại `titi remake N` là đi tiếp từ chỗ dừng, không gọi lại phần đã có.
"""
from __future__ import annotations

import json

from . import llm
from .config import Config
from .lint import lint
from .project import Registry, Story
from .script import parse, replace_beats
from .textnorm import read_int
from .util import ROOT, TitiError, log, read_json, read_text, sha1, write_json, write_text

ENERGY = {"CAO", "VỪA", "TRẦM", "TĂNG"}


def _tpl(name: str) -> str:
    return (ROOT / "prompts" / f"{name}.md").read_text(encoding="utf-8")


def _fill(t: str, **kv) -> str:
    for k, v in kv.items():
        t = t.replace("{{" + k + "}}", v if isinstance(v, str) else json.dumps(v, ensure_ascii=False))
    return t


def _common(cfg: Config) -> str:
    return _fill(_tpl("common"), CHANNEL=cfg.channel["name"], BANNED="\n".join(f'"{b}"' for b in cfg.banned))


def _validate_bible(cfg: Config):
    def v(b: dict) -> None:
        for k in ("five_lines", "twenty_lines", "characters", "loops", "beats", "hook", "parts"):
            assert k in b, f"thiếu '{k}'"
        assert 15 <= len(b["twenty_lines"]) <= 30, "twenty_lines phải ~20 dòng"
        keys = set()
        for c in b["characters"]:
            assert c["voice"] in cfg.voice_slots, f"voice '{c['voice']}' không có trong {cfg.voice_slots}"
            assert c.get("archetype") in cfg.archetypes, f"archetype '{c.get('archetype')}' không có trong danh sách"
            assert " " not in c["key"], f"key '{c['key']}' không được có dấu cách"
            assert len(str(c.get("appearance", "")).split()) >= 8, f"nhân vật '{c['key']}' thiếu appearance (ngoại hình tiếng Anh, cụ thể)"
            keys.add(c["key"])
        beat_ns = {x["n"] for x in b["beats"]}
        for x in b["beats"]:
            assert x["scene"] in cfg.scene_codes, f"beat {x['n']}: scene '{x['scene']}' không hợp lệ"
            assert x["energy"] in ENERGY, f"beat {x['n']}: energy '{x['energy']}'"
        for p in b["parts"]:
            assert set(p["beats"]) <= beat_ns, f"part {p['part']} chứa beat không tồn tại"
        assert any(l["id"] == "L0" for l in b["loops"]), "thiếu vòng L0"
        looks = {x.get("code"): x.get("look", "") for x in b.get("scenes", [])}
        for code in {x["scene"] for x in b["beats"]}:
            assert len(str(looks.get(code, "")).split()) >= 6, f"cảnh '{code}' thiếu look (địa điểm, thời điểm, ánh sáng, chi tiết — tiếng Anh)"

    return v


def run_bible(cfg: Config, st: Story) -> dict:
    src = read_text(st.p("source.txt"))
    tgt = int(cfg.pipeline["remake"]["target_minutes"])
    spm = cfg.pipeline["tts"]["syllables_per_minute"]
    prompt = _fill(
        _tpl("r1_bible"),
        COMMON=_common(cfg), SOURCE_TEXT=src, TARGET_MINUTES=str(tgt), TARGET_SYLLABLES=str(int(tgt * spm)),
        RECENT_MOTIFS=", ".join(Registry(cfg).recent_motifs()) or "(chưa có)",
        SCENE_CODES=", ".join(cfg.scene_codes), ARCHETYPES=", ".join(cfg.archetypes), VOICE_SLOTS=", ".join(cfg.voice_slots),
    )
    log("R1 · BIBLE …")
    b = llm.complete_json(cfg, prompt, validate=_validate_bible(cfg))
    b["target_minutes"] = tgt
    write_json(st.p("bible.json"), b)
    return b


def _part_prompt(cfg: Config, st: Story, b: dict, part: dict, tail: str, beats: list[int] | None = None, fix_note: str = "") -> str:
    spm = cfg.pipeline["tts"]["syllables_per_minute"]
    beat_map = {x["n"]: x for x in b["beats"]}
    prev = [x for p in b["parts"] if p["part"] < part["part"] for n in p["beats"] for x in [beat_map[n]]]
    summary = " → ".join(f"[{x['n']}] {x['event']}" for x in prev) or "(đây là phần đầu)"
    return _fill(
        _tpl("r2_write"),
        COMMON=_common(cfg), BIBLE_JSON=json.dumps(b, ensure_ascii=False), PART_NUMBER=str(part["part"]),
        BEATS_IN_PART=", ".join(map(str, beats or part["beats"])), FIX_NOTE=fix_note, PREVIOUS_SUMMARY=summary,
        PREVIOUS_TAIL=tail or "(không có)", TARGET_SYLLABLES=str(int(part.get("target_min", 5) * spm)),
        ENV_CODES=", ".join(cfg.env_codes), SFX_CODES=", ".join(cfg.fx_codes), SCENE_CODES=", ".join(cfg.scene_codes),
        EMOTIONS=", ".join(cfg.emotions), LABEL=cfg.channel["label"], INDEX_WORDS=read_int(st.index),
    )


def _clean(txt: str) -> str:
    lines = [l for l in txt.replace("```", "").splitlines() if l.strip()]
    return "\n".join(lines).strip() + "\n"


def part_file(st: Story, n: int):
    return st.p("remake", f"part_{int(n):02d}.txt")


def run_write(cfg: Config, st: Story, b: dict) -> str:
    out = ""
    for part in b["parts"]:
        f = part_file(st, part["part"])
        if f.exists() and f.read_text(encoding="utf-8").strip():
            log(f"R2 · phần {part['part']}/{len(b['parts'])}: đã có ({f.name}), bỏ qua")
            out += read_text(f)
            continue
        tail = "\n".join(out.strip().splitlines()[-15:])
        log(f"R2 · phần {part['part']}/{len(b['parts'])} (nhịp {part['beats'][0]}–{part['beats'][-1]}) …")
        txt = _clean(llm.complete(cfg, _part_prompt(cfg, st, b, part, tail)))
        sc = parse(txt)
        if sc.errors:  # sai cú pháp: gọi lại 1 lần kèm lỗi
            errs = "; ".join(f"dòng {e.lineno}: {e.message}" for e in sc.errors[:10])
            log(f"  sai cú pháp ({len(sc.errors)}), viết lại phần này")
            txt = _clean(llm.complete(cfg, _part_prompt(cfg, st, b, part, tail) + f"\n\nBẢN TRƯỚC SAI CÚ PHÁP: {errs}"))
        write_text(f, txt)   # lưu ngay: hết hạn mức ở phần sau thì phần này không mất
        out += txt
    write_text(st.p("script.txt"), out)
    return out


def _title_refs(cfg: Config, b: dict) -> str:
    """{{TITLE_REFS}} cho R3: tiêu đề vượt trội gần nhất của đối thủ (titi iq rivals) — chỉ tham chiếu cấu trúc."""
    try:
        from .iq.refs import title_refs
        return title_refs(cfg, [str(m) for m in b.get("motif_tags") or []])
    except Exception:  # noqa: BLE001
        return "(chưa có dữ liệu đối thủ)"


def run_qa(cfg: Config, st: Story, b: dict, script_text: str) -> tuple[dict, dict]:
    sc = parse(script_text)
    rep = lint(sc, cfg, b, index=st.index)
    write_json(st.p("lint.json"), rep.to_dict())
    log(rep.text().splitlines()[0])
    prompt = _fill(
        _tpl("r3_qa"), COMMON=_common(cfg), BIBLE_JSON=json.dumps(b, ensure_ascii=False), FULL_SCRIPT=script_text,
        LINT_REPORT=rep.text(), LABEL_FORMAT=cfg.channel["title"]["label_format"].format(n=st.index),
        TITLE_REFS=_title_refs(cfg, b),
    )
    h = sha1(script_text, json.dumps(b, ensure_ascii=False, sort_keys=True))
    prog = read_json(st.p("remake", "progress.json"), default={}) or {}
    if prog.get("qa_for") == h and st.p("qa_llm.json").exists():
        log("R3 · QA: đã có cho bản kịch bản này, dùng lại")
        return rep.to_dict(), read_json(st.p("qa_llm.json"))
    log("R3 · QA …")
    qa = llm.complete_json(cfg, prompt, validate=lambda d: (d["pass"], d["issues"], d["title_options"]), temperature=0.3)
    write_json(st.p("qa_llm.json"), qa)
    write_json(st.p("remake", "progress.json"), {**prog, "qa_for": h})
    return rep.to_dict(), qa


def run_fix(cfg: Config, st: Story, b: dict, script_text: str, qa: dict, lint_rep: dict) -> str:
    beats = sorted(set(qa.get("rewrite_beats") or []) | {i["beat"] for i in qa.get("issues", []) if i.get("severity") == "high" and i.get("beat")})
    if not beats:
        return script_text
    beat_part = {n: p for p in b["parts"] for n in p["beats"]}
    notes = [f"- nhịp {i.get('beat')}: {i.get('problem')} → {i.get('fix')}" for i in qa.get("issues", []) if i.get("beat") in beats]
    notes += [f"- {i['rule']}: {i['message']}" for i in lint_rep.get("issues", []) if i["level"] == "error"][:15]
    by_part: dict[int, list[int]] = {}
    for n in beats:
        if n in beat_part:
            by_part.setdefault(beat_part[n]["part"], []).append(n)
    for pn, ns in by_part.items():
        part = next(p for p in b["parts"] if p["part"] == pn)
        log(f"  sửa phần {pn}, nhịp {ns}")
        note = "\n\nCHỈ VIẾT LẠI các nhịp " + ", ".join(map(str, ns)) + " (mỗi nhịp mở đầu bằng [BEAT:n]), sửa theo:\n" + "\n".join(notes)
        new = _clean(llm.complete(cfg, _part_prompt(cfg, st, b, part, "", beats=ns, fix_note=note)))
        script_text = replace_beats(script_text, new)
        write_text(st.p("script.txt"), script_text)   # lưu ngay sau mỗi phần sửa
    return script_text


def reset_from(st: Story, from_step: str) -> None:
    """Xóa tiến độ từ bước `from_step` trở đi (auto = giữ hết, đi tiếp từ chỗ dừng)."""
    drop: list = []
    if from_step == "bible":
        drop = [st.p("bible.json"), st.p("script.txt"), st.p("qa_llm.json"), st.p("remake")]
    elif from_step == "write":
        drop = [st.p("script.txt"), st.p("qa_llm.json"), st.p("remake")]
    elif from_step == "qa":
        drop = [st.p("qa_llm.json"), st.p("remake", "progress.json")]
    for f in drop:
        if f.is_dir():
            import shutil
            shutil.rmtree(f)
        else:
            f.unlink(missing_ok=True)


def remake(cfg: Config, st: Story, *, from_step: str = "auto") -> dict:
    st.require("remake")
    try:
        return _remake(cfg, st, from_step)
    except llm.LLMQuotaError as e:
        done = sorted(p.name for p in st.p("remake").glob("part_*.txt")) if st.p("remake").exists() else []
        saved = ["bible.json"] * st.p("bible.json").exists() + done + ["qa_llm.json"] * st.p("qa_llm.json").exists()
        when = f"sau {e.reset_at}" if e.reset_at else "sau"
        raise llm.LLMQuotaError(f"{e}\n⏸ Hết hạn mức — đã lưu: {', '.join(saved) or '(chưa có gì)'}. "
                                f"Chạy lại {when} bằng `titi remake {st.index}` (đi tiếp từ chỗ dừng).", e.reset_at) from None


def _remake(cfg: Config, st: Story, from_step: str) -> dict:
    reset_from(st, from_step)
    b = st.bible() if st.p("bible.json").exists() else run_bible(cfg, st)
    prog = read_json(st.p("remake", "progress.json"), default={}) or {}
    text = read_text(st.p("script.txt")) if st.p("script.txt").exists() and prog.get("write_done") else run_write(cfg, st, b)
    write_json(st.p("remake", "progress.json"), {**(read_json(st.p("remake", "progress.json"), default={}) or {}), "write_done": True})
    lint_rep, qa = run_qa(cfg, st, b, text)
    for rnd in range(int(cfg.pipeline["remake"]["max_fix_rounds"])):
        if qa.get("pass") and lint_rep["ok"]:
            break
        log(f"Vòng sửa {rnd + 1} …")
        text = run_fix(cfg, st, b, text, qa, lint_rep)
        lint_rep, qa = run_qa(cfg, st, b, text)
    write_json(st.p("seo_draft.json"), {k: qa.get(k) for k in ("summary", "description_line1", "title_options", "thumbnail_text_options", "thumbnail_scene", "chapters", "shorts", "hashtags")})
    Registry(cfg).set(st.index, motifs=b.get("motif_tags", []), title_seed=b.get("title_seed", ""))
    passed = bool(qa.get("pass")) and lint_rep["ok"]
    st.mark("remake", pass_=passed, scores=qa.get("scores"))
    st.state["steps"]["gate1"] = {"status": "pending"}
    st.save()
    if not passed:
        log("⚠ Chưa đạt sau các vòng sửa — xem qa_llm.json và lint.json trước khi duyệt.")
    return qa
