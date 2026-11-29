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


KEEP_TAGS = ("LOOP_OPEN", "LOOP_CLOSE", "REHOOK", "AD_BREAK", "SHORT_START", "SHORT_END")
LOOP_TAGS = ("LOOP_OPEN", "LOOP_CLOSE")


def lint_errors(cfg: Config, b: dict, text: str, index: int | None = None) -> list:
    return lint(parse(text), cfg, b, index=index).errors


def _autofix(cfg: Config, st: Story, b: dict, text: str, where: str = "") -> str:
    """Sửa tất định (titi/autofix.py) — chỉ nhận thay đổi làm giảm lỗi chặn."""
    if cfg.pipeline["remake"].get("autofix", True) is False:
        return text
    from .autofix import autofix
    new, done = autofix(cfg, b, text, st.index)
    if done:
        log(f"  tự sửa{(' ' + where) if where else ''}: " + "; ".join(done))
    return new


def _one(line: str):
    ev = parse(line).events
    return ev[0] if ev else None


def restore_tags(old: str, new: str, allow_loops: bool = False) -> str:
    """Giữ cấu trúc nhịp khi LLM viết lại: tag LOOP/REHOOK/AD_BREAK/SHORT của bản cũ bị mất → chèn lại ở vị trí tương ứng (theo tỉ lệ
    câu nói); tag loại đó mà bản cũ không có → bỏ (trừ khi đang sửa lỗi vòng lặp); mất SCENE / mất hết SHOT → lấy lại từ bản cũ."""
    old_ev = parse(old).events
    want = [(e.kind, e.value) for e in old_ev if e.kind in KEEP_TAGS]
    lines, seen = [], set()
    for line in new.splitlines():
        e = _one(line)
        if e and e.kind in KEEP_TAGS:
            k = (e.kind, e.value)
            if k in seen or (k not in want and not (allow_loops and e.kind in LOOP_TAGS)):
                continue
            seen.add(k)
        lines.append(line)
    old_sp = [e.lineno for e in old_ev if e.is_speech]

    def head_end(ls: list[str]) -> int:   # vị trí sau [BEAT]/[SCENE]/[ENV]/[NL] đầu nhịp
        i = 0
        while i < len(ls) and (e := _one(ls[i])) is not None and e.kind in ("BEAT", "SCENE", "ENV", "NL"):
            i += 1
        return i

    if not any((e := _one(x)) and e.kind == "SHOT" for x in lines):
        shot = next((e for e in old_ev if e.kind == "SHOT"), None)
        if shot:
            lines.insert(head_end(lines), f"[SHOT: {shot.value}]")
    old_scene = next((e.value for e in old_ev if e.kind == "SCENE"), None)
    if old_scene and not any((e := _one(x)) and e.kind == "SCENE" for x in lines):
        lines.insert(1 if lines and lines[0].strip().startswith("[BEAT:") else 0, f"[SCENE:{old_scene}]")
    for e in old_ev:
        if e.kind not in KEEP_TAGS or (e.kind, e.value) in seen:
            continue
        if allow_loops and e.kind in LOOP_TAGS:
            continue                            # đang sửa vòng lặp: theo bản mới
        frac = sum(1 for n in old_sp if n < e.lineno) / max(1, len(old_sp))
        new_sp = [i for i, x in enumerate(lines) if (f := _one(x)) is not None and f.is_speech]
        k = round(frac * len(new_sp))
        at = new_sp[k - 1] + 1 if k > 0 and new_sp else head_end(lines)
        if e.kind in ("REHOOK", "SHORT_START") and k < len(new_sp) and k > 0:
            at = new_sp[k]                      # đứng TRƯỚC câu re-hook / câu mở Shorts
            while at > 0 and (f := _one(lines[at - 1])) is not None and f.kind == "SHOT":
                at -= 1
        lines.insert(at, f"[{e.kind}:{e.value}]" if e.value else f"[{e.kind}]")
        seen.add((e.kind, e.value))
    return "\n".join(lines)


def _beat_starts(text: str) -> dict[int, int]:
    import re
    return {int(m[1]): i for i, line in enumerate(text.splitlines(), 1) if (m := re.match(r"^\[BEAT:(\d+)\]\s*$", line.strip()))}


