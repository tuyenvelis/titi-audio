# Bộ luật Ti Ti Audio

Luật đã chốt qua trao đổi. Cột **Máy kiểm** cho biết luật nào được kiểm tự động (lint = trước DUYỆT 1, qa = trước DUYỆT 2).
Số ngưỡng nằm ở `config/pipeline.yaml` mục `rules`, đổi ở đó chứ không sửa code.

## 1. Ngách và kênh
- Kênh chính: hào môn, đại gia, dòng tộc, gia đình quyền quý, công sở, hiện đại Việt Nam. Kênh 2 (cổ trang Việt) để dành.
- **CHỈ LÀM TRUYỆN HIỆN ĐẠI ĐƯƠNG THỜI** (chủ kênh 05/12/2026): truyện cổ trang, dân quốc, niên đại (thập niên 50–90), giả
  tưởng / xuyên không → không làm. Máy kiểm hai lớp: cổng tìm nguồn (`titi discover`, model chấm `thoi_dai` trong lượt kiểm cổng,
  `discover.allowed_eras`) và G0 (nguồn không phải hiện đại hoặc bảng đạo cụ buộc giữ cổ trang → chặn trước lượt Việt hóa,
  `rules.source_eras`). Các luật cổ trang bên dưới (tiền chỉ / cây vàng…) giữ cho kênh 2.
- Nguồn: truyện đang nổ trên Bilibili (`titi discover`) và nguồn khác, CHỈ LẤY CỐT; truyện là tự sáng tác (§2).

## 2. Kịch bản = SÁNG TÁC TỪ CỐT (chủ kênh 07/12/2026 → 17/12/2026)
**ĐÂY LÀ NƠI DUY NHẤT GHI LUẬT VIẾT TRUYỆN** (chủ kênh 17/12/2026: gộp KYTHUAT-VIET.md + SANGTAC.md vào đây, không để rải rác).
Mọi bước viết dàn ý, viết, sửa, soát truyện đọc trọn §2 và Phụ lục cuối file trước. Truyện mẫu viết tay theo luật này:
`docs/sangtac/ghi-so/` (dàn, truyện, kết quả soát).

### 2.1 Vì sao, và nguyên tắc
Chuyển thể bám câu 1-1 (luồng cũ, docs/ADAPT.md) dính chính sách kiếm tiền YouTube (§11): không kiếm tiền cho "Content that
exclusively features readings of other materials you did not originally create" (áp cả khi có phép tác giả) và nội dung
"templated", "characters put in the same situation over and over again with the same outcome". Số 1, Số 2 (chuyển thể 1-1) đã xóa
khỏi kênh 07/12/2026.

**Nguyên tắc (chủ kênh 07/12/2026):**
- Nguồn nào cũng chỉ là CỐT: video Bilibili, truyện chữ Trung, Reddit, bài Tâm sự / Afamily / Webtretho. Bỏ toàn bộ câu chữ nguồn.
- Truyện là TỰ SÁNG TÁC: nhân vật Việt, quan hệ, tuyến phụ, cú lật, kết của kênh. Không so với nguồn, không chấm "độ khác biệt",
  không so id với câu nguồn.
- Kiểm ở DÀN Ý, ngay khi lấy truyện — không đẻ cả truyện rồi mới kiểm.
- Trùng tình huống + kết với truyện kênh đã làm → SỬA dàn ý cho khác đi (đổi cú lật / kết), không chặn.
- Trọng tâm kiểm: LOGIC truyện, nhân vật, quan hệ.
- Lồng câu hot trend hợp thời, hợp cảnh, hợp nhân vật.
- Không làm kẹt luồng: mỗi bước sửa một vòng, lỗi còn lại ghi cảnh báo cho DUYỆT 1.
- Mọi bước viết dàn ý / viết / sửa truyện đọc TOÀN BỘ §2 này trước. Không chia chương, không ép số phút, không giảng bài học trong truyện.

### 2.2 Lõi quy trình viết (chủ kênh 15/12/2026) — áp cho cả truyện viết tay lẫn khi code

Bài học từ 4 truyện thử hỏng (3–6, đã bỏ): viết thẳng ra văn từ một cái cốt lờ mờ rồi mới soát thì truyện nào cũng thiếu logic,
mâu thuẫn và nhạt. Lý do: phản diện không có kế hoạch thật, nhân vật biết và làm theo cảnh cần chứ không theo cái họ đã thấy,
phe chính thắng nhờ trùng hợp, và bước dàn ý bị bỏ qua. Từ nay **thiết kế trước, viết văn sau cùng.** Chưa xong bước 1–4 thì
chưa viết câu văn nào.

1. **Hồ sơ sự thật** — chuyện thật đã và đang xảy ra theo dòng thời gian, KỂ CẢ phần người kể không thấy. Phản diện làm gì,
   khi nào, vì sao, bằng cách nào. Kế hoạch của phản diện phải tự chạy được tới đích nếu không ai cản. Tiền, giấy tờ, luật,
   thủ tục chạy được ngoài đời Việt Nam (không chắc thì tra, không bịa).
2. **Nhân vật** — mỗi người có tên: muốn gì, sợ gì, lúc truyện mở biết gì, không biết gì; nếu không ai can thiệp thì họ sẽ
   làm gì. Tuổi, nghề, quan hệ khớp nhau.
3. **Cho chuyện tự chạy** — thả người kể vào hồ sơ. Mỗi bước người kể làm phải dựa trên điều đã thấy, đã nghe ở bước trước
   (ghi rõ "biết từ đâu"). Điều đoán thì nhân vật tự biết là đoán và đi kiểm. Mỗi bước của phe chính, đối thủ phản ứng theo mục
   tiêu của họ, không đứng yên chờ thua. Chỗ nào phe chính được lợi nhờ trùng hợp (người cần tới tự dưng có mặt, nói đúng câu
   cần nói) thì bỏ, hoặc bắt phe chính phải tự tạo ra nó và trả giá.
4. **Kiểm hấp dẫn trên chuỗi sự kiện** (chưa có văn): câu hỏi giữ người nghe là gì và tới đâu mới trả lời; mỗi bước có làm
   tình hình xấu đi hoặc đổi hướng không; phe chính có lúc thua thật không; cú lật đã cài từ trước chưa, người nghe có tự đoán
   ra quá sớm không; có cảm xúc thật (hài, bi, tình) gắn với nhân vật không; có chỗ mới so với truyện trước không. Yếu thì sửa
   ở đây.
5. **Tự kiểm dàn** (chủ kênh 15/12/2026: không gửi dàn, agent tự theo dõi, tự kiểm). Rà lại bước 1–4 từ đầu tới cuối: mọi
   bước có "biết từ đâu", kế hoạch phản diện chạy được, không thắng nhờ trùng hợp, câu hỏi bước 4 đều trả lời được. Còn chỗ
   chưa thông thì sửa dàn, chưa viết. Thông hết mới viết. Dàn lưu kèm truyện để chủ kênh tra khi cần.
6. **Viết văn theo dàn đã tự kiểm** — từng cảnh viết bằng mắt người kể, chỉ dùng điều người kể đã biết tới cảnh đó. Không thêm
   sự kiện, nhân vật, thông tin ngoài dàn; thấy cần thì quay lại sửa dàn.
7. **Soát bảng §2.8** — bắt lỗi câu chữ và lỗi sót. Không phải chỗ đi tìm logic; logic đã chốt ở 1–4.
8. **Người đọc độc lập** (chủ kênh duyệt 15/12/2026). Một tác tử chưa thấy dàn chỉ đọc file truyện như người nghe lần đầu,
   liệt kê mọi chỗ: nhảy thời gian, ai biết gì vô lý, mâu thuẫn chi tiết và số, hành động phi lý, thắng nhờ trùng hợp, câu
   sượng, chỗ nhạt. Agent sửa theo danh sách (lỗi logic thì sửa dàn trước nếu cần), ghi vào file soát, rồi mới gửi chủ kênh.
   Chạy tuần tự, chỉ đọc một file bản sao ngoài repo, không sửa gì.

Dạng file dàn (truyện viết tay để ở `docs/sangtac/<tên>/dan.md`): Hồ sơ sự thật (mốc giờ/ngày) → Bảng nhân vật → Chuỗi bước
(mỗi bước: người kể biết gì trước bước, biết từ đâu, làm gì, đối thủ phản ứng gì, kết quả) → Kiểm hấp dẫn (trả lời từng câu
ở bước 4) → Mưu dùng ở đâu (không gọi tên trong truyện).

### 2.3 Truyện nghe và văn phong (chủ kênh 12/12/2026)

A1…A16, B1…B18 là mục trong Phụ lục cuối file.

**Luật cứng (chủ kênh 12/12/2026): truyện nghe không phải phim.**

Phim có hình nên người xem tự hiểu. Truyện nghe thì người nghe chỉ có lời. Câu mở vào giữa mà không có bối cảnh, không giới thiệu nhân vật, thì nghe 10 phút vẫn không hiểu gì.

- **Hồi 1 phải trả lời được:** Ai kể? Ở đâu? Làm nghề gì? Nhà mình thế nào? Đối thủ là ai, muốn gì? Vì sao chuyện này sống còn? Mở bằng một câu móc được, nhưng câu móc đó phải nói rõ người, việc và hậu quả. Không đánh đố.
- **Mỗi nhân vật khi ra mặt lần đầu:** tên, tuổi, quan hệ với người kể, vai trò, cộng một nét dáng người hoặc tính nết để người nghe hình dung được.
- **Từ nghề, từ chuyên môn** (nhà thùng, chượp, gia công, thẩm định, phụ lục, điều khoản…): giải nghĩa bằng lời thường ngay lần đầu xuất hiện, lồng vào câu kể. Sau đó mới dùng trơn.
- **Tả cho người nghe thấy được:** kích thước, màu, mùi, âm thanh, so sánh với vật quen (cao hơn đầu người, rộng cỡ cái giường đôi). Không dùng hình ảnh mơ hồ như "tách tách" mà không nói cái gì kêu, ở đâu, vì sao.
- **Kỹ thuật giấu thông tin (A1, B6)** chỉ giấu động cơ và bí mật. Không giấu bối cảnh. Người nghe phải luôn biết mình đang ở đâu, với ai.

**Văn phong (chủ kênh 12/12/2026): giọng kể chuyện bằng văn nói, không cụt, không sượng.**

