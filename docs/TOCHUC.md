# Ti Ti Audio — bộ máy agent tinh gọn (ĐỀ XUẤT, chưa áp vào code)

**Không phải luật.** Phần đang dùng thật chỉ là bảng vai §4 và văn phòng ảo §9 (`titi office`). Chỗ nào khác docs/RULES.md hoặc CLAUDE.md thì
theo hai tệp đó.

Suy từ quy trình hiện có (docs/PIPELINE.md, docs/RULES.md mục 2). Mỗi vị trí là một agent: vai, đầu vào, đầu ra, công cụ, quyền,
chỉ số. Luật nội dung chỉ nằm ở docs/RULES.md; tệp này chỉ nói AI LÀM GÌ.

Bản trước 28 agent, 4 cấp. Bản này **7 agent trong luồng + 1 phiên kỹ thuật, 3 cấp**. Chất lượng giữ nhờ ba chỗ không gộp:
thiết kế tách khỏi viết, người kiểm tách khỏi người làm, code chấm đạt / không đạt.

## 1. Nguyên tắc tinh gọn

1. **Gộp những việc cần chung một mạch suy nghĩ.** Rút cốt, dựng dàn, đặt mưu là một mạch thiết kế; tách ra ba người thì mỗi lần
   giao lại mất ý, truyện rời rạc. Gộp lại cho một agent thì truyện liền hơn.
2. **Không gộp người kiểm với người làm.** Người đọc độc lập không thấy dàn. Đây là chỗ chặn lỗi trước khi
   tới chủ kênh, không cắt.
3. **Việc máy làm được thì không thuê agent.** Đọc giọng, trộn âm, dựng hình, chọn Short, lint, cổng, QA, xếp mức lỗi, chặn khi
   còn lỗi nặng: đều là công cụ code. Bỏ cả lớp trưởng phòng; việc gom và chặn do code và điều phối làm.
4. **Một người quyết.** Chủ kênh duyệt, đăng, xóa, chi, đổi luật. Agent không tự duyệt, không tự thêm bước (CLAUDE.md §VẬN HÀNH).
5. **Agent là vai, không phải phiên song song.** Mỗi agent là một lượt gọi model với prompt riêng, điều phối gọi lần lượt. Chạy
   song song theo CLAUDE.md §VẬN HÀNH 7.

## 2. Cấp bậc

| Cấp | Ai | Quyền |
|---|---|---|
| C0 | Chủ kênh (người) | Chọn truyện, DUYỆT 1, DUYỆT 2, cho đăng, xóa, chi, đổi luật |
| C1 | Điều phối (1 agent) | Giao việc, chạy luồng, theo dõi tiến độ, hạn mức, lỗi; gom báo cáo. Không duyệt nội dung |
| C2 | Chuyên viên (6 agent) | Mỗi người một khâu, đầu vào và đầu ra rõ |
| — | Công cụ code | Chạy và báo số; chấm đạt / không đạt |
| — | Kỹ thuật (Claude Code trên máy dev) | Phiên làm việc thật trên repo, ngoài luồng truyện |

## 3. Sơ đồ

```
                         CHỦ KÊNH
                            │
                       ĐIỀU PHỐI ─────────────── Kỹ thuật (Claude Code, ngoài luồng)
                            │
   ┌──────────┬─────────────┼─────────────┬──────────────┬──────────────┐
 DỮ LIỆU   BIÊN KỊCH     NHÀ VĂN      KIỂM DÀN    ĐỌC ĐỘC LẬP      PHÁT HÀNH
                                     └─ kiểm định: báo thẳng điều phối ─┘
                 công cụ code: lint · cổng · giọng · âm · hình · Shorts · QA
```

## 4. Bảy vị trí

Model: O = mạnh (thiết kế, viết, đọc độc lập); S = vừa (kiểm, dữ liệu, chữ đăng).

