"""REMAKE 3 giai đoạn (prompts/r1_bible.md, r2_write.md, r3_qa.md) và vòng tự sửa trước DUYỆT 1.

Chạy tiếp được: bible.json, từng phần R2 (remake/part_XX.txt), kết quả R3 (qa_llm.json + remake/progress.json) được lưu
ngay sau mỗi lần gọi LLM. Hết hạn mức giữa chừng → chạy lại `titi remake N` là đi tiếp từ chỗ dừng, không gọi lại phần đã có.
"""
from __future__ import annotations

import json

from . import llm
from .config import Config
from .lint import estimate_times, lint
from .project import Registry, Story
from .script import parse, replace_beats
from .textnorm import read_int, syllables
from .util import ROOT, TitiError, log, read_json, read_text, sha1, write_json, write_text

ENERGY = {"CAO", "VỪA", "TRẦM", "TĂNG"}


def _tpl(name: str) -> str:
    return (ROOT / "prompts" / f"{name}.md").read_text(encoding="utf-8")


def _fill(t: str, **kv) -> str:
    for k, v in kv.items():
        t = t.replace("{{" + k + "}}", v if isinstance(v, str) else json.dumps(v, ensure_ascii=False))
    return t


def _vn_banned() -> str:
    from .shots import guard
    G = guard().get("banned", {})
    return ", ".join([*G.get("vi", []), *G.get("en", [])])


def _common(cfg: Config) -> str:
    return _fill(_tpl("common"), CHANNEL=cfg.channel["name"], BANNED="\n".join(f'"{b}"' for b in cfg.banned))


def _validate_bible(cfg: Config):
    def v(b: dict) -> None:
        for k in ("five_lines", "twenty_lines", "characters", "loops", "beats", "hook", "parts"):
            assert k in b, f"thiếu '{k}'"
        assert 15 <= len(b["twenty_lines"]) <= 30, "twenty_lines phải ~20 dòng"
        keys = {c["key"] for c in b["characters"]}
        for c in b["characters"]:
            assert " " not in c["key"], f"key '{c['key']}' không được có dấu cách"
            if c.get("variant_of"):   # biến thể tuổi: kế thừa giọng/nguyên mẫu của nhân vật gốc
                assert c["variant_of"] in keys, f"biến thể '{c['key']}': variant_of '{c['variant_of']}' không có trong characters"
                assert str(c.get("age", "")).strip(), f"biến thể '{c['key']}' thiếu age"
                assert len(str(c.get("appearance", "")).split()) >= 6, f"biến thể '{c['key']}' thiếu appearance riêng (tiếng Anh)"
                continue
            assert c["voice"] in cfg.voice_slots, f"voice '{c['voice']}' không có trong {cfg.voice_slots}"
            assert c.get("archetype") in cfg.archetypes, f"archetype '{c.get('archetype')}' không có trong danh sách"
            assert len(str(c.get("appearance", "")).split()) >= 6, f"nhân vật '{c['key']}' thiếu appearance (ngoại hình tiếng Anh, cụ thể)"
        _vn_bible(b)
        _family_ok(cfg, b)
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


def _vn_bible(b: dict) -> None:
    """R1 phải ra look/appearance Việt Nam hiện đại: từ cấm (config/vn_guard.yaml) → gọi lại R1 (vòng sửa R2 không sửa được bible)."""
    from .lint import find_terms
    from .shots import guard
    ban = [*guard().get("banned", {}).get("vi", []), *guard().get("banned", {}).get("en", [])]
    for s in b.get("scenes", []) or []:
        bad = find_terms(str(s.get("look", "")), ban)
        assert not bad, f"look cảnh '{s.get('code')}' có chi tiết Trung/Nhật/cổ trang ({', '.join(bad)}) — thay bằng chi tiết Việt Nam hiện đại"
    for c in b.get("characters", []) or []:
        bad = find_terms(str(c.get("appearance", "")), ban)
        assert not bad, f"appearance '{c.get('key')}' có chi tiết Trung/Nhật/cổ trang ({', '.join(bad)})"