- **Viết như một người ngồi kể cho người khác nghe.** Văn nói, đúng phương ngữ của người kể (truyện Nam Bộ thì dùng thiệt, hông, mấy, vô, ổng/bả…). Câu đủ chủ ngữ, vị ngữ. Có từ nối (thì, mà, nên, rồi, vậy mà, hồi đó, tới lúc) để đoạn này trôi sang đoạn kia.
- **Không chặt câu thành mẩu** kiểu "Để một năm. Có thùng để mười tám tháng." trong lời kể thường. Câu ngắn chỉ dùng ở cao trào hoặc trong lời thoại gấp (A7), không dùng làm giọng mặc định.
- **Không dùng câu sượng, nói tắt, nghe như văn viết cứng,** như "đen bóng vì tuổi", "mất họ thì nhà thùng chết", "về tới đầu đường là nhận ra nhà". Nói theo cách người Việt nói: "gỗ đã lên nước đen bóng vì đứng đó mấy chục năm", "nếu họ không lấy hàng nữa thì nhà thùng coi như hết đường sống", "xe chưa tới đầu hẻm mà đã ngửi thấy mùi mắm, là biết sắp về tới nhà".
- **Không câu độn.** Câu nào không đẩy truyện tới, không cho người nghe thấy thêm cảnh hay người, không lộ thêm tính nhân vật thì bỏ. Ví dụ phải bỏ: "Chuyện này nói ra thì dài, nên để tôi kể từ đầu", "tôi kể sơ một chút", "Tôi hiểu. Hóa ra…" (giảng lại điều người nghe vừa thấy). Chuyển cảnh bằng chính nội dung của cảnh mới.
- **Không chen câu nhảy tới tương lai giữa cảnh** (kiểu "Phải tới mười tháng sau tôi mới mở ra nghe"). Truyện nghe đi theo dòng thời gian. Muốn gài chi tiết cho sau này thì chỉ cần cho nó xuất hiện tự nhiên ("tôi lưu file lại rồi quên luôn"), không báo trước.
- **Soát logic hành động:** hành động nào cũng phải có lý do thật. Chuyển khoản thì không cần đi lấy thẻ. Nhân vật rời khỏi phòng thì phải có việc khiến họ rời đi.
- **Câu cửa miệng phải hợp ngữ cảnh,** không chêm máy móc. Câu "người trong nhà mà" chỉ đặt ở chỗ nhân vật đang lấy tình thân ra để né hay để ép. Đừng ghép nó với một vế không ai nhắc tới (như "giấy tờ chi" trong khi chẳng ai đòi giấy).
- **Tuổi, nghề, học vấn phải khớp thực tế** (ví dụ vào đại học năm 18 tuổi, học 4 năm). Chỗ nào dễ gây thắc mắc thì nói cụ thể ("vừa học xong, chờ lấy bằng").
- **Thử bằng tai:** đọc to từng đoạn. Chỗ nào nghe cụt, sượng, như bản tin hay như đọc gạch đầu dòng thì viết lại.

- **Không chia chương, không đọc tiêu đề.** Truyện đọc liền một mạch. Chuyển cảnh bằng một câu mốc thời gian hoặc âm thanh ("Ba ngày sau…", "Điện thoại rung."), không bằng "Chương 2".
- **Độ dài theo truyện, không ép phút.** Cảnh nào không đẩy xung đột, không gài chi tiết, không mở hay đóng câu hỏi thì cắt.
- **30 giây đầu:** dùng hố thông tin (A2), thường kèm khởi đầu giữa cao trào (B6). Câu nhãn "Đây là Ti Ti Audio, truyện số N" đặt ngay sau câu mở.
- **Mạch nền nên dùng:** khởi đầu giữa cao trào + truyện lồng truyện + tuyến tính, có đồng hồ đếm ngược (A5) và 3 nấc thử thách (A6). Chỉ dùng phi tuyến tính nặng (B9, B13) khi giọng đọc vẫn giữ người nghe không lạc.
- **Tài liệu giả (A10) hợp với audio:** tin nhắn, điều khoản hợp đồng, thư thông báo đọc nguyên văn, ngắn, như một tiếng "ting".
- **Motif (A15) nên là âm thanh hoặc mùi,** vì người nghe không thấy hình.
- **Nhịp câu (A7):** cao trào dùng câu ngắn. TTS đọc câu ngắn rõ hơn, nên đây là lợi thế.
- **Không giảng giải giữa truyện, không rút bài học ở cuối (A16).** Người nghe học qua việc nhân vật làm. Muốn ghi "điều dùng được" thì đưa vào mô tả video hoặc bình luận ghim, không đọc trong truyện.
- **Twist phải công bằng (A8):** mọi manh mối của cú lật phải đã xuất hiện trước đó trong truyện. Soát lại bằng bảng nhân vật (ai biết gì, từ lúc nào) trước khi gửi.

### 2.4 Luật mưu: 36 kế và Tam Quốc làm gốc (chủ kênh 09/12/2026)

**Luật**

1. Mọi kịch bản sáng tác phải có mưu.
   - Truyện kinh doanh, hào môn, đấu trí: dựng xương sống bằng 3–5 kế nối nhau (liên hoàn kế), kèm ít nhất 1 bài học Tam Quốc.
   - Truyện tình cảm, gia đình, văn phòng: ít nhất 1–2 kế, dùng ở mức xử lý một tình huống cụ thể (đòi nợ, bị chèn ép, bị tố oan, chia tài sản…).
2. **Không gọi tên.** Trong lời đọc không có chữ "36 kế", "binh pháp", "Tam Quốc", tên kế, tên nhân vật cổ, điển tích. Người nghe chỉ thấy nhân vật làm. Mỗi kế được nói ra nhiều nhất một câu, bằng lời đời thường, do nhân vật nói đúng lúc. Người kể không đứng ra giảng.
3. **Người nghe phải học được cách xử lý.** Mỗi kế gắn với một tình huống đời thường mà người nghe có thể gặp: hợp đồng, nhà cung cấp, sếp, đối tác, họ hàng, hàng xóm. Họ phải thấy rõ từng bước nhân vật làm: điều kiện, cách làm, cái giá phải trả.
4. **Hợp pháp, có đạo.** Phe chính không lừa đảo, không phạm pháp, không phá hợp đồng. Họ thắng vì hiểu tính người và để đối thủ tự sai. Phe phản diện được dùng mưu bẩn, nhưng thua vì lỗ hổng của chính mình. Không nêu tội danh hay điều luật.
5. **Mưu phải có giá.** Kế nào cũng phải làm nhân vật mất một thứ (danh dự, tiền, tình thân, thời gian) và có lúc suýt hỏng. Không có mưu nào trơn tru từ đầu tới cuối.
6. **Ghi trong bảng soát** (không đọc): bảng nối nước đi → gốc (kế / Tam Quốc) → câu nhân vật nói → bài học dùng được. Phần "điều dùng được" đưa vào mô tả video hoặc bình luận ghim, không đọc trong truyện.
7. **Không lặp khuôn.** Kế làm xương sống của truyện mới không trùng với 3 truyện gần nhất của kênh.

**36 kế và cách dùng trong kinh doanh, đời thường**

*Thắng chiến (khi mình đang thế mạnh)*

| # | Kế | Cách dùng |
|---|---|---|
| 1 | Man thiên quá hải | Làm việc lớn giữa thanh thiên bạch nhật, lẫn vào thói quen để không ai để ý |
| 2 | Vây Ngụy cứu Triệu | Không đỡ đòn trực diện, đánh vào chỗ đối thủ phải quay về giữ |
| 3 | Tá đao sát nhân | Mượn quy định, đối tác hay dư luận để xử lý thay mình (phe chính chỉ mượn cái đúng) |
| 4 | Dĩ dật đãi lao | Chuẩn bị sẵn, để đối thủ tự hao sức rồi mới ra tay |
| 5 | Sấn hỏa đả kiếp | Đối thủ gặp nạn thì giành thị phần (phe chính: giành mà không đạp) |
| 6 | Thanh đông kích tây | Làm ồn chỗ này, ra tay chỗ khác |

*Địch chiến (khi hai bên ngang nhau)*

| # | Kế | Cách dùng |
|---|---|---|
| 7 | Vô trung sinh hữu | Từ cái không, tạo ra cái có: tin đồn, thế lực giả, rồi biến thành thật |
| 8 | Ám độ Trần Thương | Đường công khai để che mắt, đường thật đi lặng lẽ |
| 9 | Cách ngạn quan hỏa | Đứng bờ bên kia xem hai phe kia đánh nhau |
| 10 | Tiếu lý tàng đao | Ngoài mặt thân thiện, trong có tính toán; dạy người nghe cách nhận ra kiểu này |
| 11 | Lý đại đào cương | Hy sinh cái nhỏ để giữ cái lớn |
| 12 | Thuận thủ khiên dương | Tiện tay lấy cơ hội nhỏ đối thủ để hở |

*Công chiến (khi tấn công)*

| # | Kế | Cách dùng |
|---|---|---|
| 13 | Đả thảo kinh xà | Thăm dò bằng một động tác nhỏ để xem phản ứng |
| 14 | Tá thi hoàn hồn | Hồi sinh thứ người ta bỏ: thương hiệu cũ, nhân sự cũ |
| 15 | Điệu hổ ly sơn | Kéo đối thủ ra khỏi sân nhà của họ |
| 16 | Dục cầm cố túng | Muốn bắt thì thả trước, cho họ tự lộ hoặc tự phục |
| 17 | Phao chuyên dẫn ngọc | Ném gạch nhử ngọc: cho cái nhỏ, lấy cái lớn |
| 18 | Cầm tặc cầm vương | Đánh thẳng vào người ra quyết định |

*Hỗn chiến (khi tình thế rối)*

| # | Kế | Cách dùng |
|---|---|---|
| 19 | Phủ để trừu tân | Rút củi đáy nồi: cắt nguồn (nhà cung cấp, vốn, người) |
| 20 | Hỗn thủy mạc ngư | Đục nước béo cò |
| 21 | Kim thiền thoát xác | Ve sầu lột xác: rút đi mà vỏ còn để đó |
| 22 | Quan môn tróc tặc | Đóng cửa bắt trộm: dụ vào thế không lối thoát (phe chính nhớ chừa lối, xem Tam Quốc) |
| 23 | Viễn giao cận công | Thân với xa, đánh với gần |
| 24 | Giả đạo phạt Quắc | Mượn đường rồi chiếm luôn; dạy người nghe đề phòng kiểu "cho mượn" |

*Tịnh chiến (đánh với đồng minh hoặc nội bộ)*

| # | Kế | Cách dùng |
|---|---|---|
| 25 | Thâu lương hoán trụ | Thay rường cột: lặng lẽ đổi cái nền của đối thủ |
| 26 | Chỉ tang mạ hòe | Chỉ cây dâu mắng cây hòe: cảnh cáo gián tiếp |
| 27 | Giả si bất điên | Giả ngu mà không điên, chờ thời |
| 28 | Thượng ốc trừu thê | Dụ lên lầu rồi rút thang |
| 29 | Thụ thượng khai hoa | Cây không hoa thì gắn hoa: làm thế mình trông lớn hơn |
| 30 | Phản khách vi chủ | Từ khách thành chủ |

*Bại chiến (khi mình yếu thế)*

| # | Kế | Cách dùng |
|---|---|---|
| 31 | Mỹ nhân kế | Đánh vào lòng tham hoặc ham muốn; phe chính không dùng tình dục làm mồi |
| 32 | Không thành kế | Mở hết ra, minh bạch đúng lúc để đối thủ tự nghi |
| 33 | Phản gián kế | Dùng chính tay trong của đối thủ để đưa tin |
| 34 | Khổ nhục kế | Tự chịu thiệt thật để người ta tin |
| 35 | Liên hoàn kế | Nối nhiều kế thành chuỗi; hoặc làm đối thủ tự xích mình lại |
| 36 | Tẩu vi thượng sách | Biết rút lui đúng lúc là thắng |

**Bài học Tam Quốc dùng được**

| Điển | Bài học |
|---|---|
| Tam cố thảo lư | Muốn người giỏi thì phải hạ mình và kiên trì |
| Liên Tôn kháng Tào | Kẻ nhỏ liên kết với nhau thì chống được kẻ lớn |
| Xích Bích | Đối thủ tự buộc mình cho chắc thì một mồi lửa cháy cả hệ thống; đừng phụ thuộc một điểm |
| Tưởng Cán trộm thư | Người đa nghi tin thứ tự mình "phát hiện" |
| Hoa Dung đạo | Thắng rồi thì chừa lối ra; dồn người vào đường cùng là tự chuốc họa |
| Thất cầm Mạnh Hoạch | Thắng lòng người hơn thắng một trận |
| Mượn Kinh Châu | Cho mượn mà không giấy tờ rõ thì mất luôn |
| Quan Vũ mất Kinh Châu | Kiêu ngạo và coi thường kẻ nhỏ thì mất cơ nghiệp |
| Khóc chém Mã Tắc | Kỷ luật kể cả với người mình thương |
| Tư Mã Ý giả bệnh | Ẩn nhẫn chờ thời, để đối thủ mất cảnh giác |
| Thiên hạ tam phân | Không tranh chỗ đông, tìm thế đứng riêng (thị trường ngách) |
| Lưu Bị gửi con (Bạch Đế) | Giao quyền đúng người, nói rõ điều kiện |

