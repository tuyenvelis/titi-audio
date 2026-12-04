# Báo cáo chuyển thể — p003-bilibili-bv1g31dzgekk (BÀI TẬP)

## Cần anh quyết

- [đổi_cơ_chế] cơ chế mới (không có tương đương sẵn): Luật Trẻ em 2016 (Điều 6) cấm bỏ rơi, bỏ mặc trẻ em. Cha mẹ bỏ rơi con có thể bị xử phạt hành chính theo Nghị định 130/2021/NĐ-CP. Nếu việc bỏ mặc khiến trẻ lâm vào tình trạng nguy hiểm đến tính mạng thì có thể bị truy cứu trách nhiệm hình sự. Trẻ bị bỏ rơi sẽ được người phát hiện báo cho công an ho
- [đổi_cơ_chế] cơ chế mới (không có tương đương sẵn): Tội cố ý gây thương tích theo Điều 134 Bộ luật Hình sự 2015 (sửa đổi 2017). Dùng hung khí nguy hiểm gây tỷ lệ tổn thương cơ thể cao thì bị xét xử theo khung nặng, có thể từ 10 đến 15 năm tù; trường hợp gây thương tích đặc biệt nghiêm trọng thì mức phạt còn cao hơn. Công an điều tra, Viện kiểm sát tr

Chi tiết kỹ thuật (21 dòng: câu gỡ băng chưa chắc, người nói phụ, thuật ngữ, cơ chế chưa tra đủ…): adapt/review_tech.md

- Cổng: **G2 · ĐẠT** · mã băm script fb633b6cd493
- Phạm vi: câu nguồn 1–666
- Nguồn 11645 ký tự Hán → 11236 âm tiết (tỉ lệ 0.96, ~49 phút ở 230 âm tiết/phút)
- Mở đầu 0 câu · 5 điểm quảng cáo · câu treo 5 · Shorts: chọn sau giọng (titi shorts)
- Gói thể loại: Mẹ chồng nàng dâu / gia đình chồng

## Lượt gọi model và thời gian

- Tổng: **93 lượt**, 2639 giây gọi model

- G0.clean: 5 lượt, 482 s
- G0.entities: 1 lượt, 26 s
- G0.localize: 1 lượt, 130 s
- check: 8 lượt, 171 s
- comment: 1 lượt, 19 s
- comment_check: 1 lượt, 8 s
- events: 8 lượt, 179 s
- faithful: 7 lượt, 503 s
- fcheck: 7 lượt, 138 s
- ffix: 6 lượt, 55 s
- fix: 8 lượt, 80 s
- open: 1 lượt, 19 s
- review: 1 lượt, 35 s
- review.fix: 1 lượt, 10 s
- rewrite: 13 lượt, 482 s
- scenefix: 10 lượt, 113 s
- seo: 1 lượt, 9 s
- sofar: 13 lượt, 180 s

Thời gian đồng hồ từng bước + bước con (lần chạy này; bước con chạy song song nên cộng dồn có thể lớn hơn bước cha):

| bước | lần này | p002-bilibili-bv1xh15z7e56 |
|---|---|---|
| 1 làm sạch + chia cảnh | 0 s | 317 s |
| 2 bảng Việt hóa | 0 s | 111 s |
| 3a bước 1 dịch chuẩn + kiểm + sửa | 201 s | — |
| 3d (8 việc, cộng dồn) | 335 s | — |
| 3c (13 việc, cộng dồn) | 596 s | — |
| 3b truyện đến đây (từ bản dịch chuẩn) | 180 s | — |
| 3e (8 việc, cộng dồn) | 257 s | — |
| 3–5 dịch chuẩn + viết lại theo cảnh + kiểm + sửa | 558 s | 1026 s |
| 6 đọc toàn truyện + sửa | 47 s | 81 s |
| lời bình cuối tập | 27 s | 28 s |
| 7 mở đầu + câu treo + Shorts | 20 s | 29 s |
| cổng (kiểm code cuối + sửa tại chỗ) | 2 s | 1 s |
| seo_draft | 9 s | 10 s |
| **tổng bước chính** | **662 s** | **1682 s** |

