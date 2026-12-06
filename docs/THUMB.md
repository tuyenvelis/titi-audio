# Thumbnail — mẫu cố định của kênh (`titi hook N` → `titi seo N` → `titi thumb N`)

Code: `titi/hooks.py` (câu móc), `titi/thumb.py` (dàn trang + kiểm), `legacy/style/thumb_bench.py` (đã cất: đo thumbnail video thắng) · cấu hình:
`config/thumb.yaml` · prompt: `prompts/title_*.md` (docs/TITLE.md), `prompts/thumb.md` ·
linh vật: `titi/brand/mascot.py` (xuất `assets/brand/mascot/*.png`, không commit).
Áp cho mọi truyện, không luật riêng truyện nào.

## 1. Mẫu (1280×720, giống nhau mọi video; chỉ đổi chữ, cụm tô màu, hình)
- Trái: giấy sáng TRƠN — không kẻ ô, không thớ giấy (chủ kênh 05/12/2026: nền lợn cợn làm nhòe dấu khi thu nhỏ; `card.grid: null`,
  `card.grain: 0`; cụm đỏ dùng đỏ sẫm `#B0101C` cho tương phản ~6,7:1), mép phải xé. Không xuống dòng giữa cụm tô đỏ (`keep_highlights`). Huy hiệu "FULL" góc trên; khối chữ câu móc ngay dưới; nhãn viên
  thuốc "Ti Ti Audio · Số N" (bài tập: số giả "Số 0", không ghi "Bài tập") kèm logo linh vật nhỏ ngay dưới khối chữ.
  Nguồn chia nhiều tập: huy hiệu "TẬP k" cạnh "FULL" (`card.episode_badge`).
- Phải: linh vật Ti Ti (8 biểu cảm vẽ bằng code, đã duyệt), ngăn với giấy bằng mép xé. Model chọn biểu cảm theo cảm xúc chính của
  câu móc, kèm lý do. Chỉ một ảnh: `upload/thumbnail.png`. Mẫu B minh họa (ComfyUI) đã cất ở `legacy/titi_thumb_b/`, chỉ dùng lại
  khi chủ kênh yêu cầu thử A/B. Cấm ảnh tải từ mạng (Pinterest, Douyin, ảnh diễn viên, sticker có chủ).
- Tỉ lệ bề ngang giấy, số dòng, cỡ chữ tối thiểu KHÔNG viết cứng: công cụ đã cất `legacy/style/thumb_bench.py` từng tải thumbnail của ~20 video thắng
  trong `data/style/benchmark.json` (chỉ để đo, ảnh ở `data/style/thumbs/` không commit), claude -p đo khối chữ/số dòng/chiều cao chữ
  → `data/style/thumb_bench.json` (phân phối). `thumb.bench_layout`: giấy = trung vị bề ngang khối chữ + 2 lề; số dòng = [p25, p75];
  cỡ chữ ưu tiên = chữ hoa cao bằng p25. Đo 2026-12-01 (n = 20): khối chữ rộng 47% (p25–p75 43–55%), 3–4 dòng, chữ hoa cao 7–13%
  khung, 1–2 cụm tô màu, 60% có huy hiệu FULL. Đây là điểm XUẤT PHÁT; câu dài thì bố cục tự co giãn (§3a), không phải giới hạn.

## 2. Câu móc (dùng chung tiêu đề và thumbnail)
- Tiêu đề / câu móc: **docs/TITLE.md** (kỹ năng tiêu đề — 5 ứng viên, lọc bằng code, đọc lạnh có đáp án, xếp hạng mù với
  tiêu đề thắng thật; nhãn `| Ti Ti Audio Số {n} · Tập {k}`, bài tập `Số 0`; nhiều tập chung tiêu đề).
- 3 gói A/B: mỗi gói = tiêu đề + thumbnail có chữ là câu móc của chính tiêu đề đó. Gói 1 dùng linh vật, gói 2 dùng tranh minh họa mẫu B (Z-Image), gói 3 dùng linh vật khác biểu cảm và màu nền (docs/TITLE.md §7).
- Thumbnail chạy sau seo.plan và KHÔNG tự đổi câu móc.

## 3. Chữ trên thumbnail
- IN HOA, Barlow Condensed Black (OFL); code kiểm đủ glyph tiếng Việt có dấu (fontTools), không rơi về font thay thế.
- Ngắt dòng chỉ ở ranh giới cụm nghĩa (LLM cắt cụm, code kiểm không cắt đôi cụm trong `compounds`); một cụm không vắt qua dấu câu;
  ưu tiên xuống dòng ở ranh giới mệnh đề (sau dấu phẩy…), chấp nhận co chữ tới `clause_shrink` 75% để có (chủ kênh 03/12/2026);
  không dòng một chữ; các dòng dài gần bằng nhau; chữ tự tăng tới sát giới hạn khối; khối chữ sát dưới "FULL".

### 3a. Tự co giãn cho vừa TRỌN câu móc (chủ kênh 02/12/2026 — không đụng tiêu đề)
Chữ thumbnail = TOÀN BỘ câu móc, không cắt, không rút gọn. `thumb.plan_layout` thử theo thứ tự, dừng ở nấc đầu tiên vừa:
1. **Xếp lại dòng** (`card.fit_lines` 2 → 4), ngắt ở ranh giới cụm nghĩa, giấy rộng chuẩn, cỡ ≥ cỡ ưu tiên của benchmark.
2. **Nới khối chữ**: tờ giấy rộng dần (`paper_frac_step`) tới `paper_frac_max` 0.72 (khối chữ ~64% bề ngang); linh vật / tranh
   bên phải vẽ lại theo bề ngang còn lại (thu nhỏ / dời), không bị cắt méo.