**Ví dụ: Truyện thử 3 "Nhà thùng Huỳnh Ký"**

Truyện dùng các kế sau:
- Phản gián: dùng chú Tư đưa Phúc tới Bảo.
- Khổ nhục: Phúc bị cách chức thật.
- Liên hoàn: điều khoản mười ngày buộc cả 35 đại lý vào nhau.
- Không thành: mở hết sổ sách cho đoàn thẩm định.
- Phủ để trừu tân: Hòn Rơm không gia hạn gia công.
- Dĩ dật đãi lao: kho 400.000 lít chờ sẵn.

Phần Tam Quốc gồm:
- Liên Tôn kháng Tào: hai nhà nhỏ đứng chung.
- Xích Bích: "một chiếc thuyền cháy".
- Hoa Dung đạo: chừa lối ra.

### 2.5 Học từ truyện mẫu (chủ kênh 15/12/2026) — HƯỚNG THAM KHẢO, KHÔNG PHẢI CÔNG THỨC

Rút từ việc ĐỌC TRỌN cả 10 truyện mẫu (Dứa Audio, Mèo Lười, Tuyết Lộc, Mộng Lạc, Cô Ta Review), mỗi luật ghi rõ bao nhiêu trên 10 truyện làm vậy. Bản trước rút từ 4 truyện đọc trọn và 6 truyện đọc lướt nên có luật sai, đã bỏ. Mục này lo CHỮ NGHĨA, GIỌNG, GIỚI THIỆU NHÂN VẬT. Nhịp, mạch, mưu theo §2.3, §2.4 và Phụ lục. Không chép nguyên văn truyện mẫu; ví dụ dưới đây là câu tự viết.

**MỤC E LÀ HƯỚNG THAM KHẢO, KHÔNG PHẢI CÔNG THỨC** (chủ kênh 15/12/2026). Số đếm cho biết truyện mẫu đã làm gì, không phải tỉ lệ phải theo. Truyện phải sáng tạo, đổi mới, có lối nghĩ khác lạ và cái móc khiến người nghe không dứt ra được. Viết theo khuôn thì YouTube xếp vào nội dung lặp khuôn ("templated"), kênh bị gõ. Chỉ phần "lỗi của truyện mẫu" và các luật logic, người nghe hiểu được là bắt buộc; còn lại lấy làm vốn rồi phá, trộn, đảo theo từng truyện.

10 truyện, đánh số để tra:
1 hợp đồng hôn nhân, cô vợ lười · 2 nhà họ Trịnh mỏ hỗn · 3 cô gái bị tưởng thất nghiệp · 4 tiệm thú cưng nghe tiếng lòng · 5 cậu bé lạc quan lớn lên · 6 minh tinh bị ghét đi show sinh tồn · 7 dì Mai, mẹ kế · 8 thiên kim thật giả, nhà có camera · 9 bị sa thải đền 6,23 tệ · 10 cô vợ võ sĩ dạy thiếu gia.

#### 2.5.1 Mở đầu

| Kiểu mở | Số truyện | Truyện |
|---|---|---|
| Văn án: vài câu nén tình huống, thường hé luôn kết quả | 5/10 | 1, 6, 8, 9, 10 |
| Tự giới thiệu "Tôi tên…" kèm thân phận hoặc nghịch lý | 3/10 | 3, 5, 7 |
| Vào thẳng tình huống (bị đuổi việc) | 1/10 | 4 |
| Giới thiệu một lèo cả nhà | 1/10 | 2 |

- Ít nhất 4/10 (7, 8, 9, 10) cho người nghe biết trước kết quả hoặc biết trước bí mật mà phản diện không biết (8: nhà có camera). Người nghe ở lại để xem *diễn ra thế nào*, không phải để đoán *cái gì*.
- Sau phần mở, truyện vào một cảnh cụ thể có người, có chỗ, có việc đang xảy ra (quán vỉa hè, phòng họp, phòng trọ). Không truyện nào mở bằng tả cảnh suông.
- Đổi kiểu mở giữa các truyện. Không trùng kiểu mở với 3 truyện gần nhất (xem §2.8).

#### 2.5.2 Giới thiệu nhân vật

| Điều đếm được | Số truyện |
|---|---|
| Nhân vật phụ được giới thiệu lúc họ ra mặt lần đầu | 10/10 (truyện 2 có 4 vai chính giới thiệu đầu truyện, nhân vật phụ vẫn ra mặt mới giới thiệu) |
| Nhân vật phụ có tật dùng làm vũ khí hay trang trí | 0/10 |
| Nhân vật phụ có một nét hành vi, và nét đó chính là xung đột của màn họ xuất hiện | 2/10 rõ (5: đại ca chặn đường, bạn tự ép điểm, bạn giả chưa ôn; 10: bọn bắt cóc ngu là chỗ hài của màn) |
| Nhân vật phụ có nhãn ví von ("loa phường", "ăng ten hóng hớt") | 3/10 (1, 3, 6) |
| Nhân vật chính có "chế độ" (lười, lạc quan, đói, mê tiền…) | 5/10 (1, 2, 5, 6, 10) |
| Nhân vật chính có thân phận hoặc năng lực ngầm thay cho chế độ | 2/10 (3, 4) |
| Nhân vật chính là người bình thường gặp chuyện, không chế độ | 3/10 (7, 8, 9) |

Luật rút ra:

- **Nhân vật ra mặt lúc nào giới thiệu lúc đó.** Một hai câu: vai hoặc quan hệ với người kể, cộng một chi tiết để hình dung (trang phục, dáng, tuổi, giọng, hoặc một hành động đang làm trong cảnh). Ví dụ tự viết: "Ông Tư chủ vựa, ngoài sáu mươi, nói câu nào cũng ngắn như cắt."
- **Nhân vật phụ không có tật.** Tính cách lộ qua việc họ làm và câu họ nói trong cảnh. Chỉ cho nhân vật phụ một nét riêng khi nét đó là chuyện của màn họ xuất hiện (cái nét gây ra xung đột, hoặc là chỗ cười của màn đó). Hết màn thì thôi, không kéo nét đó theo suốt truyện cho có.
- **Nhãn ví von cho phản diện là tùy chọn** (3/10), không bắt buộc. Có dùng thì một nhãn, đặt lúc họ ra mặt.
- **Chế độ của nhân vật chính không bắt buộc** (5/10 có, 5/10 không). Xen kẽ giữa các truyện của kênh.
- **Lý lịch nhân vật chính có thể nhỏ giọt** (truyện 10: nghề bán cá, vô địch võ, huấn luyện viên, từng dạy trường cảnh sát; mỗi chi tiết lộ ra đúng lúc nó giải quyết hoặc tạo ra tình huống). Điều kiện: chi tiết lộ trước hoặc ngay lúc được dùng, và các chi tiết không mâu thuẫn nhau (truyện 10 vừa "bán cá 10 năm" vừa "huấn luyện viên đội tuyển": lỗi, mình tránh).
- **Giới thiệu một lèo** chỉ 1/10 làm (truyện 2): nhóm tối đa 4 người, cả 4 là vai chính và cùng hành động ngay cảnh đầu. Ngoài trường hợp đó không giới thiệu theo danh sách.
- **Nhân vật quay lại sau quãng dài vắng mặt:** nhắc một chi tiết nhận diện cho người nghe nhớ.
- **Một nhân vật làm "đường dây tin"** (truyện 9: đồng nghiệp cũ nhắn tin kể chuyện công ty cũ sụp; truyện 6: bình luận livestream) giúp kể tuyến bên kia mà không phải nhảy cảnh. Dùng khi truyện có hai tuyến.

#### 2.5.3 Mạch

| Điều đếm được | Số truyện |
|---|---|
| Truyện là chuỗi màn, mỗi màn một tình huống | 10/10 |
| Trục thời gian rõ (theo tuổi, theo ngày) | 4/10 (5, 6, 7, 9) |
| Phản diện quay lại nhiều lần, lần sau nặng hơn hoặc thấp hèn hơn | 3/10 (3, 7, 8) |
| Chi tiết hoặc câu thoại đầu truyện được gọi lại ở cuối | 6/10 (3, 5, 6, 7, 9, 10) |
| Không có phản diện ra tay, chỉ có kẻ hèn tự sụp hoặc hoàn cảnh | 2/10 (5, 9) |

Màn được dựng theo ba kiểu, tùy truyện:

- **Phản diện ra chiêu, phe chính hóa giải** (1, 2, 3, 6, 8). Truyện 8 dùng quy tắc ba nấc: ba chiêu tăng dần, lật mặt, rồi một nấc cuối nguy hiểm nhất.
- **Mỗi màn một người hoặc một việc mới tới** (4: mỗi màn một khách và một con vật; 9: mỗi màn một hợp đồng khó, song song tin công ty cũ đi xuống; 5: mỗi màn một năm học).
- **Mỗi màn một lần thử tình cảm,** đáp lại bằng một chi tiết nghẹn hoặc một lần bênh vực (7: cái chăn dày, áo len hồng, bao lì xì dưới gối).

Luật rút ra:

- Màn nào cũng phải có một cú vả, một chỗ cười, hoặc một chỗ nghẹn.
- Cài một chi tiết ở đầu để gọi lại ở cuối (6/10 làm). Nó là cái khóa cho kết.
- Kiến thức nghề đặt vào màn thì cho người nghe thấy nhân vật làm, không giảng (truyện 9: hỏi giới hạn tạm ứng trước khi báo giá, ký được hợp đồng kẹt bốn tháng). Đúng với §2.4 "học được cách xử lý".
- Không trùng kiểu mạch với 3 truyện gần nhất (rủi ro "templated", xem §2.8).

#### 2.5.4 Chữ nghĩa, giọng

- **Giọng người kể có thái độ** và nói như kể cho bạn nghe. Truyện hài cà khịa (1, 2, 6, 10), truyện nghẹn giản dị, câu ngắn, ít tính từ (7), truyện nghề lạnh và kiệm lời (9).
- **Con số cụ thể** làm chỗ cười và làm bằng chứng (9 lấy con số làm tên truyện).
- **Câu cụt chỉ đặt ở chỗ cười hoặc chỗ căng.** Đoạn kể thường vẫn theo luật văn phong mục C.
- **Tiếng động làm nhịp:** bốp, rầm, cạch, xoảng.
- **Phản ứng tả bằng mặt, tay, giọng,** không bằng tính từ cảm xúc.
- **Câu lặp làm thương hiệu** chỉ một câu, của người kể, gọi lại 2–3 lần ở chỗ đắt (10: "…có đấy, nhưng mà không nhiều"). Lặp dày thành lỗi (9 lặp "nhìn 3 giây" và con số hàng chục lần: tránh).
- **Từ chuyên môn giải bằng lời dân dã ngay trong thoại.**
- **Từ mạng, câu trend** đặt vào miệng nhân vật hợp tuổi, hợp cảnh. Dày đặc như truyện 10 chỉ hợp truyện hài.
- **Lỗi của truyện mẫu, mình không theo:** người kể đứng ra giảng động cơ của nhân vật khác thay vì cho thấy (8); chen đoạn ngôi thứ ba về phản diện ở cuối (9); chèn quảng cáo kênh giữa truyện (10).

#### 2.5.5 Kết

| Kiểu kết | Số truyện |
|---|---|
| Không đạo lý: câu đùa, hình ảnh, vòng lặp | 3/10 (1, 2, 10) |
| Một câu đạo lý hay ẩn dụ ngắn | 5/10 (3, 4, 5, 6, 7) |
| Giảng đạo lý một tràng | 2/10 (8, 9) |