## Lượt dịch

| lượt | câu nguồn | cảnh | Hán | âm tiết | phủ | lỗi code trước → sau | lỗi model | sửa câu |
|---|---|---|---|---|---|---|---|---|
| 1 | 1–43 | 1 | 612 | 621 | 100% | 1 → 0 | 0 | 1 |
| 2 | 44–135 | 2 | 1630 | 1463 | 100% | 4 → 0 | 0 | 6 |
| 3 | 136–258 | 3,4 | 1942 | 1760 | 100% | 2 → 0 | 3 | 5 |
| 4 | 259–347 | 5 | 1512 | 1309 | 100% | 1 → 0 | 0 | 2 |
| 5 | 348–450 | 6,7,8 | 2117 | 1983 | 100% | 0 → 0 | 3 | 4 |
| 6 | 451–525 | 9,10 | 1624 | 1519 | 100% | 0 → 0 | 2 | 4 |
| 7 | 526–621 | 11,12 | 1504 | 1418 | 100% | 2 → 0 | 2 | 4 |
| 8 | 622–666 | 13 | 704 | 660 | 100% | 1 → 0 | 2 | 4 |

## Hai bước

Bước 1 — dịch chuẩn (stories/<id>/script_faithful.txt, không đọc thành audio):

| lượt | câu nguồn | phủ | lỗi code trước → sau | lỗi model | sửa câu |
|---|---|---|---|---|---|
| 1 | 1–135 | 100% | 14 → 1 | 1 | 13 |
| 2 | 136–258 | 100% | 0 → 0 | 1 | 1 |
| 3 | 259–347 | 100% | 2 → 0 | 1 | 3 |
| 4 | 348–450 | 100% | 2 → 1 | 1 | 3 |
| 5 | 451–525 | 100% | 0 → 0 | 0 | 0 |
| 6 | 526–621 | 100% | 3 → 0 | 0 | 3 |
| 7 | 622–666 | 100% | 0 → 0 | 4 | 4 |

Bước 2 — viết lại theo cảnh, kiểm (a) đủ sự kiện (b) không quá giống bản dịch chuẩn:

- kiểm 1 (cảnh 1): sự kiện thiếu 0/14 · câu gần như chép 15% · thoại nguồn → bản viết: cảnh 1 35%→33% · thoại thành kể còn 0
- kiểm 2 (cảnh 2): sự kiện thiếu 0/17 · câu gần như chép 12% · thoại nguồn → bản viết: cảnh 2 25%→21% · thoại thành kể còn 0
- kiểm 3 (cảnh 3, 4): sự kiện thiếu 0/19 · câu gần như chép 5% · thoại nguồn → bản viết: cảnh 3 35%→35%, cảnh 4 36%→36% · thoại thành kể còn 0
- kiểm 4 (cảnh 5): sự kiện thiếu 0/21 · câu gần như chép 9% · thoại nguồn → bản viết: cảnh 5 20%→19% · thoại thành kể còn 0
- kiểm 5 (cảnh 6, 7, 8): sự kiện thiếu 0/31 · câu gần như chép 4% · thoại nguồn → bản viết: cảnh 6 27%→19%, cảnh 7 14%→14%, cảnh 8 0%→0% · thoại thành kể còn 0
- kiểm 6 (cảnh 9, 10): sự kiện thiếu 0/9 · câu gần như chép 3% · thoại nguồn → bản viết: cảnh 9 30%→30%, cảnh 10 34%→34% · thoại thành kể còn 0
- kiểm 7 (cảnh 11, 12): sự kiện thiếu 1/17 · câu gần như chép 6% · thoại nguồn → bản viết: cảnh 11 46%→46%, cảnh 12 15%→15% · thoại thành kể còn 0
- kiểm 8 (cảnh 13): sự kiện thiếu 0/12 · câu gần như chép 5% · thoại nguồn → bản viết: cảnh 13 38%→33% · thoại thành kể còn 0

Lời bình cuối tập: 23 câu (adapt/commentary.json)

Đọc toàn truyện: 4 lỗi, đã sửa 4

