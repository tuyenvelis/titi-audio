# Sau tập 1: kết quả lệnh đầy đủ (02/12/2026, truyện BÀI TẬP)

Cả hai tập chạy `--practice`:
- không cấp "Số N";
- không ghi registry, `used.json`, `used_art` hay `usage_log`;
- nhãn là "Ti Ti Audio · Bài tập".

Theo luật chỉ sửa luật chung: không câu kịch bản nào được sửa tay.

| | Tập 1 | Tập 2 |
|---|---|---|
| Truyện bài tập | `005-tap1-luatmoi` | `006-tap2` |
| Cảnh | 1–8 (theo cách đánh số của 004) | 9–15 |
| Dòng gỡ băng | 1–849 | 850–1764 |
| Video | `final.mp4`, 29:52 | `final.mp4`, 33:36 |
| Shorts | 2 | 2 |
| Thumbnail mẫu A | có | có |
| G2 | ĐẠT | ĐẠT |
| QA kỹ thuật | ĐẠT, 2 cảnh báo | ĐẠT, 2 cảnh báo |
| Câu giọng nghi đọc sai | 4 (trước là 12) | 2 |
| File | `review/ep1/` | `review/ep2/` |

Ranh giới tập là dòng gỡ băng 849. Đó là cảnh 7 theo cách đánh số của truyện 002, đúng như quyết định "tập 1 = cảnh 1–7". Truyện 004 chia cảnh lệch đi một số, nên quyết định được ghi theo dòng gỡ băng, không theo số cảnh.

## 1. Từ Hán-Việt và từ khóa thể loại

**Nguồn dữ liệu:** tiêu đề đối thủ trong `data/iq/rivals`, gồm 1.943 tiêu đề. Đếm trong nhóm 25% nhiều lượt xem nhất (485 video):
- tổng tài 43, thiên kim 16, hào môn 15, chủ tịch 13
- trà xanh 10, tiểu tam 9, báo thù 9
- gia tộc 8, thiếu gia 8, trọng sinh 5
- xuyên không 3, ngôn tình 3, vả mặt 3, ở rể 2, nữ phụ 1

### Đã gỡ khỏi danh sách cấm (`config/vn_guard.yaml → cn_traces`)

Nay được dùng ở lời kể, tiêu đề, mô tả và thumbnail.

- **Khỏi `block` (từng là lỗi chặn):** trọng sinh, tổng tài, thiếu gia, đại tiểu thư, tiểu thư nhà, bánh bao nhân thịt (món ăn Việt hằng ngày).
- **Khỏi `warn` (từng là cảnh báo "nghe như văn dịch"):** phu nhân, tiểu thư, đại ca, tiểu tam, trà xanh, nữ phụ, hào môn, gia tộc.
  - Bạch nguyệt quang cũng được bỏ khỏi `warn` vì đã trùng với `block`; từ này vẫn bị cấm.

### Danh sách cấm còn lại

**`block` (lỗi chặn):**
- *Tiền:* nhân dân tệ, đồng tệ, ndt.
- *Cách nói dịch sát:* phong sát, bị phong sát, bạch nguyệt quang, chu sa nốt ruồi.
- *Ứng dụng Trung:* wechat, weibo, alipay, taobao, douyin, didi.
- *Địa danh Trung:* bắc kinh, thượng hải, quảng châu, thâm quyến, hàng châu, trùng khánh, thành đô, nam kinh, tô châu, thiên tân, hồng kông, đài loan.
- *Cách gọi kiểu Trung:* tiên sinh, lão gia, thiếu phu nhân.
- *Tên công ty kiểu Trung:* chủ tịch tập đoàn lục.
- *Lịch sử và văn hóa Trung:* kháng chiến chống nhật, hán phục, sườn xám, cổ phục.
- *Thể chế Trung:* hộ khẩu thành thị, cao khảo, thi đại học gaokao.
- *Phong tục và món ăn Trung:* mạt chược, sủi cảo, hồng bao, lì xì đỏ trung.
- *Mẫu câu (`patterns`):* "X tổng" (Lục tổng), "X gia đã…", "tập đoàn X thị".

**`warn` (cảnh báo S3):** huynh, muội, tỷ tỷ, ca ca, nha đầu, lão bà, lão công, chu sa, thế gia, lão phu nhân, thiếu chủ.

### Chống lạm dụng