- 7/10 truyện mẫu có đạo lý, nhưng luật kênh vẫn là **không giảng** (A16, chủ kênh). Kết bằng hình ảnh, câu thoại, hoặc chi tiết đầu truyện được gọi lại (10 kết bằng chính cảnh mở đầu lặp lại ở thế hệ sau; 9 kết bằng tờ giấy giữ trong ví; 7 kết bằng ngày cưới, người mẹ ruột bị chặn ngoài cửa).
- Tối đa một câu rút ý, nói bằng giọng nhân vật và gắn vào hình ảnh cuối (kiểu "tình cảm như ống heo, không bỏ vô thì lấy đâu ra mà rút"). Không viết đoạn giảng.

### 2.6 Luật máy giữ từ luồng cũ (tên, tiền, xưng hô, lint)
Các luật này đã có code kiểm (cột Máy kiểm là code hiện tại, viết cho luồng chuyển thể; khi code luồng sáng tác thì nối vào).

| Luật | Máy kiểm |
|---|---|
| **Chỉ truyện hiện đại đương thời** (chủ kênh 05/12/2026): không cổ trang, dân quốc, niên đại, giả tưởng / xuyên không. Thời tiết theo khí hậu Việt nơi đặt truyện (`config/vn_context.yaml` climate): không tuyết / băng giá trừ vùng núi cao | discover (`allowed_eras`) + G0 |
| **Tên người do code bốc** (`config/names.yaml`): không tên AI hay dùng, không họ phiên âm Trung, không tên đã dùng; tên công ty kiểu Việt; địa danh trong danh sách — cặp khu – thành phố nói đủ một lần lúc bối cảnh xuất hiện, sau đó chỉ nói một vế (chủ kênh 02/12/2026). Lưu ý: từ 7/2025 Việt Nam bỏ cấp quận/huyện và sáp nhập tỉnh — tên cũ chỉ dùng như cách gọi quen miệng của nhân vật | G0 |
| **Đơn vị tiền** (chủ kênh 05/12/2026): chỉ ĐỒNG, CHỈ / CÂY VÀNG (1 cây = 10 chỉ), và ĐÔ LA (Mỹ). Sáng tác: số tiền đặt ở dàn ý, đúng giá trị thật ở Việt Nam đương thời, giữ tương quan giữa các khoản, bấm máy mọi phép cộng trừ. Nguồn có số tiền thì quy ước 1 tệ = 5.000 đồng (`money.factor_vnd_per_cny`) chỉ để giữ cỡ, rồi chỉnh cho hợp đời thực | G0 + G2 (`tiền`) |
| **Luật / thủ tục Việt**: tra `config/vn_context.yaml` (đã kiểm web, có nguồn + ngày); không viết điều `must_not`; không chắc thì tra, không bịa | G0 + G2 mềm (`thủ_tục_vn`) |
| **Không dấu vết Trung** (`vn_guard.yaml → cn_traces`), không chữ Hán, không tên viết hoa ngoài bảng, từ Latin có cách đọc (lexicon), số viết bằng chữ | G2 (chặn) |
| **Hán-Việt**: được dùng từ phổ thông và từ khóa thể loại (trọng sinh, thiên kim, hào môn, tổng tài, trà xanh, tiểu tam, vả mặt…). Nghĩa tương đương thì ưu tiên thuần Việt; Hán-Việt hiếm / chồng nhiều từ một câu → `hán_việt_khó` (chủ kênh 02/12/2026) | G2 (S2/S3) |
| **Lời gọi tên đứng một mình** ("Tú,") chung một dòng với câu sau của cùng người nói | lint `gọi_tên_lẻ` |
| **Mốc thời gian, có mặt, biết sớm**: người lên tiếng phải có mặt trong cảnh; không ai biết bí mật trước cảnh họ biết; không thời gian nhập nhằng ("đêm này"), không khoảng thời gian mâu thuẫn | G2 cứng (`mốc_thời_gian`, `có_mặt`, `biết_sớm`, `thời_gian`) |
| **Mở đầu**: không chào hỏi, không giới thiệu kênh trong 40 giây đầu; câu mở giống ≥ 80% một câu trong 5 phút sau = lỗi | lint + G2 |
| **Kết**: không khẩu hiệu / bài học (`ending.slogan_patterns`); kết bằng hành động / hình ảnh cụ thể → một câu hỏi bình luận → câu nhãn "Đây là Ti Ti Audio, truyện số N." | G2 (`kết_khẩu_hiệu`) + lint |
| **Lời bình cuối truyện** (~1–2 phút, trước câu nhãn): góc nhìn riêng về nhân vật và câu chuyện; không nhắc điều luật, tội danh, mức án; dán được cho truyện khác → loại | code + model rẻ; `lời_bình_luật` |
| **Nhịp**: tối đa 2 vòng lặp mở cùng lúc, đóng trong ~5 phút; re-hook ≤ 3 phút; một mức năng lượng ≤ 4 phút; thoại 40–60%; câu dẫn ≤ 35 âm tiết, thoại ≤ 25 | lint (cảnh báo) |
| Không [ENV], không [SFX] (chỉ giọng) | lint (chặn) |
| **Giới thiệu nhân vật**: lần đầu nhân vật được nhắc tên hoặc lên tiếng, lời dẫn câu đó / câu trước nói tên + vai (`role_short`); người kể tự giới thiệu | lint (`giới_thiệu`) |
| **Cây gia phả** (`titi/kinship.py`, `config/kinship.yaml`): một bố một mẹ, không vòng, họ khai sinh, tuổi bố mẹ ≥ con + 16; mẹ kế / cha dượng: con riêng gọi "dì" / "dượng", xưng "con"; con ngoài giá thú gọi vợ của bố "dì"; mẹ nuôi / bố nuôi chỉ khi có nhận nuôi thật và không máu mủ; người thân không tên (bà nội…) vẫn có trong cây, gọi bằng danh xưng họ hàng; giận dữ thì "tao / mày" kể cả người nhà, nguôi thì về xưng hô của bảng; đổi cách gọi phải có mốc trong cây; anh chị em cùng cha khác mẹ gọi như ruột; lời dẫn ngôi thứ nhất nhắc họ hàng bằng danh xưng của cây (chi tiết đã chốt 03–06/12/2026) | G0 + lint (chặn) |
| **Xưng hô ngoài gia đình**: mỗi cặp có thoại MỘT cách, theo tuổi + quan hệ, hai chiều đối xứng (`PAIR_OK`); người lớn tuổi đối đầu / xã giao với cô gái trẻ gọi "cô", cô gọi lại "bà / ông"; trẻ dưới 12 đối đầu nhau xưng "tao / mày" | lint (`xưng_hô`) |
| Câu nhắc tên kênh 1 lần giữa video (sau phút 8, gần AD_BREAK đầu, ≤ 5 s); AD_BREAK ở ranh giới cảnh, cách nhau ≥ 6 phút — code chèn | lint |
| 2–5 Short, mỗi Short một khúc truyện liền mở bằng câu xung đột, ≤ 179 s — chọn sau giọng (§7) | `titi shorts` |
| **Sửa kịch bản: SAI CÂU NÀO SỬA CÂU ĐÓ** — chỉ thay câu có id trong danh sách lỗi, một vòng; lỗi còn lại ghi cảnh báo; cấm sinh lại cả cảnh / hồi để sửa lỗi. Pass/fail do code và cổng; agent không tự kết luận "đã soát đạt" | code |

Cú pháp tag: `prompts/adapt_translate.md`; parser `titi/script.py`. `[BEAT]` do code đặt.

### 2.7 Luồng `titi go <nguồn>` sáng tác (THIẾT KẾ, CHƯA CODE — code hiện vẫn chạy remake luồng cũ, docs/ADAPT.md)
| # | Bước | Ai làm | File (stories/<id>/write/) |
|---|---|---|---|
| 1 | **Rút cốt**: tiền đề, xung đột lõi, cú lật chính, kết nguồn (để biết mà ĐỔI), motif — từ nguồn bất kỳ ngôn ngữ | 1 lượt model | `cot.json` |
| 2 | **Dàn ý** theo LÕI QUY TRÌNH bước 1–4 (hồ sơ sự thật, nhân vật muốn/sợ/biết, chuỗi bước có "biết từ đâu", kiểm hấp dẫn) + bảng nhân vật (tên Việt do code bốc `config/names.yaml`, tuổi, giới, vai, nghề, quan hệ → cây gia phả + `ties`), bối cảnh (nơi, thời đại = đương thời), 3–4 hồi → cảnh (mục tiêu cảnh, ai có mặt, ai biết gì sau cảnh, cú lật), tuyến phụ, kết, độ dài mục tiêu theo phút | 1 lượt model | `outline.json` |
| 3 | **Kiểm dàn ý** (xem dưới) → sửa dàn ý MỘT vòng | code + 1 lượt model kiểm + 1 lượt sửa | `outline_check.json` |
| 4 | **Viết** theo cảnh (song song), cú pháp tag kịch bản hiện có (`prompts/adapt_translate.md` ↔ `titi/script.py`), câu hot trend từ danh sách | 1 lượt / 1–3 cảnh | `scenes/*.json` → `script.txt` |
| 5 | **Kiểm kịch bản** (code + 1 lượt model đọc cả truyện) → SỬA CÂU NÀO SỬA CÂU ĐÓ theo id câu của chính kịch bản, một vòng | code + model | `report.md`, `verdict.json` |
| 6 | Mở đầu + câu treo, lời bình cuối tập (giữ `commentary.py`), câu nhãn | như hiện tại | |
| — | DUYỆT 1 → giọng → audio → hình → Short → QA → DUYỆT 2 → kho đăng: giữ nguyên | | |

#### Kiểm dàn ý (bước 3) — chỗ quan trọng nhất
**Logic quan hệ — CODE (chặn ở dàn ý, model sửa một vòng):**
- Cây gia phả đúng (`titi/kinship.py`, `config/kinship.yaml`): một bố một mẹ, không vòng, tuổi bố mẹ ≥ con + 16, họ khai sinh.
- Mỗi cặp có thoại có đúng MỘT cách xưng hô theo tuổi + quan hệ (`PAIR_OK`), kể cả mẹ kế / con riêng / con ngoài giá thú (RULES §2).
- Tuổi, mốc thời gian không mâu thuẫn (ai bao nhiêu tuổi lúc nào, khoảng cách các hồi).
- Ai biết bí mật gì từ cảnh nào: không ai dùng một thông tin trước cảnh họ biết nó.
- Mỗi nhân vật có mặt trong cảnh phải có trong bảng; nhân vật có tên phải có vai trong ít nhất một cảnh.

**Logic truyện — MODEL (1 lượt, trả danh sách lỗi có chỗ):** kế hoạch phản diện không tự chạy được, bước nào của người kể dựa trên điều chưa biết, phe chính thắng nhờ trùng hợp, đối thủ đứng yên không phản ứng, động cơ hụt, nhân quả gãy, cú lật không được gieo trước, tình
tiết thừa không dẫn đến đâu, nhân vật hành xử trái tính cách đã dựng, kết không giải quyết xung đột chính, chi tiết phi lý với
bối cảnh Việt đương thời (thủ tục, luật, tiền — `config/vn_context.yaml`).

**So với truyện kênh đã làm — CODE + MODEL (không chặn):** mỗi truyện lưu "dấu dàn ý" (motif, tình huống mở, cú lật chính, kiểu
kết) vào sổ `data/write/outlines.json`. Dàn ý mới trùng tình huống + kiểu kết với truyện trong `recent_n` truyện gần nhất → lượt sửa
dàn ý được yêu cầu đổi cú lật hoặc kết (ghi rõ truyện trùng). Không chặn.

