# Kỹ năng tiêu đề (titi hook) — chủ kênh 02/12/2026

Tiêu đề là thứ quyết định video có được bấm hay không. Tài liệu này là luật và kỹ năng làm tiêu đề. Code `titi/hooks.py` và
`titi/iq/title_kb.py` làm đúng theo đây. Nó **thay toàn bộ** cách làm cũ: ghép vế, luật cứng "Trọng Sinh", sửa câu chữ một lần.

## 1. Mục tiêu (theo thứ tự ưu tiên)
1. **Được bấm.** Người lướt điện thoại đọc một lần là hiểu ngay: *ai* – *chuyện gì* – và thấy *tò mò* (cú lật / phản đòn).
2. **Được tìm.** Có từ khóa thể loại người Việt hay gõ (lấy từ gói thể loại và dữ liệu, không viết cứng).
3. **Đúng truyện.** Không hứa điều truyện không có.
4. **Nhận diện.** Đuôi tiêu đề là `| Ti Ti Audio Số {n} · Tập {k}`.
   - Truyện một tập thì bỏ `· Tập k`.
   - Truyện bài tập dùng đúng định dạng thật với `Số 0`; dấu "bài tập" chỉ nằm trong metadata.

Khi hai mục tiêu chọi nhau, mục đứng trước thắng. Ví dụ: một tiêu đề dễ bấm hơn nhưng thiếu từ khóa vẫn bị loại ở bước lọc
(mục 2 là điều kiện bắt buộc). Còn giữa hai ứng viên cùng đạt lọc, ứng viên được xếp hạng bấm cao hơn thắng.

## 2. Kho kiến thức tiêu đề — `data/title_kb.json`
Kho được dựng từ tiêu đề đối thủ đã thu (`data/iq/rivals/*.json`). Chạy `titi iq titlekb` để dựng; `titi iq daily` tự dựng lại
sau bước đối thủ.

**Cách tính lift**
- Lượt xem mỗi ngày của một video = lượt xem ở lần chụp mới nhất ÷ số ngày từ lúc đăng (tối thiểu 1 ngày).
- Lift = lượt xem mỗi ngày ÷ trung vị lượt xem mỗi ngày **của chính kênh đó**. Lift cao nghĩa là tiêu đề làm tốt hơn mức thường của kênh.
- Chỉ xét video **trong ngách**: tiêu đề có "truyện" hoặc có một từ khóa của bất kỳ gói thể loại nào.

**Đặc điểm đo trên mỗi tiêu đề** (code, không gọi model)
- Khuôn câu:
  - ngôi thứ nhất "tôi…"
  - `[bất công], tôi [phản đòn]`
  - `[thể loại]: …` hoặc thể loại đứng đầu
  - câu hỏi
  - trích thoại
  - có mốc thời gian, có kết quả
  - kể thẳng
- Độ dài phần móc (bỏ tiền tố `[...]`, bỏ phần sau dấu `|`).
- Vị trí từ khóa thể loại: đầu, giữa, cuối hoặc không có.
- Có con số / vật cụ thể.
- Có vai (mẹ chồng, tổng tài…): lấy từ `core_words` và `title_words` của các gói thể loại.
- Có tên riêng.
- Kiểu viết hoa: IN HOA hết, Hoa Đầu Từ, hay câu thường.
- Dấu câu: `! ? : , …` và ngoặc.

**Kho rút ra**
- Theo từng đặc điểm: số video, lift trung vị, tỉ lệ có mặt trong nhóm 25% lift cao nhất.
- Theo từng gói thể loại:
  - các **khuôn thắng** (lift trung vị ≥ 1, đủ số video), kèm lift và 3 ví dụ thật;
  - **khoảng độ dài phần móc** = p25–p75 của nhóm 25% lift cao nhất;
  - **từ khóa thể loại** = các từ `title_words` của gói có xuất hiện trong dữ liệu, xếp theo số lần;
  - **10 tiêu đề thắng thật**, dùng để xếp hạng mù.
- Thể loại có ít dữ liệu hơn `title.yaml → min_titles` thì dùng số chung của cả ngách.
- Mọi ngưỡng mà code dùng (khoảng độ dài, từ khóa, khuôn) đều lấy từ kho. `config/title.yaml` chỉ giữ số đếm (bao nhiêu ứng
  viên, bao nhiêu tiêu đề thắng…) và model.

## 3. Viết ứng viên (MỘT lượt model mạnh, `prompts/title_write.md`)
**Đầu vào**
- Tiêu đề nguồn đã nổ.
- Bảng Việt hóa và phần mở đầu kịch bản.
- Gói thể loại kèm các khuôn thắng của thể loại đó (lift + ví dụ thật), khoảng độ dài và từ khóa thể loại.

