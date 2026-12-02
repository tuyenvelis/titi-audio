# Báo cáo chạy trọn quy trình (bài tập Số 0) — p001-bilibili-bv1xh15z7e56

Ngày 02/12/2026. Chế độ `--practice`: máy tự duyệt, cổng vẫn chặn.

**Video nằm trên máy, không commit:**
- `D:\TI TI AUDIO\titi-audio\stories\p001-bilibili-bv1xh15z7e56\final.mp4` (40:17, 103 MB)
- Shorts: `stories\p001-bilibili-bv1xh15z7e56\shorts\short_1.mp4`, `short_2.mp4`
- Giọng: `stories\p001-bilibili-bv1xh15z7e56\audio\p001_giong.mp3`
- Thumbnail: `stories\p001-bilibili-bv1xh15z7e56\upload\thumbnail.png`

## 1. Truyện và lý do chọn

Truyện được chọn là **BV1xh15z7E56**, 【完结文】古言/大女主：授人以鱼不如授人以渔！. Đây là truyện có điểm cao nhất trong số chưa dùng
của lần discover 02/12 lúc 14:24 (`discover_2026-12-02_1424.md`):
- Bảng TRUYỆN có 6 truyện; truyện này đứng hạng 1 với 102.2 điểm.
- Tuổi 76 giờ, tốc độ 115 view/giờ, gấp 15.3 lần nhóm tuổi và 3.8 lần mức thường của kênh.
- Truyện đã kết; dài 32 phút.

Hai truyện kế tiếp là BV1K91SzJEEw (101.6 điểm) và BV1UX1QzoEtk (99.9 điểm).

Có một rủi ro đã biết từ trước: điểm Việt hóa chỉ 2, vì truyện gắn chặt với bối cảnh cổ đại Trung Hoa. Bản chuyển thể đưa truyện sang
Việt Nam hiện đại, thể loại Hào môn (Tây Hồ).

## 2. Thời gian và lượt gọi model theo bước

| Bước | Thời gian | Lượt gọi |
|---|---|---|
| ingest | — | 0 |
| G0 thực thể | 40 s | 1 opus |
| G0 làm sạch | 903 s | 6 sonnet (1 lượt chạy lại vì đổi số không khai) |
| G0 Việt hóa | 256 s | 2 opus (gồm 1 lượt chạy lại sau sửa luật họ) |
| G2 dịch (6 lượt) | 595 s | 6 opus |
| G2 kiểm | 196 s | 6 sonnet |
| G2 sửa | 104 s | 7 opus |
| đọc toàn truyện + sửa | 162 s | 4 opus |
| mở đầu / câu treo / Shorts | 54 s | 2 opus |
| SEO nháp | 25 s | 2 sonnet |
| tiêu đề (lần cuối) | 53 s | 3 (1 opus viết, 1 haiku đọc lạnh, 1 haiku xếp hạng) |
| SEO kiểm + sửa (lần cuối) | ~33 s | 3 sonnet |
| giọng | 831 s | 0 (700 câu, VieNeu chạy trên máy) |
| âm thanh | 115 s | 0 |
| hình | 244 s | 0 |
| Shorts | 26 s | 0 |
| thumbnail | 28 s | 2 (đọc thử ảnh) |
| QA | 34 s | 0 |

- **Tổng lượt gọi model, kể cả các lần chạy lại tiêu đề/SEO:** 55 lượt, 2,624 s (`adapt/calls.jsonl`).
- **Riêng chuyển thể:** 36 lượt, 2,336 s.

## 3. Kịch bản

- File: `script.txt`, 767 dòng.
- Cổng G2 **ĐẠT**, mã băm ae0ed163e431. Báo cáo ở `adapt/report.md`, chi tiết kỹ thuật ở `adapt/review_tech.md`.
- Bảng Việt hóa: `adapt/localization.md`. Gia phả: `family.md`.

Cảnh báo G2 (không chặn):
- Tỉ lệ âm tiết so với chữ Hán là 0.87–0.88.
- Lời thoại chiếm 31%, trong khi nguồn có 223/636 câu thoại.
- Có những đoạn dẫn dài liền nhau.
- S2: thiếu vài con số tiền của nguồn (52, 520, 620, 1200).
- Mức `NL:VỪA` kéo dài 8:28.

## 4. Tiêu đề và gói A/B

**Chỉ có 1 gói, không đủ 3.** Gói 1, hướng `cau_hoi_dao_nguoc`:

> Nữ Cường: Thiếu Gia Đòi Cứu Không Công? Cho Cá Sao Bằng Dạy Câu Cá | Ti Ti Audio Số 0

Cả 5 ứng viên đều qua lọc code. Đọc lạnh thì chỉ ứng viên trên đạt 2/2; 4 ứng viên còn lại chỉ 1/2. Không còn ứng viên đạt nào để
thay, nên hai hướng `su_viec` và `cam_xuc` bị trống và có ghi cảnh báo.

Lý do trượt (`hooks.json → candidates[].cold`):
- **c2, c3, c4** trượt ý "ai". Người đọc lạnh đáp "nữ thần y và hào môn", không ra vai đối diện là thiếu gia. Đây là trượt đúng.
- **c1** trượt ý "chuyện gì" dù câu đáp sát nghĩa: "thần y dạy thiếu gia câu cá thay vì cho cá". Lý do là code so khớp liền cụm:
  "dạy … câu cá" có chữ chen giữa nên không khớp cụm "dạy câu cá". Đây là cùng độ nghiêm khớp cụm mà anh đã chốt, nên tôi không
  đổi.

