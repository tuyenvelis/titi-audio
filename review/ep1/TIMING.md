# Tập 1: thời gian chạy trọn luồng từ lúc bắt đầu dịch tới khi ra video

Truyện bài tập `004-tap1-lanh`, cùng nguồn với tập 1 (câu nguồn 1–471, cảnh 1–8).

Đây là **lần chạy lạnh**, nghĩa là không dùng lại cache dịch, cache gọi model hay giọng đọc từ trước. Chỉ dùng lại kết quả ingest gồm `source.txt`, phụ đề nguồn và `scout.json`.

Máy chạy: Windows, RTX 2060 6 GB. Model gọi qua `claude -p`. Lệnh chạy:
- `titi remake <truyện> --practice --scope ep1`
- `titi run <truyện>`

## Tổng: 36 phút 50 giây
Từ 23:23:49 (01/12) tới 00:00:39 (02/12).

Kết quả:
- **Video:** `final.mp4` dài 29:50, 1920×1080, 15 khung/giây, AAC 48 kHz, 75 MB.
- **Shorts:** 2 video.
- **Thumbnail:** `upload/thumbnail.png`.
- **Kèm theo:** metadata, phụ đề `captions.srt`, chương, điểm quảng cáo.
- **Kết quả QA:**
  - Kỹ thuật ĐẠT, 0 lỗi, 2 cảnh báo.
  - Nội dung (verdict G2, mã băm khớp) ĐẠT.
  - DUYỆT 1 và DUYỆT 2 do máy tự duyệt vì đây là truyện bài tập; cổng vẫn chặn như truyện thật.

| # | Bước | Bắt đầu | Thời gian | Ghi chú |
|---|---|---|---|---|
| 1 | **Dịch chuyển thể** (`remake`, G0 → G2) | 23:23:50 | **20:40** (1.240 s) | 40 lượt gọi model (16 opus, 24 sonnet). Tổng giây gọi model là 2.534 s, lớn hơn thời gian đồng hồ vì các lượt chạy song song. |
| 1.1 | Làm sạch nguồn + chia cảnh | | 10:10 (610 s) | 19 lượt gọi (gộp với bảng Việt hóa: 1.892 s gọi model). Đây là chặng chậm nhất của phần dịch. |
| 1.2 | Bảng Việt hóa (tên, xưng hô, tiền, cơ chế) | | 1:54 (114 s) | 1 lượt opus |
| 1.3 | Dịch + kiểm + sửa theo câu, 5 lượt chạy song song | | 6:44 (404 s) | Viết: 5 lượt, 342 s. Kiểm gộp: 5 lượt, 113 s. Sửa theo câu: 5 lượt, 48 s. |
| 1.4 | Đọc soát cả truyện + sửa theo câu | | 1:26 (86 s) | 2 lượt |
| 1.5 | Làm sắc mở đầu, câu treo trước quảng cáo, chọn Shorts | | 0:17 | 1 lượt |
| 1.6 | Cổng: kiểm code cuối, G2 ĐẠT | | 0:01 | 0 lỗi chặn, 0 S1/S2, 45 mục S4 |
| 1.7 | seo_draft | | 0:10 | 1 lượt sonnet |
| 2 | Câu móc (`hook`): dịch tiêu đề nguồn + kiểm đọc là hiểu | 23:44:31 | 0:27 | 2 lượt; câu móc qua kiểm |
| 3 | Đóng băng chữ (`seo` plan) + DUYỆT 1 (máy) | 23:44:58 | 0:02 | |
| 4 | **Giọng đọc** (VieNeu, giọng clone narrator, kiểm Whisper) | 23:45:00 | **10:21** (621 s) | 534 câu (4 câu dài được tách), đọc lại 30 câu nghi lỗi, còn 12 câu thành cảnh báo. Tốc độ khoảng 0,35 lần thời lượng audio (29,8 phút audio trong 10,4 phút). |
| 5 | Audio: timeline + trộn | 23:55:21 | 1:17 | 29,8 phút, 18 SFX (bỏ 7), −14,0 LUFS, đỉnh thật −1,7 dBTP |
| 6 | seo_pack: metadata, srt, chương | 23:56:38 | 0:00 | |
| 7 | **Hình** (`visual`): tranh tô màu, sổ lò xo | 23:56:38 | **2:51** (171 s) | Render song song, không dùng GPU |
| 8 | Shorts | 23:59:29 | 0:17 | 2 video |
| 9 | Thumbnail mẫu A | 23:59:46 | 0:29 | Gồm các lượt claude -p đọc ảnh 320×180 và 168×94, và phép thử chữ đỏ. Các lượt này không ghi vào sổ `calls.jsonl`. |
| 10 | QA + DUYỆT 2 (máy) | 00:00:15 | 0:24 | |

