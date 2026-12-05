# Báo cáo tối ưu sau p004 + p005 (04/12/2026)

p004 chạy theo quy trình CŨ. p005 là truyện đầu tiên chạy quy trình GỘP LƯỢT GỌI (commit 2c4970c, chủ kênh duyệt "Áp cả 4 mục").
Số liệu chi tiết lấy bằng máy ở phần "Số liệu" bên dưới. Phần này là phân tích và đề xuất. Mọi đề xuất CHƯA làm, chờ chủ kênh duyệt.

## 1. Kết quả gộp lượt gọi (phần chuyển thể bước 3–5)

| | lượt gọi | phút gọi | lượt / 100 câu | thời gian đồng hồ bước 3–5 |
|---|---|---|---|---|
| p004 (cũ: faithful + fcheck + ffix + events + sofar ×cảnh + rewrite + scenefix + check + fix) | 113 | 66.7 | 9.0 | 1189 s |
| p005 (mới: faithful kèm sự kiện + ffix + sofar 1 lượt + rewrite + check + fix) | 29 | 27.8 | 3.3 | 554 s |

- Giảm khoảng **63% lượt / 100 câu** ở phần chuyển thể. Không còn lượt `fcheck`, `events` (0 lượt dự phòng), `scenefix`.
  `sofar` từ 18 lượt xuống còn 1.
- Chất lượng: G2 của p005 vẫn bắt và sửa lỗi theo câu như cũ. Lưới an toàn (kiểm nhóm + G2) không đổi.
- Thời gian đồng hồ cả bước `remake`: 24.1 phút (p004) → 12.4 phút (p005, truyện ngắn hơn khoảng 30%).

## 2. Chỗ tốn nhất còn lại

### 2a. G0.clean: 6 lượt, 20.5 phút. Bước đắt nhất của p005, nặng hơn cả dịch chuẩn
- Vào 44k ký tự, **ra 135k ký tự**: model trả JSON đầy đủ cho TỪNG câu (khoảng 150 ký tự/câu, kể cả `fixes` / `flag` rỗng).
  Gần như toàn bộ thời gian là thời gian sinh chữ ra.
- Các khúc chạy NỐI TIẾP, vì ngữ cảnh "TRƯỚC" của khúc sau lấy từ kết quả khúc trước.
- **Đề xuất A**:
  - (1) Đổi định dạng trả về sang chỉ liệt kê câu CÓ thay đổi (id + bản sửa + cờ). Câu không đổi thì code giữ nguyên nguồn.
    Ước tính ra giảm còn khoảng 15–25% → bước này còn khoảng 4–6 phút.
  - (2) Ngữ cảnh "TRƯỚC" lấy từ NGUỒN thô của khúc trước (không chờ kết quả), để các khúc chạy song song.
  - Ước tính tiết kiệm khoảng 15 phút mỗi truyện, số lượt gọi không đổi.

### 2b. G0.localize: 3 lượt ở p005
- Không phải do quy trình, mà do 2 lần chạy lại G0 sau 2 lỗi (e226a1e NameError `is_ancient`; e30848b thiếu cặp cậu ↔ cháu).
  Bình thường là 1 lượt.
- Bài học: lỗi tên chưa định nghĩa lọt qua test, vì nhánh cổ trang của `add_ancient_money` không có test chạy qua.
  **Đề xuất B**: thêm 1 test chạy `run_localize` với truyện cổ trang giả. Đây là test, không phải cơ chế mới.

### 2c. voice: 14 phút cho 880 câu (khoảng 1 giây/câu). visual 4.7 phút, shorts 6.8 phút
- Chạy trên máy (GPU), không tốn lượt gọi. Shorts 408 s ở cả hai truyện. Hai truyện cùng con số nghĩa là gần như cố định
  theo số Shorts, đáng xem lại riêng: render từng Shorts nối tiếp.
- Không đề xuất đổi lúc này.

### 2d. Các lượt phụ đọc lại cả kịch bản (khoảng 50–125k ký tự vào mỗi lượt)
- Gồm `open`, `shorts pick` ×2, `hook.facts` ×2, `seo.check`, `seo.recheck`, `review`: 9 lượt, mỗi lượt mang cả kịch bản.
- **Đề xuất C** (nhỏ): `seo.recheck` chỉ gửi phần mô tả đã sửa + bảng sự thật (không gửi cả kịch bản).
  `shorts pick r#` dùng lại danh sách ứng viên của `shorts pick`.
  Mỗi truyện bớt khoảng 130–200k ký tự vào; thời gian không đáng kể.