def _family_ok(cfg: Config, b: dict) -> None:
    """Cây gia phả bible.family bắt buộc; lỗi cây (titi/kinship.py) → gọi lại R1 kèm lỗi."""
    from .kinship import Family
    assert isinstance(b.get("family"), dict) and b["family"].get("persons"), \
        "thiếu family (cây gia phả: persons, parents, marriages, vung, goi_bo_me, goc_nhin)"
    fam = Family.from_bible(b)
    errs = fam.check((cfg.pipeline.get("rules") or {}).get("kinship") or {},
                     [c["key"] for c in b.get("characters", []) if isinstance(c, dict) and c.get("key")])
    assert not errs, "cây gia phả sai: " + "; ".join(errs[:8])


def kinship_table(b: dict, keys: list[str] | None = None) -> str:
    """Bảng xưng hô do code tính (R2/R3 phải dùng đúng)."""
    from .kinship import Family
    fam = Family.from_bible(b)
    if fam is None:
        return "(bible chưa có cây gia phả)"
    pov = f"ngôi thứ nhất — người kể là {fam.pov}" if fam.pov else "ngôi thứ ba"
    return f"Vùng xưng hô: {fam.region}; gọi bố mẹ: {'/'.join(fam.parents_word)}; lời dẫn: {pov}.\n" + fam.table_text(keys)


def part_keys(b: dict, part: dict) -> list[str]:
    """Nhân vật có mặt trong phần: tên/key xuất hiện trong sự kiện các nhịp của phần (thiếu thì lấy hết)."""
    ev = " ".join(str(x.get("event", "")) for x in b.get("beats", []) if x["n"] in part.get("beats", []))
    keys = []
    for c in b.get("characters", []):
        if not isinstance(c, dict) or c.get("variant_of"):
            continue
        names = {c["key"].replace("_", " "), *(str(c.get("name", "")).split()[-1:])}
        if any(n and n in ev for n in names):
            keys.append(c["key"])
    if b.get("family", {}).get("goc_nhin", "").startswith("ngôi thứ nhất:"):
        keys.append(b["family"]["goc_nhin"].split(":", 1)[1].strip())
    return keys if len(keys) >= 2 else [c["key"] for c in b.get("characters", []) if isinstance(c, dict) and not c.get("variant_of")]


def fill_variants(b: dict) -> None:
    """Biến thể tuổi (variant_of) kế thừa voice/archetype/name của nhân vật gốc nếu thiếu — bước giọng, thẻ nhân vật dùng được ngay."""
    chars = {c["key"]: c for c in b.get("characters", []) if isinstance(c, dict) and c.get("key")}
    for c in chars.values():
        base = chars.get(str(c.get("variant_of") or ""))
        if base:
            for k in ("voice", "archetype", "name"):
                if not c.get(k) and base.get(k):
                    c[k] = base[k]


def split_minutes(b: dict, target: float) -> None:
    """Chuẩn hóa parts[].target_min cho tổng = mục tiêu (giữ tỉ lệ R1 chia; thiếu thì chia theo số nhịp)."""
    parts = b.get("parts") or []
    if not parts:
        return
    w = [float(p.get("target_min") or 0) for p in parts]
    if sum(w) <= 0 or any(x <= 0 for x in w):
        w = [float(len(p.get("beats") or [1])) for p in parts]
    k = target / sum(w)
    for p, x in zip(parts, w):
        p["target_min"] = round(x * k, 2)


def run_bible(cfg: Config, st: Story) -> dict:
    src = read_text(st.p("source.txt"))
    tgt = int(cfg.pipeline["remake"]["target_minutes"])
    spm = cfg.pipeline["tts"]["syllables_per_minute"]
    prompt = _fill(
        _tpl("r1_bible"),
        COMMON=_common(cfg), SOURCE_TEXT=src, TARGET_MINUTES=str(tgt), TARGET_SYLLABLES=str(int(tgt * spm)),
        RECENT_MOTIFS=", ".join(Registry(cfg).recent_motifs()) or "(chưa có)",
        SCENE_CODES=", ".join(cfg.scene_codes), ARCHETYPES=", ".join(cfg.archetypes), VOICE_SLOTS=", ".join(cfg.voice_slots),
        VN_BANNED=_vn_banned(),
    )
    log("R1 · BIBLE …")
    b = llm.complete_json(cfg, prompt, validate=_validate_bible(cfg))
    b["target_minutes"] = tgt
    split_minutes(b, tgt)
    fill_variants(b)
    write_json(st.p("bible.json"), b)
    from .kinship import family_md
    write_text(st.p("family.md"), family_md(b, st.state.get("title", "")))   # xem ở DUYỆT 1
    return b


