# Báo cáo chuyển thể — 002-rut-gon (BÀI TẬP)

## Cần anh quyết

- [cần_xác_nhận] 唐宇宁: cần xác nhận giới tính
- [tách_tập] ước 96.6 phút > 75 — đề xuất 2 tập: tập 1: cảnh 1–7 (~45.0 phút); tập 2: cảnh 8–14 (~51.6 phút)

Chi tiết kỹ thuật (31 dòng: câu gỡ băng chưa chắc, người nói phụ, thuật ngữ, cơ chế chưa tra đủ…): adapt/review_tech.md

- Cổng: **G2 · ĐẠT** · mã băm script 295f35b27ea5
- Phạm vi: câu nguồn tới 468 (một phần)
- Nguồn 7506 ký tự Hán → 7484 âm tiết (tỉ lệ 1.00, ~33 phút ở 230 âm tiết/phút)
- Mở đầu 0 câu · 2 điểm quảng cáo · câu treo 2 · Shorts [[241, 258], [359, 373]]
- Gói thể loại: Trọng sinh

## Lượt gọi model và thời gian

- Tổng: **70 lượt**, 2232 giây gọi model

- check: 15 lượt, 411 s
- fix: 21 lượt, 278 s
- open: 6 lượt, 124 s
- review: 6 lượt, 394 s
- review.fix: 6 lượt, 123 s
- seo: 6 lượt, 132 s
- write: 10 lượt, 771 s

Thời gian đồng hồ từng bước (lần chạy gần nhất):

- seo_draft: 25 s
- 1 làm sạch + chia cảnh: 0 s
- 2 bảng Việt hóa: 0 s
- 3–5 dịch + kiểm + sửa theo lượt: 17 s
- 6 đọc toàn truyện + sửa: 88 s
- 7 mở đầu + câu treo + Shorts: 16 s
- cổng (kiểm code cuối): 1 s
- seo_draft: 21 s

## Lượt dịch

| lượt | câu nguồn | cảnh | Hán | âm tiết | phủ | lỗi code trước → sau | lỗi model | sửa câu |
|---|---|---|---|---|---|---|---|---|
| 1 | 1–112 | 1,2 | 1658 | 1631 | 100% | 2 → 0 | 0 | 2 |
| 2 | 113–184 | 3 | 1144 | 1097 | 100% | 1 → 0 | 0 | 1 |
| 3 | 185–317 | 4,5 | 2132 | 2135 | 100% | 4 → 0 | 4 | 8 |
| 4 | 318–401 | 6 | 1439 | 1378 | 100% | 0 → 0 | 2 | 2 |
| 5 | 402–468 | 7 | 1133 | 1182 | 100% | 11 → 0 | 1 | 10 |

Đọc toàn truyện: 7 lỗi, đã sửa 7

## Lỗi còn lại theo mức

- **S3**: kiểm:thiếu_ý 1
- **S4**: lint:câu_dài 24, lint:dẫn_dài 1, lint:kết 1, lint:năng_lượng 1, lint:sfx_dày 8, lint:short 2, lint:sáo_ngữ 4, lint:tỉ_lệ_thoại 1

### Chặn + S1 (vị trí)


### S2 (cảnh báo)


## Bảng xưng hô

- Hạnh gọi Khoa "em", xưng "tôi"
- Khoa gọi Hạnh "chị", xưng "tôi"
- Thịnh gọi Khoa "anh", xưng "tôi"
- Khoa gọi Thịnh "anh", xưng "tôi"
- Khoa gọi Phát "em", xưng "anh"
- Phát gọi Khoa "anh", xưng "em"
- Phước gọi Khoa "em", xưng "tôi"
- Khoa gọi Phước "anh", xưng "tôi"
- Khoa gọi Minh_Châu "em", xưng "anh"
- Minh_Châu gọi Khoa "anh", xưng "em"
- Uyên gọi Khoa "em", xưng "tôi"
- Khoa gọi Uyên "chị", xưng "tôi"
- ông_Hưng gọi Khoa "cháu", xưng "chú"
- Khoa gọi ông_Hưng "chú", xưng "cháu"
- Hạnh gọi Thịnh "em", xưng "chị"
- Thịnh gọi Hạnh "chị", xưng "em"
- ông_Hưng gọi Phước "em", xưng "anh"
- Phước gọi ông_Hưng "anh", xưng "em"
- Khoa gọi Tú "anh", xưng "tôi"
- Tú gọi Khoa "em", xưng "tôi"