## 3. Thumbnail: cổng đọc 168×94 cho kết quả ngẫu nhiên (p005 kẹt ở đây)

- Gói 1 trượt kiểm 168×94 **ba truyện liền** (p003, p004, p005). Câu móc dài 15–17 chữ, xếp 4 dòng cỡ 72–74 px. Ở cỡ 168×94,
  model đọc nhầm dấu thanh: TỈNH→TÌNH, GIẢ→GIÀ, Ở RỂ→Ô RỀ, ĐỔI→ĐỐI, LAU→LẠNH.
- Ngưỡng `check.read_min = 1.0` (đúng 100% từ). Cùng một ảnh gói 2 (tranh minh họa, chỉ khác màu cụm đỏ),
  **lần 1 đọc 100%, lần 2 đọc 83%**. Nghĩa là cổng đang quyết bằng độ ngẫu nhiên của model, không phải độ rõ của chữ.
- Phép thử "chỉ đọc chữ đỏ" cũng dao động. Lần 1, gói 2 bị chấm trượt với lý do sai: chữ đỏ «VỢ THỰC VẬT, … ĐÒI MẸ ĐỔI NGƯỜI
  KHÁC» đúng nghĩa câu móc. Lần 2, autofix bớt còn «VỢ THỰC VẬT,» thì qua.
- Tôi KHÔNG chạy lại để "quay" cho qua cổng. p005 đang dừng ở QA CHƯA ĐẠT vì lỗi này.
- **Đề xuất D** (chọn một, cần chủ kênh duyệt):
  1. Đọc 168×94 hai lần, lấy lần TỐT hơn, hoặc so theo đa số. Thêm 1 lượt gọi haiku/sonnet mỗi gói.
  2. Giữ ngưỡng 100% cho chữ không dấu. Phần dấu thanh cho sai tối đa 1 từ ở cỡ 168×94 (320×180 vẫn phải 100%).
  3. Giới hạn chữ thumbnail khoảng 12 từ, rút từ câu móc (đổi luật "chữ = nguyên câu móc"), hoặc tăng sàn cỡ chữ.
     Đây là đổi luật kênh, ảnh hưởng mọi truyện sau.
  - Tôi nghiêng về (2) + (1): sửa đúng nguyên nhân (đo độ đọc, không đo may rủi), không đổi luật chữ.

### Đã áp 05/12/2026 (chủ kênh: "sửa đi, fix cả luật đi")
- Không xuống dòng giữa cụm tô đỏ (`keep_highlights`). Prompt chia cụm 1–5 chữ, ranh giới cụm là chỗ xuống dòng tự nhiên (3c3847c).
- Nền giấy sau chữ trơn (bỏ kẻ ô và thớ giấy). Đọc 168×94 cho sai dấu ≤ 1 từ, trượt thì đọc lại một lần (2794f95).
- Đọc 168×94 và "chỉ đọc chữ đỏ" chỉ CẢNH BÁO, không chặn. Cụm đỏ đổi sang đỏ sẫm #B0101C (c4b6406).
- Kết quả: p005 qua QA, máy tự duyệt 2 (bài tập) → **luồng đầu tiên chạy thông từ đầu đến cuối**.
- Thực đo sau khi đổi nền và màu: đọc 168×94 vẫn dao động 83–100% trên cùng một ảnh. Chính con số này cho thấy đây là nhiễu của
  người đọc, không phải lỗi của ảnh.
- Chưa làm: bìa Shorts p005 dựng trước khi đổi nền nên vẫn là giấy kẻ ô; chạy lại `titi shorts p5` nếu muốn đồng bộ.

## 4. Các lỗ còn biết (chưa sửa)
- Tên nhân vật chưa theo thời đại (truyện cổ trang vẫn có thể ra tên hiện đại).
- Tranh tô màu chưa theo thời đại (p004 có cái radio trong truyện cổ trang).
- p004: tiêu đề chính là gói 1 nhưng thumbnail chính là ảnh gói 2 (lệch chữ). Cần chủ kênh chọn gói đăng.
- ComfyUI không tự bật: lần chạy p005 đầu, gói 2 rơi về linh vật dự phòng (chỉ cảnh báo).
  **Đề xuất E**: `titi run` kiểm ComfyUI ngay đầu lượt và báo sớm, thay vì phát hiện ở bước thumb.