## Lỗi còn lại theo mức

- **S2**: thiếu_sự_kiện 1
- **S4**: lint:câu_dài 10, lint:dẫn_dài 9, lint:năng_lượng 1, lint:tỉ_lệ_thoại 1

### Chặn + S1 (vị trí)


### S2 (cảnh báo)

- thiếu_sự_kiện — lượt 7 (câu nguồn 526–621) dòng 650: thiếu sự kiện «Tôi vạch ra bố từng định đưa tôi vào trung tâm bảo trợ, người nuôi tôi là dì.» (thiếu 'bà Hạnh')

## Bảng xưng hô

- Nhân gọi Hà "cô", xưng "tôi"
- Hà gọi Nhân "anh", xưng "tôi"
- Hà gọi Huyền "chị", xưng "tôi"
- Huyền gọi Hà "em", xưng "tôi"

## Gia phả

# Cây gia phả

Vùng xưng hô: **bac** · gọi bố mẹ: **bố/mẹ** · góc nhìn kể: **ngôi thứ nhất: Hà**

```
Nguyễn Quang Tùng [ông_Tùng] (nam, 60t) ═ Trần Phương Huyền [Huyền] (nữ, 36t) ═ Trần Thị Hạnh [bà_Hạnh] (nữ, 58t)
├─ Nguyễn Hoàng Trí [Trí] (nam, 32t)
└─ Nguyễn Thùy Hà [Hà] (nữ, 27t)

Nguyễn Đức Nhân [Nhân] (nam, 28t)
```

## Bảng xưng hô (code tính từ cây — R2/lint/R3 dùng đúng bảng này)

| X | Y | Y là … của X | X gọi Y | X xưng | Y gọi X | Bên |
|---|---|---|---|---|---|---|
| bà_Hạnh | ông_Tùng | chồng | anh | em | em |  |
| bà_Hạnh | Trí | con trai | con | mẹ | mẹ | ruột |
| bà_Hạnh | Hà | con riêng của chồng | con | dì | dì |  |
| ông_Tùng | bà_Hạnh | vợ | em | anh | anh |  |
| ông_Tùng | Huyền | vợ | em | anh | anh |  |
| ông_Tùng | Trí | con trai | con | bố | bố | ruột |
| ông_Tùng | Hà | con gái | con | bố | bố | ruột |
| Huyền | ông_Tùng | chồng | anh | em | em |  |
| Huyền | Trí | con riêng của chồng | con | dì | dì |  |
| Huyền | Hà | con riêng của chồng | con | dì | dì |  |
| Trí | bà_Hạnh | mẹ | mẹ | con | con | ruột |
| Trí | ông_Tùng | bố | bố | con | con | ruột |
| Trí | Huyền | mẹ kế | dì | con | con |  |
| Trí | Hà | em gái | em | anh | anh | ruột |
| Hà | bà_Hạnh | mẹ kế | dì | con | con |  |
| Hà | ông_Tùng | bố | bố | con | con | ruột |
| Hà | Huyền | mẹ kế | dì | con | con |  |
| Hà | Trí | anh trai | anh | em | em | ruột |

## Xưng hô ngoài gia đình (family.ties — code tính theo tuổi + quan hệ; lint chặn khi lệch)

- Nhân ↔ Hà (đối_đầu): Nhân gọi Hà "cô", xưng "tôi"; Hà gọi Nhân "anh", xưng "tôi"; lời dẫn (ngôi thứ nhất, Hà) nhắc Nhân: tên "Nhân" hoặc "anh ấy"/"hắn"/"gã"

## Kiểm cây

- Đạt


## Kiểm lại G2 + sửa tại chỗ (2026-12-03T11:28:13)

- Kết quả: **ĐẠT**


## Kiểm lại G2 + sửa tại chỗ (2026-12-03T13:16:41)

- Kết quả: **ĐẠT**


## Kiểm lại G2 + sửa tại chỗ (2026-12-03T13:30:19)

- Kết quả: **ĐẠT**


## Kiểm lại G2 + sửa tại chỗ (2026-12-03T13:40:07)

- Kết quả: **ĐẠT**

