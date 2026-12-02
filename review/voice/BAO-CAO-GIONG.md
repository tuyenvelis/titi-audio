# Báo cáo giọng đọc: chưa sửa, chờ chủ kênh duyệt (02/12/2026)

Phạm vi:
- Đo 1.107 câu của 2 video bài tập: 005 (tập 1, 522 câu) và 006 (tập 2, 585 câu).
- Thử tách nguyên nhân trên 10 câu tệ nhất.
- Chưa sửa gì trong code hay cấu hình giọng.

## 1. Cơ chế sinh giọng hiện tại
Chi tiết từng bước, theo đúng thứ tự chạy và kèm file:dòng, ở [co_che.md](co_che.md). Tóm tắt:
1. **Chuẩn hóa chữ** (`titi/textnorm.py`):
   - Số, ngày, giờ, phần trăm được đổi ra chữ.
   - Từ ngoại lai và chữ viết tắt đọc theo từ điển phát âm (`config/lexicon.yaml` cộng lexicon riêng của truyện).
2. **Tách câu:** câu quá dài (theo trần âm tiết trong config) được tách thành nhiều phần ("parts"), đọc riêng rồi nối lại.
3. **Engine:** VieNeu-TTS, chế độ `v3turbo`, chạy trên GPU, theo lô.
   - Tham số sinh để mặc định (`infer_kwargs: {}`): temperature 0.8, top_k 25, top_p 0.95, repetition_penalty 1.2.
   - Kiểu số: bf16, không được thì fp16. RTX 2060 không hỗ trợ bf16 thật.
4. **Clip giọng clone:** `narrator_ref.wav` dài 7,68 giây, 48 kHz.
   - Clip này được cắt từ một file MP3 122 kb/s của một giọng AI tổng hợp, nên đã là bản sao của bản sao.
   - Băng thông đầu ra thực chỉ khoảng 10 kHz, nên giọng nghe đục.
5. **Cảm xúc trên một giọng:**
   - Chỉ đổi tốc độ và độ lớn; cao độ luôn 1,0.
   - Một số cảm xúc chèn thêm thẻ `[cười]` hoặc `[thở dài]` vào chữ gửi cho model, ví dụ cảm xúc mỉa mai.
6. **Tăng tốc ×1,1:**
   - Dùng atempo (WSOLA) của ffmpeg, áp cho 100% câu, hệ số 1,06–1,13 tùy cảm xúc.
   - Bản thô trước khi tăng tốc bị xóa sau xử lý.
7. **Kiểm Whisper:**
   - Model large-v3. CER được tính bằng `1 − difflib ratio`, có gộp các phụ âm dễ lẫn (tr = ch, s = x, gi = d = r).
   - Câu có CER > 0,12 được đọc lại, tối đa 3 vòng.
   - Câu vẫn còn lỗi sau 3 vòng được gắn cờ trong REVIEW.md, nhưng vẫn được trộn vào video.
8. **Hậu xử lý:** đổi về 48 kHz mono, cắt lặng (−45 dB), chuẩn RMS về −20 dB, hạ cả câu nếu đỉnh vượt trần, fade.
9. **Trộn và master:** chỉ còn giọng (SFX đã bỏ), −14 LUFS, đỉnh thật ≤ −1,5 dBTP.
10. **Cache:** theo băm chữ, giọng, xử lý và POST_VERSION. Đổi tham số sinh không làm đổi băm, nên câu cũ không tự đọc lại.

## 2. Đo từng câu: 20 câu tệ nhất
Bảng đầy đủ kèm mốc thời gian, chữ, số đo và lý do ở [worst20.md](worst20.md). Số đo từng câu nằm ở `.cache/voice_report/metrics_00*.csv`. Chỉ số theo từng câu:
- Tỉ lệ đọc sai theo Whisper.
- Tốc độ âm tiết/giây so với trung vị.
- Đỉnh âm và clipping.
- Khoảng lặng bất thường.
- Độ phẳng phổ và năng lượng trên 8 kHz.

**Kết quả đo:**
- **Không phải nguyên nhân:**
  - Không có clipping; đỉnh cao nhất −3 dBFS.
  - Master gần như không chạm bộ giới hạn (0,0014% mẫu).
  - Không có khoảng lặng bất thường.
  - Mức âm đều nhau.
- **Đi cùng câu lỗi:**
  - **Câu ngắn.** Câu lỗi trung vị 7 tiếng, câu ổn 14 tiếng (Mann-Whitney p ≈ 4e-16).
  - **Thẻ `[cười]` / `[thở dài]`** (Spearman với CER +0,14, p 5e-6). Các câu có thẻ này chậm 0,55–0,74 lần trung vị, vì tiếng cười bị lẫn vào lời.
- **Kết luận phần đo:** các chỉ số rẻ đo theo từng câu gần như không bắt được "méo". Nhiều khả năng méo là tính chất chung của cả giọng (clip mẫu kém, codec, atempo), không phải vài câu lẻ.
- **Bộ chấm chất lượng tự động:** chưa có bộ nào chạy offline trên máy. Ứng viên (chưa cài): DNSMOS P.835 ONNX (MIT), UTMOS (MIT), TorchAudio-SQUIM (BSD), chủ yếu được huấn luyện bằng tiếng Anh.

**File nghe:** `.cache/voice_report/worst20.wav` (khoảng 45 giây, bíp trước mỗi câu; mục lục ở [worst20_index.txt](worst20_index.txt)).

## 3. Tách nguyên nhân trên 10 câu tệ nhất
Mỗi biến thể đọc lại một lần rồi đo bằng Whisper, đúng như bước giọng. Bảng đầy đủ ở [ab_cer.csv](ab_cer.csv).

