"""GÓI ĐĂNG `goi_dang/` — mọi thứ chủ kênh cần để đăng, gom một chỗ, đúng mẫu Số 1 (chủ kênh 06/12/2026: "p1 có goi_dang mà p2
không làm"). Chạy cuối `titi qa` (trước DUYỆT 2): video_dai.mp4, thumbnail + ảnh từng gói A/B, phụ đề, Short + bìa,
GOI_DANG.txt (tiêu đề, mô tả, tag, hashtag, mốc quảng cáo, A/B, khai báo, chữ đăng từng Short). Không gọi model."""
from __future__ import annotations

import os
import shutil
from pathlib import Path

from .config import Config
from .project import Story
from .util import log, mmss, read_json, write_text

BAR = "=" * 70


def _copy(src: Path, dst: Path) -> bool:
    """Chép khi khác (cỡ / giờ sửa) — chạy lại QA không chép lại video 100 MB."""
    if not src.exists():
        return False
    if dst.exists() and dst.stat().st_size == src.stat().st_size and dst.stat().st_mtime >= src.stat().st_mtime:
        return True
    shutil.copy2(src, dst)
    return True


def _sec(title: str, body: str) -> str:
    return f"{BAR}\n{title}\n{BAR}\n{body.rstrip()}\n"


def build(cfg: Config, st: Story) -> Path:
    out = st.p("goi_dang")
    out.mkdir(exist_ok=True)
    for f in out.iterdir():          # Short / gói A/B cũ không còn trong kế hoạch → bỏ (tránh đăng nhầm bản cũ)
        if f.is_file():
            f.unlink()
    m = read_json(st.p("upload", "metadata.json"), default={}) or {}
    thumbs = read_json(st.p("upload", "thumbnails.json"), default=[]) or []
    shorts = read_json(st.p("shorts", "shorts.json"), default=[]) or []
    title = m.get("title") or ""
    _copy(st.p("final.mp4"), out / "video_dai.mp4")
    _copy(st.p("upload", "thumbnail.png"), out / "thumbnail.png")
    _copy(st.p("upload", "captions.srt"), out / "phu_de.srt")
    tl = read_json(st.p("timeline.json"), default={}) or {}
    dur = mmss(float(tl.get("duration") or 0)) if tl.get("duration") else ""
    tags = ", ".join(m.get("tags") or [])
    hashtags = " ".join(m.get("hashtags") or [])

    ab = []
    for p in thumbs:
        k = p.get("pack")
        src = st.p("upload", p.get("file") or "")
        name = f"ab_goi_{k}_thumbnail.png"
        _copy(src, out / name)
        chk = p.get("check") or {}
        ok = "ĐẠT" if chk.get("pass") else "TRƯỢT kiểm đọc (" + "; ".join(chk.get("errors") or []) + ")"
        ab.append(f"Gói {k}: {p.get('title')}\n   ảnh: {name} · {p.get('kind', '')} · {ok}")

    sh_txt = []
    for s in shorts:
        k = s["k"]
        _copy(st.p("shorts", s["file"]), out / f"short_{k}.mp4")
        cov = (s.get("cover") or {}).get("file")
        bia = f"short_{k}_bia.png" if cov and _copy(st.p("shorts", cov), out / f"short_{k}_bia.png") else ""
        name = s["title"].split("|")[0].strip()
        sh_txt.append(
            f"--- short_{k}.mp4 ({round(float(s.get('duration') or 0))}s)" + (f" · bìa: {bia}" if bia else "") + "\n"
            f"Tiêu đề:\n{s['title']}\n"
            f"Mô tả:\n{name}. Nghe trọn truyện ở video dài: {title}\n\n"
            f"Truyện hư cấu. Giọng đọc được tạo bằng AI.\n{hashtags} #Shorts\n"
            f"Bình luận ghim:\nNghe trọn truyện tại đây 👉 [dán link video dài]\n")

    body = [f"GÓI ĐĂNG · {st.num_text and 'Ti Ti Audio ' + st.num_text or st.id}" + (f" · video dài {dur}" if dur else "") + "\n",
            _sec("1. TIÊU ĐỀ VIDEO DÀI", title),
            _sec("2. MÔ TẢ (dán nguyên khối)", m.get("description") or ""),
            _sec("3. TAG (dán vào ô Thẻ, phân cách dấu phẩy)", tags),
            _sec("4. HASHTAG", hashtags),
            _sec("5. MỐC QUẢNG CÁO GIỮA VIDEO", "\n".join(mmss(float(x)) for x in m.get("ad_breaks") or [])),
            _sec("6. THUMBNAIL MẶC ĐỊNH", "thumbnail.png (= gói 1)"),
            _sec("7. THỬ A/B (Test & compare: mỗi gói = tiêu đề + thumbnail cùng số, không ghép chéo)",
                 "\n".join(ab) if len(ab) > 1 else (ab[0] + "\n(chỉ 1 gói đạt — không thử A/B)" if ab else "(chưa có)")),
            _sec("8. KHAI BÁO YOUTUBE STUDIO",
                 "- Nội dung đã thay đổi/tổng hợp: CÓ — giọng đọc là giọng AI; hình là tranh minh họa, không phải người/cảnh thật.\n"
                 "- Phụ đề: tải phu_de.srt (không đốt vào hình)."),
            _sec("9. SHORTS / TIKTOK (một bản dùng chung)", "\n" + "\n".join(sh_txt)
                 + "\nKhi đăng Short trên YouTube: gắn «Video liên quan» trỏ về video dài.")]
    write_text(out / "GOI_DANG.txt", "\n".join(body))
    log(f"✔ goi_dang/ · {len(os.listdir(out))} tệp · {st.p('goi_dang', 'GOI_DANG.txt')}")
    return out