**Đầu ra**
- **Dữ kiện móc** của truyện: ai (vai chính), chuyện gì (nỗi bất công / sự việc), cú lật (phản đòn), vật / con số đáng tò mò.
  Mỗi ý ngắn (≤ `title.yaml → cold.fact_words` chữ, code kiểm), như một người lạ nói lại — đây là đáp án chấm đọc lạnh.
- **5 ứng viên tiếng Việt**:
  - nói được thành lời, không kiểu điện tín;
  - không tên nhân vật, chỉ dùng vai;
  - chữ quan trọng nhất đặt đầu;
  - **ứng viên số 1 luôn là bản dịch theo nghĩa sát tiêu đề nguồn**.

## 4. Lọc bằng code
Một ứng viên bị loại nếu trượt bất kỳ điều kiện nào. Model không bị bắt nén lại.
- Cả tiêu đề, kể cả nhãn, dài quá 100 ký tự (`channel.yaml → title.max_chars`).
- Độ dài phần móc nằm ngoài khoảng của kho.
- Không có từ khóa thể loại của gói.
- Còn chữ Hán hoặc dấu vết Trung (`vn_guard.yaml → cn_traces.block`).
- Có tên nhân vật trong bảng Việt hóa.
- Có dấu chấm phẩy.

## 5. Chấm bằng dữ liệu, không tự khen (mỗi việc MỘT lượt model rẻ)
**a. Đọc lạnh có đáp án** (`prompts/title_cold.md`)
- Model không biết gì về truyện, chỉ đọc từng tiêu đề và trả lời: ai, chuyện gì, cú lật là gì.
- Code so từng câu trả lời với dữ kiện móc ở mục 3: một ý đúng khi đủ tỉ lệ từ nội dung trùng nhau (`title.yaml → cold.match`).
- Đúng ít nhất 2 trên 3 ý thì ứng viên đạt.

**b. Xếp hạng mù** (`prompts/title_rank.md`)
- Trộn các ứng viên đạt với 10 tiêu đề thắng thật cùng thể loại lấy từ kho. Thứ tự trộn cố định theo truyện.
- Model xếp hạng theo khả năng tự mình bấm xem, không biết câu nào là của kênh.
- Ứng viên xếp cao nhất thành tiêu đề. Ứng viên thứ hai được lưu làm bản thử A/B (`hooks.json → ab`). Không hỏi chủ kênh chọn.

**Khi không có ứng viên đạt**
- Không ứng viên nào qua đọc lạnh → xếp hạng trên các ứng viên qua lọc, ghi cảnh báo.
- Không ứng viên nào qua lọc → lỗi bước câu móc (báo rõ từng lý do).

## 6. Nhiều tập cùng nguồn
- Các tập dùng chung tiêu đề của tập 1 (cùng `scout.json → bvid`), chỉ đổi `· Tập {k}`. Tập ≥ 2 không viết hay chấm lại.
- Thumbnail có thêm huy hiệu "TẬP {k}".

## 7. Thumbnail
- Chữ trên thumbnail = phần móc của tiêu đề đã chọn.
- Nếu chữ không đọc đúng toàn bộ ở cỡ 168×94, hoặc không vừa khối chữ, thì dùng ứng viên đạt **ngắn hơn** kế tiếp, theo thứ tự
  xếp hạng. Không thu chữ nhỏ lại.

## 8. Học vòng lại
- Sau khi đăng, `titi iq track` ghi vào `data/title_kb.json → own`: CTR và giữ chân 48 giờ đầu, kèm khuôn tiêu đề đã dùng.
- Khuôn nào đã dùng ≥ `title.yaml → learn.min_videos` video mà CTR trung vị thấp hơn trung vị CTR của kênh thì bị hạ trọng số
  (`weights`, nhân `learn.low_weight`). Bước viết ứng viên xếp khuôn theo lift × trọng số.
- `titi iq daily` báo các khuôn đang bị hạ trọng số.

## 9. Tệp
| Phần | Tệp |
|---|---|
| Code | `titi/hooks.py` (viết, lọc, đọc lạnh, xếp hạng, nhiều tập), `titi/iq/title_kb.py` (kho, học vòng lại) |
| Prompt | `prompts/title_write.md`, `prompts/title_cold.md`, `prompts/title_rank.md` |
| Cấu hình | `config/title.yaml` |
| Kết quả | `upload/hooks.json` gồm: `candidates` (lọc, đọc lạnh), `rank`, `chosen`, `ab`, `title`, `thumb_alts`, `facts` |
