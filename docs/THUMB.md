# Thumbnail — mẫu cố định của kênh (`titi hook N` → `titi seo N` → `titi thumb N`)

Code: `titi/hooks.py` (câu móc), `titi/thumb.py` (dàn trang + kiểm), `titi/thumb_bench.py` (đo thumbnail video thắng) · cấu hình:
`config/thumb.yaml` · prompt: `prompts/hook_write.md`, `prompts/hook_judge.md`, `prompts/thumb.md` · linh vật: `titi/brand/mascot.py`
(xuất `assets/brand/mascot/*.png`, không commit) · ảnh so sánh: `tools/thumb_compare.py`. Áp cho mọi truyện, không luật riêng truyện nào.

## 1. Mẫu (1280×720, giống nhau mọi video; chỉ đổi chữ, cụm tô màu, hình)
- Trái: giấy kẻ ô sáng (đồng bộ sổ tô màu trong video), mép phải xé. Huy hiệu "FULL" góc trên; khối chữ câu móc ngay dưới; nhãn viên
  thuốc "Ti Ti Audio · Số N" (bài tập: "Bài tập") kèm logo linh vật nhỏ ngay dưới khối chữ.
- Phải: hình, ngăn với giấy bằng mép xé. 2 phương án để A/B bằng "Thử nghiệm và so sánh" của YouTube:
  - **A (mặc định)** linh vật Ti Ti — 8 biểu cảm vẽ bằng code (đã duyệt). Model chọn biểu cảm theo cảm xúc chính của câu móc, kèm lý do.
  - **B** minh họa cảnh then chốt (Z-Image, phong cách tranh, không ảnh như người thật, không giống người nổi tiếng, bối cảnh Việt):
    ưu tiên cảm xúc nhân vật chính / khoảnh khắc đối mặt; không tiếp xúc cơ thể dễ hiểu sai; mặt đủ to ở 320×180; không chữ.
  - Không còn phương án đồ vật. Cấm ảnh tải từ mạng (Pinterest, Douyin, ảnh diễn viên, sticker có chủ).
- Tỉ lệ bề ngang giấy, số dòng, cỡ chữ tối thiểu KHÔNG viết cứng: `python -m titi.thumb_bench` tải thumbnail của ~20 video thắng
  trong `data/style/benchmark.json` (chỉ để đo, ảnh ở `data/style/thumbs/` không commit), claude -p đo khối chữ/số dòng/chiều cao chữ
  → `data/style/thumb_bench.json` (phân phối). `thumb.bench_layout`: giấy = trung vị bề ngang khối chữ + 2 lề; số dòng = [p25, p75];
  cỡ chữ tối thiểu = chữ hoa cao bằng p25. Đo 2026-12-01 (n = 20): khối chữ rộng 47% (p25–p75 43–55%), 3–4 dòng, chữ hoa cao 7–13%
  khung, 1–2 cụm tô màu, 60% có huy hiệu FULL.

## 2. Câu móc (dùng chung tiêu đề và thumbnail)
- `titi hook N`: model viết (adapt `models.write`) đề xuất nhiều câu móc từ phần mở đầu đã duyệt + dữ kiện + từ khóa thể loại (gói thể
  loại / benchmark); model chấm KHÁC (`models.judge`) trả lời từng câu: dán được cho truyện khác không (chung chung → loại), có ai làm gì
  + cú phản đòn không, lộ điều người nghe chưa biết không (bảng bí mật của bản đồ nguồn: bí mật người nghe chỉ biết sau hồi 1), có
  đúng truyện không. Code loại thêm: quá dài, thực thể lạ, thiếu từ khóa thể loại. Giữ 3 câu → `upload/hooks.json`.
- Chủ kênh chọn: `titi hook N --pick K` (truyện thật chỉ ở terminal). `titi seo N` đóng băng tiêu đề
  `[Truyện Audio Full] {Câu Móc} | Ti Ti Audio Số N` (tiền tố ở `config/channel.yaml → title.prefix`).
- Thumbnail chạy sau seo.plan và KHÔNG tự đổi câu móc.

## 3. Chữ trên thumbnail
- IN HOA, Barlow Condensed Black (OFL); code kiểm đủ glyph tiếng Việt có dấu (fontTools), không rơi về font thay thế.
- Ngắt dòng chỉ ở ranh giới cụm nghĩa (LLM cắt cụm, code kiểm không cắt đôi cụm trong `compounds`); không dòng một chữ; các dòng dài
  gần bằng nhau; chữ tự tăng tới sát giới hạn khối; khối chữ sát dưới "FULL".
- Màu: chữ chính xanh đen rất đậm; tối đa 2 cụm tô ĐỎ, cụm trọn nghĩa (ưu tiên từ khóa thể loại → chi tiết gây sốc → cụm phản đòn).
  Code kéo từ phủ định/mức độ đứng trước vào cụm (`modifiers`) và chặn nếu còn tách; model chấm riêng làm phép thử "chỉ đọc chữ đỏ".

## 4. Kiểm tự động (`upload/thumbnails.json → check.tests`; trượt là lỗi, sửa rồi kiểm lại)
`font_glyph` · `chu_khong_de_hinh` · `full_va_nhan` · `trung_tieu_de` (câu móc thumbnail = câu móc tiêu đề) · `to_mau_cum_tron_nghia` ·
`khong_dong_mot_chu` · `doc_320x180` + `doc_168x94` (claude -p đọc ảnh thu nhỏ, phải đúng TOÀN BỘ câu móc, có dấu) · `chi_doc_chu_do` ·
`hinh_khong_chu` (B).

## 5. Lệnh
`titi hook N` · `titi hook N --pick K` · `titi seo N` · `titi thumb N [--only A|B] [--no-comfy] [--no-llm]` ·
`python -m titi.thumb_bench` · `python -m titi.brand.mascot` · `python tools/thumb_compare.py <truyện> <ảnh đối thủ> <ra.png>`.
