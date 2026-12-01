# Báo cáo chuyển thể — 004-tap1-lanh (BÀI TẬP)

## Cần anh quyết

- [cần_xác_nhận] 唐宇宁: cần xác nhận giới tính
- [tách_tập] ước 96.7 phút > 75 — đề xuất 2 tập: tập 1: cảnh 1–8 (~46.0 phút); tập 2: cảnh 9–15 (~50.7 phút)

Chi tiết kỹ thuật (30 dòng: câu gỡ băng chưa chắc, người nói phụ, thuật ngữ, cơ chế chưa tra đủ…): adapt/review_tech.md

- Cổng: **G2 · ĐẠT** · mã băm script d252210ef47a
- Phạm vi: câu nguồn tới 493 (một phần)
- Nguồn 7511 ký tự Hán → 7536 âm tiết (tỉ lệ 1.00, ~33 phút ở 230 âm tiết/phút)
- Mở đầu 0 câu · 3 điểm quảng cáo · câu treo 3 · Shorts [[265, 279], [377, 392]]
- Gói thể loại: Trọng sinh

## Lượt gọi model và thời gian

- Tổng: **38 lượt**, 2506 giây gọi model

- G0.clean: 17 lượt, 1736 s
- G0.entities: 1 lượt, 43 s
- G0.localize: 1 lượt, 114 s
- check: 5 lượt, 113 s
- fix: 5 lượt, 48 s
- open: 1 lượt, 17 s
- review: 1 lượt, 61 s
- review.fix: 1 lượt, 24 s
- seo: 1 lượt, 10 s
- write: 5 lượt, 342 s

Thời gian đồng hồ từng bước (lần chạy gần nhất):

- 1 làm sạch + chia cảnh: 610 s
- 2 bảng Việt hóa: 114 s
- 3–5 dịch + kiểm + sửa theo lượt: 404 s
- 6 đọc toàn truyện + sửa: 86 s
- 7 mở đầu + câu treo + Shorts: 17 s
- cổng (kiểm code cuối): 1 s
- seo_draft: 10 s

## Lượt dịch

| lượt | câu nguồn | cảnh | Hán | âm tiết | phủ | lỗi code trước → sau | lỗi model | sửa câu |
|---|---|---|---|---|---|---|---|---|
| 1 | 1–132 | 1,2 | 1658 | 1618 | 100% | 3 → 0 | 0 | 3 |
| 2 | 133–253 | 3,4 | 1773 | 1658 | 100% | 1 → 0 | 0 | 1 |
| 3 | 254–344 | 5,6 | 1508 | 1527 | 100% | 3 → 0 | 1 | 4 |
| 4 | 345–427 | 7 | 1439 | 1463 | 100% | 0 → 0 | 4 | 4 |
| 5 | 428–493 | 8 | 1133 | 1156 | 100% | 2 → 0 | 2 | 4 |

Đọc toàn truyện: 9 lỗi, đã sửa 9

## Lỗi còn lại theo mức

- **S4**: lint:câu_dài 27, lint:dẫn_dài 1, lint:kết 1, lint:sfx_dày 9, lint:short 3, lint:sáo_ngữ 3, lint:tỉ_lệ_thoại 1

### Chặn + S1 (vị trí)


### S2 (cảnh báo)


## Bảng xưng hô

- Giang gọi Tú "em", xưng "chị"
- Tú gọi Giang "chị", xưng "em"
- Tùng gọi Tú "anh", xưng "tôi"
- Tú gọi Tùng "anh", xưng "tôi"
- Ly gọi Tú "em", xưng "chị"
- Tú gọi Ly "chị", xưng "em"
- Lộc gọi Tú "em", xưng "anh"
- Tú gọi Lộc "anh", xưng "em"
- Tú gọi Thảo "em", xưng "anh"
- Thảo gọi Tú "anh", xưng "em"
- Bình gọi Tú "cháu", xưng "chú"
- Tú gọi Bình "chú", xưng "cháu"
- Tú gọi Khánh "em", xưng "anh"
- Khánh gọi Tú "anh", xưng "em"
- Giang gọi Khánh "em", xưng "chị"
- Khánh gọi Giang "chị", xưng "em"
- Tùng gọi Khánh "em", xưng "anh"
- Khánh gọi Tùng "anh", xưng "em"
- Bình gọi Lộc "em", xưng "anh"
- Lộc gọi Bình "anh", xưng "em"
- Tùng gọi Giang "em", xưng "anh"
- Giang gọi Tùng "anh", xưng "em"
- Tú gọi Bảo "anh", xưng "tôi"
- Bảo gọi Tú "em", xưng "tôi"

