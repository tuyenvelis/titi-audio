# Thumbnail — mẫu cố định của kênh (`titi hook N` → `titi seo N` → `titi thumb N`)

Code: `titi/hooks.py` (câu móc), `titi/thumb.py` (dàn trang + kiểm), `legacy/style/thumb_bench.py` (đã cất: đo thumbnail video thắng) · cấu hình:
`config/thumb.yaml` · prompt: `prompts/hook_translate.md`, `prompts/hook_check.md`, `prompts/thumb.md` ·
linh vật: `titi/brand/mascot.py` (xuất `assets/brand/mascot/*.png`, không commit).
Áp cho mọi truyện, không luật riêng truyện nào.

## 1. Mẫu (1280×720, giống nhau mọi video; chỉ đổi chữ, cụm tô màu, hình)
- Trái: giấy kẻ ô sáng (đồng bộ sổ tô màu trong video), mép phải xé. Huy hiệu "FULL" góc trên; khối chữ câu móc ngay dưới; nhãn viên
  thuốc "Ti Ti Audio · Số N" (bài tập: số giả "Số 0", không ghi "Bài tập") kèm logo linh vật nhỏ ngay dưới khối chữ.
  Nguồn chia nhiều tập: huy hiệu "TẬP k" cạnh "FULL" (`card.episode_badge`).
- Phải: linh vật Ti Ti (8 biểu cảm vẽ bằng code, đã duyệt), ngăn với giấy bằng mép xé. Model chọn biểu cảm theo cảm xúc chính của
  câu móc, kèm lý do. Chỉ một ảnh: `upload/thumbnail.png`. Mẫu B minh họa (ComfyUI) đã cất ở `legacy/titi_thumb_b/`, chỉ dùng lại
  khi chủ kênh yêu cầu thử A/B. Cấm ảnh tải từ mạng (Pinterest, Douyin, ảnh diễn viên, sticker có chủ).
- Tỉ lệ bề ngang giấy, số dòng, cỡ chữ tối thiểu KHÔNG viết cứng: công cụ đã cất `legacy/style/thumb_bench.py` từng tải thumbnail của ~20 video thắng
  trong `data/style/benchmark.json` (chỉ để đo, ảnh ở `data/style/thumbs/` không commit), claude -p đo khối chữ/số dòng/chiều cao chữ
  → `data/style/thumb_bench.json` (phân phối). `thumb.bench_layout`: giấy = trung vị bề ngang khối chữ + 2 lề; số dòng = [p25, p75];
  cỡ chữ tối thiểu = chữ hoa cao bằng p25. Đo 2026-12-01 (n = 20): khối chữ rộng 47% (p25–p75 43–55%), 3–4 dòng, chữ hoa cao 7–13%
  khung, 1–2 cụm tô màu, 60% có huy hiệu FULL.

## 2. Câu móc (dùng chung tiêu đề và thumbnail)
- `titi hook N` (chủ kênh 02/12/2026 — không để model nén chữ):
  1. **Vế**: MỘT lượt model dịch tiêu đề gốc thành các vế tiếng Việt tự nhiên (đủ chủ–vị, dịch theo nghĩa, giữ ý gốc: 白月光 = người
     mình thầm thương, không thay bằng vai trong truyện), mỗi vế một độ ưu tiên (1 = sự việc + cú lật). Chưa vế nào có từ khóa thể
     loại → thêm một vế mở đầu ngắn bằng từ khóa của GÓI THỂ LOẠI truyện (`config/style.yaml → genres.<gói>.title_words`; code kiểm).
  2. **Code ghép**: lấy vế theo ưu tiên, GIỮ NGUYÊN chữ, đến khi cả tiêu đề (kể cả nhãn) chạm 100 ký tự; vế không vừa bỏ NGUYÊN vế;
     ghép theo thứ tự đọc bằng dấu phẩy; cấm dấu chấm phẩy.
  3. **Kiểm** (1 lượt mỗi tổ hợp): đọc nguội là hiểu + giữ ý gốc trên tiêu đề đã ghép; trượt → tổ hợp vế kế tiếp (`hooks.max_combos`),
     không viết lại chữ. → `upload/hooks.json` (parts, chosen_parts, text, title, thumb_text).
- Nhãn: `{Câu Móc} | Ti Ti Audio Số {n} · Tập {k}` (một tập: không có "· Tập k"). Bài tập: đúng định dạng với số giả **Số 0**;
  dấu bài tập chỉ ở metadata + tên thư mục, không ở tiêu đề / thumbnail. `titi seo N` đóng băng tiêu đề.
- Nguồn chia nhiều tập: tập ≥ 2 dùng CHUNG vế + tổ hợp của tập 1 (cùng `scout.json → bvid`), chỉ khác nhãn tập.
- Chữ thumbnail = MỌI vế (không giới hạn 100 ký tự). Không vừa khối chữ ở cỡ sàn, hoặc đọc 168×94 không đúng toàn bộ → bỏ vế ưu
  tiên thấp nhất trên thumbnail (không thu chữ nhỏ thêm).
- Thumbnail chạy sau seo.plan và KHÔNG tự đổi câu móc.

## 3. Chữ trên thumbnail
- IN HOA, Barlow Condensed Black (OFL); code kiểm đủ glyph tiếng Việt có dấu (fontTools), không rơi về font thay thế.
- Ngắt dòng chỉ ở ranh giới cụm nghĩa (LLM cắt cụm, code kiểm không cắt đôi cụm trong `compounds`); không dòng một chữ; các dòng dài
  gần bằng nhau; chữ tự tăng tới sát giới hạn khối; khối chữ sát dưới "FULL".
- Màu: chữ chính xanh đen rất đậm; tối đa 2 cụm tô ĐỎ, cụm trọn nghĩa (ưu tiên từ khóa thể loại → chi tiết gây sốc → cụm phản đòn).
  Code kéo từ phủ định/mức độ đứng trước vào cụm (`modifiers`) và chặn nếu còn tách; model chấm riêng làm phép thử "chỉ đọc chữ đỏ".

## 4. Kiểm tự động (`upload/thumbnails.json → check.tests`; trượt là lỗi, sửa rồi kiểm lại)
`font_glyph` · `chu_khong_de_hinh` · `full_va_nhan` · `to_mau_cum_tron_nghia` ·
`khong_dong_mot_chu` · `doc_320x180` + `doc_168x94` (claude -p đọc ảnh thu nhỏ, phải đúng TOÀN BỘ câu móc, có dấu) · `chi_doc_chu_do`.
Trượt → tự sửa MỘT vòng (bớt cụm đỏ / dàn chặt cho chữ to hơn) rồi kiểm lại; còn trượt thì cảnh báo.

## 5. Lệnh
`titi hook N` · `titi seo N` · `titi thumb N [--no-llm]` ·
`python -m titi.brand.mascot`.