## 5. Số liệu (sinh tự động)

Ghi chú: lần chạy cuối của p004 không có lượt G0.clean (dùng cache từ lần chạy trước). Bảng "so sánh" cuối tính cả G0 nên p005
thiệt hơn; con số so phần chuyển thể nằm ở mục 1.

Nguồn số liệu: `stories/<id>/adapt/calls.jsonl` (mỗi lượt gọi model thật, cache không tính), `adapt/steps.jsonl`, `run.log`.

### p004 — p004-bilibili-bv1if1kzgeke

- Lần chạy cuối trong calls.jsonl: 149 lượt gọi (cả file 324 lượt, 3 lần chạy).
- Kịch bản: 1256 câu, 80.9 phút audio.

| bước (lượt gọi model) | lượt | phút gọi (cộng dồn) | ký tự vào | ký tự ra | model |
|---|---|---|---|---|---|
| faithful p# | 10 | 20.6 | 174k | 103k | sonnet |
| rewrite s# | 18 | 14.1 | 413k | 111k | opus |
| scenefix s# | 18 | 6.4 | 289k | 21k | opus |
| events g# | 10 | 5.9 | 114k | 40k | haiku |
| fcheck p# | 10 | 5.2 | 288k | 6k | sonnet |
| sofar s# | 18 | 5.0 | 113k | 19k | haiku |
| check g# | 10 | 4.8 | 299k | 5k | sonnet |
| fix g# | 10 | 3.2 | 185k | 11k | opus |
| G#.localize | 1 | 2.9 | 53k | 25k | opus |
| G#.era | 1 | 2.1 | 33k | 17k | opus |
| review r# | 1 | 2.0 | 127k | 3k | opus |
| ffix p# | 9 | 1.5 | 140k | 5k | sonnet |
| shorts match # | 8 | 1.3 | 10k | 0k | haiku |
| shorts cold # | 8 | 1.3 | 22k | 5k | haiku |
| shorts pick | 1 | 0.7 | 126k | 1k | opus |
| shorts pick r# | 1 | 0.6 | 126k | 1k | opus |
| open | 1 | 0.4 | 127k | 1k | opus |
| g#fix r# | 2 | 0.4 | 28k | 1k | opus |
| review.fix | 1 | 0.3 | 18k | 1k | opus |
| seo.check | 1 | 0.3 | 97k | 1k | sonnet |
| hook.write | 1 | 0.3 | 70k | 0k | opus |
| comment | 1 | 0.3 | 5k | 1k | opus |
| hook.facts | 2 | 0.3 | 122k | 0k | sonnet |
| seo | 1 | 0.3 | 9k | 1k | sonnet |
| seo.fix | 1 | 0.2 | 5k | 0k | sonnet |
| seo.recheck | 1 | 0.2 | 97k | 0k | sonnet |
| hook.cold | 1 | 0.2 | 0k | 0k | haiku |
| comment_check | 1 | 0.1 | 2k | 0k | haiku |
| hook.rank | 1 | 0.1 | 1k | 0k | haiku |
| **tổng** | **149** | **81.0** | **3108k** | **392k** | |

Thời gian đồng hồ từng bước (`run.log`, lần chạy cuối):

| bước | giây | phút |
|---|---|---|
| remake | 1446 | 24.1 |
| hook | 54 | 0.9 |
| seo | 0 | 0.0 |
| voice | 1225 | 20.4 |
| thumb | 148 | 2.5 |
| audio | 320 | 5.3 |
| visual | 948 | 15.8 |
| shorts | 408 | 6.8 |
| qa | 60 | 1.0 |

Bước chuyển thể (`adapt/steps.jsonl`, bước chính):

