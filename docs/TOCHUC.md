# Ti Ti Audio — mô hình tổ chức theo agent (ĐỀ XUẤT, chưa áp vào code)

Suy từ quy trình hiện có (docs/PIPELINE.md, docs/RULES.md mục 2) ra mô hình một công ty truyền thông nhỏ. Mỗi vị trí là một agent:
có vai, đầu vào, đầu ra, công cụ, quyền, chỉ số. Luật nội dung vẫn chỉ nằm ở docs/RULES.md; tệp này chỉ nói AI LÀM GÌ.

## 1. Bốn nguyên tắc tổ chức

1. **Một người quyết, agent làm.** Chủ kênh là người duy nhất duyệt (DUYỆT 1, DUYỆT 2), đăng công khai, xóa nội dung, chi tiền,
   đổi luật. Không agent nào tự duyệt hay tự đổi luật (CLAUDE.md §VẬN HÀNH 5–6).
2. **Code chấm, agent đề xuất.** Pass/fail do code và cổng (lint, cổng nội dung, QA). Agent viết, kiểm, gợi ý; không agent nào tự
   kết luận "đạt".
3. **Người làm không tự chấm bài mình.** Phòng Kiểm định độc lập với phòng làm ra sản phẩm, không thấy dàn khi đọc truyện, báo
   thẳng lên Giám đốc điều hành.
4. **Agent là vai, không phải phiên chạy song song.** Mỗi agent là một lượt gọi model (`claude -p`) với prompt, đầu vào, đầu ra
   riêng, do bộ điều phối gọi tuần tự trong một phiên. Không mở nhiều phiên trên cùng thư mục repo (CLAUDE.md §7). Việc chỉ cần
   máy làm (đọc giọng, trộn âm, dựng hình, đếm, so) là **công cụ**, không phải agent.

## 2. Cấp bậc

| Cấp | Tên | Ai | Quyền |
|---|---|---|---|
| C0 | Chủ kênh | người | Quyết định cuối: duyệt, đăng, xóa, chi, đổi luật, chọn hướng |
| C1 | Điều hành | 1 agent | Điều phối cả công ty: giao việc, theo dõi tiến độ, hạn mức, lỗi; báo cáo chủ kênh. Không duyệt nội dung |
| C2 | Trưởng phòng | 5 agent | Nhận việc từ C1, chia cho C3, gom kết quả, đối chiếu luật của phòng, báo lên C1 |
| C3 | Chuyên viên | 22 agent | Làm một việc hẹp, đầu vào và đầu ra rõ |
| C4 | Công cụ | code | Đọc giọng, trộn âm, dựng hình, lint, cổng, QA, đếm, so. Không suy luận, chỉ chạy và báo số |

**Tổng: 1 người + 28 agent** (1 điều hành, 5 trưởng phòng, 22 chuyên viên) + bộ công cụ code. Pháp chế và Kỹ thuật mỗi phòng một người, báo thẳng điều hành, không cần trưởng phòng.
Giai đoạn đầu không cần đủ 28: xem mục 6.

## 3. Sơ đồ

```
                                  CHỦ KÊNH (C0, người)
                                          │
                              GIÁM ĐỐC ĐIỀU HÀNH (C1)
                                          │
  ┌─────────────┬──────────────┬──────────┼───────────┬──────────────┬───────────────┐
NGHIÊN CỨU    BIÊN TẬP        SẢN XUẤT    PHÁT HÀNH &   PHÁP CHẾ &     KỸ THUẬT       KIỂM ĐỊNH (độc lập,
THỊ TRƯỜNG    (sáng tác)      (hậu kỳ)    TĂNG TRƯỞNG   THƯƠNG HIỆU    (IT/dev)       báo thẳng C1)
 3 CV          6 CV            4 CV        4 CV          1 CV           1 CV           3 CV
```

## 4. Phòng ban và vị trí

Mỗi dòng là một agent. "Đọc luật" là phần RULES phải nạp vào prompt của agent đó. Model: O = mạnh (viết, thiết kế, phán đoán
khó), S = vừa (kiểm, tóm), H = rẻ (phân loại, việc lặp). C4 ghi lệnh `titi` agent được gọi.