def _part_prompt(cfg: Config, st: Story, b: dict, part: dict, tail: str, beats: list[int] | None = None, fix_note: str = "",
                 target: int | None = None) -> str:
    spm = cfg.pipeline["tts"]["syllables_per_minute"]
    beat_map = {x["n"]: x for x in b["beats"]}
    prev = [x for p in b["parts"] if p["part"] < part["part"] for n in p["beats"] for x in [beat_map[n]]]
    summary = " → ".join(f"[{x['n']}] {x['event']}" for x in prev) or "(đây là phần đầu)"
    return _fill(
        _tpl("r2_write"),
        COMMON=_common(cfg), BIBLE_JSON=json.dumps(b, ensure_ascii=False), PART_NUMBER=str(part["part"]),
        BEATS_IN_PART=", ".join(map(str, beats or part["beats"])), FIX_NOTE=fix_note, PREVIOUS_SUMMARY=summary,
        PREVIOUS_TAIL=tail or "(không có)", TARGET_SYLLABLES=str(int(target) if target else int(part.get("target_min", 5) * spm)),
        ENV_CODES=", ".join(cfg.env_codes), SFX_CODES=", ".join(cfg.fx_codes), SCENE_CODES=", ".join(cfg.scene_codes),
        EMOTIONS=", ".join(cfg.emotions), LABEL=cfg.channel["label"], INDEX_WORDS=read_int(st.index), VN_BANNED=_vn_banned(),
        KINSHIP_TABLE=kinship_table(b, part_keys(b, part)),
    )


def _clean(txt: str) -> str:
    lines = [l for l in txt.replace("```", "").splitlines() if l.strip()]
    return "\n".join(lines).strip() + "\n"


PART_TOL = 0.15   # R2: số âm tiết mỗi phần trong ±15% ngân sách


def speech_syllables(text: str) -> int:
    return sum(syllables(e.text) for e in parse(text).speech())


def part_budget(cfg: Config, part: dict) -> int:
    return int(float(part.get("target_min") or 0) * cfg.pipeline["tts"]["syllables_per_minute"])


def estimate_minutes(cfg: Config, text: str) -> float:
    return estimate_times(parse(text), cfg.pipeline["tts"]["syllables_per_minute"], cfg.pipeline["timeline"]["gaps"])[-1] / 60


def beat_of_lines(text: str) -> dict[int, int]:
    """Số dòng (1-based, như lint) → số nhịp [BEAT:n] chứa dòng đó."""
    import re
    out, cur = {}, None
    for i, line in enumerate(text.splitlines(), 1):
        m = re.match(r"^\[BEAT:(\d+)\]\s*$", line.strip())
        if m:
            cur = int(m[1])
        if cur is not None:
            out[i] = cur
    return out


def protected_beats(b: dict) -> set[int]:
    """Nhịp không rút gọn: hook (nhịp đầu + nhịp cao trào được kể trước), cú lật (new_twist), kết (nhịp cuối)."""
    ns = [x["n"] for x in b.get("beats", [])]
    keep = {x["n"] for x in b.get("beats", []) if x.get("new_twist")}
    if ns:
        keep |= {ns[0], ns[-1]}
    pk = (b.get("hook") or {}).get("peak_moment_beat")
    if pk is not None:
        keep.add(int(pk))
    return keep


def _rewrite_beats(cfg: Config, st: Story, b: dict, text: str, notes: dict[int, str], head: str,
                   targets: dict[int, int] | None = None) -> str:
    """Viết lại các nhịp (theo phần) với ghi chú riêng từng nhịp; lưu script.txt sau mỗi phần."""
    beat_part = {n: p for p in b["parts"] for n in p["beats"]}
    by_part: dict[int, list[int]] = {}
    for n in sorted(notes):
        if n in beat_part:
            by_part.setdefault(beat_part[n]["part"], []).append(n)
    for pn, ns in by_part.items():
        part = next(p for p in b["parts"] if p["part"] == pn)
        log(f"  {head}: phần {pn}, nhịp {ns}")
        note = ("\n\nCHỈ VIẾT LẠI các nhịp " + ", ".join(map(str, ns)) + " (mỗi nhịp mở đầu bằng [BEAT:n]; giữ các tag SCENE/NL/"
                "LOOP_OPEN/LOOP_CLOSE/REHOOK/AD_BREAK/SHORT_START/SHORT_END đang có trong nhịp), sửa theo:\n"
                + "\n".join(notes[n] for n in ns))
        # ngân sách = độ dài hiện tại của các nhịp viết lại (rút gọn: độ dài đích) — không phình theo ngân sách cả phần
        from .script import beat_blocks
        cur = {n: speech_syllables(body) for n, body in beat_blocks(text) if n in ns}
        target = sum((targets or {}).get(n, cur.get(n, 0)) for n in ns) or None
        new = _clean(llm.complete(cfg, _part_prompt(cfg, st, b, part, "", beats=ns, fix_note=note, target=target)))
        if parse(new).errors:
            log("  bản viết lại sai cú pháp — giữ bản cũ cho phần này")
            continue
        text = replace_beats(text, new)
        write_text(st.p("script.txt"), text)
    return text


