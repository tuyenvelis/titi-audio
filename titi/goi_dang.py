"""GÓI ĐĂNG `goi_dang/` — mọi thứ chủ kênh cần để đăng, gom một chỗ, đúng mẫu Số 1 (chủ kênh 06/12/2026: "p1 có goi_dang mà p2
không làm"). Chạy cuối `titi qa` (trước DUYỆT 2): video_dai.mp4, thumbnail + ảnh từng gói A/B, phụ đề, Short + bìa,
GOI_DANG.txt (tiêu đề, mô tả, tag, hashtag, mốc quảng cáo, A/B, khai báo, chữ đăng từng Short). Không gọi model."""
from __future__ import annotations

import shutil
from pathlib import Path

from .config import Config
from .project import Story, short_items
from .util import log, mmss, read_json, write_text
from .publish import short_description      # một nguồn: mô tả Short đăng thật = mô tả trong gói

BAR = "=" * 70


def _sync(files: dict[str, Path], out: Path) -> set[str]:
    """Đưa goi_dang/ về đúng danh sách {tên: nguồn}: bỏ tệp cũ không còn trong kế hoạch (Short / gói A/B cũ — tránh đăng nhầm),
    chép tệp khác cỡ / giờ sửa (chạy lại QA không chép lại video 100 MB). Trả các tên đã có."""
    keep = {n for n, src in files.items() if src.exists()}
    for f in out.iterdir():
        if f.is_file() and f.name not in keep | {"GOI_DANG.txt"}:
            f.unlink()
    for n in keep:
        src, dst = files[n], out / n
        if not (dst.exists() and dst.stat().st_size == src.stat().st_size and dst.stat().st_mtime >= src.stat().st_mtime):
            shutil.copy2(src, dst)
    return keep


def _sec(title: str, body: str) -> str:
    return f"{BAR}\n{title}\n{BAR}\n{body.rstrip()}\n"


def build(cfg: Config, st: Story) -> Path:
    out = st.p("goi_dang")
    out.mkdir(exist_ok=True)
    m = read_json(st.p("upload", "metadata.json"), default={}) or {}
    thumbs = read_json(st.p("upload", "thumbnails.json"), default=[]) or []
    shorts = short_items(cfg, st)      # Short tạm ngưng → gói chỉ có video dài
    title = m.get("title") or ""
    files = {"video_dai.mp4": st.p("final.mp4"), "thumbnail.png": st.p("upload", "thumbnail.png"),
             "phu_de.srt": st.p("upload", "captions.srt")}
    files |= {f"ab_goi_{p.get('pack')}_thumbnail.png": st.p("upload", p.get("file") or "") for p in thumbs}
    for s in shorts:
        files[f"short_{s['k']}.mp4"] = st.p("shorts", s["file"])
        if cov := (s.get("cover") or {}).get("file"):
            files[f"short_{s['k']}_bia.png"] = st.p("shorts", cov)
    have = _sync(files, out)
    tl = read_json(st.p("timeline.json"), default={}) or {}
    dur = mmss(float(d)) if (d := tl.get("duration")) else ""
    tags = ", ".join(m.get("tags") or [])
    hashtags = " ".join(m.get("hashtags") or [])

    ab = []
    for p in thumbs:
        k = p.get("pack")
        name = f"ab_goi_{k}_thumbnail.png"
        chk = p.get("check") or {}
        ok = "ĐẠT" if chk.get("pass") else "TRƯỢT kiểm đọc (" + "; ".join(chk.get("errors") or []) + ")"
        ab.append(f"Gói {k}: {p.get('title')}\n   ảnh: {name} · {p.get('kind', '')} · {ok}")

    sh_txt = []
    for s in shorts:
        k = s["k"]
        bia = f"short_{k}_bia.png" if f"short_{k}_bia.png" in have else ""
        name = s["title"].split("|")[0].strip()
        sh_txt.append(
            f"--- short_{k}.mp4 ({round(float(s.get('duration') or 0))}s)" + (f" · bìa: {bia}" if bia else "") + "\n"
            f"Tiêu đề:\n{s['title']}\n"
            f"Mô tả:\n{short_description(name, title, m.get('hashtags')).replace('{LONG_URL}', '[link video dài — kho tự điền khi đăng]')}\n"
            f"Bình luận ghim:\nNghe trọn truyện tại đây 👉 [dán link video dài]\n")

    if len(ab) > 1:
        ab_txt = "\n".join(ab)
    else:
        ab_txt = ab[0] + "\n(chỉ 1 gói đạt — không thử A/B)" if ab else "(chưa có)"
    body = [f"GÓI ĐĂNG · {'Ti Ti Audio ' + st.num_text if st.num_text else st.id}" + (f" · video dài {dur}" if dur else "") + "\n",
            _sec("1. TIÊU ĐỀ VIDEO DÀI", title),
            _sec("2. MÔ TẢ (dán nguyên khối)", m.get("description") or ""),
            _sec("3. TAG (dán vào ô Thẻ, phân cách dấu phẩy)", tags),
            _sec("4. HASHTAG", hashtags),
            _sec("5. MỐC QUẢNG CÁO GIỮA VIDEO", "\n".join(mmss(float(x)) for x in m.get("ad_breaks") or [])),
            _sec("6. THUMBNAIL MẶC ĐỊNH", "thumbnail.png (= gói 1)"),
            _sec("7. THỬ A/B (Test & compare: mỗi gói = tiêu đề + thumbnail cùng số, không ghép chéo)",
                 ab_txt),
            _sec("8. KHAI BÁO YOUTUBE STUDIO",
                 "- Nội dung đã thay đổi/tổng hợp: CÓ — giọng đọc là giọng AI; hình là tranh minh họa, không phải người/cảnh thật.\n"
                 "- Phụ đề: tải phu_de.srt (không đốt vào hình).")]
    if shorts:   # Short tạm ngưng → không in mục trống
        body.append(_sec("9. SHORTS / TIKTOK (một bản dùng chung)", "\n" + "\n".join(sh_txt)
                         + "\nKhi đăng Short trên YouTube: gắn «Video liên quan» trỏ về video dài."))
    write_text(out / "GOI_DANG.txt", "\n".join(body))
    log(f"✔ goi_dang/ · {len(have) + 1} tệp · {out / 'GOI_DANG.txt'}")
    return out