### 4.0 Ban điều hành

| Mã | Vị trí | Cấp | Việc | Đầu vào → đầu ra | Công cụ | Không được | Chỉ số |
|---|---|---|---|---|---|---|---|
| DH-01 | Giám đốc điều hành | C1 · O | Nhận lệnh chủ kênh, lập kế hoạch truyện tuần, giao việc từng phòng, theo dõi tiến độ (mỗi bước một dòng kèm giờ), xử lý lỗi theo §VẬN HÀNH 1–4 (thử lại, đổi model, chia nhỏ, hết hạn mức thì báo giờ có lại), gom báo cáo | lệnh chủ kênh, `titi status`, log → kế hoạch tuần, báo cáo ngày, danh sách tác vụ đang chạy | `titi status`, `titi run` (tới điểm duyệt), `titi doctor` | Duyệt, đăng, xóa, đổi luật, tự thêm bước | Truyện đúng hạn; số lần chủ kênh phải nhắc cùng một lỗi (mục tiêu 0) |

### 4.1 Phòng Nghiên cứu thị trường — tìm truyện đáng làm và từ khóa người ta tìm

| Mã | Vị trí | Cấp | Việc | Đầu vào → đầu ra | Công cụ | Không được | Chỉ số |
|---|---|---|---|---|---|---|---|
| NC-00 | Trưởng phòng Nghiên cứu | C2 · S | Gom báo cáo săn truyện + từ khóa, chọn 3–5 truyện đề xuất mỗi tuần kèm lý do (độ nóng, hợp ngách hiện đại, chưa trùng kênh) | báo cáo NC-01..03 → `de_xuat_tuan.md` | đọc `data/discover/`, `data/iq/` | Tự đưa truyện vào sản xuất khi chủ kênh chưa chọn | Tỉ lệ truyện đề xuất được chọn; view truyện làm ra so trung vị kênh |
| NC-01 | Săn truyện Bilibili | C3 · H | Chạy săn hằng ngày, đọc bảng KEY / TRUYỆN, loại truyện cổ trang, chưa kết, đã dùng | → `data/discover/<ngày>.md` | `titi discover`, `titi scout` | Chọn truyện thay trưởng phòng | Số truyện nóng mới / tuần |
| NC-02 | Săn truyện chữ | C3 · H | Reddit và nguồn chữ khác; chỉ lấy truyện kể đã kết, hợp chuyển sang bối cảnh Việt hiện đại | → báo cáo Reddit | `titi discover reddit` | Lấy nguồn có bản quyền rõ ràng cấm dùng | Số cốt dùng được / tuần |
| NC-03 | Phân tích từ khóa & đối thủ | C3 · S | Từ khóa người Việt đang tìm, kênh đối thủ đăng gì, tiêu đề nào thắng | → `data/iq/<ngày>.md` | `titi iq keywords`, `titi iq rivals`, `titi iq titlekb` | Đọc nhu cầu ước lượng như lượt tìm thật | Từ khóa đề xuất có trong tiêu đề video thắng |

### 4.2 Phòng Biên tập — làm ra kịch bản (RULES mục 2)

Thứ tự làm việc trong phòng đi đúng quy trình RULES 2.2 bước 1–6. Trưởng phòng không viết, chỉ giữ quy trình và đối chiếu luật.