## Gia phả

# Cây gia phả

Vùng xưng hô: **nam** · gọi bố mẹ: **ba/má** · góc nhìn kể: **ngôi thứ nhất: Tú**

```
Nguyễn Quốc Bình [Bình] (nam, 48t)

Võ Mạnh Lộc [Lộc] (nam, 40t)

Nguyễn Phương Ly [Ly] (nữ, 35t)

Vũ Phương Giang [Giang] (nữ, 33t)

Phạm Quốc Tùng [Tùng] (nam, 30t)

Lê Quốc Bảo [Bảo] (nam, 30t)

Võ Đức Tú [Tú] (nam, 29t)

Vũ Đức Khánh [Khánh] (nam, 27t)

Phạm Thị Thảo [Thảo] (nữ, 25t)
```

## Bảng xưng hô (code tính từ cây — R2/lint/R3 dùng đúng bảng này)

| X | Y | Y là … của X | X gọi Y | X xưng | Y gọi X | Bên |
|---|---|---|---|---|---|---|

## Xưng hô ngoài gia đình (family.ties — code tính theo tuổi + quan hệ; lint chặn khi lệch)

- Giang ↔ Tú (cấp_trên): Giang gọi Tú "em", xưng "chị"; Tú gọi Giang "chị", xưng "em"; lời dẫn (ngôi thứ nhất, Tú) nhắc Giang: tên "Giang" hoặc "chị ấy"
- Giang ↔ Tùng (người_yêu): Giang gọi Tùng "anh", xưng "em"; Tùng gọi Giang "em", xưng "anh"
- Giang ↔ Khánh (cấp_trên): Giang gọi Khánh "em", xưng "chị"; Khánh gọi Giang "chị", xưng "em"
- Tú ↔ Tùng (đồng_nghiệp, đối_đầu): Tú gọi Tùng "anh", xưng "tôi"; Tùng gọi Tú "anh", xưng "tôi"; lời dẫn (ngôi thứ nhất, Tú) nhắc Tùng: tên "Tùng" hoặc "anh ấy"/"hắn"/"gã"
- Tú ↔ Khánh (đồng_nghiệp, thân): Tú gọi Khánh "em", xưng "anh"; Khánh gọi Tú "anh", xưng "em"; lời dẫn (ngôi thứ nhất, Tú) nhắc Khánh: tên "Khánh" hoặc "cậu ấy"/"em ấy"/"nó"
- Tú ↔ Lộc (đồng_nghiệp): Tú gọi Lộc "anh", xưng "em"; Lộc gọi Tú "em", xưng "anh"; lời dẫn (ngôi thứ nhất, Tú) nhắc Lộc: tên "Lộc" hoặc "anh ấy"
- Tú ↔ Ly (đồng_nghiệp): Tú gọi Ly "chị", xưng "em"; Ly gọi Tú "em", xưng "chị"; lời dẫn (ngôi thứ nhất, Tú) nhắc Ly: tên "Ly" hoặc "chị ấy"
- Tú ↔ Bảo (lạ): Tú gọi Bảo "anh", xưng "tôi"; Bảo gọi Tú "em", xưng "tôi"; lời dẫn (ngôi thứ nhất, Tú) nhắc Bảo: tên "Bảo" hoặc "anh ấy"
- Tú ↔ Thảo (cấp_trên): Tú gọi Thảo "em", xưng "anh"; Thảo gọi Tú "anh", xưng "em"; lời dẫn (ngôi thứ nhất, Tú) nhắc Thảo: tên "Thảo" hoặc "cô ấy"/"em ấy"/"nó"
- Tú ↔ Bình (cấp_dưới): Tú gọi Bình "chú", xưng "cháu"; Bình gọi Tú "cháu", xưng "chú"; lời dẫn (ngôi thứ nhất, Tú) nhắc Bình: tên "Bình" hoặc "chú ấy"
- Tùng ↔ Khánh (cấp_trên): Tùng gọi Khánh "em", xưng "anh"; Khánh gọi Tùng "anh", xưng "em"
- Lộc ↔ Bình (cấp_dưới): Lộc gọi Bình "anh", xưng "em"; Bình gọi Lộc "em", xưng "anh"

## Kiểm cây

- Đạt

