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

## Lần 3 (02/12/2026, 12:12–12:24): diễn đạt lại tiêu đề nguồn, giữ ý gốc là lỗi chặn, vai theo kho, "ai" = quan hệ

Luật mới ở commit de613fd.

**Ý móc của tiêu đề nguồn:**
1. Kiếp trước tôi gánh tội thay người mình thầm thương.
2. Tôi phải ngồi tù vì người ấy.
3. Người ấy lại quay sang cưới cậu ấm hào môn.
4. Trọng sinh, kiếp này tôi chỉ sống cho chính mình.

**Dữ kiện móc** (đáp án đọc lạnh):
- ai: tôi và người mình thầm thương
- chuyện gì: ngồi tù thay, người ấy cưới cậu ấm
- cú lật: sống lại, chỉ sống cho mình

**Năm ứng viên** (cả 5 qua lọc code):

| # | Ứng viên | Ký tự | Giữ ý gốc | Đọc lạnh (ai / chuyện / cú lật) | Hạng mù |
|---|---|---|---|---|---|
| 1 | **Đi Tù Thay Người Thương, Nàng Lấy Cậu Ấm, Kiếp Này Sống Vì Mình** | 63 | đạt | **3/3** (✔ ✔ ✔) | 7/11 |
| 2 | Trọng Sinh, Kiếp Này Không Đi Tù Thay Nàng Để Nàng Lấy Cậu Ấm | 61 | **loại**: thiếu "người mình thầm thương", thiếu "chỉ sống cho mình" | — | — |
| 3 | Trùng Sinh, Tôi Không Đi Tù Thay Người Thương Lấy Cậu Ấm Nữa | 60 | **loại**: thiếu "chỉ sống cho mình"; gộp câu làm sai quan hệ | — | — |
| 4 | Tôi Ngồi Tù Thay Nàng, Nàng Lấy Cậu Ấm, Kiếp Này Sống Vì Mình | 61 | **loại**: "nàng" làm mất quan hệ gốc | — | — |
| 5 | Kiếp Trước Đi Tù Cho Nàng Lấy Cậu Ấm, Kiếp Này Sống Vì Mình | 59 | **loại**: "nàng"; "đi tù cho nàng lấy cậu ấm" sai nghĩa | — | — |

- Người đọc lạnh trả lời c1: ai "tôi và người thương (nàng)"; chuyện "tôi đi tù thay người thương; nàng lấy cậu ấm"; cú lật "kiếp này tôi sống vì bản thân".
- Hạng mù: c1 đứng 7/11. Sáu tiêu đề thắng thật đứng trên, cao nhất là "Cả Lớp Tôi Đều Trọng Sinh".

**Kết quả**

Tiêu đề:
- Tập 1: `Đi Tù Thay Người Thương, Nàng Lấy Cậu Ấm, Kiếp Này Sống Vì Mình | Ti Ti Audio Số 0 · Tập 1` (90 ký tự).
- Tập 2: cùng câu móc, kết thúc bằng `· Tập 2`.

Bản A/B: không có, vì chỉ c1 qua mọi bước.

Chữ thumbnail: "ĐI TÙ THAY NGƯỜI THƯƠNG, NÀNG LẤY CẬU ẤM, KIẾP NÀY SỐNG VÌ MÌNH".
- Cỡ 76 px, có huy hiệu TẬP 1 / TẬP 2.
- Phép thử đọc ở 168×94 đúng 86%. Không có ứng viên đạt nào ngắn hơn, nên đã ghi cảnh báo.

Video hai tập đã ra lại, QA đạt. Thời gian: tiêu đề 1:30 (4 lượt gọi), SEO 0:57, ra lại video tập 1 4:18, tập 2 4:53.