| Mã | Vị trí | Cấp | Việc | Đầu vào → đầu ra | Đọc luật | Không được | Chỉ số |
|---|---|---|---|---|---|---|---|
| BT-00 | Tổng biên tập | C2 · O | Giữ quy trình 2.2; chặn không cho viết văn khi dàn chưa thông; so dấu dàn với 3 truyện gần nhất; gửi bản cho Kiểm định | các bản của BT-01..06 → bộ hồ sơ truyện | toàn bộ mục 2 | Tự chấm "đạt"; bỏ qua bước | Số lỗi nặng Kiểm định bắt được / truyện (giảm dần) |
| BT-01 | Rút cốt | C3 · S | Đọc nguồn mọi ngôn ngữ, rút tiền đề, xung đột lõi, cú lật và kết của nguồn (để đổi), bỏ toàn bộ câu chữ nguồn | nguồn → `cot.json` | 2.1 | Chép câu, giữ tên, giữ kết của nguồn | Cốt đủ để dựng dàn, không dấu vết câu nguồn |
| BT-02 | Biên kịch dàn | C3 · O | Hồ sơ sự thật (cả phần người kể không thấy), kế hoạch phản diện tự chạy được, bảng nhân vật (muốn, sợ, biết gì), chuỗi bước có "biết từ đâu", mọi con số bấm máy | cốt + tên do code bốc, cây gia phả → `dan.md` / `outline.json` | 2.1–2.3 | Viết văn; để trùng hợp cứu phe chính | Dàn qua kiểm lần đầu không lỗi nặng |
| BT-03 | Cố vấn mưu | C3 · O | Dựng 1–5 nước mưu theo 36 kế, Tam Quốc cho chuỗi bước; mỗi nước có giá, hợp pháp; ghi bảng nước đi → gốc → câu nhân vật nói → điều người nghe dùng được | dàn → bảng mưu trong dàn | 2.4, Phụ lục C | Gọi tên kế trong truyện; cho phe chính phạm luật | Mưu xương sống không trùng 3 truyện gần nhất |
| BT-04 | Nhà văn | C3 · O | Viết từng cảnh theo dàn, bằng mắt người kể, văn nói, cú pháp tag kịch bản; câu trend chỉ khi hợp | dàn đã kiểm → `script.txt` | 2.5, cú pháp `prompts/adapt_translate.md` | Thêm sự kiện, nhân vật ngoài dàn | Lỗi câu chữ / nghìn chữ |
| BT-05 | Biên tập câu | C3 · S | Sửa đúng các câu có id trong danh sách lỗi, một vòng; còn lại ghi cảnh báo | danh sách lỗi → bản sửa | 2.6 dòng "sai câu nào sửa câu đó" | Sửa câu ngoài danh sách; viết lại cả cảnh | Tỉ lệ lỗi sửa xong một vòng |
| BT-06 | Lời bình & câu móc | C3 · S | Lời bình cuối truyện (góc nhìn riêng, không nhắc luật), câu hỏi bình luận, câu mở 60 giây đầu | kịch bản → đoạn mở, lời bình | 2.5 Mở đầu, Kết; 2.6 Lời bình | Lời bình dán được cho truyện khác; nhắc điều luật | Giữ chân 30 giây đầu (từ phòng Tăng trưởng) |

Công cụ C4 của phòng: bốc tên (`config/names.yaml`), cây gia phả và xưng hô (`titi kinship`), lint (`titi lint`), kiểm tiền,
mốc thời gian.

### 4.3 Phòng Kiểm định — độc lập, không thấy dàn khi đọc truyện

| Mã | Vị trí | Cấp | Việc | Đầu vào → đầu ra | Đọc luật | Không được | Chỉ số |
|---|---|---|---|---|---|---|---|
| KD-00 | Trưởng ban Kiểm định | C2 · S | Gom lỗi KD-01..03 + kết quả cổng code, xếp nặng / vừa / nhẹ, trả về Tổng biên tập; chỉ cho đi tiếp khi không còn lỗi nặng | → `soat.md`, `report.md` | 2.7 | Sửa truyện; nhận chỉ đạo từ Biên tập | Lỗi lọt tới chủ kênh (mục tiêu 0) |
| KD-01 | Người đọc độc lập | C3 · O | Đọc truyện như người nghe lần đầu, CHỈ đọc kịch bản (không dàn, không ghi chú): nhảy thời gian, ai biết gì vô lý, mâu thuẫn số, trùng hợp, câu sượng, chỗ nhạt. Mỗi vòng một agent mới | `script.txt` → danh sách lỗi có trích câu | 2.7 | Đọc dàn; khen; viết lại truyện | Lỗi nặng chủ kênh bắt được mà KD-01 bỏ sót |
| KD-02 | Kiểm logic dàn | C3 · O | Kiểm dàn trước khi viết: kế hoạch phản diện chạy được, mỗi bước có "biết từ đâu", không trùng hợp, đối thủ có phản ứng, cú lật đã cài, con số đúng | `dan.md` → lỗi dàn | 2.3 | Kiểm câu chữ (chưa có văn) | Lỗi logic phát hiện ở dàn thay vì ở truyện |
| KD-03 | Kiểm sự thật Việt Nam | C3 · S | Thủ tục, luật, giá cả, địa danh, đơn vị hành chính mới (sau 7/2025), khí hậu đúng đời thật; tra `config/vn_context.yaml`, thiếu thì tra web và ghi nguồn + ngày | dàn + kịch bản → danh sách chỗ sai kèm nguồn | 2.6 | Bịa nguồn | Số chỗ sai thực tế lọt qua |