def beat_errors(text: str, errs: list) -> dict[int, list]:
    """Lỗi chặn (có số dòng) → nhịp chứa dòng đó."""
    lb = beat_of_lines(text)
    out: dict[int, list] = {}
    for i in errs:
        n = lb.get(int(getattr(i, "lineno", 0) or 0))
        if n is not None:
            out.setdefault(n, []).append(i)
    return out


def _present_keys(b: dict, body: str) -> list[str]:
    from .lint import char_names
    from .script import parse_shot
    keys = []
    for e in parse(body).events:
        if e.is_speech and e.key:
            keys.append(e.key)
        if e.listener:
            keys.append(e.listener)
        if e.kind == "SHOT":
            keys += parse_shot(e.value)["chars"]
    import re
    for nm, ks in char_names(b).items():
        if re.search(rf"(?<!\w){re.escape(nm)}(?!\w)", body):
            keys += sorted(ks)
    g = str((b.get("family") or {}).get("goc_nhin", ""))
    if g.startswith("ngôi thứ nhất") and ":" in g:
        keys.append(g.split(":", 1)[1].strip())
    return list(dict.fromkeys(keys))


def beat_context(cfg: Config, b: dict, text: str, n: int, errs: list) -> str:
    """Ngữ cảnh sửa một nhịp: lỗi chính xác (kèm dòng), vòng lặp đang mở, tag bắt buộc giữ, bảng xưng hô người có mặt, bản hiện tại."""
    from .script import beat_blocks
    body = dict((k, v) for k, v in beat_blocks(text) if k is not None).get(n, "")
    lines = text.splitlines()
    start = _beat_starts(text).get(n, 10 ** 9)
    open_ = []
    for e in parse(text).events:
        if e.lineno >= start:
            break
        if e.kind == "LOOP_OPEN":
            open_.append(e.value)
        elif e.kind == "LOOP_CLOSE" and e.value in open_:
            open_.remove(e.value)
    ev = parse(body).events
    keep = [f"[{e.kind}:{e.value}]" if e.value else f"[{e.kind}]" for e in ev if e.kind in KEEP_TAGS or e.kind == "SCENE"]
    out = [f"NHỊP {n}:"]
    mine = beat_errors(text, errs).get(n, [])
    for i in mine:
        ln = int(i.lineno or 0)
        src = lines[ln - 1].strip() if 0 < ln <= len(lines) else ""
        hint = LINT_HINT.get(i.rule, "")
        out.append(f"  - LỖI CHẶN {i.rule}: {i.message}" + (f" ({hint})" if hint else "") + (f"\n      dòng lỗi: {src}" if src else ""))
    out.append(f"  - Vòng lặp đang mở trước nhịp này: {', '.join(open_) or '(không)'} — tối đa "
               f"{cfg.pipeline['rules']['max_open_loops']} vòng mở cùng lúc (không tính L0); chỉ đóng vòng đang mở.")
    out.append(f"  - Tag BẮT BUỘC giữ nguyên (đúng giá trị, đúng chỗ tương ứng): {' '.join(keep) or '(không có)'}; "
               "không thêm LOOP_OPEN/LOOP_CLOSE/SHORT/AD_BREAK nào khác.")
    keys = _present_keys(b, body)
    if b.get("family"):
        out.append("  - Xưng hô giữa những người có mặt (code tính, dùng đúng):\n" +
                   "\n".join("      " + x for x in kinship_table(b, keys).splitlines()))
    out.append("  - Mỗi người được tả trong SHOT phải có key trong cột nhân vật; SHOT cận ≤ "
               f"{float(cfg.pipeline['rules'].get('max_closeup_ratio', 0.35)):.0%} — ưu tiên trung/toàn, đồ vật, bàn tay, bóng lưng.")
    out.append(f"  - Bản hiện tại:\n<beat>\n{body.strip()}\n</beat>")
    return "\n".join(out)