| Mã | Vị trí | Model | Việc | Đầu vào → đầu ra | Đọc luật / công cụ | Không được | Chỉ số |
|---|---|---|---|---|---|---|---|
| A0 | **Điều phối** | S | Nhận lệnh chủ kênh; chạy luồng 5.1; gọi đúng agent đúng lúc; chặn khi công cụ báo chưa đạt; theo dõi tiến độ (mỗi bước một dòng kèm giờ), hạn mức, lỗi theo §VẬN HÀNH 1–4; báo cáo ngày; liệt kê việc đang chạy | lệnh, `titi status`, log → báo cáo | `titi run` (tới điểm duyệt), `titi status`, `titi doctor` | Duyệt, đăng, xóa, đổi luật, thêm bước | Truyện đúng hạn; số lần chủ kênh phải nhắc cùng một lỗi (mục tiêu 0) |
| A1 | **Dữ liệu** | S | Săn truyện mỗi sáng (Bilibili, truyện chữ), từ khóa và đối thủ, đề xuất 3–5 truyện/tuần có lý do; sau đăng: đọc số 48 giờ, biểu đồ giữ chân theo §9, A/B, rút bài học cho Biên kịch; khi trang chính sách YouTube đổi: đọc lại, đề xuất sửa §11 | → `de_xuat_tuan.md`, báo cáo sau đăng | `titi discover`, `titi discover reddit`, `titi iq *` | Tự chọn truyện; đọc nhu cầu ước lượng như lượt tìm thật; tự đổi tiêu đề video đang chạy | Tỉ lệ đề xuất được chọn; giữ chân 30 giây của truyện được chọn |
| A2 | **Biên kịch** | O | Rút cốt (bỏ hết câu chữ nguồn); dựng dàn: hồ sơ sự thật, kế hoạch phản diện tự chạy được, bảng nhân vật, chuỗi bước có "biết từ đâu", mưu (bảng nước đi → gốc → câu nói → điều dùng được), mọi con số bấm máy; sửa dàn theo lỗi của Kiểm dàn | nguồn + tên do code bốc + cây gia phả → `cot.json`, `dan.md` / `outline.json` | RULES 2.1–2.4, Phụ lục; `titi kinship` | Viết văn; để trùng hợp cứu phe chính; gọi tên kế | Dàn qua Kiểm dàn không lỗi nặng ngay lần đầu |
| A3 | **Kiểm dàn** | O | Kiểm dàn trước khi viết: kế hoạch phản diện chạy được, mỗi bước có "biết từ đâu", không trùng hợp, đối thủ có phản ứng, cú lật đã cài, con số đúng, thủ tục / giá / địa danh / đơn vị hành chính đúng đời thật (tra `config/vn_context.yaml`, thiếu thì tra web ghi nguồn + ngày), không trùng 3 truyện gần nhất | `dan.md` → danh sách lỗi dàn | RULES 2.3, 2.6 | Sửa dàn; bịa nguồn | Lỗi logic bắt ở dàn thay vì ở truyện |
| A4 | **Nhà văn** | O | Viết từng cảnh theo dàn đã thông, bằng mắt người kể, văn nói, cú pháp tag; viết câu móc, lời bình cuối truyện, câu hỏi bình luận; sửa đúng các câu có id trong danh sách lỗi, một vòng | dàn → `script.txt` | RULES 2.5, 2.6; `prompts/adapt_translate.md`; `titi lint` | Thêm sự kiện, nhân vật ngoài dàn; sửa câu ngoài danh sách; viết lại cả cảnh | Số lỗi nặng Đọc độc lập bắt / truyện (giảm dần) |
| A5 | **Đọc độc lập** | O | Đọc CHỈ kịch bản như người nghe lần đầu (không dàn, không ghi chú): nhảy thời gian, ai biết gì vô lý, mâu thuẫn số, trùng hợp, câu sượng, chỗ nhạt; xếp nặng / vừa / nhẹ. | `script.txt` → danh sách lỗi có trích câu | RULES 2.7 | Đọc dàn; khen; viết lại truyện | Lỗi nặng chủ kênh bắt được mà A5 bỏ sót (mục tiêu 0) |
| A6 | **Phát hành** | S | Tiêu đề (câu móc từ chính truyện), từ khóa, mô tả (ghi "điều dùng được" của mưu), hashtag; chữ và gói A/B thumbnail; xếp lịch đăng video và Short | kịch bản → `upload/plan.json`, thumbnail, lịch | RULES §6; `titi hook`, `titi seo`, `titi thumb`, `titi kho` | Tiêu đề có chi tiết truyện không có; hình người thật; tự đăng | CTR; đăng đúng giờ |

**Kỹ thuật** (Claude Code trên máy dev): sửa code theo việc chủ kênh giao, chạy test, commit từng tệp, push; giữ máy chạy được.
Không thêm cơ chế ngoài lệnh.

## 5. Luồng việc

### 5.1 Một truyện