| bước | giây |
|---|---|
| 1 làm sạch + chia cảnh | 0 |
| 2 bảng Việt hóa | 0 |
| 3–5 dịch chuẩn + viết lại theo cảnh + kiểm + sửa | 1189 |
| 6 đọc toàn truyện + sửa | 145 |
| lời bình cuối tập | 25 |
| 7 mở đầu + câu treo + Shorts | 28 |
| cổng (kiểm code cuối + sửa tại chỗ) | 42 |
| seo_draft | 17 |
| cổng G2 (kiểm lại + sửa tại chỗ, không sinh lại) | 39 |

### p005 — p005-bilibili-bv1ux1qzoetk

- Lần chạy cuối trong calls.jsonl: 72 lượt gọi (cả file 72 lượt, 1 lần chạy).
- Kịch bản: 880 câu, 45.6 phút audio.

| bước (lượt gọi model) | lượt | phút gọi (cộng dồn) | ký tự vào | ký tự ra | model |
|---|---|---|---|---|---|
| G#.clean | 6 | 20.5 | 44k | 135k | sonnet |
| faithful p# | 5 | 10.3 | 91k | 70k | sonnet |
| rewrite s# | 8 | 8.2 | 192k | 65k | opus |
| G#.localize | 3 | 5.8 | 95k | 43k | opus |
| fix g# | 5 | 5.0 | 140k | 20k | opus |
| check g# | 5 | 2.4 | 136k | 1k | sonnet |
| shorts match # | 9 | 1.6 | 12k | 1k | haiku |
| review r# | 1 | 1.6 | 73k | 4k | opus |
| ffix p# | 5 | 1.5 | 62k | 6k | sonnet |
| shorts cold # | 7 | 1.2 | 17k | 4k | haiku |
| G#.era | 1 | 1.1 | 17k | 8k | opus |
| shorts pick r# | 1 | 0.8 | 77k | 1k | opus |
| shorts pick | 1 | 0.6 | 77k | 1k | opus |
| hook.write | 1 | 0.5 | 56k | 1k | opus |
| sofar | 1 | 0.4 | 41k | 2k | haiku |
| G#.entities | 1 | 0.4 | 13k | 2k | opus |
| review.fix | 1 | 0.4 | 13k | 1k | opus |
| comment | 1 | 0.4 | 5k | 1k | opus |
| open | 1 | 0.3 | 74k | 1k | opus |
| hook.facts | 2 | 0.3 | 100k | 0k | sonnet |
| seo.check | 1 | 0.3 | 52k | 0k | sonnet |
| seo | 1 | 0.2 | 5k | 1k | sonnet |
| seo.fix | 1 | 0.1 | 3k | 0k | sonnet |
| hook.cold | 1 | 0.1 | 0k | 0k | haiku |
| seo.recheck | 1 | 0.1 | 51k | 0k | sonnet |
| comment_check | 1 | 0.1 | 3k | 0k | haiku |
| hook.rank | 1 | 0.1 | 1k | 0k | haiku |
| **tổng** | **72** | **64.6** | **1462k** | **377k** | |

Thời gian đồng hồ từng bước (`run.log`, lần chạy cuối):

| bước | giây | phút |
|---|---|---|
| remake | 742 | 12.4 |
| hook | 66 | 1.1 |
| seo | 0 | 0.0 |
| voice | 839 | 14.0 |
| audio | 120 | 2.0 |
| visual | 279 | 4.7 |
| shorts | 408 | 6.8 |
| thumb | 58 | 1.0 |
| qa | 36 | 0.6 |

Bước chuyển thể (`adapt/steps.jsonl`, bước chính):

| bước | giây |
|---|---|
| 1 làm sạch + chia cảnh | 0 |
| 2 bảng Việt hóa | 0 |
| 3–5 dịch chuẩn + viết lại theo cảnh + kiểm + sửa | 554 |
| 6 đọc toàn truyện + sửa | 123 |
| lời bình cuối tập | 28 |
| 7 mở đầu + câu treo + Shorts | 21 |
| cổng (kiểm code cuối + sửa tại chỗ) | 2 |
| seo_draft | 14 |

### So sánh

| | lượt gọi | phút gọi | ký tự vào | câu | phút audio | lượt / 100 câu | phút gọi / phút audio |
|---|---|---|---|---|---|---|---|
| p004 | 149 | 81.0 | 3108k | 1256 | 80.9 | 11.9 | 1.00 |
| p005 | 72 | 64.6 | 1462k | 880 | 45.6 | 8.2 | 1.42 |