def salvage(txt: str) -> str:
    """Bỏ rác LLM hay chép lại từ prompt (<beat>, "NHỊP n:", "- LỖI…", dòng giải thích không tag) trước khi kiểm cú pháp."""
    import re
    keep = []
    for line in txt.splitlines():
        s = line.strip()
        if not s or re.match(r"^</?beat>$", s, re.I) or not s.startswith("["):
            continue
        keep.append(s)
    return "\n".join(keep) + "\n"


def fix_score(cfg: Config, b: dict, text: str, errs: list) -> tuple[int, float]:
    """(số lỗi chặn, phần thời lượng lệch VƯỢT dải mềm) — bản viết lại chỉ được nhận khi điểm không tệ hơn (so theo thứ tự).
    Dải mềm = remake.duration_soft × rules.duration_tolerance (mặc định ±10%): ngoài dải này bản viết lại không được kéo lệch thêm,
    để các vòng sửa QA không đẩy thời lượng dần ra mép ±20%."""
    tgt = float(b.get("target_minutes") or cfg.pipeline["remake"]["target_minutes"] or 0)
    tol = float(cfg.pipeline["rules"].get("duration_tolerance", 0.2)) * float(cfg.pipeline["remake"].get("duration_soft", 0.5))
    over = max(0.0, abs(estimate_minutes(cfg, text) / tgt - 1) - tol) if tgt else 0.0
    return len(errs), round(over, 4)


def _rewrite_beats(cfg: Config, st: Story, b: dict, text: str, notes: dict[int, str], head: str,
                   targets: dict[int, int] | None = None, retry_beats: set[int] | None = None, stats: dict | None = None) -> str:
    """Viết lại các nhịp (gom theo phần) kèm ngữ cảnh sửa từng nhịp; lưu script.txt sau mỗi phần.
    Mỗi nhịp mới được thử riêng: thay vào → tự sửa tất định → lint; chỉ NHẬN khi số lỗi chặn không tăng (giữ bản ít lỗi nhất).
    Nhịp trong `retry_beats` còn lỗi chặn → gọi lại (tối đa remake.beat_fix_attempts lần) kèm lỗi mới nhất."""
    from .script import beat_blocks
    stats = stats if stats is not None else {}
    beat_part = {n: p for p in b["parts"] for n in p["beats"]}
    by_part: dict[int, list[int]] = {}
    for n in sorted(notes):
        if n in beat_part:
            by_part.setdefault(beat_part[n]["part"], []).append(n)
    attempts = max(1, int(cfg.pipeline["remake"].get("beat_fix_attempts", 2))) if retry_beats else 1
    errs = lint_errors(cfg, b, text, st.index)
    for pn, ns in by_part.items():
        part = next(p for p in b["parts"] if p["part"] == pn)
        todo = list(ns)
        for attempt in range(attempts):
            if not todo:
                break
            log(f"  {head}: phần {pn}, nhịp {todo}" + (f" (lần {attempt + 1})" if attempt else ""))
            ctx = "\n\n".join(beat_context(cfg, b, text, n, errs) for n in todo)
            asks = "\n".join(notes[n] for n in todo if notes.get(n)) if attempt == 0 else \
                "BẢN VIẾT LẠI TRƯỚC VẪN CÒN LỖI CHẶN (xem LỖI CHẶN ở trên — đó là lỗi của bản hiện tại). Sửa đúng các dòng đó."
            note = ("\n\nCHỈ VIẾT LẠI các nhịp " + ", ".join(map(str, todo)) + " (mỗi nhịp mở đầu bằng [BEAT:n]). Sửa TỐI THIỂU trên bản "
                    "hiện tại: đổi đúng các dòng có lỗi / được yêu cầu, giữ nguyên các dòng khác và mọi tag bắt buộc.\n"
                    + ctx + ("\n\nYÊU CẦU SỬA:\n" + asks if asks else ""))
            # ngân sách = độ dài hiện tại của các nhịp viết lại (rút gọn: độ dài đích) — không phình theo ngân sách cả phần
            cur = {n: speech_syllables(body) for n, body in beat_blocks(text) if n in todo}
            target = sum((targets or {}).get(n, cur.get(n, 0)) for n in todo) or None
            stats["llm_calls"] = stats.get("llm_calls", 0) + 1
            new = salvage(_clean(llm.complete(cfg, _part_prompt(cfg, st, b, part, "", beats=todo, fix_note=note, target=target))))
            bad = parse(new).errors
            if bad:
                log(f"  bản viết lại sai cú pháp ({bad[0].message}: {bad[0].line[:60]}) — giữ bản cũ")
                stats["rejected"] = stats.get("rejected", 0) + len(todo)
                continue
            new_blocks = {n: body for n, body in beat_blocks(new) if n in todo}
            old_blocks = {n: body for n, body in beat_blocks(text) if n is not None}
            mine = beat_errors(text, errs)
            cur_score = fix_score(cfg, b, text, errs)
            for n in todo:
                if n not in new_blocks or n not in old_blocks:
                    continue
                loops_fix = any(i.rule == "vòng_lặp" for i in mine.get(n, []))
                body = restore_tags(old_blocks[n], new_blocks[n], allow_loops=loops_fix)
                cand = _autofix(cfg, st, b, replace_beats(text, body), f"nhịp {n}")
                ce = lint_errors(cfg, b, cand, st.index)
                sc = fix_score(cfg, b, cand, ce)
                if sc <= cur_score:
                    text, errs, cur_score = cand, ce, sc
                    stats["accepted"] = stats.get("accepted", 0) + 1
                else:
                    why = f"{len(ce)} lỗi chặn > {len(errs)}" if len(ce) > len(errs) else f"thời lượng lệch thêm ({sc[1]:+.1%})"
                    log(f"  nhịp {n}: bản mới {why} — bỏ, giữ bản cũ")
                    stats["rejected"] = stats.get("rejected", 0) + 1
            write_text(st.p("script.txt"), text)
            left = beat_errors(text, errs)
            todo = [n for n in todo if n in (retry_beats or set()) and left.get(n)]
    return text