## Gia phả

# Cây gia phả

Vùng xưng hô: **nam** · gọi bố mẹ: **ba/má** · góc nhìn kể: **ngôi thứ nhất: Khoa**

```
Nguyễn Văn Hưng [ông_Hưng] (nam, 50t)

Dương Văn Phước [Phước] (nam, 40t)

Trần Thu Hạnh [Hạnh] (nữ, 33t)

Trần Quốc Tú [Tú] (nam, 32t)

Văn Thu Uyên [Uyên] (nữ, 31t)

Võ Văn Thịnh [Thịnh] (nam, 30t)

Cao Hoàng Khoa [Khoa] (nam, 29t)

Nguyễn Tuấn Phát [Phát] (nam, 27t)

Vũ Minh Châu [Minh_Châu] (nữ, 25t)
```

## Bảng xưng hô (code tính từ cây — R2/lint/R3 dùng đúng bảng này)

| X | Y | Y là … của X | X gọi Y | X xưng | Y gọi X | Bên |
|---|---|---|---|---|---|---|

## Xưng hô ngoài gia đình (family.ties — code tính theo tuổi + quan hệ; lint chặn khi lệch)

- Hạnh ↔ Khoa (cấp_trên, đối_đầu): Hạnh gọi Khoa "em", xưng "tôi"; Khoa gọi Hạnh "chị", xưng "tôi"; lời dẫn (ngôi thứ nhất, Khoa) nhắc Hạnh: tên "Hạnh" hoặc "chị ấy"
- Hạnh ↔ Thịnh (cấp_trên): Hạnh gọi Thịnh "em", xưng "chị"; Thịnh gọi Hạnh "chị", xưng "em"
- Khoa ↔ Thịnh (đồng_nghiệp, đối_đầu): Khoa gọi Thịnh "anh", xưng "tôi"; Thịnh gọi Khoa "anh", xưng "tôi"; lời dẫn (ngôi thứ nhất, Khoa) nhắc Thịnh: tên "Thịnh" hoặc "anh ấy"/"hắn"/"gã"
- Khoa ↔ Phát (đồng_nghiệp, thân): Khoa gọi Phát "em", xưng "anh"; Phát gọi Khoa "anh", xưng "em"; lời dẫn (ngôi thứ nhất, Khoa) nhắc Phát: tên "Phát" hoặc "cậu ấy"/"em ấy"/"nó"
- Khoa ↔ Phước (đồng_nghiệp, đối_đầu): Khoa gọi Phước "anh", xưng "tôi"; Phước gọi Khoa "em", xưng "tôi"; lời dẫn (ngôi thứ nhất, Khoa) nhắc Phước: tên "Phước" hoặc "anh ấy"/"hắn"/"gã"
- Khoa ↔ Uyên (đồng_nghiệp, đối_đầu): Khoa gọi Uyên "chị", xưng "tôi"; Uyên gọi Khoa "em", xưng "tôi"; lời dẫn (ngôi thứ nhất, Khoa) nhắc Uyên: tên "Uyên" hoặc "chị ấy"
- Khoa ↔ Tú (lạ, đối_đầu): Khoa gọi Tú "anh", xưng "tôi"; Tú gọi Khoa "em", xưng "tôi"; lời dẫn (ngôi thứ nhất, Khoa) nhắc Tú: tên "Tú" hoặc "anh ấy"/"hắn"/"gã"
- Khoa ↔ Minh_Châu (cấp_trên): Khoa gọi Minh_Châu "em", xưng "anh"; Minh_Châu gọi Khoa "anh", xưng "em"; lời dẫn (ngôi thứ nhất, Khoa) nhắc Minh_Châu: tên "Châu" hoặc "cô ấy"/"em ấy"/"nó"
- Khoa ↔ ông_Hưng (cấp_dưới): Khoa gọi ông_Hưng "chú", xưng "cháu"; ông_Hưng gọi Khoa "cháu", xưng "chú"; lời dẫn (ngôi thứ nhất, Khoa) nhắc ông_Hưng: tên "Hưng" hoặc "chú ấy"
- Phước ↔ ông_Hưng (cấp_dưới): Phước gọi ông_Hưng "anh", xưng "em"; ông_Hưng gọi Phước "em", xưng "anh"

## Kiểm cây

- Đạt