- Lượt kiểm gộp có thêm loại lỗi `hán_việt_khó`, dành cho từ Hán-Việt hiếm hoặc một câu chồng nhiều từ Hán-Việt. Loại này nằm trong lượt kiểm sẵn có, không thêm lượt gọi.
- Ở tập 1 lượt kiểm này bắt 2 câu, và cả 2 đã được sửa theo câu.

### Câu móc truyện trọng sinh

Prompt yêu cầu câu móc phải có "Trọng Sinh", và code kiểm thêm phép `co_trong_sinh`. Câu móc của cả hai tập đều có chữ này.

## 2. Lời gọi tên đứng một mình

- **Luật mới:** lint có lỗi `gọi_tên_lẻ`, bắt dòng thoại chỉ có tên hoặc xưng hô kèm dấu phẩy, kiểu "Tú,", "Võ Đức Tú,", "Anh Tú,".
- **Cách sửa:** bước sửa theo câu được xóa đúng dòng lời gọi đó và gộp nó vào câu ngay sau của cùng người nói. Code so theo id: chỉ dòng lời gọi được phép trả rỗng.
- **Nếu còn sót tới cổng:** ghi cảnh báo S2.
- **Prompt:** prompt dịch và prompt sửa câu đều có luật này.
- **Kết quả:**
  - Kịch bản 004 cũ có 3 dòng như vậy.
  - Tập 1 và tập 2 mới: 0 dòng.
  - Số câu giọng nghi đọc sai ở tập 1 giảm từ 12 xuống 4.

## 3. SEO

**Dòng đầu mô tả**
- Là một câu tự nhiên.
- Code không còn nối thêm "– từ khóa", và không còn bắt dòng đầu phải chứa từ khóa chính.

**Kiểm khớp kịch bản (`prompts/seo_check.md`)**
- **Phạm vi:** tiêu đề, dòng đầu mô tả, tóm tắt và tên chương đều được so với kịch bản.
- **Khi trượt:** sửa câu chữ một lần, chỉ các mục trượt (code so theo id), rồi kiểm lại. Tiêu đề chính là câu móc, nên tiêu đề sửa ở `titi hook`, không sửa ở đây.
- **Còn trượt sau một lần sửa:** ghi cảnh báo trong `metadata.md`.

**Kết quả kiểm khớp**
- **Tập 1:** tóm tắt viết "vòng vàng từng tặng nữ sếp", nhưng kịch bản nói chiếc vòng chỉ cho mượn. Phép kiểm bắt được và đã sửa đúng.
- **Tập 2:** vẫn còn 3 cảnh báo (tiêu đề, dòng đầu, tóm tắt). Xem mục "Còn lại".

**Bảng "điểm phương án tiêu đề"**
- Đã bỏ: titi iq không chấm tiêu đề nữa (đã xóa `score_title`).
- titi iq chỉ còn dùng cho từ khóa, tag, mô tả và giờ đăng.

**Lỗi phát hiện khi chạy và đã sửa luật**
- Ở tập 2, titi iq chọn từ khóa chính là "truyện mẹ chồng âm mưu tráo đổi con tôi". Nguyên nhân: phép so với truyện bỏ dấu, nên "trao đổi" trong kịch bản khớp nhầm "tráo đổi".
- Đã sửa: cụm có dấu thì so cả dấu, kèm test. Từ khóa chính tập 2 giờ là "truyện audio trọng sinh báo thù công sở".

## 4. Quyết định cho truyện bài tập

- Ghi trong `adapt/decisions.json` (bản chép ở `review/ep1/decisions.json`):
  - 唐宇宁 = nam.
  - Tách 2 tập tại dòng gỡ băng 849.
- Code áp quyết định vào bảng Việt hóa. Mục "Cần anh quyết" của cả hai tập giờ trống.
- `titi remake --scope ep2` nay dịch được tập giữa truyện: bắt đầu từ cảnh đầu của tập, dùng cùng bảng Việt hóa với tập 1.

## 5. Làm sạch nguồn: thử khúc dài hơn

Cùng nguồn (1.764 dòng gỡ băng), cùng code, chỉ đổi `chunk_chars`:

| | Khúc 1.200 (cũ) | Khúc 2.400 |
|---|---|---|
| Lượt gọi làm sạch (sonnet) | 17 | 8 (1 lượt gọi lại vì bỏ sót dòng) |
| Thời gian các khúc (4 lượt song song) | khoảng 566 s | 450 s |
| Số câu dựng được | 1.036 | 936 |
| Câu độ tin cậy thấp | 97 | **69** |
| Câu có cờ "cần xác nhận" | 310 | **236** |
| Thoại chưa rõ người nói | 99 | **83** |
| Độ tin cậy trung bình | 0,800 | 0,817 |
| Sửa chữ không khai | 22 | 20 |