**Tỉ trọng:** dịch 56% (20:40), giọng 28% (10:21), hình và shorts 8%, phần còn lại 8%. Toàn bộ lượt gọi model nằm ở phần dịch, câu móc và thumbnail; các bước giọng, audio và hình chạy trên máy.

## Nên rút ngắn ở đâu (đề xuất, chưa làm)
1. **Làm sạch nguồn (10 phút, 19 lượt)** là chặng tốn nhất. Có thể tăng độ dài mỗi khúc gửi model, hoặc dùng model rẻ hơn cho bước này. Cần đo xem chất lượng có giảm không trước khi đổi.
2. **Giọng (10 phút)**: 30 câu phải đọc lại. Nếu giảm câu ngắn kiểu "Tú," (CER cao vì quá ngắn) thì giảm được vòng đọc lại.

## Lần chạy lạnh đầu tiên (003) bị cổng chặn
- 003 dịch xong sau 18:12 nhưng **G2 CHƯA ĐẠT**, với 2 lỗi chặn xưng hô. Nguyên nhân: code bốc tên gọi "Anh" cho người kể. Câu "Anh này, …" vừa nghe lẫn với đại từ "anh", vừa khiến lint báo lệch xưng hô.
- Đã sửa luật chung, không sửa tay câu nào: bộ bốc tên không bốc tên gọi trùng đại từ hay danh xưng (Anh, Em, Chị…), có kèm test. Commit 48bcc6c.
- Sau đó chạy lạnh lại từ đầu bằng truyện 004. Số đo trong bảng trên là của lần chạy 004.

## Kiểm sau khi ra video
- Bốn phép thử trên kịch bản 004:
  - Mở đầu chỉ làm sắc câu tại chỗ, không lặp cảnh.
  - Không có từ chỉ giới tính sai với người kể (Tú, nam).
  - 封杀 dịch là "bị cả ngành cấm cửa" ở cả 4 chỗ (câu 7, 44, 249, 307).
  - [BEAT:1] tới [BEAT:8], mỗi số một lần.
- Đã chụp 4 khung (0:05, 10:00, 20:00, 29:40). Cả 4 khung đều có sổ lò xo, tranh tô dần, nhãn "Ti Ti Audio · Bài tập", tiêu đề ở đầu trang và chữ chống reup mờ.
- Đã xem thumbnail: đúng mẫu A, gồm câu móc in hoa, 2 cụm tô đỏ, FULL, nhãn kênh và linh vật "giận".
- Chưa nghe hết video. REVIEW.md liệt kê các mốc cần nghe:
  - 12 câu giọng nghi lỗi, phần lớn là câu cụt như "Tú,", "Tan làm,".
  - 7 SFX bị bỏ.

## Cần chủ kênh quyết
- Câu móc có chữ "**Trọng Sinh**". Chữ này nằm trong danh sách cấm của kịch bản (`vn_guard.yaml → block`), nhưng lại là từ khóa thể loại trong `style.yaml → title_words`. Cho phép ở tiêu đề, cấm trong lời kể. **Đã chốt (02/12/2026): giữ ở tiêu đề.**
- Hai mục trong `report.md`:
  - Tách tập: tập 1 là cảnh 1–8.
  - Giới tính của 唐宇宁 cần xác nhận.

File của lần ra video nằm trong `review/ep1/video/`:
- `script.txt`, `report.md`, `review_tech.md`
- `REVIEW.md`, `metadata.md`
- `run.log` (mốc giờ từng bước), `adapt_steps.jsonl` (mốc giờ từng chặng dịch)

Video và ảnh không commit; chúng nằm ở `.cache/practice/stories/004-tap1-lanh/`.