| # | Việc | Làm | Kiểm | Quyết |
|---|---|---|---|---|
| 1 | Săn, xếp hạng, đề xuất | A1 | — | **Chủ kênh chọn** |
| 2 | Rút cốt + dàn + mưu | A2 (+ công cụ bốc tên, gia phả, tính tiền) | A3 + công cụ kiểm gia phả, xưng hô, mốc thời gian | Công cụ + A0: dàn hết lỗi nặng mới cho viết (sửa dàn tới khi thông, RULES §2.8) |
| 3 | Viết + câu móc + lời bình | A4 | — | — |
| 4 | Kiểm kịch bản | A4 sửa theo câu | lint, cổng nội dung, A5 (một lượt) | Công cụ: sai câu nào sửa câu đó, một vòng; lỗi còn lại ghi cảnh báo cho DUYỆT 1 (RULES §2.6) |
| 5 | Chữ đăng (đóng băng) | A6 | công cụ seo | — |
| 6 | **DUYỆT 1** | — | — | **Chủ kênh** ("duyệt 1 số N") |
| 7 | Giọng → âm → hình → Short → QA | công cụ (`titi run`) | `titi qa` | A0 chặn khi QA chưa đạt |
| 8 | Thumbnail, gói A/B, lịch | A6 | công cụ thumb | — |
| 9 | **DUYỆT 2**, chọn gói A/B | — | — | **Chủ kênh** ("duyệt 2 số N") |
| 10 | Đăng | công cụ kho | — | **Chủ kênh cho đăng** |
| 11 | Đọc số 48 giờ, A/B, bài học | A1 | — | Chủ kênh quyết có đổi luật không |

### 5.2 Nhịp định kỳ
- **Mỗi sáng:** A1 săn truyện + từ khóa; A0 báo cáo truyện đang ở bước nào, lỗi, hạn mức.
- **Mỗi tuần:** A1 đề xuất truyện tuần + tổng hợp số; A0 gom các lỗi lặp lại (từ A3, A5, chủ kênh) thành đề xuất sửa luật.
- **Khi chủ kênh bắt lỗi:** A0 tìm gốc (luật thiếu hay agent làm sai), đề xuất sửa luật hoặc sửa prompt, chờ chủ kênh duyệt.

### 5.3 Chặn và báo
- Còn lỗi nặng ở dàn hoặc kịch bản thì không bước nào sau được chạy.
- Lỗi không tự xử được → A0 báo chủ kênh: bước nào, lỗi gì, đã thử gì. Quá 5 phút không tiến độ là kẹt, báo ngay.
- Lệnh DỪNG của chủ kênh dừng mọi việc đang chạy.

## 6. Vì sao gọn mà không tụt chất lượng

| Gộp / bỏ | Vì sao vẫn giữ chất lượng |
|---|---|
| Rút cốt + dàn + mưu → A2 | Cùng một mạch thiết kế; gộp lại truyện liền hơn, ít mất ý khi giao |
| Viết + sửa câu + câu móc + lời bình → A4 | Người viết hiểu giọng truyện nhất; sửa vẫn bị giới hạn theo id câu, A5 vẫn đọc lại |
| Kiểm logic dàn + kiểm sự thật Việt Nam → A3 | Cùng soi một bản dàn, cùng lúc |
| Săn truyện + từ khóa + đọc số + chính sách → A1 | Đều là đọc dữ liệu ngoài; một agent thấy được truyện chọn tuần trước thắng hay thua |
| Tiêu đề + thumbnail + lịch → A6 | Đều là đóng gói chữ đăng, cần nhất quán với nhau |
| Bỏ 5 trưởng phòng | Việc gom, xếp mức, chặn do code và A0 làm, không cần suy luận |
| Bỏ 4 agent sản xuất | Giọng, âm, hình, Short, QA đã là công cụ code chạy được |
| **Không gộp** A5 với ai | Người đọc không thấy dàn là chỗ bắt được lỗi mà người viết không thấy |
| **Không gộp** A3 với A2 | Người dựng dàn không tự kiểm dàn mình |

**Lượt gọi mỗi truyện:** khoảng 15–30 (bản 28 agent là 30–60). Lượt A5 giữ nguyên vì đó là lưới chặn lỗi.

## 7. Bản 28 agent quy về bản 7

| Bản cũ | Bản gọn |
|---|---|
| Giám đốc điều hành, trưởng phòng Nghiên cứu, Sản xuất, Phát hành | A0 Điều phối (+ công cụ) |
| Săn Bilibili, săn truyện chữ, từ khóa & đối thủ, đọc số sau đăng, pháp chế | A1 Dữ liệu |
| Tổng biên tập, rút cốt, biên kịch dàn, cố vấn mưu | A2 Biên kịch (giữ quy trình → A0 + công cụ chặn) |
| Kiểm logic dàn, kiểm sự thật Việt Nam | A3 Kiểm dàn |
| Nhà văn, biên tập câu, lời bình & câu móc | A4 Nhà văn |
| Người đọc độc lập (trưởng ban kiểm định → công cụ) | A5 Đọc độc lập |
| Tiêu đề & SEO, thumbnail, lịch đăng | A6 Phát hành |
| Giọng, âm thanh, dựng hình, Shorts | công cụ code |
| Kỹ sư pipeline | Kỹ thuật (ngoài luồng) |