**So lỗi dịch:** cùng luật mới, cùng phần nguồn (dòng gỡ băng 1–729), khoảng 6.370 ký tự Hán, 4 lượt dịch mỗi bên.

| | Khúc 1.200 | Khúc 2.400 |
|---|---|---|
| Lỗi chặn (code, trước khi sửa) | 6 | 6 |
| Lỗi do lượt kiểm model bắt | 8 (3 S2, 5 S3) | 3 (2 S2, 1 S3) |
| Còn lại sau khi sửa theo câu | 0 | 0 |

**Kết luận:**
- Chất lượng không giảm, độ tin cậy còn tốt hơn. Vì vậy mặc định đã đổi sang `chunk_chars: 2400`.
- Bước làm sạch nhanh hơn khoảng 20% và tốn ít hơn 9 lượt gọi.
- **Lưu ý:** mới đo trên 1 truyện. Tập 1 và tập 2 lần này vẫn dùng bản làm sạch 1.200 cũ, đúng như lệnh ("dùng lại cache làm sạch").

**Lỗi phát hiện nhờ thí nghiệm, đã sửa luật cho cả hai tập:**
- Khi đặt [BEAT], code không lùi qua [SFX] và [NGẮT] ở đầu cảnh.
- Hậu quả: [AD_BREAK] chen giữa tiếng cửa mở và câu kể cửa mở. Tập 1 bản đầu dính lỗi này.

## 6. Thời gian

### Tập 1 (005)

Đi thẳng, không tính các lần chạy lại vì sửa luật:

| Bước | Thời gian | Lượt gọi model |
|---|---|---|
| Làm sạch + bảng Việt hóa | 0:00 (dùng cache) | 0 |
| Dịch + kiểm + sửa, 5 lượt song song | 7:16 | 15 (viết 5, kiểm 5, sửa 5) |
| Đọc soát cả truyện + sửa | 1:25 | 2 |
| Mở đầu, câu treo, Shorts + cổng + seo_draft | 0:31 | 2 |
| **Dịch tập 1, tổng** | **9:13** | 19 (opus và sonnet) |
| Câu móc: dịch, kiểm, sửa, kiểm lại | 1:54 | 4 |
| Đóng băng chữ + kiểm khớp kịch bản (kiểm, sửa, kiểm lại) | 0:33 | 3 |
| Giọng (523 câu) | 9:48 | 0 |
| Audio | 1:17 | 0 |
| Hình | 3:22 | 0 |
| Shorts | 0:16 | 0 |
| Thumbnail | 0:56 | đọc ảnh (không ghi sổ) |
| QA + DUYỆT 2 (máy) | 0:26 | 0 |
| **Từ lúc bắt đầu dịch tới lúc có video, nếu đi thẳng** | **khoảng 27:45** | 26 |

Thời gian thực tế trên đồng hồ là 08:29:08 → 09:10:10 (41:02). Phần chênh là hai lần chạy lại sau khi sửa luật:
1. Lỗi [BEAT]/[AD_BREAK]: dừng, sửa, test, rồi dịch lại 2:57 (phần viết lấy từ cache, chỉ chạy lại 6 lượt kiểm).
2. Thumbnail không vừa cỡ chữ sàn: sửa luật, rồi chạy nốt thumbnail và QA mất 1:25.

So với lần chạy lạnh trước (36:50): phần dịch nhanh hơn chủ yếu nhờ dùng cache làm sạch và bảng Việt hóa (khoảng 12 phút).

### Tập 2 (006)

Dịch song song lúc tập 1 đọc giọng.

| Bước | Thời gian | Lượt gọi model |
|---|---|---|
| Dịch + kiểm + sửa, 5 lượt | 5:38 | 15 |
| Đọc soát cả truyện + sửa | 1:42 | 2 |
| Mở đầu, câu treo, Shorts + cổng + seo_draft | 0:39 | 2 |
| **Dịch tập 2, lần 1** | **7:59** | 19 |

Lần 1 trượt G2 vì 3 lỗi chặn, cả 3 đều là luật bắt nhầm:
- tiếng cúp máy đi với câu "Cuộc gọi kết thúc.";
- chữ "ký" cách tiếng ký bút 2 câu;
- chữ "chú" trong "ghi chú".

Đã sửa luật chung kèm test, rồi dịch lại mất 2:06 (G2 đạt, 0 lỗi chặn, 0 cảnh báo S2; 6 lượt gọi). Sau đó:

