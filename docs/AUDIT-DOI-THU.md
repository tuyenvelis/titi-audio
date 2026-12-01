# Audit đối thủ — ngách truyện audio YouTube Việt Nam

Kết luận từ đợt audit kênh đối thủ, đã áp vào repo (`config/channel.yaml`, `prompts/adapt_seo.md` (trước là r3_qa.md), `titi/seo.py`, `docs/RULES.md`).
Mục nào chưa có số đo cụ thể ghi rõ "chưa đo" — bổ sung khi có số liệu, không đoán.

## 1. Chuẩn đặt tên / đánh số của ngách
- Kênh trong ngách đánh số truyện ở **cuối tiêu đề** dạng `| <Tên kênh> Số N` → người xem tìm lại được đúng truyện.
- Ti Ti Audio theo chuẩn này: `label_format: "| Ti Ti Audio Số {n}"`, Shorts `"{hook} | Ti Ti Audio Số {n}"`.
- Câu nhãn cuối truyện: "Đây là Ti Ti Audio, truyện số <số đọc bằng chữ>." (lint kiểm có "Ti Ti Audio" và "truyện số").
- Tag bắt lỗi gõ nhãn: `ti ti audio số N`, `ti ti audio so N`, `titi audio so N`, `titi audio số N`, `ti ti audio N`…
- Giữ cách viết hoa hiện có: viết hoa chữ đầu mỗi từ, không viết hoa toàn bộ (`seo.check_title`).

## 2. Công thức tiêu đề
- Phần móc nằm trong ~45 ký tự đầu (mobile cắt phần sau), dùng **từ khóa search intent** (mục 6).
- Dạng thắng nhất: **ngôi thứ nhất, xung đột → phản đòn** — "Mẹ Chồng …, Tôi …".
- (Đã thay, audit mục 20) Tiêu đề = câu móc dịch từ tiêu đề nguồn + nhãn kênh; seo_draft ghi `keyword` = từ khóa nhắm tới.
- Mô tả: dòng 1 = móc + từ khóa chính (không lặp nguyên văn tiêu đề), 2–3 câu tóm tắt cho người đọc, không câu hướng dẫn
  kiểu "tìm số truyện"/"kênh này sẽ…".

## 3. Hai tệp khán giả
| Tệp | Họ tìm gì | Hệ quả cho Ti Ti Audio |
|---|---|---|
| Remake truyện Trung (hào môn, tổng tài, thế gia, nghìn tỷ, giả nghèo, sủng vợ) | cốt truyện "sảng văn", vả mặt, phản đòn | đây là nguồn chính (Bilibili) — giữ mạch, đổi chất liệu |
| Kể chuyện đêm khuya (gia đình, mẹ chồng nàng dâu, nhân quả) | giọng kể đều, nghe để ngủ/làm việc, bài học | tiêu đề/hashtag "đêm khuya", "trọn bộ", "full"; đoạn kết có bài học ngắn |

## 4. Khoảng trống: drama Việt hóa 100%
- Đối thủ remake truyện Trung thường còn lộ chất Trung (tên, xưng hô, bối cảnh, tiền tệ, phong tục).
- Ti Ti Audio chiếm khoảng trống **drama hào môn/gia đình Việt hóa 100%**: tên theo thế hệ, bối cảnh Việt, tiền đồng, phong tục
  (đám giỗ, mâm cỗ, cưới hỏi), xưng hô đúng vai — (remake cũ R1/R3 đã bỏ; nay Việt hóa theo bảng ở G0).

## 5. Nhịp đăng của đối thủ
- Kênh dẫn đầu ngách đăng **1+ video/ngày**.
- Mục tiêu sản xuất của pipeline để theo kịp: xem số đo thời gian ở `docs/PIPELINE.md` (máy RTX 2060: dựng hình ~1 s/1 s video).
- Số video/ngày cụ thể từng kênh, khung giờ đăng: *chưa đo* — bổ sung.

## 6. Từ khóa search intent
Từ khóa người Việt thật sự gõ tìm, dùng cho phần móc tiêu đề, `keyword` của phương án tiêu đề, tag và hashtag:

`full` · `trọn bộ` · `đêm khuya` · `mẹ chồng độc ác` · `con dâu phản công` · `giả nghèo` · `sủng vợ` · `gia đấu` · `thế gia` ·
`nghìn tỷ` · `báo thù` · `nhân quả`

- Lượng tìm kiếm / độ cạnh tranh từng từ khóa: *chưa ghi số trong repo* — khi có, thêm bảng ở đây; `titi discover` (YouTube VN)
  sẽ đo số kênh và trung vị lượt xem theo từ khóa.

## Hashtag và tag
- Hashtag: `#TiTiAudio #TruyenAudio` luôn đứng đầu + 1–3 theo motif (`#TruyenHaoMon`, `#MeChongNangDau`, `#TruyenDemKhuya`,
  `#TruyenBaoThu`) — không dấu, ghép từ, viết hoa chữ đầu (`seo.norm_hashtag`, bảng `channel.yaml → hashtags_by_motif`).
- Tag video: biến thể nhãn số + từ khóa search intent của tiêu đề + motif từng truyện + `truyện audio`.
  Bỏ tag cố định "truyện hào môn, truyện gia đình".