**Cần chủ kênh xem**
- Bước kiểm giữ ý gốc chấm chưa nhất quán. Nó loại c4 và c5 vì dùng "nàng", nhưng lại cho c1 đạt, dù c1 cũng có "Nàng" và dùng "Người Thương" thay cho "người mình thầm thương".
- Phép kiểm do một model chấm, nên kết quả có thể lệch kiểu này giữa các ứng viên.
- Chỉ một ứng viên qua được, nên không có bản A/B, và thumbnail cũng không có bản ngắn hơn để thay.

## Lần 5 (02/12/2026, 12:55–13:13): ý móc có hạng, cụm nhận diện, code chấm (4970028, trần lượt gọi 7b7d46c)

**Ý móc của tiêu đề nguồn**
- **Lõi, ô "chuyện gì":** Kiếp trước ngồi tù thay người mình thầm thương.
  - Nhận diện, nhóm 1: ngồi tù thay / đi tù thay / gánh tội thay / chịu tội thay / nhận tội thay / đổ vỏ thay / ngồi tù vì / đi tù vì.
  - Nhận diện, nhóm 2: người mình thầm thương / người thương / người mình thương …
- **Lõi, ô "cú lật":** Cô ấy lại quay sang cưới cậu ấm hào môn.
  - Nhận diện: cưới cậu ấm / lấy cậu ấm / gả cho cậu ấm / cưới thiếu gia / gả vào hào môn / lấy công tử …
- **Phụ:** Sống lại, kiếp này chỉ sống cho bản thân.
  - Nhận diện: sống cho mình / sống vì mình / sống cho bản thân …
- **Vai đối diện:** người mình thầm thương (người thương / người mình thương / người mình yêu / người trong lòng / người tôi thương).
- **Từ khóa thể loại:** nguồn có ("trọng sinh"); kho cho thấy vị trí có lift cao nhất là "đầu".

**Đáp án đọc lạnh** (code ghép):
- ai: tôi và người mình thầm thương
- chuyện gì: Kiếp trước ngồi tù thay người mình thầm thương
- cú lật: Cô ấy lại quay sang cưới cậu ấm hào môn

**Năm ứng viên** (cả 5 qua lọc code: đủ 2 ý lõi, từ khóa ở đầu, không cách gọi cổ):

| # | Ứng viên | Ký tự | Đọc lạnh (ai / chuyện / cú lật) | Hạng mù |
|---|---|---|---|---|
| 1 | Trọng Sinh, Tôi Ngồi Tù Thay Người Thương, Cô Ấy Cưới Cậu Ấm | 60 | 1/3 (✔ ✘ ✘) | 15/15 |
| 2 | Trùng Sinh, Tôi Đi Tù Thay Người Thương Rồi Cô Ta Cưới Cậu Ấm | 61 | 1/3 (✔ ✘ ✘) | 14/15 |
| 3 | Trọng Sinh, Tôi Không Ngồi Tù Thay Người Thương Cưới Cậu Ấm Nữa | 63 | 1/3 (✔ ✘ ✘) | 13/15 |
| 4 | Trọng Sinh, Đi Tù Thay Người Thương, Cô Ấy Cưới Cậu Ấm Hào Môn | 62 | 1/3 (✔ ✘ ✘) | 12/15 |
| 5 | **Trọng Sinh, Gánh Tội Thay Người Mình Thương Để Cô Ấy Lấy Cậu Ấm** | 63 | 1/3 (✔ ✘ ✘) | **11/15** |

- Không ứng viên nào qua đọc lạnh, nên xếp hạng mù chạy trên cả 5 ứng viên qua lọc, và có ghi cảnh báo.
- Mười tiêu đề thắng thật đứng hạng 1–10, trên cả 5 ứng viên.
- Lý do trượt đọc lạnh: người đọc hiểu đúng toàn bộ câu chuyện, nhưng
  - kể "cô ấy cưới cậu ấm" ở ô "chuyện gì" chứ không ở ô "cú lật";
  - ở ô "chuyện gì" gọi "cô ấy" thay vì "người thương", vì quan hệ này đã nêu ở ý "ai".

  Code chấm theo từng ô và đòi đủ mọi nhóm cụm của ý, nên cả hai ô đều trượt.

