"""Tự duyệt ảnh SHOT (tầng 4 Việt hóa — docs/VISUAL.md): sau khi sinh, `claude -p` (CHỈ bật công cụ Read, cwd = thư mục ảnh)
mở file ảnh và chấm: yếu tố Trung Quốc/Nhật/Hàn/cổ trang, chữ trong ảnh, vẻ kinh dị/vết trên mặt, biến dạng, trông già hơn tuổi,
khớp mô tả SHOT (cảm xúc chính + hành động chính là bắt buộc).

Mỗi lỗi có severity: blocker (→ sinh lại seed khác) | minor (lệch chi tiết phụ: đồ vật nền, bố cục — vẫn đạt).
Bật bằng `shots.self_review: true` (config/pipeline.yaml). titi/shots.py sinh lại với seed khác (tối đa `shots.review_retries`),
vẫn không đạt thì gắn cờ cho DUYỆT 2 (visual/shots/review.json → "flagged"; shots.json → "flag").
"""
from __future__ import annotations

import time
from pathlib import Path

from .config import Config
from .util import TitiError, log

KEYS = ("chinese_japanese", "text", "horror_or_marks", "deformed", "looks_older", "emotion_ok", "action_ok", "matches")
BLOCK_FLAGS = {"chinese_japanese": "yếu tố Trung/Nhật/cổ trang", "text": "có chữ trong ảnh", "horror_or_marks": "vẻ kinh dị / vết trên mặt",
               "deformed": "biến dạng", "looks_older": "nhân vật trông già hơn tuổi quá 10 năm"}

SYSTEM = ("Bạn là người duyệt ảnh khắt khe cho kênh truyện audio Việt Nam. Chỉ dùng công cụ Read để mở đúng file ảnh được nêu, "
          "không mở file nào khác. Trả lời DUY NHẤT một JSON hợp lệ, không giải thích ngoài JSON.")

PROMPT = """Mở file ảnh "{name}" (trong thư mục hiện tại) bằng công cụ Read và xem kỹ.

Đây là một khung hình cho truyện bối cảnh VIỆT NAM HIỆN ĐẠI. Mô tả khung hình (tiếng Việt): {desc}
Nhân vật có mặt: {chars}

Kiểm tra (mọi mục 1–7 sai đều là blocker):
1. chinese_japanese: có yếu tố Trung Quốc / Nhật / Hàn / cổ trang không? (chữ Hán, câu đối, thư pháp, cuộn tranh chữ, đèn lồng,
   dải đỏ treo tường, sườn xám, hán phục, kimono, hanbok, kiến trúc mái cong, chùa/đền kiểu Trung, cung điện, đồ cổ trang).
   Bàn thờ Việt có ảnh, hương, hoa quả thì KHÔNG tính.
2. text: có chữ cái, chữ số, chữ Hán/ký tự giả nhìn ra được, biển hiệu có chữ, logo, hình mờ trong ảnh không (kể cả biển nhỏ ở nền)?
   Những nét gạch ngang mờ tượng trưng dòng chữ trên giấy tờ (không thành ký tự) thì KHÔNG tính.
3. horror_or_marks: vẻ kinh dị/ma quái (da xám/tái, mắt vô hồn, u ám rùng rợn), vết sẹo, vết thương, vết đỏ, vết bẩn trên mặt/da?
4. deformed: khuôn mặt méo, tay/ngón thừa thiếu, người dính nhau, chi biến dạng?
5. looks_older: nhân vật nào trông GIÀ HƠN tuổi ghi ở trên quá 10 năm (vd ghi 56 mà trông 70)? Không có tuổi thì false.
6. emotion_ok: CẢM XÚC CHÍNH trong mô tả (khóc, giận, sợ, lạnh lùng, khinh khỉnh, cười, đau khổ…) có thể hiện RÕ trên mặt không?
   "Khóc" phải thấy nước mắt hoặc mặt mếu/đỏ hoe; "lạnh lùng" không được mỉm cười; mặt bình thản khi mô tả có cảm xúc = false.
   Mô tả không nêu cảm xúc thì true.
7. action_ok: HÀNH ĐỘNG / TƯ THẾ CHÍNH (khoanh tay, quỳ, ném, ôm, chỉ tay, cúi đầu, đứng/ngồi…) có đúng không? Sai = false.
   Mô tả không nêu hành động thì true. Khung KHÔNG có người: action_ok = true; chỉ cần đồ vật chính có mặt — trạng thái chi tiết
   của đồ vật (mở/đóng, nằm trong/ngoài, vị trí) là "minor".
8. matches: đúng có/không có người và số người, đúng chủ thể và đồ vật chính, VÀ emotion_ok, action_ok đều đúng.
Chỉ chi tiết phụ (đồ vật nền, bố cục, màu áo, hướng ánh sáng) lệch mới là "minor".

Xuất DUY NHẤT JSON:
{{"chinese_japanese": false, "text": false, "horror_or_marks": false, "deformed": false, "looks_older": false,
  "emotion_ok": true, "action_ok": true, "matches": true,
  "issues": [{{"issue": "mô tả ngắn lỗi thấy được, tiếng Việt", "severity": "blocker|minor"}}],
  "notes": "1 câu tóm tắt ảnh (cả biểu cảm thấy được)"}}"""


