# Tiêu đề theo kỹ năng mới (docs/TITLE.md): kết quả chạy cho truyện bài tập, 02/12/2026

Kho kiến thức `data/title_kb.json`:
- 1.509 tiêu đề trong ngách, lấy từ 40 kênh đối thủ.
- Lift = lượt xem mỗi ngày ÷ trung vị lượt xem mỗi ngày của chính kênh.

Số liệu gói **Trọng sinh** (56 tiêu đề):
- **Từ khóa có trong dữ liệu:** trùng sinh, trọng sinh, kiếp này, kiếp trước.
- **Độ dài phần móc của nhóm 25% cao nhất:** 54–63 ký tự.
- **Khuôn thắng:**

| Khuôn | Lift | Số video |
|---|---|---|
| thể loại mở đầu | ×1,53 | 41 |
| `[bất công], tôi [phản đòn]` | ×1,53 | 21 |
| có số | ×1,50 | 17 |
| ngôi thứ nhất | ×1,49 | 44 |

- **Vị trí từ khóa thể loại (cả ngách):** đặt ở đầu có lift ×1,29; ở cuối ×1,08; không có từ khóa ×1,00.

**Dữ kiện móc** (đáp án để chấm đọc lạnh):
- ai: nhân viên nam
- chuyện gì: ngồi tù thay nữ sếp
- cú lật: sống lại, đòi lại chiếc vòng vàng
- vật / con số: vòng vàng 820 triệu

**Năm ứng viên**

Cả 5 đều qua lọc. Hạng mù xếp chung với 10 tiêu đề thắng thật, tổng 11 câu; ứng viên trượt đọc lạnh thì không được đưa vào xếp hạng.

| # | Ứng viên | Ký tự | Lọc | Đọc lạnh (ai / chuyện / cú lật) | Hạng mù |
|---|---|---|---|---|---|
| 1 | Kiếp Trước Ngồi Tù Thay Người Thầm Thương, Kiếp Này Chỉ Vì Mình *(dịch sát)* | 63 | đạt | 1/3 (✘ / ✔ / ✘) trượt | — |
| 2 | **Trọng Sinh, Tôi Đòi Lại Vòng Vàng Từ Nữ Sếp Từng Đẩy Tôi Vào Tù** | 63 | đạt | **2/3** (✘ / ✔ / ✔) đạt | **1/11** |
| 3 | Trùng Sinh, Tôi Không Gánh Tội Thay Nữ Sếp Để Cô Ta Cưới Cậu Ấm | 63 | đạt | 1/3 (✘ / ✔ / ✘) trượt | — |
| 4 | Trùng Sinh, Tôi Đòi Lại Vòng Vàng 820 Triệu Giữa Tiệc Công Ty | 61 | đạt | 1/3 (✘ / ✘ / ✔) trượt | — |
| 5 | Trọng Sinh Về Ngày Tỏ Tình, Tôi Đòi Nữ Sếp Trả Lại Vòng Vàng | 60 | đạt | 1/3 (✘ / ✘ / ✔) trượt | — |

Ứng viên 2 được xếp trên cả 10 tiêu đề thắng thật. Các tiêu đề thật đứng hạng 2–11; cao nhất trong số đó là "Trùng Sinh, Tôi Nhường Con Trai Bất Hiếu Cho Chồng…".

**Kết quả**

Tiêu đề:
- Tập 1: `Trọng Sinh, Tôi Đòi Lại Vòng Vàng Từ Nữ Sếp Từng Đẩy Tôi Vào Tù | Ti Ti Audio Số 0 · Tập 1` (90 ký tự).
- Tập 2: cùng câu móc, kết thúc bằng `| Ti Ti Audio Số 0 · Tập 2`.

Bản A/B: không có, vì chỉ một ứng viên qua đọc lạnh.

Chữ thumbnail: "TRỌNG SINH, TÔI ĐÒI LẠI VÒNG VÀNG TỪ NỮ SẾP TỪNG ĐẨY TÔI VÀO TÙ".
- Cỡ 76 px, 4 dòng.
- Có huy hiệu FULL + TẬP 1 / TẬP 2, và nhãn "Ti Ti Audio · Số 0".
- Phép thử đọc ở 168×94 đúng 93% (tập 1) và 87% (tập 2). Không có ứng viên đạt nào ngắn hơn để thay, nên đã ghi cảnh báo.

Cả hai video đã ra lại, QA đạt. Thời gian:
- tiêu đề 0:55 (3 lượt gọi model: viết bằng opus, đọc lạnh và xếp hạng bằng haiku);
- SEO 1:14;
- ra lại video: tập 1 4:15, tập 2 5:06.

**Lần chạy đầu bị hủy**
- Dữ kiện móc do model viết dài cả câu. Code so theo tỉ lệ từ, nên mọi ứng viên trượt đọc lạnh.
- Đã sửa: mỗi ý ≤ 10 chữ (`title.yaml → cold.fact_words`), code kiểm. Sau đó chạy lại.

**Nhận xét để chủ kênh xem**
- Không ứng viên nào đúng ý "ai". Người lạ chỉ đọc ra được "tôi", trong khi đáp án là "nhân viên nam", vì không tiêu đề nào nói rõ vai.
- Đề xuất (chưa làm): thêm luật viết ứng viên "nêu vai trong tiêu đề", hoặc chấp nhận "tôi" là đúng ý "ai" khi truyện kể ngôi thứ nhất.