#### Câu hot trend
- Danh sách `config/trends.yaml`: câu / cụm, nghĩa, sắc thái, kiểu nhân vật hợp (tuổi, giới, vai: trẻ / trung niên / già), hoàn cảnh
  hợp (cãi nhau, khoe, mỉa, an ủi…), **ngày hết hạn**, nguồn.
- Người viết (model) chỉ được dùng câu trong danh sách còn hạn, đặt vào thoại của nhân vật đúng kiểu.
- CODE kiểm: câu trend đúng kiểu nhân vật nói; mật độ ≤ `trend.max_per_10min`; không câu trend ở lời dẫn của người kể nếu
  `trend.narrator: false`; câu hết hạn → lỗi sửa câu.
- Cập nhật danh sách: đề xuất làm sau (lấy từ bình luận kênh đối thủ `titi iq`, trend TikTok / YouTube Việt) — chủ kênh duyệt.

#### Bỏ / giữ so với chuyển thể hiện tại
- BỎ: làm sạch nguồn từng dòng, bảng Việt hóa tiền theo tỉ giá nguồn, dịch chuẩn đủ câu, phủ 100% câu nguồn, đếm "thiếu sự kiện",
  `chép_bản_dịch`, so câu nguồn.
- GIỮ: tên do code bốc, cây gia phả + xưng hô, luật tiền / đơn vị của kênh (đặt số ở dàn ý), khí hậu / địa danh Việt, thời đại,
  không dấu vết Trung, lint kịch bản (tag, câu dài, giới thiệu nhân vật, AD_BREAK, câu nhắc kênh), lời bình cuối tập, cổng G2
  (pass/fail do code), DUYỆT 1/2.
- Nguồn tiếng Anh / Việt không cần đường riêng: bước 1 đọc mọi ngôn ngữ.

#### Cần chủ kênh chốt trước khi code
1. Độ dài mục tiêu mỗi truyện (phút) khi cốt ngắn: cố định (vd 35–45) hay theo độ dày cốt?
2. `recent_n` (so dàn ý với bao nhiêu truyện gần nhất), `trend.max_per_10min`, người kể có được dùng câu trend không.
3. Đánh số truyện sau khi xóa Số 1, Số 2: truyện mới là Số 1 hay Số 3.

### 2.8 Bảng soát (bước 7 của lõi quy trình)

Chỉ soát SAU khi dàn đã thiết kế và tự kiểm đạt (§2.2 bước 1–5). Logic phải chốt ở dàn, không trông vào bảng này để tìm. Bảng gom mọi luật ở §2.3–2.6. Nhóm 1, 2, 4 là luật cứng. Nhóm 3 (Chuyện) soát để tránh lỗi và tránh lặp khuôn, không phải để ép truyện vào một hình dạng. Viết xong truyện thì đọc soát từng đoạn theo bảng, mỗi câu trả lời CÓ hoặc KHÔNG. Đoạn nào trượt thì viết lại cả đoạn, không chêm câu vá. Gửi truyện kèm kết quả soát.

**1. Logic**

- [ ] Hành động nào cũng có lý do thật và làm được ngoài đời (không có chuyển khoản mà đi lấy thẻ).
- [ ] Ai biết gì, biết từ lúc nào, khớp từ đầu tới cuối với bảng nhân vật. Người kể không khẳng định điều mình chỉ đoán.
- [ ] Nhân vật không hỏi điều họ đã biết để giải thích cho người nghe; cần giải thích thì người kể tự kể (bài học "Ghi sổ", 15/12/2026).
- [ ] Tuổi, nghề, học vấn, số năm, chức vụ khớp thực tế và khớp nhau.
- [ ] Ngày tháng và số tiền cộng trừ đúng (bấm máy, không nhẩm).
- [ ] Quy định, thủ tục ngoài đời mô tả đúng (giấy tờ, nhà đất, hợp đồng…), không bịa.
- [ ] Phe chính không phạm pháp, không lừa đảo, không phá hợp đồng.

**2. Người nghe hiểu được**

- [ ] 60 giây đầu nói rõ ai kể, ở đâu, chuyện gì, vì sao đáng nghe. Không đánh đố.
- [ ] Nhân vật xuất hiện lúc nào thì giới thiệu lúc đó: tên, quan hệ, một chi tiết để hình dung.
- [ ] Nhân vật phụ không có tật. Nét riêng của nhân vật phụ chỉ có khi nét đó là chuyện của màn họ xuất hiện. Câu lặp thương hiệu tối đa một câu, của người kể.
- [ ] Chi tiết lý lịch nhân vật chính lộ trước hoặc ngay lúc được dùng, và không mâu thuẫn nhau.
- [ ] Từ nghề, từ chuyên môn được giải bằng lời thường ngay lần đầu, lồng trong thoại hoặc trong một câu kể.
- [ ] Đi theo dòng thời gian. Không chen câu nhảy tới tương lai giữa cảnh. Không lùi về rồi kể lại một chi tiết đã kể (bài học "Ghi sổ").
- [ ] Đọc như người ngoài nghề: đoạn nào phải đọc lại mới hiểu thì viết lại.

**3. Chuyện**

- [ ] Mỗi màn có một cú vả, một chỗ cười, hoặc một chỗ nghẹn. Không có màn chỉ để kể cho có.
- [ ] Đối thủ có động cơ hợp lý và ít nhất một lần suýt thắng.
- [ ] Mưu có giá phải trả. Mưu không gọi tên kế, không nhắc Tam Quốc hay điển tích.
- [ ] Kế xương sống, kiểu mở, kiểu mạch và chế độ của nhân vật chính không trùng 3 truyện gần nhất.
- [ ] Có hài, có bi, có tình.
- [ ] Truyện có ít nhất một chỗ mới mà các truyện trước của kênh chưa làm (cách mở, cách kể, cú lật, góc nhìn, hay cách dùng mưu).
- [ ] Súng Chekhov được cài trước, và được bắn.
- [ ] Kết bằng hình ảnh hoặc câu thoại, không giảng đạo lý (tối đa một câu rút ý bằng giọng nhân vật).

**4. Câu chữ**

- [ ] Giọng kể văn nói, câu đủ ý, có từ nối. Câu cụt chỉ dùng ở chỗ cười hoặc chỗ căng.
- [ ] Không câu độn, không câu giảng lại điều người nghe vừa nghe.
- [ ] Câu cửa miệng và câu trend đặt đúng ngữ cảnh, đúng miệng nhân vật hợp tuổi.
- [ ] Không câu sượng, không hình ảnh khó hình dung.
- [ ] Phản ứng của đối thủ tả bằng mặt, tay, giọng, không bằng tính từ cảm xúc.


## 3. Giọng
- VieNeu-TTS v3 Turbo chạy trên máy. **Một giọng** `narrator` (clone, `titi voices clone`) cho mọi tag dẫn và thoại
  (docs/VOICE.md). Clip clone thiếu/không đọc được → preset `narrator_fallback` + cảnh báo ⚠ mỗi lần chạy bước giọng.
- Cảm xúc → cách đọc theo `voices.yaml → emotion_style`: tốc độ (khóc/sợ chậm ~7%, giận nhanh ~5%), nghỉ (`pause_s`),
  KHÔNG đổi độ lớn (chủ kênh 03/12/2026: mọi `gain_db` = 0; mọi câu chuẩn về `tts.line_target_rms_db` khi trộn); trên một giọng độ lệch nhân `single.style_scale`. KHÔNG dùng thẻ `[cười]`/`[thở dài]` khi đọc
  (chủ kênh 02/12/2026 — làm méo chữ, review/voice/BAO-CAO-GIONG.md); lint báo lỗi `thẻ_cảm_xúc` nếu kịch bản còn hai thẻ này.
- Chỉ dùng giọng có quyền dùng; không clone giọng người nổi tiếng. Mô tả video ghi "Giọng đọc AI (VieNeu-TTS)".
- Từ điển phát âm `config/lexicon.yaml`; số/ngày/giờ/% tự đổi ra chữ. Mục VIẾT HOA (AI, CEO…) chỉ khớp đúng hoa thường; không bao giờ thay một chữ thường / viết hoa đầu mà dạng thường là âm tiết Việt (đại từ "ai" ≠ "AI"); mục G0 sinh trùng âm tiết Việt chỉ nhận dạng VIẾT HOA. Câu nào bản đọc đổi một chữ Việt so với câu gốc → lỗi chặn TRƯỚC khi đọc giọng; CER so Whisper với câu GỐC (chủ kênh 03/12/2026).
- Kiểm tra từng câu bằng Whisper: sai > 12% ký tự thì đọc lại tối đa 3 lần, vẫn sai thì gắn cờ cho DUYỆT 2. *(máy)*

- **Câu kết cố định cuối MỌI tập** (`channel.yaml → closing`): code chèn ngay sau câu nhãn cuối, giọng narrator; không để model viết,
  không qua dịch/kiểm, không lời kêu gọi, không tính vào chương SEO. *(máy)*

## 4. Âm thanh
- **Chỉ giọng: không nhạc nền, không âm nền (ENV), không SFX** (chủ kênh 12/2026; thư viện SFX cất ở `legacy/sfx/`).
- Giọng: tốc độ chung ×1,10 (`voices.yaml → speed`), không đổi cao độ.
- Âm lượng mọi câu như nhau, không theo cảm xúc: khi trộn (cả Shorts) mỗi câu chuẩn RMS về `tts.line_target_rms_db`; qa cảnh báo (kèm số câu) câu lệch quá ±`tts.line_level_tol_db` (2 dB) (chủ kênh 03/12/2026). *(máy: mix + qa)*
- Master −14 LUFS, đỉnh ≤ −1 dBTP; không có khoảng lặng ≥ 3 s ngoài ý muốn. *(máy: qa)*

## 5. Hình
- **Hướng cũ đã bỏ (30/11/2026)**: ảnh AI chân thật theo `[SHOT]` từng câu, chân dung gốc, IP-Adapter, tự duyệt ảnh bằng `claude -p`,
  thư viện nền dự phòng — gỡ khỏi code, config và `titi run`. Truyện audio được NGHE, không cần minh họa từng câu.
- **Tranh tô màu** (chủ kênh đã duyệt): suốt video là một cuốn sổ lò xo trên bàn, nhìn từ trên xuống, một trang tranh nét do code vẽ
  được tô chậm bằng bút dạ — không GPU, không ảnh AI, không vẽ tay/người. < 20 phút: 1 trang; 20–45: 2; > 45: 3; lật trang ở mốc
  AD_BREAK (không có thì ranh giới SCENE) gần điểm chia đều. Sổ cố định (khổ, vị trí); lật = tờ cũ gập lên qua gáy. Chi tiết docs/VISUAL.md.
- **Không lặp tranh giữa các video** *(máy: sổ `data/visual/used_art.json`)*: không trùng vân tay (bố cục + tham số), nét không gần
  giống trang đã dùng (dHash), không cùng nhóm bố cục với 3 trang gần nhất, không cùng bộ bút với trang ngay trước.
- Màu tươi nhẹ (14 bộ pastel), hai vùng kề khác màu, trang tô xong không tối (độ sáng trung bình ≥ ngưỡng); vùng ≥ (1,5 × bút)².
- Nhãn in trên sổ: "Ti Ti Audio" + "Số N" + tên truyện (hook của tiêu đề); chữ "Ti Ti Audio" trôi chống reup là lớp thứ hai
  (độ mờ 25–35%, né thẻ, trong vùng an toàn) *(máy: qa)*. Thẻ tên (chỉ chữ) khi nhân vật nói lần đầu, thẻ mốc thời gian.
  **Không phụ đề ở video dài.** Shorts: trang tô riêng mỗi Short, không phụ đề, không chữ móc (§7).