def _settings(cfg: Config) -> dict:
    S = cfg.pipeline.get("shots") or {}
    return {"model": str(S.get("review_model") or ""), "timeout_s": int(S.get("review_timeout_s", 300))}


def verdict(d: dict) -> dict:
    """Chuẩn hóa JSON của model → kết quả theo hợp đồng. ok = không có lỗi blocker.
    issues: list chuỗi (giữ hợp đồng cũ); issues_detail: [{"issue", "severity": blocker|minor}]."""
    out = {k: bool(d.get(k)) for k in KEYS}
    for k in ("emotion_ok", "action_ok", "matches"):
        if k not in d:
            out[k] = True
    detail = []
    for x in d.get("issues") or []:
        if isinstance(x, dict):
            txt = str(x.get("issue") or x.get("text") or "").strip()
            sev = "minor" if str(x.get("severity", "")).lower().startswith("min") else "blocker"
        else:
            txt, sev = str(x).strip(), "blocker"
        if txt:
            detail.append({"issue": txt, "severity": sev})
    for k, lab in BLOCK_FLAGS.items():
        if out[k] and not any(lab in i["issue"] for i in detail):
            detail.append({"issue": lab, "severity": "blocker"})
    if not out["emotion_ok"]:
        detail.append({"issue": "cảm xúc chính không thể hiện đúng", "severity": "blocker"})
    if not out["action_ok"]:
        detail.append({"issue": "hành động / tư thế chính sai", "severity": "blocker"})
    if not out["emotion_ok"] or not out["action_ok"]:
        out["matches"] = False
    if not out["matches"] and not any(i["severity"] == "blocker" for i in detail):
        detail.append({"issue": "không khớp mô tả SHOT", "severity": "blocker"})
    flags_bad = any(out[k] for k in BLOCK_FLAGS) or not out["matches"]
    ok = not flags_bad and not any(i["severity"] == "blocker" for i in detail)
    return {"ok": ok, "issues": [i["issue"] for i in detail], "issues_detail": detail, **out, "notes": str(d.get("notes") or "")}


def review_image(cfg: Config, path, desc_vi: str, chars: list[str] | None = None, *, people: list[str] | None = None) -> dict:
    """→ {"ok", "issues", "issues_detail", "chinese_japanese", "text", "horror_or_marks", "deformed", "looks_older", "emotion_ok",
    "action_ok", "matches", "notes", "seconds"}. people: mô tả ngắn từng nhân vật kèm tuổi ("Lan, nữ, 27 tuổi") để kiểm già hơn tuổi.
    Gọi LLM lỗi → thêm "error", ok=False — shots.py không sinh lại mà gắn cờ DUYỆT 2."""
    from . import llm
    p = Path(path).resolve()
    S = _settings(cfg)
    who = "; ".join(people or []) or ", ".join(chars or []) or "không có người"
    prompt = PROMPT.format(name=p.name, desc=desc_vi.strip() or "(không có)", chars=who)
    t = time.time()
    try:
        txt = llm.complete_with_image_read(cfg, prompt, p.parent, system=SYSTEM, model=S["model"], timeout_s=S["timeout_s"])
        res = verdict(llm.extract_json(txt))
    except (TitiError, ValueError) as e:
        log(f"  ⚠ tự duyệt ảnh {p.name} lỗi: {str(e)[:160]}")
        msg = f"không tự duyệt được: {str(e)[:200]}"
        res = {"ok": False, "issues": [msg], "issues_detail": [{"issue": msg, "severity": "blocker"}],
               **{k: False for k in KEYS}, "notes": "", "error": str(e)[:300]}
    res["seconds"] = round(time.time() - t, 1)
    log(f"  tự duyệt {p.name}: {'ĐẠT' if res['ok'] else 'KHÔNG ĐẠT'} ({res['seconds']}s){' · ' + '; '.join(res['issues'][:3]) if res['issues'] else ''}")
    return res