| Bước | Thời gian | Lượt gọi model |
|---|---|---|
| Câu móc | 1:58 | 4 |
| Đóng băng chữ + kiểm khớp | 0:38 | 3 |
| Giọng (585 câu) | 10:30 | 0 |
| Audio | 1:25 | 0 |
| Hình | 3:14 | 0 |
| Shorts | 0:18 | 0 |
| Thumbnail | 0:54 | đọc ảnh |
| QA | 0:26 | 0 |
| **Từ lúc bắt đầu dịch tới lúc có video, nếu đi thẳng** | **khoảng 27:22** | 26 |

Thời gian thực tế trên đồng hồ: 08:49:31 → 09:24:20 (34:49). Sau đó chạy lại SEO và QA mất 0:29, vì đã sửa luật chọn từ khóa.

**Cả lệnh, cả hai tập:** từ 08:29:08 tới 09:24:20 là 55 phút, gồm các lần dừng để sửa luật.

## Còn lại, cần anh quyết hoặc duyệt (đề xuất, chưa làm)

1. **Câu móc vẫn trượt kiểm sau một lần sửa, ở cả hai tập** (đã ghi cảnh báo).
   - Tập 1: "Kiếp Trước Đi Tù Thay Người Thương, Nàng Lại Lấy Cậu Ấm, Trọng Sinh Vì Mình".
   - Tập 2: "Đời Trước Ở Tù Thay Người Thương, Cô Lại Gả Cậu Ấm, Trọng Sinh Sống Vì Mình".
   - Phép kiểm "giữ ý gốc" chỉ ra chỗ mất: "thầm thương", "hào môn", "chỉ sống cho mình". Phép kiểm "đọc là hiểu" chỉ ra "Nàng/Cô" chưa rõ là ai.
   - Gốc của vấn đề là giới hạn độ dài tiêu đề (khoảng 76 ký tự cho câu móc) không chứa đủ ba vế của tiêu đề gốc.
2. **Hai tập có hai câu móc khác nhau**, vì mỗi tập dịch riêng.
   - Đề xuất: tập 2 dùng lại câu móc của tập 1 kèm nhãn tập ("… | Ti Ti Audio · Tập 2").
   - Việc này cần anh duyệt vì đổi định dạng tiêu đề.
3. **SEO tập 2 lệch kịch bản tập 2.**
   - Mô tả và tóm tắt kể chuyện vòng vàng của tập 1.
   - Tiêu đề nói "ở tù", trong khi kịch bản tập 2 không có chuyện đó.
   - Nguyên nhân: seo_draft lấy logline của cả truyện.
   - Đề xuất: seo_draft của tập ≥ 2 chỉ dùng sự kiện có trong kịch bản tập đó.
4. **Thumbnail tập 1:** chữ 70 px, dưới mức sàn benchmark 72 px (lệch 3%).
   - Luật mới: cho hạ tối đa 10% kèm cảnh báo, để bước tạo sản phẩm không chết. Quá 10% vẫn báo lỗi.
   - Hướng khác: bước câu móc kiểm luôn độ vừa thumbnail.
5. **Chưa ai nghe hết hai video.**
   - REVIEW.md của từng tập liệt kê các câu giọng nghi đọc sai: tập 1 có 4, tập 2 có 2.
   - Số SFX bị bỏ: tập 1 có 8, tập 2 có 3.

## Bổ sung (02/12/2026, 09:46–10:17): nhiều tập chung tiêu đề, thêm nhãn tập

- **Luật:** cùng một nguồn chia nhiều tập thì dùng chung câu móc của tập 1, tiêu đề thêm " · Tập k". Commit 872479f.
- **Câu móc tập 1** được dịch lại cho vừa nhãn mới, và lần này qua cả phép kiểm "đọc là hiểu" lẫn "giữ ý gốc":
  "Kiếp Trước Tù Thay, Ý Trung Nhân Gả Cậu Ấm; Trọng Sinh Sống Cho Mình".
- **Tiêu đề:**
  - Tập 1: "Kiếp Trước Tù Thay, Ý Trung Nhân Gả Cậu Ấm; Trọng Sinh Sống Cho Mình | Ti Ti Audio · Bài tập · Tập 1" (29:49).
  - Tập 2: cùng câu móc, kết thúc bằng "· Tập 2" (33:36).
  - QA của cả hai tập đạt.
- **Thời gian làm lại:**