**Kết quả**

Tiêu đề (cả 5 ứng viên đều trượt đọc lạnh nên hạng mù quyết định):
- Tập 1: `Trọng Sinh, Gánh Tội Thay Người Mình Thương Để Cô Ấy Lấy Cậu Ấm | Ti Ti Audio Số 0 · Tập 1` (90 ký tự).
- Tập 2: cùng câu móc, kết thúc bằng `· Tập 2`.

Bản A/B: "Trọng Sinh, Đi Tù Thay Người Thương, Cô Ấy Cưới Cậu Ấm Hào Môn".

Chữ thumbnail: "TRỌNG SINH, TÔI NGỒI TÙ THAY NGƯỜI THƯƠNG, CÔ ẤY CƯỚI CẬU ẤM" (74 px).
- Đã lần lượt thử 3 ứng viên dài hơn nhưng đều đọc chưa đúng ở 168×94.
- Bản cuối đọc đúng 92% (tập 1) và 69% (tập 2); đã ghi cảnh báo.

**Lượt gọi và thời gian từng bước**

| Bước | Thời gian | Lượt gọi model |
|---|---|---|
| Tiêu đề tập 1 | 1:06 | 3 (viết opus, đọc lạnh haiku, xếp hạng haiku) |
| Tiêu đề tập 2 | 0:00 | 0 (dùng chung) |
| SEO tập 1 | 0:29 | 3 (kiểm, sửa, kiểm lại) |
| SEO tập 2 | 0:37 | 3 |
| Video tập 1 | 7:53 | hình 3:00, Shorts 0:18, thumbnail 4:09 (thử 4 bản), QA 0:25; giọng và audio dùng cache |
| Video tập 2 | 7:51 | hình 3:30, thumbnail 3:31, QA 0:28 |
| **Tổng** | **17:57** | |

Lượt gọi trong thumbnail (đọc ảnh, chữ đỏ) đi qua `claude -p` riêng nên không ghi vào sổ.

Tổng lượt gọi tích lũy của truyện, chỉ để theo dõi chi phí: 005 là 76, 006 là 47.

## Lần 6 (02/12/2026, 13:41–13:42): đọc lạnh chấm trên toàn bộ câu trả lời (8251247)

- **Đọc lạnh:** cả 5 ứng viên giờ đạt 3/3.
  - Câu trả lời của người đọc giống lần 5, vì lượt gọi model có cache.
  - Kết quả đổi chỉ vì code chấm lại: mỗi ý lõi được tìm trên cả "chuyện gì" + "cú lật", và nhóm cụm vai đối diện không bắt lặp lại.
- **Xếp hạng mù:** giữ nguyên (cache). Mười tiêu đề thắng thật vẫn đứng hạng 1–10; c5 hạng 11, c4 hạng 12, c3 hạng 13, c2 hạng 14, c1 hạng 15.
- **Kết quả:**
  - Tiêu đề không đổi: `Trọng Sinh, Gánh Tội Thay Người Mình Thương Để Cô Ấy Lấy Cậu Ấm | Ti Ti Audio Số 0 · Tập 1` (tập 2: `· Tập 2`).
  - Bản A/B: ứng viên 4.
  - Không còn cảnh báo "không ứng viên nào qua đọc lạnh".
- **Bước làm lại:**
  - Bản chữ đóng băng không đổi, nên SEO, hình, Shorts và thumbnail không phải dựng lại.
  - Chỉ chạy lại QA: tập 1 0:28, tập 2 0:30, cả hai đạt.
  - Không gọi model lần nào (tiêu đề 0,1 giây, toàn bộ lấy từ cache).
- **Chỗ chấm còn lỏng:** ở c3, người đọc ghi "chuyện cưới cậu ấm không rõ", nhưng vẫn được tính là có cụm "cưới cậu ấm". Code so cụm, không hiểu câu phủ định.