| Biến thể | Số câu | CER trung bình | Câu > 0,05 |
|---|---|---|---|
| Hiện tại (clone, ×1,1) | 10 | 0,101 | 8 |
| (a) Bỏ tăng tốc (cùng bản thô, không atempo) | 10 | 0,097 | 8 |
| (b) Giọng preset dự phòng | 10 | 0,109 | 6 |
| (c) Câu ngắn hơn (tách đôi) | 5 | 0,118 | 5 |
| Thêm: bỏ `[cười]` (chỉ 3 câu có thẻ) | 3 | **0,015** | 0 |

**Nhận định:**
1. **Thẻ `[cười]` / `[thở dài]` là nguyên nhân rõ nhất đo được.**
   - Ở cả 3 câu có thẻ, bỏ thẻ đưa CER từ 0,12–0,14 xuống 0–0,045.
   - Câu cũng hết bị kéo dài: 1,18 giây còn 0,87 giây.
   - Tiếng cười do model sinh ra lẫn vào lời và làm méo chữ đầu câu.
2. **Tăng tốc atempo ×1,1 không làm giảm độ rõ chữ** theo Whisper: 9/10 câu không đổi.
   - Có thể atempo vẫn làm giọng nghe "máy" hơn; Whisper không đo được điều này, phải nghe.
3. **Giọng preset không tốt hơn một cách ổn định:** 3 câu tốt hơn, 2 câu tệ hơn (một câu lên 0,4).
   - Khác biệt về độ trong (clip clone băng thông khoảng 10 kHz) chỉ nghe mới đánh giá được.
4. **Tách câu ngắn hơn không giúp, có câu còn tệ hơn:** 0,138 lên 0,206.
5. **Câu ngắn có tên** ("Tùng cúi đầu.", "Tùng nhếch môi nhìn tôi.", "phai sai được tạo ra…") giữ nguyên khoảng 0,13–0,14 ở mọi biến thể.
   - Nhiều khả năng là sai số đo của Whisper trên câu rất ngắn hoặc trên tên riêng, cùng cách chép "file/phai", chứ không phải âm méo.
   - Cổng CER đang tính tỉ lệ ký tự nên câu 3–4 tiếng rất nhạy.

**Lưu ý:** mỗi biến thể chỉ sinh một lần. Model có lấy mẫu ngẫu nhiên (temperature 0,8), nên chênh lệch nhỏ dưới 0,03 chưa đủ kết luận.

**File nghe** (thư mục `.cache/voice_report/`):
- `ab_cur.wav`, `ab_a_nospeed.wav`, `ab_b_preset.wav`, `ab_c_short.wav`, `ab_d_nocue.wav`: mỗi file là 10 câu của một biến thể.
- `ab_theo_cau.wav`: mỗi câu nghe liền mọi biến thể. Số tiếng bíp cho biết biến thể: 1 hiện tại, 2 bỏ tăng tốc, 3 preset, 4 câu ngắn, 5 bỏ thẻ.

## 4. Đề xuất sửa (chưa làm, chờ duyệt)
1. **Bỏ thẻ `[cười]` / `[thở dài]` khỏi chữ gửi model** (`voices.yaml → single.cues: false`). Cảm xúc chỉ còn biểu hiện qua tốc độ và độ lớn. Đây là bằng chứng mạnh nhất.
2. **Thay clip giọng mẫu bằng bản thu sạch hơn:** WAV gốc 44,1–48 kHz, không qua MP3, dài 10–15 giây.
   - Cần chủ kênh cung cấp hoặc duyệt nguồn.
   - Cần nghe so sánh, vì Whisper không đo được độ trong.
3. **Đo lại phần atempo bằng tai.** Nếu nghe thấy tiếng "máy", cân nhắc thay WSOLA bằng tăng tốc ngay trong model (nếu VieNeu hỗ trợ) hoặc dùng rubberband.
4. **Đổi cách kiểm Whisper cho câu ngắn:** câu dưới 6 tiếng chấm theo số từ sai thay vì tỉ lệ ký tự, để không đọc lại oan.
5. **Thử kiểu số float32 và temperature thấp hơn** (ví dụ 0,6) trên cùng 10 câu, mỗi biến thể đọc nhiều lần để có thống kê.

## 5. Quyết định của chủ kênh (02/12/2026), đã áp dụng
- **Bỏ thẻ `[cười]` / `[thở dài]` khi đọc.**
  - `voices.yaml`: đặt `single.cues: false` và xóa mọi `cue_start` / `cue_end` khỏi `emotion_style`.
  - Cảm xúc vẫn thể hiện qua tốc độ, nghỉ và nhấn (khóc nghỉ thêm 0,3 giây, mỉa mai nghỉ thêm 0,15 giây; giữ nguyên gain_db).
  - Lint: kịch bản còn chứa `[cười]` / `[thở dài]` thì báo lỗi `thẻ_cảm_xúc`.
  - Prompt dịch: cấm chèn hai thẻ này vào lời.
- **Giữ nguyên** tăng tốc ×1,1 và cách cắt câu hiện tại.
- **Clip giọng mẫu:**
  - Khi chủ kênh đưa file WAV mới, sẽ clone lại (`titi voices clone`) và render một đoạn kiểm tra cố định để chủ kênh nghe.
  - Không chờ việc này: phần 2 (chạy trọn quy trình) dùng cấu hình giọng đã sửa ở trên.
- **Chưa làm:** đề xuất 3–5 ở §4 (atempo đo bằng tai, cách kiểm Whisper cho câu ngắn, float32 / temperature).
