# Báo cáo chuyển thể — p001-bilibili-bv1xh15z7e56 (BÀI TẬP)

## Cần anh quyết

- (không có)

Chi tiết kỹ thuật (20 dòng: câu gỡ băng chưa chắc, người nói phụ, thuật ngữ, cơ chế chưa tra đủ…): adapt/review_tech.md

- Cổng: **G2 · ĐẠT** · mã băm script ae0ed163e431
- Phạm vi: câu nguồn 1–636
- Nguồn 11622 ký tự Hán → 10209 âm tiết (tỉ lệ 0.88, ~44 phút ở 230 âm tiết/phút)
- Mở đầu 0 câu · 5 điểm quảng cáo · câu treo 5 · Shorts [[8, 25], [181, 198]]
- Gói thể loại: Hào môn

## Lượt gọi model và thời gian

- Tổng: **36 lượt**, 2336 giây gọi model

- G0.clean: 6 lượt, 903 s
- G0.entities: 1 lượt, 40 s
- G0.localize: 2 lượt, 256 s
- check: 6 lượt, 196 s
- fix: 7 lượt, 104 s
- open: 2 lượt, 54 s
- review: 2 lượt, 114 s
- review.fix: 2 lượt, 48 s
- seo: 2 lượt, 25 s
- write: 6 lượt, 595 s

Thời gian đồng hồ từng bước (lần chạy gần nhất):

- seo_draft: 16 s
- 1 làm sạch + chia cảnh: 0 s
- 2 bảng Việt hóa: 0 s
- 3–5 dịch + kiểm + sửa theo lượt: 21 s
- 6 đọc toàn truyện + sửa: 84 s
- 7 mở đầu + câu treo + Shorts: 24 s
- cổng (kiểm code cuối): 1 s
- seo_draft: 9 s

## Lượt dịch

| lượt | câu nguồn | cảnh | Hán | âm tiết | phủ | lỗi code trước → sau | lỗi model | sửa câu |
|---|---|---|---|---|---|---|---|---|
| 1 | 1–112 | 1 | 2214 | 1815 | 100% | 10 → 0 | 2 | 11 |
| 2 | 113–210 | 2 | 2214 | 1804 | 100% | 2 → 0 | 4 | 6 |
| 3 | 211–337 | 3 | 2206 | 2028 | 100% | 3 → 0 | 8 | 5 |
| 4 | 338–454 | 4 | 2212 | 1807 | 100% | 4 → 0 | 6 | 9 |
| 5 | 455–601 | 5 | 2213 | 1966 | 100% | 0 → 0 | 2 | 2 |
| 6 | 602–636 | 6 | 563 | 620 | 100% | 3 → 0 | 2 | 3 |

Đọc toàn truyện: 10 lỗi, đã sửa 10

## Lỗi còn lại theo mức

- **S2**: kiểm:sai_ý 1, kiểm:thiếu_ý 3
- **S3**: kiểm:thiếu_ý 1, tỉ_lệ 1
- **S4**: lint:câu_dài 24, lint:dẫn_dài 5, lint:năng_lượng 1, lint:short 2, lint:sáo_ngữ 4, lint:tỉ_lệ_thoại 1

### Chặn + S1 (vị trí)


### S2 (cảnh báo)

- kiểm:thiếu_ý — lượt 3 (câu nguồn 211–337) dòng 258: thiếu_ý: Nguồn nêu số tiền thưởng mỗi ngày ở lại (52), bản Việt chỉ nói 'một khoản'.
- kiểm:thiếu_ý — lượt 3 (câu nguồn 211–337) dòng 268: thiếu_ý: Bỏ con số 520 mà Thanh_Hương đưa ra.
- kiểm:thiếu_ý — lượt 3 (câu nguồn 211–337) dòng 270: thiếu_ý: Mất hai con số 620 (đã trả) và thêm 520 (không có đủ).
- kiểm:sai_ý — lượt 3 (câu nguồn 211–337) dòng 301: sai_ý: Nguồn Huyền nói con số 1200 rồi xin hai gói ghi nợ; bản Việt đổi thành 'giá gấp đôi', sai và mất số tiền.

## Bảng xưng hô

- Huyền gọi Thanh_Hương "chị", xưng "em"
- Thanh_Hương gọi Huyền "em", xưng "chị"
- Thảo gọi Thanh_Hương "cháu", xưng "tôi"
- Thanh_Hương gọi Thảo "cô", xưng "tôi"
- Thành gọi Thanh_Hương "cô", xưng "tôi"
- Thanh_Hương gọi Thành "anh", xưng "tôi"
- bà_Huế gọi Thanh_Hương "cháu", xưng "cô"
- Thanh_Hương gọi bà_Huế "cô", xưng "cháu"
- Thảo gọi Hiển "anh", xưng "em"
- Hiển gọi Thảo "em", xưng "anh"
- ông_Quân gọi Hiển "em", xưng "anh"
- Hiển gọi ông_Quân "anh", xưng "em"
- ông_Quân gọi Thanh_Hương "cháu", xưng "tôi"
- Thanh_Hương gọi ông_Quân "chú", xưng "tôi"
- Hiển gọi Thanh_Hương "cháu", xưng "tôi"
- Thanh_Hương gọi Hiển "chú", xưng "tôi"