def shorten(cfg: Config, st: Story, b: dict, text: str) -> str:
    """Tổng ước tính vượt mục tiêu > rules.duration_tolerance → rút gọn các nhịp dài nhất (giữ hook, cú lật, kết)."""
    from .script import beat_blocks
    tgt = float(b.get("target_minutes") or cfg.pipeline["remake"]["target_minutes"])
    tol = float(cfg.pipeline["rules"].get("duration_tolerance", 0.2))
    est = estimate_minutes(cfg, text)
    if est <= tgt * (1 + tol):
        return text
    spm = cfg.pipeline["tts"]["syllables_per_minute"]
    need = (est - tgt) * spm * 1.1            # âm tiết cần bớt (nhắm về đúng mục tiêu, dư 10%)
    keep = protected_beats(b)
    sizes = sorted(((speech_syllables(body), n) for n, body in beat_blocks(text) if n is not None and n not in keep), reverse=True)
    notes, cut, targets = {}, 0.0, {}
    for size, n in sizes:
        if cut >= need or size < 40:
            break
        to = max(25, int(size * 0.55))
        notes[n] = f"- nhịp {n}: RÚT GỌN còn khoảng {to} âm tiết (hiện {size}): giữ sự kiện chính, thoại then chốt và SHOT cần thiết; bỏ lời dẫn thừa, gộp câu."
        cut += size - to
        targets[n] = to
    if not notes:
        return text
    log(f"Rút gọn: ước tính {est:.1f} phút > mục tiêu {tgt:g} phút +{tol:.0%} — rút {len(notes)} nhịp dài nhất")
    return _rewrite_beats(cfg, st, b, text, notes, "rút gọn", targets)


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
        budget = part_budget(cfg, part)
        n = speech_syllables(txt)
        if budget and cfg.pipeline["remake"].get("part_rewrite", True) and abs(n / budget - 1) > PART_TOL:   # ngoài ngân sách ±15%: viết lại 1 lần kèm số đo
            log(f"  phần {part['part']}: {n} âm tiết, ngân sách {budget} (±{PART_TOL:.0%}) — viết lại cho đúng độ dài")
            fix = (f"\n\nBẢN TRƯỚC DÀI {n} ÂM TIẾT, NGÂN SÁCH PHẦN NÀY LÀ {budget} (±{PART_TOL:.0%}, tức "
                   f"{int(budget * (1 - PART_TOL))}–{int(budget * (1 + PART_TOL))}). "
                   + ("Viết GỌN lại: bớt lời dẫn thừa, gộp câu, giữ sự kiện và thoại then chốt." if n > budget
                      else "Viết ĐẦY ĐỦ hơn: thêm hành động, chi tiết, thoại cho các nhịp, không thêm sự kiện mới."))
            txt2 = _clean(llm.complete(cfg, _part_prompt(cfg, st, b, part, tail) + fix))
            if not parse(txt2).errors and abs(speech_syllables(txt2) / budget - 1) < abs(n / budget - 1):
                txt = txt2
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
        TITLE_REFS=_title_refs(cfg, b), KINSHIP_TABLE=kinship_table(b),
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


