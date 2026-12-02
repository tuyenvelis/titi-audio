# Báo cáo chuyển thể — 006-tap2 (BÀI TẬP)

## Cần anh quyết

- (không có)

Chi tiết kỹ thuật (30 dòng: câu gỡ băng chưa chắc, người nói phụ, thuật ngữ, cơ chế chưa tra đủ…): adapt/review_tech.md

- Cổng: **G2 · ĐẠT** · mã băm script 0412f0b1df1a
- Phạm vi: câu nguồn 494–1036
- Nguồn 8374 ký tự Hán → 8620 âm tiết (tỉ lệ 1.03, ~37 phút ở 230 âm tiết/phút)
- Mở đầu 0 câu · 4 điểm quảng cáo · câu treo 4 · Shorts [[301, 312], [271, 286]]
- Gói thể loại: Trọng sinh

## Lượt gọi model và thời gian

- Tổng: **32 lượt**, 1050 giây gọi model

- check: 5 lượt, 136 s
- fix: 7 lượt, 103 s
- hook.check: 1 lượt, 24 s
- hook.fix: 1 lượt, 38 s
- hook.recheck: 1 lượt, 22 s
- hook.translate: 1 lượt, 34 s
- open: 2 lượt, 46 s
- review: 2 lượt, 124 s
- review.fix: 2 lượt, 51 s
- seo: 2 lượt, 24 s
- seo.check: 1 lượt, 16 s
- seo.fix: 1 lượt, 9 s
- seo.recheck: 1 lượt, 14 s
- write: 5 lượt, 412 s

Thời gian đồng hồ từng bước (lần chạy gần nhất):

- seo_draft: 10 s
- 1 làm sạch + chia cảnh: 0 s
- 2 bảng Việt hóa: 0 s
- 3–5 dịch + kiểm + sửa theo lượt: 5 s
- 6 đọc toàn truyện + sửa: 3 s
- 7 mở đầu + câu treo + Shorts: 0 s
- cổng (kiểm code cuối): 2 s
- seo_draft: 0 s

## Lượt dịch

| lượt | câu nguồn | cảnh | Hán | âm tiết | phủ | lỗi code trước → sau | lỗi model | sửa câu |
|---|---|---|---|---|---|---|---|---|
| 1 | 494–592 | 9 | 1745 | 1816 | 100% | 3 → 0 | 2 | 5 |
| 2 | 593–672 | 10,11 | 1625 | 1607 | 100% | 1 → 0 | 1 | 2 |
| 3 | 673–798 | 12 | 1854 | 1905 | 100% | 6 → 0 | 0 | 6 |
| 4 | 799–955 | 13,14 | 2019 | 2113 | 100% | 17 → 0 | 2 | 17 |
| 5 | 956–1036 | 15 | 1131 | 1069 | 100% | 1 → 0 | 1 | 2 |

Đọc toàn truyện: 9 lỗi, đã sửa 9

## Lỗi còn lại theo mức

- **S4**: lint:câu_dài 29, lint:dẫn_dài 1, lint:kết 1, lint:sfx_dày 2, lint:short 1, lint:sáo_ngữ 3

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