def shorten(cfg: Config, st: Story, b: dict, text: str, stats: dict | None = None, deep: bool = False) -> str:
    """Tổng ước tính vượt mục tiêu > rules.duration_tolerance → rút gọn các nhịp dài nhất (giữ hook, cú lật, kết).
    deep (vòng sửa): nhịp thường đã ngắn mà vẫn vượt → rút cả nhịp ngắn hơn, rồi tỉa nhẹ (~80%) nhịp hook/cú lật/kết dài
    — giữ nguyên sự kiện, câu then chốt."""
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
    floor = 28 if deep else 40
    for size, n in sizes:
        if cut >= need or size < floor:
            break
        to = max(20 if deep else 25, int(size * (0.6 if deep else 0.55)))
        notes[n] = f"- nhịp {n}: RÚT GỌN còn khoảng {to} âm tiết (hiện {size}): giữ sự kiện chính, thoại then chốt và SHOT cần thiết; bỏ lời dẫn thừa, gộp câu."
        cut += size - to
        targets[n] = to
    if deep and cut < need:
        big = sorted(((speech_syllables(body), n) for n, body in beat_blocks(text) if n in keep), reverse=True)
        for size, n in big:
            if cut >= need or size < 60:
                break
            to = int(size * 0.8)
            notes[n] = (f"- nhịp {n}: TỈA NHẸ còn khoảng {to} âm tiết (hiện {size}) — đây là nhịp hook/cú lật/kết: GIỮ NGUYÊN sự kiện, "
                        "câu then chốt, tag; chỉ bỏ lời dẫn thừa, gộp câu.")
            cut += size - to
            targets[n] = to
    if not notes:
        return text
    log(f"Rút gọn: ước tính {est:.1f} phút > mục tiêu {tgt:g} phút +{tol:.0%} — rút {len(notes)} nhịp dài nhất")
    return _rewrite_beats(cfg, st, b, text, notes, "rút gọn", targets, stats=stats)