- Không intro logo đầu video. Không đoạn hình đứng yên ≥ 30 s; độ dài hình = mix.wav *(máy: qa)*.
- **Thumbnail** (`titi thumb`): mẫu A — giấy trái in câu móc của tiêu đề + linh vật Ti Ti bên phải → `upload/thumbnail.png`
  (docs/THUMB.md). Không sinh ảnh bằng ComfyUI (mẫu B cất ở legacy/titi_thumb_b/).

## 6. Tiêu đề, mô tả, tag
- Tiêu đề: theo **docs/TITLE.md** (chủ kênh 02/12/2026: một tình huống cụ thể → đúng truyện → nhận diện `| Ti Ti Audio Số {n} · Tập {k}`;
  bài tập `Số 0`). Lọc cứng chỉ 4 điều (≤ 100 ký tự cả nhãn; không Hán/pinyin, tên đúng tên Việt hóa; không sự việc ngoài truyện;
  xưng hô hợp bối cảnh); từ khóa thể loại chỉ là điểm cộng. Viết hoa chữ đầu mỗi từ. *(máy: lọc cứng + sửa một vòng + đọc nguội + xếp hạng mù)*
- N là số duy nhất trong `data/registry.json`, không bao giờ dùng lại; Shorts mang cùng số với video gốc.
- Một nguồn chia nhiều tập (`titi remake --scope epN` ghi `state.episode`): các tập CHUNG câu móc của tập 1 (`titi hook` tập ≥ 2
  lấy lại, không dịch riêng), tiêu đề thêm nhãn tập `· Tập k` (`channel.yaml → title.episode_format`). *(máy)*
- Chữ thumbnail = phần móc của tiêu đề gói (docs/TITLE.md §7); thumbnail tự co giãn cho vừa TRỌN câu (xếp dòng → nới khối chữ → giảm cỡ tới sàn đọc ở 320×180), không cắt, không báo lỗi
  chặn (docs/THUMB.md §3a). *(máy)*
- Thumbnail dễ đọc khi thu nhỏ (chủ kênh 05/12/2026): nền giấy sau chữ TRƠN (không kẻ ô / thớ); không xuống dòng giữa cụm tô đỏ;
  kiểm đọc 168×94 cho sai dấu tối đa 1 từ (đúng mặt chữ), 320×180 đúng cả dấu; trượt thì đọc lại một lần lấy lần tốt hơn. Đọc 168×94 (model nhiễu) trượt chỉ cảnh báo, không chặn; đọc 320×180 đúng 100%
  và "chỉ đọc chữ đỏ" (chỉ trượt khi chữ đỏ nói SAI: đổi chủ thể / ngược nghĩa; tự bớt / chọn lại cụm trước) vẫn chặn. *(máy)*
- Mô tả: dòng 1 = MỘT câu tự nhiên gợi tò mò (không gạch nối thêm cụm từ khóa, không lặp từ khóa, không lặp nguyên văn tiêu đề), 2–3 câu tóm tắt cho người đọc, không lộ twist,
  không câu hướng dẫn kiểu "tìm số truyện"/"kênh này sẽ…"; chương (0:00, ≥ 3, cách ≥ 10 s); "Truyện hư cấu, nhân vật và tình
  tiết không có thật. Giọng đọc được tạo bằng AI."; hashtag #TiTiAudio #TruyenAudio đứng đầu + 1–3 theo motif (không dấu, viết hoa chữ đầu). *(máy)*
- Mọi chi tiết trong tiêu đề các gói, tiêu đề Shorts, dòng 1, từng câu tóm tắt, tên chương phải khớp kịch bản — so đến chi tiết
  cụ thể (vật: dao hay kiếm; ai làm / ai chịu; số lượng; quan hệ), không chỉ "có sự việc này". `titi seo` kiểm một lượt
  (`prompts/seo_check.md`). Trượt → sửa MỘT vòng, chỉ các mục trượt: tiêu đề / chữ thumbnail / tiêu đề Shorts → code thay ĐÚNG CỤM
  LỆCH bằng cụm đúng theo kịch bản (`hooks.swap_phrase`, không viết lại câu; thumbnail chỉ dựng lại gói đổi chữ); câu mô tả, tên
  chương → `prompts/seo_fix.md` trả đúng các id lỗi (id khác = hủy lần sửa) → kiểm lại; còn lại ghi cảnh báo, không dừng. *(máy)*
- Tên chương: cụm 3–8 chữ nói rõ chuyện gì xảy ra trong đoạn (ai – làm gì), dùng tên/vai đã Việt hóa; không câu móc, câu bí ẩn,
  trích thoại; chen từ khóa khi tự nhiên. Code đo số chữ + cấm dấu hỏi/chấm than/bỏ lửng/ngoặc kép (`channel.yaml →
  description_rules.chapter_words`); model kiểm "ai – làm gì". *(máy)*
- Mô tả gọi nhân vật / vai ĐÚNG CHỮ như tiêu đề gói mặc định (thần y, cậu ấm, bà chủ tịch…), không câu khiến người đọc hiểu nhầm
  hai nhân vật là một; từ khóa chính trong 2 câu đầu, 1–2 từ khóa phụ trong tóm tắt nếu đọc tự nhiên. Code kiểm: tên vai của tiêu
  đề gói mặc định có trong mô tả (`seo.title_roles`: vai quen + `description_rules.role_words` + tên đã Việt hóa), từ khóa chính
  trong `keyword_chars` = 200 ký tự đầu; trượt → sửa đúng câu một vòng, không dừng. *(máy)*
- Tag: biến thể nhãn số (`ti ti audio số 20`, `ti ti audio so 20`, `titi audio so 20`…) + từ khóa search intent + motif của truyện.
- Tải `captions.srt` làm phụ đề (không đốt vào hình).
- **Câu hỏi "Nội dung đã thay đổi hoặc tổng hợp"** của YouTube Studio khi đăng: trả lời đúng thực tế — giọng đọc là giọng AI;
  hình là tranh minh họa do code vẽ (không chân thật, không người/cảnh thật). REVIEW.md và metadata.md có mục nhắc. *(máy nhắc, người chọn)*
- Dán mốc quảng cáo giữa video từ `upload/ad_breaks.txt`.

## 7. Shorts / TikTok (chủ kênh 02/12/2026 — SHORT LÀ MỘT KHÚC TRUYỆN LIỀN, KHÔNG CẮT GHÉP TÌNH TIẾT; MỘT bản dùng chung YouTube Shorts + TikTok)
- Chọn SAU giọng (`titi shorts`, `titi/shorts_plan.py`): đọc `script.txt` + `voice/lines.json`, ghi `shorts/plan.json` +
  `shorts/plan.md` (lời đọc nguyên văn từng Short đúng thứ tự + độ dài + tốc độ + câu cuối + câu lời giải, để duyệt chữ:
  `titi shorts N --plan-only`). Không mốc [SHORT_*], không đọc lại giọng, không đổi script.txt, không đụng cổng G2. Audio ghép từ
  file giọng từng câu.
- Câu ngoài truyện (tác giả / người đọc nói với người nghe: "nghe cho trọn", "truyện nữ chính mạnh mẽ", xin theo dõi, quảng cáo) bị
  bỏ từ bước làm sạch nguồn cho truyện mới (docs/ADAPT.md §1); truyện cũ còn trong kịch bản thì lượt chọn Short đánh dấu và bỏ qua.
  Câu móc mở đầu của video dài (mục 7 chuyển thể) giữ nguyên ở video dài, không vào Short.
- Short = các câu LIÊN TIẾP đúng thứ tự kịch bản: không bỏ câu giữa, không kéo câu lên đầu, không lặp; chỉ được bỏ qua câu ngoài
  truyện và câu nhắc kênh/nhãn. Các Short theo thứ tự truyện, không chồng nhau; Short sau bắt đầu SAU câu cuối Short trước (được bỏ
  qua đoạn ở giữa để mở bằng câu xung đột — 06/12/2026). 2–5 Short mỗi truyện (ưu tiên phần đầu truyện).
- **Luật hook** (chủ kênh 06/12/2026, số liệu thật Số 1: "Về đâu cũng bị xua đuổi" mở bằng bà nội trọng nam khinh nữ đẩy ngã → ở lại
  52,4 %; "Bị vợ bố ép đuổi khỏi nhà" mở "Ngày đầu tiên tôi bước chân vào nhà mới, cả căn nhà như nổ tung" (ẩn dụ, cần biết chuyện
  trước) → 22,1 %; "Bữa cơm cuối trước khi bị bỏ" mở bằng câu thoại không rõ ai nói với ai → 24,4 %):
  - HOOK MỞ: câu đầu (3 giây đầu — câu đầu, thêm câu thứ hai nếu câu đầu < 3 s) TỰ NÓ là xung đột / tình huống gây sốc, nghe riêng đã
    muốn nghe tiếp. Mở bằng câu dẫn bối cảnh / tả cảnh / giới thiệu nhân vật / thoại chưa rõ ai nói → loại; dời điểm bắt đầu tới câu
    xung đột gần nhất mà vẫn đủ hiểu. Short "mở màn" vẫn ưu tiên phần đầu truyện nhưng bắt đầu ở câu xung đột đầu tiên.
  - LUẬT CỨNG CÂU MỞ (chủ kênh 06/12/2026 — code kiểm TRƯỚC khi chấm, `shorts_plan.open_problems`, từ khóa ở
    `config/pipeline.yaml → shorts.open_rules`; trượt → `fix_open` dời điểm bắt đầu tới câu đạt GẦN NHẤT phía sau, giữ điểm cắt;
    cả đoạn không câu nào đạt → lỗi, chọn lại):
    1. Câu đầu có chủ thể gọi rõ VAI (bà nội, vợ của bố, anh trai, người yêu cũ của vợ…). TÊN TRẦN KHÔNG ĐỦ (siết 06/12/2026
       sau Số 2: "Rồi Trung tới, quỳ bên giường em Hằng" → người nghe nguội hỏi Trung là ai, Hằng là ai). KHÔNG mở bằng đại từ
       (nó, hắn, bà ấy, anh ta…) khi chưa ai được nhắc trước nó trong Short.
    2. KHÔNG mở bằng ẩn dụ / so sánh cần biết chuyện mới hiểu ("như", "tựa", "chẳng khác gì"…; trừ "như vậy/như thế/như cũ"…).
    3. KHÔNG mở bằng câu thoại — câu mở Short luôn là lời dẫn (siết 06/12/2026 sau Số 2: thoại có chữ vai vẫn không rõ ai nói
       với ai — «Chồng cô mất sớm…», «Dạ đúng, đúng... cũng là chồng em luôn.»).
    4. Trong 3 giây đầu có hành động / xung đột cụ thể (động từ trong `action`, hoặc "bị …").
    Ví dụ thật Số 1 (test `tests/test_shorts_plan.py::OpenRules`):
    | Short | Câu mở | Giữ chân | Luật cứng |
    |---|---|---|---|
    | «Về đâu cũng bị xua đuổi» | "Bà nội vốn nặng tư tưởng trọng nam khinh nữ." + "…bà… lôi tôi ra cửa, rồi đẩy mạnh một cái." | 52,4 % | ĐẠT — vai "bà nội", hành động lôi/đẩy trong 3 s |
    | «Bị vợ bố ép đuổi khỏi nhà» | "Ngày đầu tiên tôi bước chân vào nhà mới, cả căn nhà như nổ tung." | 22,1 % | TRƯỢT — không vai/tên, ẩn dụ "như nổ tung", không hành động |
    | «Bữa cơm cuối trước khi bị bỏ» | (thoại) "Ăn xong anh đưa nó đi ngay, chỉ bữa này thôi em." | 24,4 % | TRƯỢT — thoại chưa rõ ai nói với ai, "nó" chưa ai được nhắc |
  - GIỮ CHÂN: code tìm khúc lời dẫn liền không thoại > `shorts.slack_s` (15 s); MỘT lượt model xét từng khúc có sự việc mới (hành
    động, biến cố, tiết lộ, quyết định) không — CHÙNG → loại phương án đó, chọn đoạn khác (không cắt câu). Không loại theo độ dài
    đơn thuần: Short 52 % của Số 1 có hai khúc lời dẫn 45 s dồn dập sự việc.
  - CHẤM HOOK: model chọn đề xuất 1–3 phương án mỗi Short; MỘT lượt đọc nguội (model chỉ thấy câu mở) trả "nghe tiếp không, có hiểu
    ai – chuyện gì không, vì sao" + xếp hạng mù trộn 10 câu mở Short THẮNG thật của kênh đối thủ (`data/shorts_hooks.json`, phụ đề
    tự động của Short ≥ 2,5× trung vị kênh) — như cách chấm tiêu đề. Mỗi Short lấy phương án đạt (code + không chùng + câu mở đủ
    hiểu) có câu mở xếp hạng cao nhất; đủ số Short đạt thì bỏ Short trượt, không lấp chỗ. Kiểm người chấm trên Số 1: câu mở Short
    52 % xếp 3/17, hai Short 22–24 % xếp 11 và 16 (`stories/001…/shorts/hook_calib.json`).
  - Tiêu đề / bìa / trần 179 s / khúc liền không đổi.