## 8. Chủ kênh cần chốt trước khi áp
1. Dùng bản gọn này làm chuẩn không.
2. Mỗi agent một tệp prompt `prompts/agents/<mã>.md` (vai, đầu vào, đầu ra, luật phải nạp, cấm) để `titi go` gọi theo bảng 5.1:
   đồng ý thì giao Kỹ thuật làm cùng lúc với luồng sáng tác (RULES 2.8).

## 9. Văn phòng ảo — `titi office`

Trang 3D chạy trên máy (`http://127.0.0.1:8770`), mở bằng `titi office` (`--demo` để xem với sự kiện giả khi agent chưa có).
Mã: `titi/office.py`, `titi/office.html` (three.js), test `tests/test_office.py`.

- **Xem:** mỗi agent một bàn: Chủ kênh trong phòng kính, Điều phối ở giữa, sáu chuyên viên xếp vòng cung, phòng máy cho công cụ
  code. Màu vòng dưới bàn và màn hình theo trạng thái: xám rảnh, xanh lá đang làm, vàng chờ bàn giao, cam chờ chủ kênh duyệt,
  đỏ lỗi (nhấp nháy), xanh dương xong. Trên đầu mỗi người là tên, trạng thái, việc đang làm. Bàn giao giữa hai agent hiện thành
  tập hồ sơ bay từ bàn này sang bàn kia. Bảng bên phải: danh sách agent (bấm để nhìn gần), số lượt gọi trong ngày, nhật ký trực tiếp.
- **Giao việc:** chọn lệnh trong danh sách cho phép (`discover`, `discover reddit`, `iq daily`, `go --practice`, `run`, `status`,
  `lint`, `doctor`), nhập số truyện hoặc link nếu cần, bấm Giao. Việc chạy lần lượt từng việc một; tiến độ của lệnh hiện trên bàn
  agent làm việc đó.
- **DỪNG tất cả:** dừng lệnh đang chạy, hủy hàng chờ.
- **Không có:** duyệt, đăng, xóa. DUYỆT 1/2 vẫn gõ trong chat; văn phòng chỉ hiện bàn Chủ kênh màu cam "chờ duyệt".
- **Nguồn dữ liệu duy nhất:** sổ `data/office/events.jsonl`. Agent, điều phối, công cụ ghi vào bằng
  `titi.office.emit(agent, state, msg, story=, step=, calls=, to=)`: một dòng khi bắt đầu việc, một dòng mỗi lượt gọi model (kèm số
  lượt), một dòng khi xong hoặc lỗi (`to=` = agent nhận bàn giao). Văn phòng chỉ đọc sổ này, không suy luận, không chấm đạt.

## 10. Cách tạo agent (việc của Kỹ thuật)

1. **Mỗi agent một tệp prompt** `prompts/agents/<mã>.md`: vai; đầu vào; đầu ra (định dạng JSON / markdown cố định); phần luật phải
   nạp (trích đúng các mục RULES ở bảng 4, nạp từ docs/RULES.md lúc chạy, không chép tay vào prompt để khỏi lệch luật); điều cấm.
2. **Một hàm chạy chung** `titi/agents.py`: `run_agent(mã, story, inputs) -> output` = ghép prompt + luật + đầu vào → `claude -p`
   (gói đã đăng nhập, theo cách gọi hiện có ở `titi/llm.py`) → kiểm định dạng đầu ra bằng code → ghi file vào
   `stories/<id>/write/` → `office.emit` đầu, cuối, mỗi lượt gọi. Cache theo mã băm (prompt + luật + đầu vào) như các bước hiện có.
   A5 Đọc độc lập: MỘT lượt, CHỈ đưa `script.txt`.
3. **A0 Điều phối là code** trong `titi go` / `titi run`: gọi agent theo bảng 5.1, chặn khi công cụ báo còn lỗi nặng, giới hạn số
   vòng, hết hạn mức thì chờ rồi chạy tiếp. Chỉ phần viết báo cáo ngày mới gọi model.
4. **Công cụ code** (lint, cổng, giọng, âm, hình, Shorts, QA) giữ nguyên; thêm `office.emit` ở đầu và cuối mỗi bước để văn phòng thấy.