def lengthen(cfg: Config, st: Story, b: dict, text: str, stats: dict | None = None) -> str:
    """Tổng ước tính thiếu mục tiêu > rules.duration_tolerance → viết đầy hơn các nhịp ngắn nhất (giữ sự kiện, không thêm nhân vật)."""
    from .script import beat_blocks
    tgt = float(b.get("target_minutes") or cfg.pipeline["remake"]["target_minutes"])
    tol = float(cfg.pipeline["rules"].get("duration_tolerance", 0.2))
    est = estimate_minutes(cfg, text)
    if est >= tgt * (1 - tol):
        return text
    spm = cfg.pipeline["tts"]["syllables_per_minute"]
    need = (tgt - est) * spm * 1.1
    keep = protected_beats(b)
    sizes = sorted((speech_syllables(body), n) for n, body in beat_blocks(text) if n is not None and n not in keep)
    notes, add, targets = {}, 0.0, {}
    for size, n in sizes:
        if add >= need:
            break
        to = int(max(size * 1.7, size + 40))
        notes[n] = (f"- nhịp {n}: VIẾT ĐẦY HƠN, khoảng {to} âm tiết (hiện {size}): thêm hành động, chi tiết, thoại cho đúng sự kiện "
                    "trong bible; không thêm sự kiện hay nhân vật mới.")
        add += to - size
        targets[n] = to
    if not notes:
        return text
    log(f"Viết đầy: ước tính {est:.1f} phút < mục tiêu {tgt:g} phút −{tol:.0%} — mở rộng {len(notes)} nhịp ngắn nhất")
    return _rewrite_beats(cfg, st, b, text, notes, "viết đầy", targets, stats=stats)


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


LINT_HINT.update({
    "vòng_lặp": "giữ đúng LOOP_OPEN/LOOP_CLOSE của nhịp; chỉ đóng vòng đang mở, mỗi vòng mở một lần",
    "shot": "mỗi BEAT ít nhất một [SHOT: góc | key | mô tả | đồ vật]; cột nhân vật chỉ gắn key có trong bible",
    "cận_cảnh": "đổi bớt SHOT cận sang trung/toàn, hoặc cận đồ vật/bàn tay/bóng lưng",
    "nhắc_kênh": "một câu [DẪN] ngắn nhắc tên kênh gần [AD_BREAK] đầu",
})


def fix_family(cfg: Config, st: Story, b: dict, errors: list[str], stats: dict | None = None) -> bool:
    """Lỗi cây gia phả (vd anh chị em cùng tuổi không có thứ) không sửa được bằng viết lại nhịp → nhờ LLM sửa riêng bible.family
    (một lần gọi nhỏ, kiểm bằng code). Đạt → lưu bible.json + family.md."""
    import copy
    prompt = _fill(_tpl("r1_family_fix"), FAMILY_JSON=json.dumps(b.get("family") or {}, ensure_ascii=False, indent=1),
                   CHARACTERS=json.dumps([{k: c.get(k) for k in ("key", "name", "age", "role", "variant_of") if c.get(k) is not None}
                                          for c in b.get("characters", []) if isinstance(c, dict)], ensure_ascii=False),
                   ERRORS="\n".join(f"- {e}" for e in errors))

    def v(d: dict) -> None:
        fam = d.get("family", d)
        b2 = copy.deepcopy(b)
        b2["family"] = fam
        _family_ok(cfg, b2)

    log("  sửa cây gia phả: " + "; ".join(errors)[:200])
    try:
        if stats is not None:
            stats["llm_calls"] = stats.get("llm_calls", 0) + 1
        d = llm.complete_json(cfg, prompt, validate=v)
    except TitiError as e:
        log(f"  không sửa được cây gia phả: {e}")
        return False
    b["family"] = d.get("family", d)
    write_json(st.p("bible.json"), b)
    from .kinship import family_md
    write_text(st.p("family.md"), family_md(b, st.state.get("title", "")))
    return True