3. **Giảm cỡ chữ** từng bước tới **sàn đọc**: cỡ nhỏ nhất mà khi thu thumbnail về 320×180, chữ hoa có dấu còn cao ≥ `read_px`
   14 px — đo bằng cách render chữ rồi thu nhỏ (`thumb.read_floor`, Barlow Condensed Black ≈ 48 px ở 1280×720). Sàn 72 px cố
   định cũ đã bỏ.
4. Nấc cuối (câu quá dài, hiếm): thêm dòng tới `fit_lines_max`, rồi cho ngắt giữa cụm, rồi xuống dưới sàn đọc — vẫn ra ảnh,
   ghi cảnh báo trong `thumbnails.json`.
Không nấc nào báo lỗi chặn quy trình; câu 100 ký tự vẫn ra thumbnail (p001: câu 76 ký tự → cỡ 74 px, 4 dòng, giấy 0.60).
`thumbnails.json → meta`: `fit_stage`, `paper_frac`, `read_floor`, `below_read_floor`.

- Màu: chữ chính xanh đen rất đậm; tối đa 2 cụm tô ĐỎ, cụm trọn nghĩa (ưu tiên từ khóa thể loại → chi tiết gây sốc → cụm phản đòn).
  Code kéo từ phủ định/mức độ đứng trước vào cụm (`modifiers`) và chặn nếu còn tách; model chấm riêng làm phép thử "chỉ đọc chữ đỏ".

## 3b. Bìa Short 9:16 (`thumb.short_cover`, `config/thumb.yaml → short_cover`; chủ kênh 03/12/2026)
Cùng mẫu: giấy trơn phía trên (KHÔNG nhãn "PHẦN k" — mỗi Short một video độc lập; câu móc = tiêu đề Short in hoa căn giữa, nhãn viên thuốc + logo), mép xé ngang,
linh vật phía dưới (biểu cảm theo câu, cùng lượt LLM `prompts/thumb.md`). Tự co giãn như 3a (mép xé 56% → 66% chiều cao). `titi shorts`
đè bìa lên `shorts.cover_frames` (5) khung đầu mỗi Short (`shorts.stamp_cover`), ghi `shorts/cover_k.png` + `shorts.json → cover`.
Vùng an toàn (06/12/2026): lưới Shorts trang kênh cắt 9:16 còn ~2:3 → khối chữ + nhãn bắt đầu từ y ≥ `safe_top` (200), phần còn
lại tự co như trên.

## 4. Kiểm tự động (`upload/thumbnails.json → check.tests`; trượt là lỗi, sửa rồi kiểm lại)
`font_glyph` · `chu_khong_de_hinh` · `full_va_nhan` · `to_mau_cum_tron_nghia` ·
`khong_dong_mot_chu` · `doc_320x180` + `doc_168x94` (claude -p đọc ảnh thu nhỏ, phải đúng TOÀN BỘ mặt chữ câu móc; 320×180 đúng cả dấu,
168×94 cho sai DẤU tối đa 1 từ — `check.read_rules`; trượt thì đọc lại một lần, lấy lần tốt hơn — `check.read_tries`; chủ kênh
05/12/2026: cùng một ảnh model lúc đọc 100% lúc 83%, cổng không được quyết theo may rủi của người đọc) · `chi_doc_chu_do`.
Phép thử chữ đỏ trượt thì chấm lại một lần (`check.read_tries`). Chữ đỏ trượt (kể cả khi chỉ cảnh báo) → tự bớt cụm đỏ; bớt không
qua thì MỘT lượt model chọn lại cụm theo lý do trượt (`red_repick`, code kiểm nguyên văn) rồi chấm lại (05/12/2026). `doc_168x94` là phép kiểm bằng model NHIỄU
(cùng một ảnh lúc đạt lúc trượt) → trượt chỉ CẢNH BÁO, không chặn (`check.warn_only`, chủ kênh 05/12/2026). `chi_doc_chu_do` CHẶN: judge
chỉ trượt khi chữ đỏ nói SAI (đổi chủ thể, ngược nghĩa, vô nghĩa), thiếu ý / thiếu bối cảnh là bình thường; các phép còn lại chặn.
Phép chặn trượt → tự sửa MỘT vòng (bớt cụm đỏ / dàn chặt cho chữ to hơn) rồi kiểm lại; còn trượt thì cảnh báo.
`titi qa`: ảnh chính `upload/thumbnail.png` trùng một gói còn TRƯỢT kiểm → **lỗi chặn**, nêu gói đạt để chép đè (chủ kênh
03/12/2026 sau p004: ảnh chính = gói 1 trượt `chi_doc_chu_do` mà QA không chặn). Ảnh chính tự thay ngoài các gói thì không xét.
qa ghi mã băm ảnh chính; chép ảnh khác vào `upload/thumbnail.png` sau qa — hoặc một bước thành phẩm (voice, audio, seo_pack,
visual, shorts, thumb) chạy lại sau qa (chủ kênh 05/12/2026) — thì `titi run` tự chạy lại qa (duyệt 2 cũ hết hiệu
lực, duyệt theo qa mới) — chủ kênh 03/12/2026.

## 5. Lệnh
`titi hook N` · `titi seo N` · `titi thumb N [--no-llm]` ·
`python -m titi.brand.mascot`.