Công cụ C4: cổng nội dung (`titi/content_gate.py`), lint, kiểm dấu vết Trung, kiểm xưng hô.

### 4.4 Phòng Sản xuất — từ kịch bản đã duyệt ra video

| Mã | Vị trí | Cấp | Việc | Đầu vào → đầu ra | Công cụ | Không được | Chỉ số |
|---|---|---|---|---|---|---|---|
| SX-00 | Trưởng phòng Sản xuất | C2 · S | Chạy chuỗi sau DUYỆT 1; kiểm máy trước khi chạy (ổ đĩa, GPU, ComfyUI); báo thời gian từng bước | kịch bản đã duyệt → bộ thành phẩm | `titi run`, `titi doctor` | Chạy khi chưa DUYỆT 1 hoặc kịch bản đổi sau duyệt | Thời gian từ DUYỆT 1 tới DUYỆT 2 |
| SX-01 | Kỹ thuật viên giọng | C3 · H | Đọc giọng, nghe lại câu bị Whisper gắn cờ, đọc lại câu lỗi; giữ từ điển cách đọc (tên, từ Latin) | → `voice/` | `titi voice [--flagged]`, `titi voices test` | Đổi giọng kênh khi chủ kênh chưa duyệt | Tỉ lệ câu phải đọc lại; lỗi đọc sai số, tên |
| SX-02 | Kỹ thuật âm thanh | C3 · H | Dựng timeline, trộn âm, kiểm độ lớn và khoảng nghỉ | → `audio/mix.wav` | `titi audio` | Thêm SFX, nhạc ngoài luật §4 | QA âm thanh đạt lần đầu |
| SX-03 | Dựng hình | C3 · H | Dựng tranh và video, chụp vài khung kiểm trước khi render cả video | → `final.mp4` | `titi visual` | Render cả video khi chưa kiểm khung (CLAUDE.md) | Lỗi hình bị QA bắt |
| SX-04 | Dựng Shorts | C3 · S | Chọn 2–5 khúc truyện liền mở bằng câu xung đột, dựng Short dùng chung YouTube và TikTok | → `shorts/` | `titi shorts [--plan-only]` | Cắt ghép tình tiết; khúc chùng | Tỉ lệ xem hết / lướt qua của Short (§9) |

Công cụ C4: `titi qa` (QA kỹ thuật), sao lưu thư mục truyện.

### 4.5 Phòng Phát hành & Tăng trưởng — đưa video tới người xem và học từ số liệu

