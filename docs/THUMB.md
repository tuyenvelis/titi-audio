# Thumbnail — mẫu cố định của kênh (`titi thumb N`)

Code: `titi/thumb.py` · cấu hình: `config/thumb.yaml` · prompt phân tích câu móc: `prompts/thumb.md` · linh vật: `titi/brand/mascot.py`
(xuất `assets/brand/mascot/*.png`, không commit) · ảnh so sánh: `tools/thumb_compare.py`.

Thay toàn bộ luật cũ ("2–5 chữ, không lặp tiêu đề, mặt nhân vật") từ 2026-12-01, theo công thức đang thắng của ngách truyện audio
Việt (khảo sát Tiệm Chuyện Nhỏ, Trà Xanh, Audio Nhà Mị, Dứa, Mê Cung, Kẹo Bông Gòn): chữ to trên giấy sáng + một hình bên cạnh.

## Mẫu (1280×720, giống nhau mọi video)
- Trái ~60%: giấy kẻ ô sáng (đồng bộ sổ tô màu trong video), mép phải xé, bóng đổ nhẹ lên hình.
- Phải ~40%: hình — 3 phương án mỗi video để A/B bằng "Thử nghiệm và so sánh" của YouTube:
  - **A** linh vật Ti Ti (mèo đeo tai nghe), biểu cảm theo cảm xúc chính của câu móc (8 biểu cảm, vẽ bằng code — thiết kế gốc).
  - **B** minh họa nhân vật/cảnh then chốt: Z-Image, phong cách tranh webtoon, không ảnh như người thật, không giống người nổi tiếng.
  - **C** đồ vật biểu tượng của truyện: Z-Image vẽ vật trên nền trắng, hòa trộn nhân lên giấy kraft.
  - Cấm ảnh tải từ mạng (Pinterest, Douyin, ảnh diễn viên, sticker có chủ).
- Huy hiệu "FULL" góc trên; nhãn viên thuốc "Ti Ti Audio · Số N" (bài tập: "Ti Ti Audio · Bài tập") + logo tròn dưới khối chữ.

## Chữ = câu móc của tiêu đề
- Tiêu đề: `[Truyện Audio Full] CÂU MÓC | Ti Ti Audio Số N` — code ghép tiền tố (`config/channel.yaml → title.prefix`) và nhãn.
  seo.plan đóng băng tiêu đề; thumbnail lấy CÙNG câu móc (`thumb.hook_of`: bỏ tiền tố `[..]` và phần sau `|`), IN HOA.
- Một lượt LLM (`prompts/thumb.md`, cache `upload/thumb_spec.json`) cắt câu móc thành cụm từ, chọn 1–3 cụm từ khóa (vai/xung đột/thể
  loại) tô đỏ hoặc xanh lá, chọn biểu cảm linh vật, tả cảnh (B) và đồ vật (C). Code kiểm: ghép cụm phải đúng câu móc, không cắt đôi
  cụm trong `compounds`, từ khóa phải nguyên văn trong câu móc. LLM lỗi → cắt theo `compounds`, từ khóa theo `genre_words`.
- Dàn chữ: Barlow Condensed Black (OFL), 3–6 dòng, chỉ xuống dòng ở ranh giới cụm, chọn cỡ lớn nhất vừa khối rồi cách ngắt đều nhất.
  Chữ chính xanh rất đậm; viền sáng mỏng chỉ khi nền chữ tối.

## Kiểm tự động (`upload/thumbnails.json`)
- Font đủ glyph tiếng Việt có dấu (fontTools) — thiếu là lỗi, không để rơi về font thay thế.
- Chữ không đè hình (vùng chữ nằm trọn trên giấy).
- Bản 320×180 và 168×94: `claude -p` (ảnh gửi thẳng, không công cụ) chép chữ đọc được; phải đúng ≥ 80% từ câu móc (so có dấu).
- Hình B/C: `claude -p` soi có chữ/ký tự rác không.
- Trượt đọc → co câu móc (bỏ vế sau dấu phẩy), dựng lại, ghi cảnh báo "khác tiêu đề"; vẫn trượt → cảnh báo cho người duyệt.

## Lệnh
- `titi thumb N` (cả A/B/C) · `--only A` / `--only BC` · `--no-comfy` (bỏ B/C) · `--no-llm` (cắt cụm theo bảng, không kiểm đọc).
- `python -m titi.brand.mascot` — vẽ lại bộ linh vật. `python tools/thumb_compare.py <truyện> <thư mục ảnh đối thủ> <ra.png>`.