def run_fix(cfg: Config, st: Story, b: dict, script_text: str, qa: dict, lint_rep: dict | None = None,
            stats: dict | None = None) -> str:
    """Một vòng sửa: tự sửa tất định → cây gia phả (nếu lỗi) → thời lượng (rút gọn / viết đầy) → viết lại các nhịp QA đánh dấu +
    MỌI nhịp còn lỗi chặn (kèm lỗi chính xác, vòng lặp, tag bắt buộc, bảng xưng hô); nhịp còn lỗi được gọi lại kèm lỗi mới nhất.
    Không nhận bản viết lại nào làm tăng lỗi chặn. `lint_rep` cũ chỉ để tương thích — lỗi luôn đo lại trên bản hiện tại."""
    stats = stats if stats is not None else {}
    text = _autofix(cfg, st, b, script_text, "(trước LLM)")
    errs = lint_errors(cfg, b, text, st.index)
    fam_errs = [i.message for i in errs if i.rule == "gia_phả"]
    if fam_errs and fix_family(cfg, st, b, fam_errs, stats):
        text = _autofix(cfg, st, b, text, "(sau sửa cây)")
        errs = lint_errors(cfg, b, text, st.index)
    if any(i.rule == "thời_lượng" for i in errs):
        text = shorten(cfg, st, b, text, stats, deep=True)   # lưu script.txt sau mỗi phần
        text = lengthen(cfg, st, b, text, stats)
        errs = lint_errors(cfg, b, text, st.index)
    notes: dict[int, list[str]] = {}
    qa_beats = set(qa.get("rewrite_beats") or []) | {i["beat"] for i in qa.get("issues", []) if i.get("severity") == "high" and i.get("beat")}
    for i in qa.get("issues", []):
        if i.get("beat") in qa_beats:
            notes.setdefault(i["beat"], []).append(f"- nhịp {i.get('beat')}: {i.get('problem')} → {i.get('fix')}")
    for n in qa_beats:
        notes.setdefault(n, [])
    lint_beats = beat_errors(text, errs)
    for n in lint_beats:
        notes.setdefault(n, [])              # lỗi chính xác nằm trong ngữ cảnh nhịp (beat_context)
    general = [f"- {i.rule}: {i.message}" for i in errs if not i.lineno and i.rule not in ("thời_lượng", "gia_phả", "cận_cảnh")]
    if general and not notes:
        last = max(beat_of_lines(text).values(), default=None)
        if last is not None:
            notes[last] = []
    if not notes:
        return text
    merged = {n: "\n".join(dict.fromkeys(v + general[:10])) for n, v in notes.items()}
    text = _rewrite_beats(cfg, st, b, text, merged, "sửa", retry_beats=set(lint_beats), stats=stats)
    return _autofix(cfg, st, b, text, "(sau LLM)")


def _rule_count(lint_rep: dict) -> dict:
    out: dict = {}
    for i in lint_rep.get("issues", []):
        if i["level"] == "error":
            out[i["rule"]] = out.get(i["rule"], 0) + 1
    return out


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
    new = _autofix(cfg, st, b, text, "(sau R2)")    # lỗi tất định sửa trước khi R3 chấm
    if new != text:
        text = new
        write_text(st.p("script.txt"), text)
    lint_rep, qa = run_qa(cfg, st, b, text)
    rounds = [{"round": 0, "lint_errors": sum(1 for i in lint_rep["issues"] if i["level"] == "error"),
               "rules": _rule_count(lint_rep), "qa_pass": bool(qa.get("pass")), "minutes": round(estimate_minutes(cfg, text), 2)}]
    for rnd in range(int(cfg.pipeline["remake"]["max_fix_rounds"])):
        if qa.get("pass") and lint_rep["ok"]:
            break
        log(f"Vòng sửa {rnd + 1} …")
        stats: dict = {}
        text = run_fix(cfg, st, b, text, qa, lint_rep, stats=stats)
        write_text(st.p("script.txt"), text)
        lint_rep, qa = run_qa(cfg, st, b, text)
        rounds.append({"round": rnd + 1, "lint_errors": sum(1 for i in lint_rep["issues"] if i["level"] == "error"),
                       "rules": _rule_count(lint_rep), "qa_pass": bool(qa.get("pass")),
                       "minutes": round(estimate_minutes(cfg, text), 2), **stats})
        log(f"  sau vòng {rnd + 1}: {rounds[-1]['lint_errors']} lỗi chặn {rounds[-1]['rules'] or ''}, QA "
            f"{'đạt' if qa.get('pass') else 'chưa đạt'}, {stats.get('llm_calls', 0)} lần gọi LLM sửa")
    write_json(st.p("remake", "fix_log.json"), {"rounds": rounds})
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