LINT_HINT = {
    "nhân_vật": "chỉ dùng key nhân vật có trong bible; vai không có trong bible thì bỏ thoại hoặc để lời dẫn kể lại",
    "shot": "SHOT chỉ gắn key có trong bible",
    "shot_nhân_vật": "nhân vật được tả trong SHOT phải nằm trong cột nhân vật (key bible); SHOT \"-\" thì không tả người; "
                     "người không có trong bible thì bỏ khỏi mô tả SHOT",
    "shot_tuổi": "SHOT hồi tưởng tuổi nhỏ phải gắn biến thể tuổi có trong bible (key có variant_of); bible không có biến thể thì "
                 "tả người lớn đang nhớ lại hoặc tả đồ vật, không tả trẻ em",
    "việt_hóa": "thay chi tiết Trung/Nhật/cổ trang bằng chi tiết Việt Nam hiện đại; bàn thờ ghi rõ có ảnh thờ, không chữ Hán",
    "danh_xưng": "dùng ĐÚNG bảng xưng hô (code tính từ cây gia phả); danh xưng không kèm tên thì thêm @người_nghe vào tag thoại; "
                 "lời dẫn ngôi thứ ba luôn kèm tên (\"cậu Quang\") hoặc \"cậu của <tên>\"",
}


def run_fix(cfg: Config, st: Story, b: dict, script_text: str, qa: dict, lint_rep: dict) -> str:
    """Viết lại các nhịp QA đánh dấu + MỌI nhịp có lỗi chặn của lint (theo số dòng); thời lượng vượt → rút gọn trước."""
    errs = [i for i in lint_rep.get("issues", []) if i["level"] == "error"]
    if any(i["rule"] == "thời_lượng" for i in errs):
        script_text = shorten(cfg, st, b, script_text)   # lưu script.txt sau mỗi phần rút gọn
    line_beat = beat_of_lines(script_text)
    notes: dict[int, list[str]] = {}
    qa_beats = set(qa.get("rewrite_beats") or []) | {i["beat"] for i in qa.get("issues", []) if i.get("severity") == "high" and i.get("beat")}
    for i in qa.get("issues", []):
        if i.get("beat") in qa_beats:
            notes.setdefault(i["beat"], []).append(f"- nhịp {i.get('beat')}: {i.get('problem')} → {i.get('fix')}")
    for n in qa_beats:
        notes.setdefault(n, [])
    general = []
    for i in errs:
        if i["rule"] == "thời_lượng":
            continue
        n = line_beat.get(int(i.get("lineno") or 0))
        msg = f"- {i['rule']}: {i['message']}" + (f" ({LINT_HINT[i['rule']]})" if i["rule"] in LINT_HINT else "")
        if n is None and i["rule"] == "nhắc_kênh":   # câu nhắc tên kênh thuộc nhịp có [AD_BREAK] đầu tiên
            ad = next((k for k, line in enumerate(script_text.splitlines(), 1) if line.strip() == "[AD_BREAK]"), None)
            n = line_beat.get(ad) if ad else None
        if n is not None:
            notes.setdefault(n, []).append(msg + (f" [dòng {i['lineno']}]" if i.get("lineno") else ""))
        else:
            general.append(msg)
    if general and not notes and line_beat:   # lỗi không gắn được dòng: giao cho nhịp cuối
        notes.setdefault(max(line_beat.values()), [])
    if not notes:
        return script_text
    merged = {n: "\n".join(dict.fromkeys(v + general[:10])) or f"- nhịp {n}: viết lại cho tốt hơn" for n, v in notes.items()}
    return _rewrite_beats(cfg, st, b, script_text, merged, "sửa")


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
    prog = read_json(st.p("remake", "progress.json"), default={}) or {}
    if not prog.get("shorten_done"):   # vượt mục tiêu > 20% → rút gọn các nhịp dài nhất TRƯỚC R3
        text = shorten(cfg, st, b, text)
        write_text(st.p("script.txt"), text)
        write_json(st.p("remake", "progress.json"), {**prog, "shorten_done": True})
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
    errs = [i for i in lint_rep.get("issues", []) if i["level"] == "error"]
    st.mark("remake", pass_=passed, scores=qa.get("scores"), lint_errors=len(errs),
            minutes=round(estimate_minutes(cfg, text), 1), target_minutes=b.get("target_minutes"))
    st.state["steps"]["gate1"] = {"status": "pending", **({"blocked": True} if errs else {})}
    st.save()
    if errs:
        from .lint import Issue, format_errors
        log(f"⛔ Còn {len(errs)} lỗi chặn của lint sau {cfg.pipeline['remake']['max_fix_rounds']} vòng sửa — dừng ở DUYỆT 1, "
            "không sang shots/voice cho tới khi sửa hết:\n" + format_errors([Issue(**i) for i in errs]))
    elif not passed:
        log("⚠ Chưa đạt sau các vòng sửa — xem qa_llm.json và lint.json trước khi duyệt.")
    return qa