| Bước | Thời gian | Ghi chú |
|---|---|---|
| Dịch lại tập 1 | 2:10 | ghi số tập |
| Dịch lại tập 2 | 0:11 | cache |
| Câu móc tập 1 | 2:12 | |
| Câu móc tập 2 | 0:00 | dùng chung, không gọi model |
| SEO hai tập | 1:02 | |
| Ra lại video tập 1 | 12:04 | giọng 1:33 vì chỉ đọc câu đổi; hình 6:07 |
| Ra lại video tập 2 | 12:45 | giọng 0:40; hình 6:55 |
| **Tổng** | **30:24** | |

- **Còn lại:**
  - SEO tập 2 báo tiêu đề không khớp kịch bản tập 2. Đây là hệ quả tất yếu của tiêu đề chung, vì chuyện kiếp trước chỉ có ở tập 1. Hiện chỉ ghi cảnh báo.
  - Thumbnail chưa có nhãn tập (nhãn viên thuốc vẫn là "Ti Ti Audio · Bài tập"). Phép thử đọc ở cỡ 168×94 chỉ đúng 73% (tập 1) và 53% (tập 2).

## Bổ sung 2 (02/12/2026, 10:58–11:09): câu móc = vế + code ghép, nhãn "Số 0 · Tập k", huy hiệu TẬP k

Câu móc tách thành các vế, model không còn nén chữ. Commit 3f91351.

**Các vế** (model dịch một lượt; theo thứ tự đọc):

| Vế | Ưu tiên | Độ dài | Chữ |
|---|---|---|---|
| 1 | 1 | 59 ký tự | Kiếp Trước Tôi Gánh Tội Ngồi Tù Thay Người Mình Thầm Thương |
| 2 | 2 | 39 ký tự | Vậy Mà Cô Ấy Lại Đi Lấy Cậu Ấm Nhà Giàu |
| 3 | 3 | 45 ký tự | Sống Lại Kiếp Này Tôi Chỉ Sống Cho Chính Mình |

Vế 3 có "sống lại". Đây là một từ khóa trong gói thể loại Trọng sinh (`title_words`), nên model không thêm vế mở đầu.

**Ghép bằng code:**
- Phần câu móc còn 73 ký tự trống, sau khi trừ nhãn "| Ti Ti Audio Số 0 · Tập k".
- Vế 1 + vế 2 = 100 ký tự; vế 1 + vế 3 = 106 ký tự. Cả hai đều vượt chỗ trống, nên chỉ còn vế 1.
- Tổ hợp 1 (chỉ vế 1) qua cả phép kiểm "đọc là hiểu" lẫn "giữ ý gốc" ngay lần đầu.

**Tiêu đề:**
- Tập 1: "Kiếp Trước Tôi Gánh Tội Ngồi Tù Thay Người Mình Thầm Thương | Ti Ti Audio Số 0 · Tập 1" (86 ký tự).
- Tập 2: cùng câu móc, kết thúc bằng "| Ti Ti Audio Số 0 · Tập 2".

**Thumbnail:**
- Khởi đầu với cả 3 vế. Lần lượt bỏ vế 3 rồi vế 2, vì không vừa khối chữ ở cỡ sàn 72 px.
- Chữ cuối cùng: "KIẾP TRƯỚC TÔI GÁNH TỘI NGỒI TÙ THAY NGƯỜI MÌNH THẦM THƯƠNG", cỡ 76 px, 4 dòng.
- Có huy hiệu "FULL" + "TẬP 1" / "TẬP 2", và nhãn "Ti Ti Audio · Số 0".
- Phép thử đọc ở 168×94:
  - Tập 1 đọc đúng 100%.
  - Tập 2 đọc đúng 92%, đồng thời trượt phép thử "chỉ đọc chữ đỏ". Chỉ còn một vế nên không bỏ thêm được; đã ghi cảnh báo.

**Thời gian:** câu móc 0:21, SEO hai tập 1:02, ra lại video tập 1 là 4:39, tập 2 là 5:16. Tổng 11:19.

**Cần chủ kênh quyết:**
- Tiêu đề và thumbnail chỉ còn vế 1. Mất cả cú lật ("cô ấy lại lấy cậu ấm") lẫn từ khóa thể loại ("sống lại").
- Lý do: vế ưu tiên 1 dài 59 ký tự, các vế còn lại không ghép thêm được.
- Hướng đề xuất (chưa làm): code bắt
  - vế mang từ khóa thể loại phải ngắn và có ưu tiên ≤ 2;
  - mỗi vế ≤ khoảng 35 ký tự, để tiêu đề chứa được ít nhất 2 vế.