| Mã | Vị trí | Cấp | Việc | Đầu vào → đầu ra | Công cụ | Không được | Chỉ số |
|---|---|---|---|---|---|---|---|
| PH-00 | Trưởng phòng Phát hành | C2 · S | Chuẩn bị gói đăng, lịch đăng, đề xuất gói A/B tiêu đề + thumbnail cho chủ kênh chọn | → gói đăng chờ DUYỆT 2 | `titi kho` | Đăng công khai khi chưa DUYỆT 2 | Tỉ lệ nhấp (CTR) trung bình |
| PH-01 | Tiêu đề & SEO | C3 · S | Câu móc tiêu đề từ chính truyện, từ khóa, mô tả, hashtag; ghi "điều dùng được" của mưu vào mô tả; không lặp khuôn tiêu đề gần đây | → `upload/plan.json` | `titi hook`, `titi seo` | Tiêu đề có chi tiết truyện không có | CTR, lượt đến từ tìm kiếm |
| PH-02 | Thiết kế thumbnail | C3 · H | Thumbnail mẫu kênh, gói A/B, kiểm đọc được ở cỡ nhỏ | → `upload/thumbnail*.png` | `titi thumb` | Dùng hình người thật, hình người nổi tiếng | CTR từng gói |
| PH-03 | Lịch đăng & kho | C3 · H | Xếp giờ đăng video và Short theo lịch; theo dõi hàng chờ | → lịch trong kho đăng | `titi kho`, `titi publish` (chỉ khi chủ kênh bảo) | Tự đăng; đổi lịch đã chốt | Đăng đúng giờ |
| PH-04 | Đọc số & tối ưu sau đăng | C3 · S | 48 giờ đầu; đọc biểu đồ giữ chân theo bảng §9, chỉ ra phút tụt và nguyên nhân; chạy A/B tiêu đề + thumbnail; đề xuất bài học cho Tổng biên tập | → báo cáo sau đăng | `titi iq track`, `titi iq audit`, `titi iq ab`, studio | Sửa luật; tự đổi tiêu đề video đang chạy khi chủ kênh chưa đồng ý | Giữ chân 30 giây; % người xem tới cuối |

### 4.6 Phòng Pháp chế & Thương hiệu

| Mã | Vị trí | Cấp | Việc | Đầu vào → đầu ra | Công cụ | Không được | Chỉ số |
|---|---|---|---|---|---|---|---|
| PC-01 | Chuyên viên pháp chế & thương hiệu | C3 · S (báo thẳng C1) | Đọc lại chính sách kiếm tiền YouTube khi trang đổi, cập nhật bảng §11 (đề xuất, chủ kênh duyệt); kiểm giấy phép giọng mẫu, âm thanh (docs/LICENSES.md); giữ gói bằng chứng quy trình; theo dõi reup, soạn hồ sơ khiếu nại bản quyền cho chủ kênh gửi | → ghi chú chính sách, hồ sơ khiếu nại | `titi/proof.py`, chữ trôi chống reup (§10) | Tự gửi khiếu nại; tư vấn pháp luật trong truyện | Không video nào bị gỡ kiếm tiền; thời gian phát hiện reup |

### 4.7 Phòng Kỹ thuật

| Mã | Vị trí | Cấp | Việc | Đầu vào → đầu ra | Công cụ | Không được | Chỉ số |
|---|---|---|---|---|---|---|---|
| KT-01 | Kỹ sư pipeline (Claude Code trên máy dev) | C3 · O (báo thẳng C1) | Sửa và thêm code theo việc chủ kênh giao; chạy test sau mỗi lần sửa; commit từng tệp, push; giữ máy chạy được (VieNeu, Whisper, ComfyUI, hạn mức) | việc được giao → commit + báo cáo | toàn repo | Commit tệp không do mình sửa; thêm cơ chế, cổng, cấu hình ngoài lệnh; mở phiên song song | Test xanh; lỗi máy chặn sản xuất |

Lưu ý: KT-01 là phiên làm việc thật trên repo, không phải lượt gọi trong pipeline. Một lúc chỉ một phiên trên một thư mục.

## 5. Luồng việc

### 5.1 Một truyện (từ cốt tới đăng)