| # | Hướng | Ứng viên | Lọc | Đọc lạnh |
|---|---|---|---|---|
| 1 | su_viec | Nữ Cường: Cho Cá Không Bằng Dạy Câu Cá, Thần Y Chẳng Nể Thiếu Gia | qua | 1/2 |
| 2 | su_viec | Nữ Cường Thần Y Giữa Hào Môn: Cho Cá Không Bằng Cho Cần Câu | qua | 1/2 |
| 3 | su_viec | Nữ Cường Thần Y Đặt Luật Với Hào Môn: Cho Cá Không Bằng Cho Cần Câu | qua | 1/2 |
| 4 | cam_xuc | Nữ Cường Lòng Cứng Như Đá: Cho Cá Không Bằng Dạy Câu Cá Ở Chốn Hào Môn | qua | 1/2 |
| 5 | cau_hoi_dao_nguoc | Nữ Cường: Thiếu Gia Đòi Cứu Không Công? Cho Cá Sao Bằng Dạy Câu Cá | qua | **2/2** |

**Thumbnail gói 1** (linh vật đắc thắng, chữ 72 px, 4 dòng):
- Ảnh 320×180 đọc đúng 100%.
- Ảnh 168×94 lần đầu đọc đúng 100%, hai lần đọc lại chỉ 87% ("ĐÒI CỨU" bị đọc thành "ĐÌNH"). Ảnh không đổi; người đọc là model
  nhìn nên kết quả dao động. Chữ ở cỡ nhỏ nhất đang sát ngưỡng đọc được.

**Giới hạn cần anh biết:**
- Tiêu đề thắng của đối thủ dài 76–100 ký tự.
- Luật "chữ trên thumbnail = trọn câu móc" cùng cỡ chữ sàn 72 px làm khối chữ chỉ chứa khoảng 71 ký tự. Vì vậy phần móc của ta bị
  giới hạn ở 48–71 ký tự.

## 5. REVIEW.md và QA

- `REVIEW.md`: kỹ thuật ĐẠT (0 lỗi, 1 cảnh báo); nội dung ĐẠT (verdict G2, mã băm khớp), có 20 mục cần người xem.
- `qa_final.json`: âm lượng −14.0 LUFS, đỉnh −1.7 dBTP; thời lượng final, mix và video khớp nhau (2,417 s); vùng an toàn 0 lỗi.
  Cảnh báo duy nhất: 5 câu giọng nghi đọc sai.
- SEO: dòng 1 và tóm tắt đã được tự sửa cho khớp kịch bản. Tóm tắt vẫn chưa có từ khóa phụ (cảnh báo).

## 6. Câu giọng nghi lỗi (nghe đúng mốc)

| Mốc | CER | Câu |
|---|---|---|
| 5:37 | 0.167 | Nói láo! |
| 29:55 | 0.133 | Cái hại gì thế cháu? |
| 30:49 | 0.184 | Á á á! Bỏng chết tôi rồi! Bỏng chết tôi rồi! |
| 31:29 | 1.0 | Á á á á! |
| 39:33 | 0.286 | Giết sạch! |

## 7. Lỗi luật đã sửa trong lần chạy này (luật chung + test, không sửa tay nội dung)

| Commit | Sửa gì |
|---|---|
| 292328c | G0: con theo họ bố, vợ khác họ chồng; anh chị em cùng tuổi khai `birth_order` → thứ |
| 9434122 | Lint: câu kết cố định không tính câu dài; nhận nhãn bài tập; gọi bằng vai ("bà chủ tịch") là nhắc tới người đó. Tiêu đề: đo vị trí theo chữ thể loại của nguồn; "thần y" không phải cách gọi cổ "y" |
| 3bf52b5 | Mọi gói A/B phải vừa khối chữ thumbnail; khoảng độ dài móc thu theo sức chứa khối chữ; bước thumbnail trượt khi có gói không dựng được ảnh |
| 76e1a54 | Ứng viên phải có từ khóa của gói thể loại; chữ thể loại của nguồn không thay được. Lượt viết tự kiểm để model sửa ngay trong lượt |
| 56da6bc | Bước thumbnail xóa `goi_k` của tiêu đề cũ |

Lỗi 3bf52b5 làm lộ một vấn đề nghiêm trọng hơn ở lần chạy trước: gói 1 và 2 dài 75–81 ký tự nên không có thumbnail, vậy mà bước
thumbnail vẫn báo ✔ và QA/duyệt 2 vẫn qua.

## 8. Đề xuất (chờ anh duyệt, chưa làm)

- **Đọc lạnh trượt nhiều nên thiếu gói A/B:** khi đọc lạnh còn dưới 3 ứng viên đạt, cho một lượt viết thêm. Lượt này chỉ viết lại
  ứng viên của các hướng còn trống, có kèm lý do trượt, rồi qua lọc và đọc lạnh lại. Thêm 2 lượt gọi (opus + haiku).
- **Tiêu đề dài như đối thủ:** cho phép chữ trên thumbnail là phần đầu của câu móc (thay vì trọn câu), hoặc hạ cỡ sàn. Việc này đổi
  luật anh đã chốt nên cần anh quyết.