## Gia phả

# Cây gia phả

Vùng xưng hô: **bac** · gọi bố mẹ: **bố/mẹ** · góc nhìn kể: **ngôi thứ nhất: Thanh_Hương**

```
Phan Văn Quân [ông_Quân] (nam, 53t) ═ Bùi Thị Thảo [Thảo] (nữ, 46t)
├─ Phan Minh Thành [Thành] (nam, 20t, thứ Hai)
└─ Phan Phương Huyền [Huyền] (nữ, 20t, thứ Ba)

Đinh Thị Huế [bà_Huế] (nữ, 52t)

Nguyễn Đức Hiển [Hiển] (nam, 48t)

Trần Thanh Hương [Thanh_Hương] (nữ, 24t)
```

## Bảng xưng hô (code tính từ cây — R2/lint/R3 dùng đúng bảng này)

| X | Y | Y là … của X | X gọi Y | X xưng | Y gọi X | Bên |
|---|---|---|---|---|---|---|
| Thảo | ông_Quân | chồng | anh | em | em |  |
| Thảo | Huyền | con gái | con | mẹ | mẹ | ruột |
| Thảo | Thành | con trai | con | mẹ | mẹ | ruột |
| ông_Quân | Thảo | vợ | em | anh | anh |  |
| ông_Quân | Huyền | con gái | con | bố | bố | ruột |
| ông_Quân | Thành | con trai | con | bố | bố | ruột |
| Huyền | Thảo | mẹ | mẹ | con | con | ruột |
| Huyền | ông_Quân | bố | bố | con | con | ruột |
| Huyền | Thành | anh trai | anh | em | em | ruột |
| Thành | Thảo | mẹ | mẹ | con | con | ruột |
| Thành | ông_Quân | bố | bố | con | con | ruột |
| Thành | Huyền | em gái | em | anh | anh | ruột |

## Xưng hô ngoài gia đình (family.ties — code tính theo tuổi + quan hệ; lint chặn khi lệch)

- Thảo ↔ Thanh_Hương (lạ): Thảo gọi Thanh_Hương "cháu", xưng "tôi"; Thanh_Hương gọi Thảo "cô", xưng "tôi"; lời dẫn (ngôi thứ nhất, Thanh_Hương) nhắc Thảo: tên "Thảo" hoặc "cô ấy"
- Thảo ↔ Hiển (cấp_trên): Thảo gọi Hiển "anh", xưng "em"; Hiển gọi Thảo "em", xưng "anh"
- ông_Quân ↔ Thanh_Hương (lạ): ông_Quân gọi Thanh_Hương "cháu", xưng "tôi"; Thanh_Hương gọi ông_Quân "chú", xưng "tôi"; lời dẫn (ngôi thứ nhất, Thanh_Hương) nhắc ông_Quân: tên "Quân" hoặc "chú ấy"
- ông_Quân ↔ Hiển (cấp_trên): ông_Quân gọi Hiển "em", xưng "anh"; Hiển gọi ông_Quân "anh", xưng "em"
- bà_Huế ↔ Thanh_Hương (cấp_trên, thân): bà_Huế gọi Thanh_Hương "cháu", xưng "cô"; Thanh_Hương gọi bà_Huế "cô", xưng "cháu"; lời dẫn (ngôi thứ nhất, Thanh_Hương) nhắc bà_Huế: tên "Huế" hoặc "cô ấy"
- Thanh_Hương ↔ Hiển (lạ): Thanh_Hương gọi Hiển "chú", xưng "tôi"; Hiển gọi Thanh_Hương "cháu", xưng "tôi"; lời dẫn (ngôi thứ nhất, Thanh_Hương) nhắc Hiển: tên "Hiển" hoặc "chú ấy"
- Thanh_Hương ↔ Huyền (thân): Thanh_Hương gọi Huyền "em", xưng "chị"; Huyền gọi Thanh_Hương "chị", xưng "em"; lời dẫn (ngôi thứ nhất, Thanh_Hương) nhắc Huyền: tên "Huyền" hoặc "cô ấy"/"em ấy"/"nó"
- Thanh_Hương ↔ Thành (đối_đầu): Thanh_Hương gọi Thành "anh", xưng "tôi"; Thành gọi Thanh_Hương "cô", xưng "tôi"; lời dẫn (ngôi thứ nhất, Thanh_Hương) nhắc Thành: tên "Thành" hoặc "anh ấy"/"hắn"/"gã"

## Kiểm cây

- Đạt