| # | Việc | Ai làm | Ai kiểm | Ai quyết |
|---|---|---|---|---|
| 1 | Săn truyện, xếp hạng | NC-01, NC-02 | NC-00 | — |
| 2 | Chọn truyện làm | NC-00 đề xuất | — | **Chủ kênh** |
| 3 | Rút cốt | BT-01 | BT-00 | — |
| 4 | Dàn: hồ sơ sự thật, nhân vật, chuỗi bước | BT-02 (+ công cụ: bốc tên, gia phả) | KD-02, KD-03, công cụ | BT-00 cho viết khi dàn thông |
| 5 | Mưu | BT-03 | KD-02 | — |
| 6 | Viết | BT-04 | — | — |
| 7 | Soát + đọc độc lập (lặp tới khi không còn lỗi nặng) | BT-05 sửa | KD-01 (agent mới mỗi vòng), KD-03, lint, cổng | KD-00 cho qua |
| 8 | Lời bình, câu móc | BT-06 | KD-01 | — |
| 9 | Tiêu đề, từ khóa (đóng băng chữ) | PH-01 | công cụ seo | — |
| 10 | DUYỆT 1 | — | — | **Chủ kênh** ("duyệt 1 số N") |
| 11 | Giọng → âm → hình → Short | SX-01..04 | `titi qa` | SX-00 |
| 12 | Thumbnail, gói A/B | PH-02 | công cụ thumb | — |
| 13 | DUYỆT 2, chọn gói A/B | — | — | **Chủ kênh** ("duyệt 2 số N") |
| 14 | Xếp lịch, đăng | PH-03 | — | **Chủ kênh** cho đăng |
| 15 | Đọc số 48 giờ, A/B, bài học | PH-04 | — | Tổng biên tập nhận bài học; chủ kênh quyết đổi luật |

### 5.2 Nhịp định kỳ

| Nhịp | Việc | Ai |
|---|---|---|
| Mỗi sáng | Săn truyện + từ khóa; báo cáo ngày (truyện đang ở bước nào, lỗi, hạn mức) | NC-01..03, DH-01 |
| Mỗi tuần | Đề xuất truyện tuần; tổng hợp số liệu; danh sách lỗi lặp lại để đề xuất sửa luật | NC-00, PH-04, KD-00 → DH-01 → chủ kênh |
| Khi chính sách YouTube đổi | Đọc lại, đề xuất cập nhật §11 | PC-01 |
| Khi chủ kênh bắt lỗi | Ghi lỗi, tìm gốc (luật thiếu hay agent làm sai), đề xuất sửa luật hoặc sửa prompt | KD-00 + BT-00 → DH-01 → chủ kênh |

### 5.3 Báo lên và chặn

- Lỗi agent không tự xử được → trưởng phòng → DH-01 → chủ kênh, kèm: bước nào, lỗi gì, đã thử gì (§VẬN HÀNH 1).
- Kiểm định bắt lỗi nặng → truyện quay về Biên tập; không phòng nào sau được chạy.
- Quá 5 phút không có tiến độ mới là kẹt: DH-01 báo ngay (§VẬN HÀNH 2).
- Lệnh DỪNG của chủ kênh dừng mọi việc đang chạy.

## 6. Lộ trình áp dụng (đề xuất)

| Giai đoạn | Agent bật | Điều kiện |
|---|---|---|
| 1. Ngay khi luồng sáng tác được code (RULES 2.8) | DH-01, NC-01, NC-03, BT-00..05, KD-00..02, SX (đã có code: chỉ cần chạy), PH-01, PH-02 | Đây là bộ tối thiểu để ra một truyện đúng luật: ~14 agent |
| 2. Khi đăng đều | BT-06 tách riêng, KD-03, PH-00, PH-03, PH-04, NC-00 | Có số liệu sau đăng để PH-04 học |
| 3. Khi kênh lớn | NC-02, PC-01, SX-00 | Có reup, có nhiều nguồn truyện |

Chi phí lượt gọi: mỗi truyện ~30–60 lượt model (dàn và viết dùng O; kiểm và phân loại dùng S, H). Đọc độc lập lặp 2–4 vòng là
khoản tốn nhất, nhưng là khoản chặn lỗi trước khi tới chủ kênh.

## 7. Chủ kênh cần chốt trước khi áp

1. Có làm theo mô hình này không, hay chỉ giữ ý chính (tách Kiểm định độc lập, mỗi vai một prompt riêng).
2. Áp tới giai đoạn nào trước.
3. Mỗi agent có tệp prompt riêng trong `prompts/agents/<mã>.md` (vai, đầu vào, đầu ra, luật phải nạp, cấm) và bộ điều phối gọi
   theo bảng 5.1, hay gộp vào các bước `titi go` hiện có.