- Độ dài: tối đa 179 s (tính cả lặng đầu/cuối; chủ kênh 05/12/2026), đủ trọn một tình huống (mở – đẩy căng – treo). Quá 179 s thì tăng tốc đều cả Short giữ cao độ (atempo) tới
  ×1,3; vẫn quá = lỗi (cắt sớm hơn).
- Điểm cắt: kết ở cuối một câu trọn, ngay TRƯỚC kết quả; code kiểm câu lời giải là câu ngay sau điểm cắt và không có trong Short —
  lệch thì dời điểm cắt về ngay trước câu lời giải.
- Không đọc nguội CẢ Short để soát nội dung (chủ kênh 05/12/2026: Short là giọng gốc của video dài nên dư, dễ chặn oan) — đọc
  nguội chỉ cho câu mở (luật hook trên). Có Short không phương án nào đạt → chọn lại MỘT lần (câu mở khác / đoạn khác / điểm cắt
  khác); vẫn trượt → lấy bản tốt nhất + cảnh báo, không dừng. Tối đa 6 lượt model (`config/adapt.yaml → budget.shorts` 8).
- Kiểm kiểu lint (`shorts_plan.lint_plan`, lúc chọn và trong `titi qa`): ≥ 2 Short, không Short nào bắt đầu trước câu truyện đầu
  tiên hay chồng Short trước, liền (không thiếu câu giữa), lời giải ngay sau, ≤ 179 s; hai Short không chung trang tô.
- **Tiêu đề / nhãn trên Short** (chủ kênh 02/12/2026): tên truyện hiện TRỌN (không cắt "…"), **viết thường kiểu câu** — chỉ viết
  hoa chữ đầu câu (đầu tiêu đề, sau . ! ? kết câu, chữ đầu trong ngoặc kép) và tên riêng theo bảng Việt hóa (người, công ty, địa
  danh, tổ chức, "Ti Ti Audio"); xuống dòng **theo đúng luật ngắt dòng của thumbnail** (docs/THUMB.md §2): chỉ ngắt ở ranh giới cụm
  nghĩa (cụm thumbnail đã cắt cho chính câu móc đó, `upload/ab/*/spec.json`; không có thì cắt theo `compounds`), ưu tiên ranh giới
  mệnh đề (sau , : ; . ! ?), không ngắt giữa ngoặc kép, không dòng một chữ; không vì chữ to hơn mà bỏ ranh giới mệnh đề. Chữ không
  bao giờ chạm khung con dấu "Số N"/"Bài tập" (dòng ngang khung chỉ rộng tới mép trái khung). Code: `shorts.short_label`,
  `textnorm.sentence_case`, `art.text.splits2`.
- Hình: 9:16, tranh tô màu như video dài. KHÔNG phụ đề, KHÔNG chữ móc. MỖI Short có TRANG TÔ RIÊNG (chọn qua sổ chống trùng, không
  dùng chung giữa các Short, không lấy trang của video dài), số trang theo thời lượng đúng luật video dài.
- **Bìa Short** (chủ kênh 03/12/2026): mỗi Short một ảnh bìa 9:16 CÙNG MẪU thumbnail video dài (giấy trơn + mép xé + linh vật, nhãn
  "Ti Ti Audio · Số N"; KHÔNG nhãn "PHẦN k" — mỗi Short là một video độc lập, người xem muốn nghe ngọn ngành phải tự tìm
  video dài), chữ = tiêu đề của chính Short đó (in hoa, cụm đỏ, ngắt dòng theo luật thumbnail, ưu tiên
  ranh giới mệnh đề). Bìa đè lên `shorts.cover_frames` (5) khung ĐẦU của Short — không chèn thêm, không lệch tiếng; từ khung 6 giữ
  nguyên hình. Mục đích: TikTok / YouTube Shorts lấy khung đầu làm ảnh bìa → bìa phải đặc sắc, gây tò mò, kích thích bấm.
  **Vùng an toàn bìa Short** (chủ kênh 06/12/2026): lưới Shorts trang kênh / kệ Shorts cắt khung 9:16 còn ~2:3 (mất ~150 px mỗi đầu
  ở 1080×1920) → chữ + nhãn không lên trên y 200 (`config/thumb.yaml → short_cover.safe_top`); thiếu chỗ thì co chữ / nới mép xé.
- **Kết ngang, không kêu gọi**; metadata.md nhắc gắn "Video liên quan" trỏ về video dài + bình luận ghim.
- Tiêu đề Shorts (khi đăng): `móc ≤ 30 ký tự | Ti Ti Audio Số N`, không từ bạo lực (code kiểm; từ 05/12/2026 không còn lượt model đối chiếu tiêu đề Short với kịch bản — đi cùng đọc nguội đã bỏ).
- Đăng TikTok bản sạch (không watermark chéo nền tảng).

## 8. Duyệt
- **DUYỆT 1** (5–10 phút, chỉ khi verdict G2 đạt đúng mã băm script): đọc `adapt/report.md` (dòng cần duyệt, tỉ lệ, phủ dòng, lỗi còn lại), bảng Việt hóa `adapt/localization.md`, `family.md`, nghe thử hook. Duyệt trong chat: chủ kênh gõ "duyệt 1 số N" → agent chạy `titi approve N 1 --chat "<nguyên văn>"` (hoặc terminal, gõ lại số truyện); agent không tự duyệt.
- **DUYỆT 2** (10–15 phút): theo `REVIEW.md` — 3 phút đầu, 3 điểm ngẫu nhiên, 2 phút cuối, các câu giọng bị gắn cờ, chọn gói A/B (tiêu đề + thumbnail), xem Shorts.

## 9. Đọc số (sau đăng)
| Hình biểu đồ giữ chân | Sửa ở |
|---|---|
| Mất > 20% trong 15 s đầu | hook / thumbnail |
| Tụt đều 1–2%/phút | mật độ re-hook, đường năng lượng |
| Hố ở 40–60% | cắt nhịp giữa, thêm vòng lặp |
| Vách đứng ở một phút | nghe lại đúng mốc (giọng lỗi / nhịp hỏng) |
| Gai nhô lên | nhân bản motif đó |

Ngưỡng: giữ ở giây 30 ≥ 70% ổn, ≥ 80% rất tốt. Shorts: xem/lướt ≥ 75% tốt, < 60% đổi đoạn mở.

## 10. Chống reup
| Lớp | Cách làm | Máy kiểm |
|---|---|---|
| Chữ "Ti Ti Audio" trôi | Trôi chậm suốt video theo đường cong mượt, ngẫu nhiên nhưng xác định theo id truyện (mỗi video một đường, render lại y hệt), 20–40 px/s, opacity 0,14–0,24, xoay ±3°, scale 0,95–1,05, blend soft-light; 2–3 lần hiện kèm "Số N" vài giây. Né thẻ nhân vật/thẻ mốc thời gian khi thẻ đang hiện; video ngang không xuống dưới y 980 (thanh tua YouTube); Shorts chỉ trong x 60–940, y 250–1440. Cấu hình `visual.watermark`. | qa (safe-zone) |
| Câu nhắc tên kênh bằng giọng | 1 câu ≤ 5 s giữa video (sau phút 8, gần AD_BREAK đầu), vd "Bạn đang nghe Ti Ti Audio." + câu nhãn cuối truyện | lint |

**Sao lưu** (bằng chứng chỉ có giá trị khi còn file gốc khớp băm):
- Sau DUYỆT 2 mỗi truyện, chép nguyên thư mục `stories/<id>/` ra **ổ ngoài** và **một nơi cloud** (Google Drive / OneDrive). Ví dụ:
  `robocopy "D:\TI TI AUDIO\titi-audio\stories" "E:\TiTiAudio-backup\stories" /E /XO` (chỉ chép file mới/đổi).
- Giữ cả file dự án gốc: `script.txt`, `voice/lines/*.wav`, `upload/thumbnail_*.png` — reup không có các file này.

**Khi bị reup**:
- **YouTube**: YouTube Studio → **Bản quyền** (Copyright) → **Yêu cầu gỡ bỏ mới** (New removal request) → dán link video vi phạm,
  chọn video gốc của kênh, mốc thời gian trùng, cam kết. Đính kèm/nhắc bằng chứng nếu được hỏi (file dự án gốc ở trên).
- **Copyright Match**: khi kênh vào YPP, YouTube Studio → Bản quyền → tab **Kết quả trùng khớp** tự quét các bản đăng lại video
  dài của kênh; bật và xử lý (liên hệ / yêu cầu gỡ / lưu trữ) từ đó.
- **TikTok**: báo cáo vi phạm bản quyền qua biểu mẫu Intellectual Property của TikTok (Copyright infringement report), kèm link
  video gốc trên kênh và link vi phạm; bằng chứng như trên.
- Chữ trôi + câu nhắc tên kênh giúp chứng minh nguồn gốc nhanh và làm bản reup khó cắt sạch.

## 11. Chính sách kiếm tiền (YouTube)
Nguồn chính thức đã đọc ngày 02/12/2026: "Chính sách kiếm tiền trên kênh YouTube" —
https://support.google.com/youtube/answer/1311392?hl=vi (bản tiếng Anh `?hl=en`). Các mốc cập nhật ghi trên trang: 15/7/2025 (đổi
tên "repetitious content" thành "inauthentic content"), 10/3/2025, 3/3/2022. Trích ngắn bản tiếng Anh; diễn giải tiếng Việt kèm theo.

| Chính sách | Trang nói | Kênh làm gì | Máy kiểm |
|---|---|---|---|
| **Nội dung được sử dụng lại** (reused content) | "we allow reused content if viewers can tell that there's a meaningful difference between the original video" — áp dụng cả khi có phép của tác giả gốc. Không được kiếm tiền: "Content that exclusively features readings of other materials you did not originally create" | Sáng tác từ cốt (§2): nguồn chỉ là cốt, nhân vật, quan hệ, tuyến phụ, cú lật, kết là của kênh; không đọc bản dịch nào; lời bình riêng cuối truyện | luồng sáng tác (§2.7, chưa code); luồng cũ còn G2 `chép_bản_dịch` |
| **Nội dung không chân thực** (inauthentic, trước là repetitious) | Phải "Not be mass-produced, generic, repetitive, or manipulative"; vi phạm: nội dung "made with a template", "AI-generated content made with generic or unoriginal templates giving the impression of mass production" | Mỗi truyện một bảng Việt hóa, gói thể loại, lời bình riêng (dán được cho truyện khác → loại); tiêu đề không lặp khuôn của các video gần nhất (docs/TITLE.md) | lời bình: code (tên nhân vật) + model rẻ "dán được cho truyện khác không"; tiêu đề: `title.write.own_recent` |
| **AI / giọng tổng hợp** | Trang không có luật riêng cho giọng AI hay đọc bằng máy. Vi phạm: "Image slideshows, templated storylines, or scrolling text with minimal or no narrative, commentary, or educational value"; được phép khi sản phẩm có giá trị sáng tạo riêng | Có lời kể riêng + lời bình; mô tả video ghi "Giọng đọc AI (VieNeu-TTS)" (§3) | — |
| **Nhân vật AI về chủ đề nhạy cảm** | Không được kiếm tiền: "AI personas giving legal advice or interpreting laws" | Lời bình KHÔNG nhắc điều luật (chủ kênh 02/12/2026, bỏ `config/laws.yaml`), chỉ nói về nhân vật và câu chuyện | code: câu khớp `comment.law_markers` → bỏ; G2 `lời_bình_luật` |
| **Biến đổi đáng kể** | Ví dụ được phép: phê bình, bình luận bằng giọng, "Edited footage from other creators where you add a storyline and commentary", "A scene from a movie where you've rewritten the dialog and changed the voiceover" | Viết lại thoại + lời kể bằng giọng của kênh, thêm lời bình; giữ gói bằng chứng quy trình (bản dịch chuẩn → bản viết lại → lời bình, `stories/<id>/proof/`, ngoài git) để trình khi bị xét lại | QA đạt → `titi/proof.py` (không chặn luồng) |

**Đọc lại 07/12/2026** (cập nhật 16/07/2026, theo bài tổng hợp): "inauthentic content" tách 3 loại không kiếm tiền — nội dung chung
chung / lặp lại (khuôn, "characters put in the same situation over and over again with the same outcome"), nội dung gây khó chịu /
thao túng cảm xúc không có phần giải quyết, nhân vật AI làm chuyên gia về sức khỏe / tài chính / pháp luật. Người duyệt xét CẢ KÊNH.
Kết luận chủ kênh: chuyển thể hai bước vẫn là đọc lại truyện người khác → bỏ, chuyển sang sáng tác từ cốt (§2).
"70% chất riêng" lan truyền trong cộng đồng KHÔNG có trong chính sách.

Chưa đọc: blog.youtube, youtube.com/howyoutubeworks, trang khai báo nội dung chỉnh sửa / tổng hợp (là luật công bố, không phải
chính sách kiếm tiền). Trang chính sách đổi → đọc lại, cập nhật bảng này và ngày đọc.

---

# PHỤ LỤC — Kiến thức kỹ thuật viết (chủ kênh 09/12/2026; dùng cho §2)

## Phụ lục A. 16 kỹ thuật truyện ngắn

Viết truyện ngắn giống bắn tỉa, không phải đánh trận dài ngày. Không có hàng trăm trang để dựng thế giới hay giải thích dài dòng, nên phải dùng kỹ thuật sắc bén để khóa chặt sự chú ý trong vài nghìn chữ.

### Nhóm 1 — Tạo tò mò ngay lập tức

1. **Tảng băng trôi (Iceberg Theory).** Chỉ viết 10% trên bề mặt (hành động, lời thoại ngắn), giấu 90% lý do và cảm xúc bên dưới. Khoảng trống buộc người đọc tự suy diễn và đọc tiếp để tìm manh mối.
2. **Hố thông tin ở câu mở đầu.** Ném ra một sự thật phi lý, một nghịch lý hoặc một hậu quả bất thường ngay câu đầu, không giải thích. Ví dụ: "Tôi đã dự đám tang của chính mình vào thứ Ba tuần trước, và người khóc to nhất lại là kẻ tôi chưa từng gặp."
3. **Khẩu súng của Chekhov.** Cài một chi tiết nhỏ, tưởng vô hại ở đầu truyện (vết sẹo, lọ thuốc, thói quen lạ). Cuối truyện, khi chi tiết đó bất ngờ thành chìa khóa gỡ nút thắt, người đọc vỡ òa.
4. **Treo lơ lửng câu hỏi (Micro-tension).** Đừng chỉ giữ một bí ẩn lớn cho cuối truyện. Đoạn nào cũng cần mâu thuẫn nhỏ, ví dụ hai nhân vật nói chuyện nhưng mỗi người giấu một mục đích riêng, để người đọc luôn phải dò xét.

### Nhóm 2 — Đẩy cao trào, kiểm soát nhịp

5. **Đồng hồ đếm ngược (Ticking Clock).** Đặt nhân vật vào giới hạn thời gian hoặc không gian chật hẹp. Áp lực bên ngoài ép bản chất thật của nhân vật lộ ra nhanh.
6. **Quy tắc số 3 (Rule of Three).** Xung đột leo thang qua 3 nấc: lần đầu thử thách nhẹ, lần hai thất bại đau hơn, lần ba sinh tử hoặc đánh đổi tất cả.
7. **Biến tấu độ dài câu (Pacing Control).** Lúc êm ả hoặc cần chiều sâu tâm lý thì dùng câu dài, nhiều vế. Lúc cao trào, hành động, hoảng loạn thì dùng câu cực ngắn, bỏ liên từ.
8. **Cú lật nhận thức (O. Henry Twist).** Twist đẳng cấp không phải kiểu "hóa ra hung thủ là người khác". Twist đẳng cấp là một chi tiết ở cuối đảo lộn ý nghĩa của cả câu chuyện vừa nghe, khiến người ta muốn nghe lại từ đầu.

### Nhóm 3 — Đột phá, khác biệt

9. **Người kể không đáng tin (Unreliable Narrator).** "Tôi" kể rất hợp lý, nhưng qua kẽ hở trong lời thoại của nhân vật khác, người đọc dần nhận ra người kể đang nói dối, bị ảo giác, hoặc chính là kẻ phản diện.
10. **Tài liệu giả (Epistolary / Found Footage).** Lắp ghép truyện từ tin nhắn, biên bản, nhật ký, hóa đơn, bình luận mạng. Cách này tạo cảm giác chân thực.
11. **Lạ hóa góc nhìn (Defamiliarization).** Kể chuyện quen qua lăng kính xa lạ, ví dụ một đứa trẻ, một đồ vật, một người ngoài cuộc nhìn lần đầu.
12. **Đảo ngược mô-típ (Subverting Tropes).** Mượn một kịch bản cũ ai cũng biết để đánh lừa kỳ vọng, rồi bẻ sang hướng trái với mô-típ nhưng hợp với tâm lý người.

### Nhóm 4 — Cá tính, chất riêng

13. **Chi tiết đắt thay tính từ (Show, Don't Tell).** Bỏ những câu như "anh ta rất buồn". Thay bằng chi tiết quan sát, ví dụ: "Anh ta gõ ngón tay lên mặt bàn suốt hai tiếng, ly cà phê đá đã tan thành nước trong veo."
14. **Giọng kể có thái độ (Distinctive Voice).** Không kể giọng trung lập như bản tin. Giọng phải có thái độ rõ, cách dùng từ và nhịp câu đúng tính nhân vật.
15. **Hình ảnh xuyên suốt (Motif).** Một vật hoặc hiện tượng lặp lại (vết nứt rộng dần, tiếng đồng hồ, một mùi) để phản chiếu thay đổi trong nội tâm mà không cần nói thẳng.
16. **Kết mở ám ảnh (Lingering Ending).** Cắt truyện ngay khi cảm xúc vừa chạm đỉnh. Tuyệt đối không viết thêm đoạn giải thích hay rút bài học đạo lý.

## Phụ lục B. 18 mạch kể trong điện ảnh

Cách xếp dòng thời gian quyết định nhịp, cảm xúc và đẳng cấp. Các hướng được đánh giá cao nhất: 3 hồi (chuẩn thương mại), Kishōtenketsu (tinh tế kiểu Á Đông), phi tuyến tính, và đa dòng thời gian song song.

### Nhóm 1 — Tuyến tính kinh điển

1. **3 hồi.** Thiết lập 25%, đối đầu và phát triển 50%, giải quyết cao trào 25%. Ví dụ: *The Godfather*, *Star Wars*.
2. **Hành trình anh hùng.** 12 bước: rời thế giới bình thường, gặp người dẫn đường, thử thách sinh tử, chạm đáy, trở về với tâm thế mới. Ví dụ: *The Lord of the Rings*, *The Matrix*.
3. **5 hồi.** Giới thiệu, khởi phát, cao trào, suy thoái, kết cục, theo kịch Shakespeare. Hợp với truyện nhiều tuyến, bi kịch sâu. Ví dụ: *The Dark Knight*, *Inglourious Basterds*.
4. **Khởi – Thừa – Chuyển – Hợp (Kishōtenketsu).** Không cần đối kháng ngay từ đầu, phát triển tự nhiên, rồi phần "Chuyển" bẻ lái, lật ngược ý nghĩa trước đó. Ví dụ: *Parasite*, *My Neighbor Totoro*.
5. **Thời gian thực.** Thời lượng kể bằng thời gian trôi trong truyện. Tạo ngột ngạt, chân thực. Ví dụ: *1917*, *Before Sunset*, *Birdman*.

### Nhóm 2 — Phi tuyến tính

6. **Khởi đầu giữa cao trào (In Medias Res).** Mở bằng một cảnh giữa truyện để câu chú ý, rồi quay ngược lại. Ví dụ: *Fight Club*, *City of God*.
7. **Truyện lồng truyện (Frame Story).** Nhân vật ở hiện tại kể lại quá khứ, tạo độ lùi cảm xúc. Ví dụ: *Titanic*, *Forrest Gump*.
8. **Đảo ngược thời gian.** Kể từ kết cục về khởi đầu. Biết kết quả, không biết lý do. Ví dụ: *Memento*.
9. **Mảnh ghép phi tuyến tính.** Xếp cảnh theo logic cảm xúc hoặc chủ đề thay vì thời gian. Ví dụ: *Pulp Fiction*, *Oppenheimer*.
10. **Vòng lặp thời gian.** Mạch phát triển theo thay đổi của nhân vật qua mỗi vòng. Ví dụ: *Groundhog Day*.
11. **Hiệu ứng Rashomon (đa góc nhìn).** Một sự kiện kể nhiều lần qua nhiều người, mỗi lần thêm hoặc mâu thuẫn chi tiết. Ví dụ: *Rashomon*, *Knives Out*.

### Nhóm 3 — Đa tuyến, phân mảnh

12. **Đa tuyến hội tụ (Hyperlink).** Nhiều câu chuyện song song tưởng không liên quan, va nhau ở cao trào. Ví dụ: *Babel*, *Crash*.
13. **Song song nhiều dòng thời gian.** Cắt chuyển giữa các mốc để tương phản hoặc đẩy cao trào đồng bộ. Ví dụ: *Dunkirk*, *The Godfather Part II*.
14. **Lồng tầng (Nested).** Nhiều lớp thực tại lồng nhau. Ví dụ: *Inception*.

### Nhóm 4 — Vòng tròn, nghệ thuật

15. **Vòng tròn.** Kết ở đúng nơi bắt đầu, nhưng nhân vật hoặc góc nhìn đã đổi. Ví dụ: *Arrival*, *12 Monkeys*.
16. **Dòng ý thức.** Trôi theo ký ức, suy nghĩ, cảm xúc. Ví dụ: *Eternal Sunshine*.
17. **Lát cắt cuộc sống.** Không cao trào hay phản diện rõ, ghi lại đời thường. Ví dụ: *Boyhood*, *Roma*.
18. **Kết mở.** Dẫn chặt tới giây cuối rồi cắt trước đáp án, nhường quyền phán xét cho người xem. Ví dụ: *No Country for Old Men*, *Memories of Murder*.
