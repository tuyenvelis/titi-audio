# Bộ luật Ti Ti Audio

**Mối chung của mọi luật.** Mỗi luật chỉ ghi đầy đủ ở MỘT chỗ theo bảng dưới; nơi khác chỉ trỏ tới, không chép lại. Ngưỡng nằm ở
config, đổi ở đó chứ không sửa code. Hai chỗ nói khác nhau thì chỗ ghi trong bảng này là đúng, chỗ kia phải sửa.

| Chủ đề | Luật ghi ở | Ngưỡng, danh sách | Prompt nhận luật | Code kiểm |
|---|---|---|---|---|
| Ngách, nguồn truyện | §1; cách săn: docs/DISCOVER.md | `pipeline.yaml → discover` | `discover_*.md` | `titi/discover*.py` |
| Viết truyện | §2, Phụ lục C | `pipeline.yaml → rules`, `adapt.yaml`, `names.yaml`, `trends.yaml`, `vn_context.yaml`, `vn_guard.yaml` | `write_*.md` (lấy nguyên văn) | `titi/write/`, `titi/lint.py`, `titi/kinship.py`, `titi/adapt/gates.py` |
| Giọng, âm thanh | §3, §4; cách làm: docs/VOICE.md | `pipeline.yaml → tts, timeline, mix`, `voices.yaml`, `lexicon.yaml` | — | `titi/tts.py`, `titi/mix.py`, `titi/qa.py` |
| Hình | §5; cách làm: docs/VISUAL.md | `art.yaml`, `pipeline.yaml → visual` | — | `titi/art/`, `titi/qa.py` |
| Viết tiêu đề | §6.1 | `title.yaml` | `title_write.md`, `title_fix.md` (lấy nguyên văn) | không chấm hay dở |
| Lọc tiêu đề, 3 gói A/B, đổi tiêu đề, học từ số liệu | docs/TITLE.md | `title.yaml` | `title_facts.md` | `titi/hooks.py`, `titi/iq/title_kb.py` |
| Ảnh bìa | docs/THUMB.md | `thumb.yaml`, `thumb_b.yaml` | `thumb.md` | `titi/thumb.py`, `titi/thumb_b.py` |
| Mô tả, chương, tag | §6; từ khóa, giờ đăng: docs/IQ.md | `channel.yaml` | `seo_*.md`, `adapt_seo.md` | `titi/seo.py` |
| Shorts (đang tạm ngưng) | §7 | `pipeline.yaml → shorts` | `shorts_*.md` | `titi/shorts_plan.py`, `titi/shorts.py` |
| Duyệt | §8 | — | — | `titi/cli.py` |
| Đọc số, chống reup, kiếm tiền | §9, §10, §11 | `pipeline.yaml → visual.watermark` | — | `titi/qa.py`, `titi/proof.py` |
| Agent làm việc thế nào | CLAUDE.md | — | — | — |
| Từng bước chạy ra sao, tệp nằm ở đâu | docs/PIPELINE.md | — | — | — |
| Luồng chuyển thể cũ (`--chuyen-the`) | docs/ADAPT.md | `adapt.yaml` | `adapt_*.md` | `titi/adapt/` |

Chữ *(máy)* hoặc cột **Máy kiểm** cho biết luật nào có code kiểm (lint = trước DUYỆT 1, qa = trước DUYỆT 2).

## 1. Ngách và kênh
- Kênh chính: hào môn, đại gia, dòng tộc, gia đình quyền quý, công sở, hiện đại Việt Nam. Kênh 2 (cổ trang Việt) để dành.
- **CHỈ LÀM TRUYỆN HIỆN ĐẠI ĐƯƠNG THỜI** (chủ kênh 05/12/2026): truyện cổ trang, dân quốc, niên đại (thập niên 50–90), giả
  tưởng / xuyên không → không làm. **Ngoại lệ: trọng sinh được làm** (chủ kênh 29/12/2026) khi cả kiếp trước lẫn kiếp này đều ở Việt Nam
  đương thời; luật dựng ở 2.3. *(máy: `titi discover`, model chấm `thoi_dai`, `discover.allowed_eras`; luồng cũ
  `--chuyen-the` chặn thêm ở G0, `rules.source_eras`)*
- Nguồn: truyện đang nổ trên Bilibili (`titi discover`) và nguồn khác, CHỈ LẤY CỐT; truyện là tự sáng tác (§2).

## 2. Kịch bản = SÁNG TÁC TỪ CỐT
Đây là nơi duy nhất ghi luật viết truyện; prompt lấy nguyên văn từng mục (`titi/write/rules.py`). Phụ lục A, B chỉ để tham khảo;
chỗ nào trái mục 2 thì theo mục 2.
Truyện viết theo luật này để tham khảo: `docs/sangtac/ghi-so/` (dàn, truyện, kết quả soát).

### 2.1 Nguyên tắc
- **Truyện là của kênh.** Nguồn nào (Bilibili, truyện chữ, Reddit, báo, diễn đàn) cũng chỉ lấy CỐT: tiền đề, xung đột. Nhân vật,
  quan hệ, tuyến phụ, cú lật, kết là của kênh. Không dịch, không bám câu, không so với nguồn. Lý do: chính sách kiếm tiền YouTube
  không trả tiền cho nội dung đọc lại tác phẩm người khác và nội dung rập khuôn (§11).
- **Chỉ truyện hiện đại đương thời ở Việt Nam.** Thủ tục, giá cả, địa danh, khí hậu đúng đời thật.
- **Logic là gốc.** Truyện hay mà vô lý là hỏng. Logic chốt ở dàn, trước khi viết một câu văn.
- **Truyện nghe, không phải phim.** Người nghe chỉ có lời: phải luôn biết đang ở đâu, với ai, chuyện gì.
- **Không công thức.** Kỹ thuật và truyện mẫu là vốn để dùng, phá, trộn. Mỗi truyện có ít nhất một chỗ mới so với truyện trước
  của kênh. Kiểu mở, kiểu mạch, mưu xương sống, kiểu nhân vật chính không trùng 3 truyện gần nhất.
- **Độ dài theo truyện.** Không ép phút, không độn. Không chia chương, đọc liền một mạch.
- **Không giảng.** Người nghe học qua việc nhân vật làm, không qua lời giảng.

### 2.2 Quy trình
Thiết kế trước, viết sau. Chưa qua bước 5 thì chưa viết câu văn nào.

| # | Bước | Làm gì | Luật |
|---|---|---|---|
| 1 | Hồ sơ sự thật | Chuyện thật xảy ra theo thời gian, kể cả phần người kể không thấy | 2.3 |
| 2 | Nhân vật | Mỗi người muốn gì, sợ gì, biết gì, không ai cản thì làm gì | 2.3 |
| 3 | Cho chuyện tự chạy | Chuỗi bước của người kể và phản ứng của đối thủ, có mưu | 2.3, 2.4 |
| 4 | Kiểm hấp dẫn | Kiểm trên chuỗi sự kiện, chưa có văn | 2.3 |
| 5 | Tự kiểm dàn | Rà 1–4 từ đầu tới cuối; chỗ nào chưa thông thì sửa dàn, lặp tới khi thông; vá không được thì dựng lại mắt xích hỏng và các bước sau nó (2.8 bước 3) | 2.3 |
| 6 | Viết | Theo dàn, từng cảnh bằng mắt người kể | 2.5 |
| 7 | Soát | Theo bảng 2.7; sai câu nào sửa câu đó (2.6) | 2.7 |
| 8 | Người đọc độc lập | MỘT lượt: một tác tử chưa thấy dàn đọc truyện như người nghe lần đầu, liệt kê mọi chỗ vô lý, khó hiểu, mâu thuẫn, nhạt. Sai câu nào sửa câu đó, một vòng; lỗi còn lại ghi cảnh báo cho DUYỆT 1 (CEO chốt 17/12/2026) | 2.7 |

Dàn lưu kèm truyện. Truyện viết tay để ở `docs/sangtac/<tên>/` (dan.md, truyen.md, soat.md). Chủ kênh không duyệt dàn; agent tự
kiểm (chủ kênh 15/12/2026).

### 2.3 Dàn
**Hồ sơ sự thật.** Ghi theo dòng thời gian mọi chuyện thật, kể cả phần người kể không thấy: phản diện làm gì, khi nào, vì sao,
bằng cách nào. Kế hoạch của phản diện phải tự chạy được tới đích nếu không ai cản. Tiền, giấy tờ, luật, thủ tục phải chạy được
ngoài đời Việt Nam; không chắc thì tra, không bịa. Mọi con số (tiền, ngày, tuổi, số năm, số kỳ) bấm máy và ghi phép tính vào dàn.

**Nhân vật.** Bảng: tên, tuổi, vai, nghề, quan hệ; muốn gì, sợ gì; lúc truyện mở biết gì và không biết gì; nếu không ai can thiệp
thì sẽ làm gì. Tuổi, nghề, học vấn, số năm khớp đời thật và khớp nhau. Nhân vật chính có thể có "chế độ" (lười, mê tiền, lạc
quan…), có thể có thân phận ngầm, có thể là người bình thường gặp chuyện; đổi giữa các truyện. Nhân vật phụ không có tật.

**Chuỗi bước.** Mỗi bước ghi: người kể biết gì trước bước đó, **biết từ đâu**, làm gì, đối thủ phản ứng gì, kết quả.
- Người kể chỉ hành động dựa trên điều đã thấy, đã nghe. Điều đoán thì người kể biết là mình đoán, và đi kiểm.
- Đối thủ không đứng yên chờ thua. Mỗi bước của phe chính, đối thủ phản ứng theo mục tiêu của họ.
- Không thắng nhờ trùng hợp: người cần tới tự dưng có mặt, nói đúng câu cần nói, bằng chứng tự rơi vào tay. Phe chính phải tự tạo
  ra cơ hội và trả giá cho nó.
- Có mưu (2.4). Phe chính hợp pháp.
- **Trọng sinh** (nhân vật sống lại, trở về một mốc trong đời mình) là điều phi thực DUY NHẤT được phép; mọi thứ khác vẫn đúng đời thật.
  Hồ sơ sự thật ghi riêng hai dòng thời gian: kiếp trước xảy ra gì, trở về mốc nào, kiếp này khác từ đâu. "Biết từ đâu" được là "kiếp trước
  đã thấy", nhưng chỉ những gì nhân vật thật sự đã thấy, đã nghe ở kiếp trước. Kiếp này đã đổi thì người khác cũng phản ứng khác, nên điều
  biết trước có lúc sai. Biết trước không phải bằng chứng: muốn thắng vẫn phải tự tìm chứng cứ.

**Cảnh = màn đối đầu** (chủ kênh 27/12/2026: dàn dồn sự việc thì văn thành kể tóm, thoại 21%, truyện vụn). Mỗi cảnh một
chỗ, một lúc, MỘT cuộc đối đầu trực diện (gặp mặt hoặc qua điện thoại), ghi:
- ai muốn gì từ ai (`muon`), ai hoặc cái gì cản (`can`);
- 3–5 nước qua lại (`nuoc`): mỗi nước một người nói hoặc làm gì, bên kia đáp thế nào — đây là phần sẽ diễn bằng thoại;
- điểm lật cuối cảnh (`lat`): tình thế đổi ra sao; câu chốt (`cau_chot`): một câu thoại đắt của màn.
Hai cuộc đối đầu khác người hoặc khác buổi là hai cảnh, không gộp. Chuyện ngoài màn (đi đường, qua ngày, việc vặt) là câu nối ngắn
trong `summary`, không thành cảnh. Code chặn cảnh thiếu ô hoặc ít hơn 3 nước.

**Kiểm hấp dẫn** (trên chuỗi sự kiện, chưa có văn):
- Câu hỏi nào giữ người nghe, tới đâu mới trả lời?
- Mỗi bước có làm tình hình xấu đi hoặc đổi hướng không? Có màn nào chỉ để kể cho có không?
- Phe chính có lúc thua thật không? Đối thủ có ít nhất một lần suýt thắng không?
- Cú lật đã được cài từ trước chưa? Người nghe có đoán ra quá sớm không?
- Có hài, có bi, có tình gắn với nhân vật không?
- Chỗ mới so với truyện trước của kênh là gì?

**Tự kiểm dàn.** Rà lại từ đầu tới cuối: bước nào thiếu "biết từ đâu", kế hoạch phản diện có chỗ không chạy, có trùng hợp, có câu
hỏi kiểm hấp dẫn trả lời không được, có con số chưa bấm máy, thì sửa dàn. Thông hết mới viết.

### 2.4 Mưu
- **Truyện nào cũng có mưu.** Truyện kinh doanh, hào môn, đấu trí: xương sống là 3–5 nước mưu nối nhau, kèm ít nhất một bài học
  Tam Quốc. Truyện gia đình, tình cảm, văn phòng: ít nhất 1–2 nước, dùng để xử lý một tình huống cụ thể (đòi nợ, bị chèn ép, bị tố
  oan, chia tài sản…). Gốc: 36 kế và Tam Quốc (Phụ lục C).
- **Không gọi tên.** Trong truyện không có chữ "36 kế", "binh pháp", "Tam Quốc", tên kế, tên nhân vật cổ, điển tích. Người nghe chỉ
  thấy nhân vật làm. Mỗi nước mưu nói ra nhiều nhất một câu, bằng lời đời thường, do nhân vật nói đúng lúc.
- **Người nghe học được cách xử lý.** Gắn với tình huống đời thường (hợp đồng, nhà cung cấp, sếp, đối tác, họ hàng, hàng xóm).
  Người nghe thấy rõ điều kiện, cách làm, cái giá.
- **Phe chính hợp pháp, có đạo.** Không lừa đảo, không phạm pháp, không phá hợp đồng; thắng vì hiểu người và để đối thủ tự sai.
  Phản diện được dùng mưu bẩn nhưng thua vì lỗ hổng của chính họ. Không nêu tội danh, điều luật.
- **Mưu có giá.** Nước nào cũng làm nhân vật mất một thứ (danh dự, tiền, tình thân, thời gian) và có lúc suýt hỏng.
- Dàn ghi bảng: nước đi → gốc (kế / Tam Quốc) → câu nhân vật nói → điều người nghe dùng được. Phần "dùng được" đưa vào mô tả
  video hoặc bình luận ghim, không đọc trong truyện.

### 2.5 Viết
**Mở đầu.**
- 60 giây đầu người nghe phải biết: ai kể, ở đâu, chuyện gì, vì sao đáng nghe. Câu móc phải nói rõ người, việc, hậu quả; không đánh
  đố. Không chào hỏi, không giới thiệu kênh trước câu móc.
- Kiểu mở để chọn và đổi giữa các truyện: vài câu nén tình huống (có thể hé luôn kết quả, người nghe ở lại để xem diễn ra thế nào);
  người kể tự giới thiệu kèm một nghịch lý; vào thẳng một tình huống. Sau phần mở là một cảnh cụ thể có người, có chỗ, có việc
  đang xảy ra.
- Câu nhãn "Đây là Ti Ti Audio, truyện số N" đặt ngay sau câu móc.

**Nhân vật.**
- Nhân vật ra mặt lúc nào giới thiệu lúc đó, một hai câu: tên, vai hoặc quan hệ với người kể, một chi tiết để hình dung (dáng,
  tuổi, giọng, trang phục, việc đang làm). Không giới thiệu theo danh sách; ngoại lệ duy nhất là nhóm tối đa 4 vai chính cùng hành
  động ngay cảnh đầu.
- Nhân vật phụ không có tật. Tính cách lộ qua việc họ làm, câu họ nói. Chỉ cho một nét riêng khi nét đó là chuyện của màn họ xuất
  hiện; hết màn thì thôi. Nhãn ví von cho phản diện là tùy chọn, tối đa một nhãn.
- Lý lịch nhân vật chính có thể lộ dần, mỗi chi tiết lộ đúng lúc nó tạo ra hoặc gỡ tình huống, không mâu thuẫn nhau.
- Nhân vật quay lại sau quãng dài vắng mặt: nhắc một chi tiết nhận diện.

**Người kể và dòng thời gian.**
- Mỗi cảnh viết bằng mắt người kể, chỉ dùng điều người kể đã biết tới lúc đó. Người kể không khẳng định điều mình chỉ đoán.
- Không thêm sự kiện, nhân vật, thông tin ngoài dàn. Thấy cần thì quay lại sửa dàn.
- Đi theo dòng thời gian. Không chen câu nhảy tới tương lai giữa cảnh ("mười tháng sau tôi mới biết"). Không lùi về rồi kể lại
  một chi tiết đã kể. Lùi về quá khứ chỉ để giải thích điều vừa xảy ra, ngắn.
- Không bắt nhân vật hỏi điều họ đã biết để giải thích cho người nghe. Cần giải thích thì người kể tự kể, bằng giọng của người kể.
- Hành động nào cũng có lý do thật (chuyển khoản thì không đi lấy thẻ; rời phòng thì có việc để rời).

**Cho người nghe hiểu.**
- Từ nghề, từ chuyên môn giải bằng lời thường ngay lần đầu, lồng vào câu kể hoặc thoại, có thể ví với thứ quen ("giống sang lại
  sạp đẹp ở cửa chợ").
- Tả cho người nghe thấy được: kích thước, màu, mùi, âm thanh, so với vật quen. Không hình ảnh mơ hồ.
- Chỉ giấu động cơ và bí mật, không giấu bối cảnh.

**Giọng và câu chữ.**
- Văn nói, như một người ngồi kể cho người khác nghe, đúng phương ngữ người kể. Câu đủ chủ vị, có từ nối (thì, mà, nên, rồi, vậy
  mà, hồi đó). Giọng có thái độ, không giọng bản tin.
- Câu cụt chỉ ở chỗ cười hoặc chỗ căng. Không câu sượng, nói tắt kiểu văn viết cứng.
- Không câu độn ("chuyện này nói ra thì dài…"), không câu giảng lại điều người nghe vừa nghe. Chuyển cảnh bằng nội dung cảnh mới
  hoặc một mốc thời gian.
- Phản ứng tả bằng mặt, tay, giọng, không bằng tính từ cảm xúc.
- Con số cụ thể dùng được làm chỗ cười và làm bằng chứng. Số viết bằng chữ.
- Câu lặp thương hiệu tối đa một câu, của người kể, gọi lại 2–3 lần ở chỗ đắt. Câu cửa miệng chỉ đặt đúng ngữ cảnh.
- **Câu trend:** có thì đặt vào thoại khi hợp nhân vật (tuổi, vai) và hợp cảnh; không hợp thì thôi. Không định mức, không chêm
  cho có.
- Thử bằng tai: đọc to từng đoạn, chỗ nào cụt, sượng, như gạch đầu dòng thì viết lại.

**Mạch và nhịp.**
- Truyện là chuỗi màn. Kiểu màn để chọn: phản diện ra chiêu, phe chính gỡ (có thể leo ba nấc); mỗi màn một người hay một việc mới
  tới; mỗi màn một lần thử tình cảm. Màn nào cũng có một cú vả, một chỗ cười hoặc một chỗ nghẹn.
- Mạch nền hợp audio: tuyến tính, có thể mở giữa cao trào hoặc truyện lồng truyện, có đồng hồ đếm ngược. Phi tuyến tính nặng chỉ
  dùng khi người nghe không lạc.
- Cài chi tiết trước, dùng sau (súng Chekhov). Cú lật phải công bằng: mọi manh mối đã xuất hiện trước đó.
- **Màn đối đầu diễn bằng thoại.** Các nước qua lại của dàn viết thành lời qua lại của nhân vật, không kể tóm ("má chửi một hồi",
  "tôi giải thích mãi"). Lời dẫn để dựng chỗ, tả mặt / tay / giọng, nội tâm ngắn của người kể và nối thời gian; một khúc lời dẫn
  liền không quá ~90 giây (chừng mười hai câu). Cả truyện thoại thường chiếm 40–60%, câu dẫn ≤ 35 âm tiết, câu thoại ≤ 25.
- Tài liệu giả (tin nhắn, điều khoản, thông báo) đọc ngắn, nguyên văn. Motif nên là âm thanh hoặc mùi.
- Kiến thức nghề cho người nghe thấy nhân vật làm, không giảng.

**Kết.**
- Kết bằng hình ảnh, hành động hoặc câu thoại; tốt nhất là gọi lại một chi tiết cài từ đầu. Không giảng đạo lý, không khẩu hiệu;
  tối đa một câu rút ý, nói bằng giọng nhân vật.
- Sau kết: lời bình riêng (2.6), một câu hỏi bình luận, câu nhãn.

### 2.6 Luật máy kiểm
Áp cho mọi kịch bản. Ngưỡng ở `config/pipeline.yaml → rules`.

| Luật | Máy kiểm |
|---|---|
| Chỉ truyện hiện đại đương thời | discover (`allowed_eras`) |
| Thời tiết theo khí hậu Việt nơi đặt truyện (`config/vn_context.yaml` climate), không tuyết / băng giá trừ vùng núi cao | người đọc độc lập |
| Tên người do code bốc (`config/names.yaml`): không tên AI hay dùng, không họ phiên âm Trung, không tên đã dùng, tên gọi không bao giờ là số / thứ (Hai, Ba, Út…); thứ trong nhà ghi vào vai nhân vật (chú Ba, anh Hai; thím Ba là vợ chú Ba; gọi theo con được) (chủ kênh 18/12/2026); tên công ty kiểu Việt; địa danh KHÔNG gò bó: mọi nơi dàn dùng và địa danh Việt quen gọi (`config/vn_places.yaml`) đều được, cặp khu – thành phố nói đủ một lần rồi chỉ nói một vế. Từ 7/2025 Việt Nam bỏ cấp quận / huyện và sáp nhập tỉnh: tên cũ chỉ dùng như cách gọi quen miệng | cổng |
| Đơn vị tiền chỉ ĐỒNG, CHỈ / CÂY VÀNG (1 cây = 10 chỉ), ĐÔ LA (Mỹ). Số tiền đặt ở dàn, đúng giá trị thật ở Việt Nam, giữ tương quan giữa các khoản | cổng (`tiền`) |
| Luật / thủ tục Việt tra `config/vn_context.yaml` (có nguồn + ngày); không viết điều `must_not` | model kiểm dàn (`thủ_tục`) |
| Không dấu vết Trung (`vn_guard.yaml → cn_traces`), không chữ Hán, không tên viết hoa ngoài bảng, từ Latin có cách đọc (lexicon), số viết bằng chữ | cổng (chặn) |
| Hán-Việt: được dùng từ phổ thông và từ khóa thể loại (trọng sinh, thiên kim, hào môn, tổng tài, trà xanh, tiểu tam, vả mặt…); nghĩa tương đương thì ưu tiên thuần Việt; Hán-Việt hiếm / chồng nhiều từ một câu bị báo | cổng (`hán_việt_khó`) |
| Lời gọi tên đứng một mình ("Tú,") chung một dòng với câu sau của cùng người nói | lint (`gọi_tên_lẻ`) |
| Người lên tiếng phải có mặt trong cảnh; không ai biết bí mật trước cảnh họ biết; không thời gian nhập nhằng, không khoảng thời gian mâu thuẫn | cổng (`có_mặt`, `biết_sớm`, `thời_gian`, `mốc_thời_gian`) |
| 40 giây đầu không chào hỏi; tên kênh chỉ có trong câu nhãn ngay sau câu móc (2.5); câu mở giống ≥ 80% một câu trong 5 phút sau = lỗi | lint + cổng |
| Kết không khẩu hiệu / bài học (`ending.slogan_patterns`); kết → câu hỏi bình luận → câu nhãn | cổng + lint |
| Lời bình cuối truyện (~1–2 phút, trước câu nhãn): góc nhìn riêng về nhân vật và câu chuyện; không nhắc điều luật, tội danh, mức án; dán được cho truyện khác thì loại | code + model rẻ |
| Nhịp: một mức năng lượng ≤ 4 phút; lời dẫn liền ≤ 90 giây; thoại 40–60%; câu dẫn ≤ 35 âm tiết, thoại ≤ 25 | lint (cảnh báo) |
| Không [ENV], không [SFX] (chỉ giọng) | lint (chặn) |
| Lần đầu nhân vật được nhắc tên hoặc lên tiếng: câu đó / câu trước nói tên + vai (`role_short`) | người đọc độc lập |
| Cây gia phả (`titi/kinship.py`, `config/kinship.yaml`): một bố một mẹ, không vòng, họ khai sinh, tuổi bố mẹ ≥ con + 16; mẹ kế / cha dượng: con riêng gọi "dì" / "dượng", xưng "con"; con ngoài giá thú gọi vợ của bố "dì"; mẹ nuôi / bố nuôi chỉ khi có nhận nuôi thật và không máu mủ; người thân không tên vẫn có trong cây, gọi bằng danh xưng họ hàng; giận thì "tao / mày" kể cả người nhà, nguôi thì về xưng hô của bảng; đổi cách gọi phải có mốc; anh chị em cùng cha khác mẹ gọi như ruột; người kể ngôi thứ nhất nhắc họ hàng bằng danh xưng của cây | cổng + lint (chặn) |
| Xưng hô ngoài gia đình: mỗi cặp có thoại một cách, theo tuổi + quan hệ, hai chiều đối xứng (`PAIR_OK`); người lớn tuổi đối đầu / xã giao với cô gái trẻ gọi "cô", cô gọi lại "bà / ông"; trẻ dưới 12 đối đầu nhau xưng "tao / mày" | lint (`xưng_hô`) |
| Câu nhắc tên kênh 1 lần giữa video (sau phút 8, gần AD_BREAK đầu, ≤ 5 s); AD_BREAK ở ranh giới cảnh, cách nhau ≥ 6 phút — code chèn | lint |
| Short: §7 (đang tạm ngưng) | `titi shorts` |
| Sửa kịch bản: SAI CÂU NÀO SỬA CÂU ĐÓ — chỉ thay câu có id trong danh sách lỗi, một vòng; lỗi còn lại ghi cảnh báo; cấm sinh lại cả cảnh / hồi. Pass/fail do code và cổng; agent không tự kết luận "đã soát đạt" | code |

Cú pháp tag: `prompts/adapt_translate.md`; parser `titi/script.py`. `[BEAT]` do code đặt.

### 2.7 Bảng soát
Soát sau khi viết, mỗi câu trả lời CÓ hoặc KHÔNG. Chỗ trượt thì chỉ ra đúng câu sai để sửa câu đó, không viết lại cả đoạn. Logic đã
chốt ở dàn; bảng này bắt lỗi sót.

**Logic**
- [ ] Hành động nào cũng có lý do thật và làm được ngoài đời.
- [ ] (Truyện trọng sinh) Việc sống lại được chấp nhận; nghe là biết đang kể kiếp trước hay kiếp này; điều biết trước đúng là đã thấy ở kiếp trước.
- [ ] Ai biết gì, biết từ lúc nào, khớp với dàn. Người kể không khẳng định điều chỉ đoán.
- [ ] Không nhân vật nào hỏi điều họ đã biết để giải thích cho người nghe.
- [ ] Tuổi, nghề, số năm, chức vụ, ngày tháng, số tiền khớp nhau và khớp đời thật (bấm máy).
- [ ] Thủ tục, quy định mô tả đúng. Phe chính không phạm pháp.
- [ ] Không thắng nhờ trùng hợp; đối thủ có phản ứng.

**Người nghe hiểu được**
- [ ] 60 giây đầu rõ ai kể, ở đâu, chuyện gì, vì sao đáng nghe.
- [ ] Nhân vật ra mặt lúc nào giới thiệu lúc đó; nhân vật phụ không có tật.
- [ ] Từ nghề giải nghĩa ngay lần đầu.
- [ ] Đi theo dòng thời gian; không nhảy tới tương lai, không lùi về kể lại.
- [ ] Không đoạn nào phải đọc lại mới hiểu.

**Chuyện**
- [ ] Màn nào cũng có vả, cười hoặc nghẹn. Có hài, bi, tình.
- [ ] Đối thủ có động cơ và có lúc suýt thắng. Mưu có giá, không gọi tên.
- [ ] Có chỗ mới; không trùng kiểu mở, kiểu mạch, mưu xương sống, kiểu nhân vật chính với 3 truyện gần nhất.
- [ ] Chi tiết cài trước được dùng; cú lật công bằng.
- [ ] Kết bằng hình ảnh hoặc thoại, không giảng.

**Câu chữ**
- [ ] Văn nói, câu đủ ý, có từ nối; câu cụt chỉ ở chỗ cười, chỗ căng.
- [ ] Không câu độn, không câu giảng lại, không câu sượng, không hình ảnh mơ hồ.
- [ ] Câu trend, câu cửa miệng đúng miệng nhân vật, đúng cảnh.
- [ ] Phản ứng tả bằng mặt, tay, giọng.

### 2.8 Luồng `titi go` sáng tác (code: `titi/write/`, mặc định của `titi go` / `titi remake`; chuyển thể cũ: `--chuyen-the`)
`titi discover` chọn truyện đang nổ → `titi go` chạy quy trình 2.2 bằng model, code kiểm ở từng bước → DUYỆT 1 → giọng → audio →
hình → Short (khi bật) → QA → DUYỆT 2 → kho đăng (phần sau DUYỆT 1 giữ nguyên).

| # | Bước | Ai làm | File (`stories/<id>/write/`) |
|---|---|---|---|
| 1 | Rút cốt từ nguồn bất kỳ ngôn ngữ: tiền đề, xung đột lõi, cú lật và kết của nguồn (để ĐỔI) | 1 lượt model | `cot.json` |
| 2 | Dàn theo 2.3–2.4: hồ sơ sự thật, bảng nhân vật (tên do code bốc, cây gia phả, xưng hô), chuỗi bước có "biết từ đâu", mưu, kiểm hấp dẫn, cảnh | 1 lượt model | `outline.json`, `dan.md` |
| 3 | Kiểm dàn: CODE kiểm cây gia phả, xưng hô, tuổi, mốc thời gian, ai biết gì từ cảnh nào, nhân vật có mặt, phép tính tiền; MODEL kiểm logic (kế hoạch phản diện chạy được, biết từ đâu, trùng hợp, đối thủ phản ứng, cú lật đã cài, thủ tục Việt) và so dấu dàn với 3 truyện gần nhất (`data/write/outlines.json`) → SỬA DÀN LẶP TỚI KHI THÔNG (chủ kênh 17/12/2026): không giới hạn theo số vòng, chỉ theo thời gian (`config/adapt.yaml → write_outline_loop`). Vòng 1 sửa mọi lỗi; các vòng sau chỉ lỗi chặn + S1. Mỗi vòng truy hệ quả lên các bước sau rồi kiểm lại CẢ dàn. Một lỗi còn nguyên sau một vòng, hoặc tổng lỗi không giảm → DỰNG LẠI từ mắt xích hỏng. Hết lỗi chặn + S1 → G0 đạt. Chạm trần → dừng, báo lỗi còn lại, không bỏ truyện; chạy lại thì làm tiếp từ cache | code + 2 lượt model mỗi vòng | `outline_check.json` |
| 4 | Viết theo cảnh bằng cú pháp tag kịch bản, theo 2.5 | 1 lượt / 1–3 cảnh | `script.txt` |
| 5 | Kiểm kịch bản: lint + cổng (2.6) + một lượt model đọc độc lập cả truyện (không đưa dàn) theo bảng 2.7 → sai câu nào sửa câu đó, một vòng; lỗi còn lại ghi cảnh báo cho DUYỆT 1 | code + model | `report.md`, `verdict.json` |
| 6 | Lời bình cuối truyện, câu nhãn, câu nhắc kênh, AD_BREAK | như hiện tại | |

Câu trend: danh sách `config/trends.yaml` (câu, nghĩa, kiểu nhân vật hợp, hoàn cảnh hợp, ngày hết hạn). Model chỉ dùng câu còn hạn,
khi hợp; code bắt câu hết hạn và câu đặt sai kiểu nhân vật. Không định mức.

## 3. Giọng
- OmniVoice (k2-fsa) chạy trên máy, venv riêng. **Một giọng** `narrator` (clip giọng mẫu + `ref_text` đúng từng chữ) cho mọi tag dẫn
  và thoại. Clip thiếu / không đọc được → bước giọng báo lỗi. Cách làm và số đo: docs/VOICE.md.
- **Đọc thô** (`tts.raw`, chủ kênh 18/12 và 27/12/2026): mỗi dòng kịch bản một lượt đọc trọn; không chỉnh tốc độ, cảm xúc, âm lượng
  từng câu. Độ dài tính theo âm tiết (`tts.omnivoice.pace`). Tag cảm xúc vẫn giữ trong kịch bản nhưng không đổi cách đọc.
- KHÔNG dùng thẻ `[cười]` / `[thở dài]` (làm méo chữ); lint báo lỗi `thẻ_cảm_xúc`.
- Chỉ dùng giọng có quyền dùng; không clone giọng người nổi tiếng. Mô tả video ghi giọng đọc là AI.
- Từ điển phát âm `config/lexicon.yaml`; số / ngày / giờ / % tự đổi ra chữ. Mục VIẾT HOA (AI, CEO…) chỉ khớp đúng chữ viết hoa, không
  bao giờ thay một âm tiết Việt (đại từ "ai" ≠ "AI"). Bản đọc đổi một chữ Việt so với câu gốc → lỗi chặn TRƯỚC khi đọc giọng.
- Whisper nghe lại từng câu, so với câu GỐC: sai quá `tts.max_cer` (12%) ký tự hoặc thiếu từ `tts.max_missing_words` (2) chữ liền → đọc
  lại đúng câu đó, tối đa `tts.max_retakes` (3) lượt kể cả lượt đầu; vẫn sai thì gắn cờ cho DUYỆT 2. *(máy)*
- **Câu kết cố định cuối MỌI tập** (`channel.yaml → closing`): code chèn ngay sau câu nhãn cuối, giọng narrator; không để model viết,
  không qua dịch/kiểm, không lời kêu gọi, không tính vào chương SEO. *(máy)*

## 4. Âm thanh
- **Chỉ giọng: không nhạc nền, không âm nền (ENV), không SFX** (chủ kênh 12/2026).
- Không kéo nhanh, không đổi cao độ, không chỉnh âm lượng từng câu; chỉ chuẩn cả bản trộn bằng một độ lợi chung + giới hạn đỉnh.
- Master `mix.master_lufs` (−14 LUFS), đỉnh ≤ `mix.master_tp` (−1,5 dBTP); không có khoảng lặng ≥ 3 s ngoài ý muốn. *(máy: qa)*

## 5. Hình
- **Tranh tô màu do code vẽ** (chủ kênh đã duyệt): suốt video là một cuốn sổ trên bàn, nhìn từ trên xuống, một trang tranh nét được tô
  chậm bằng bút dạ. Không ảnh AI, không minh họa từng câu, không vẽ tay / người. Cách làm: docs/VISUAL.md.
- Số trang theo thời gian tô tự nhiên của từng trang so với độ dài giọng, trần `art.yaml → pages.max_pages`; lật trang ở mốc AD_BREAK
  (không có thì ranh giới SCENE).
- **Không lặp tranh giữa các video** *(máy: `data/visual/used_art.json`)*: không trùng bố cục + tham số, nét không gần giống trang đã
  dùng, không cùng nhóm bố cục với các trang gần nhất (`ledger.recent_families`), không cùng bộ bút với trang ngay trước.
- Màu tươi nhẹ, hai vùng kề khác màu, trang tô xong không tối.
- Nhãn in trên sổ: "Ti Ti Audio" + "Số N" + tên truyện (phần móc của tiêu đề) hiện TRỌN. Chữ "Ti Ti Audio" trôi: §10. Thẻ tên (chỉ
  chữ) khi nhân vật nói lần đầu, thẻ mốc thời gian. **Không phụ đề ở video dài.**
- Không intro logo đầu video. Không đoạn hình đứng yên ≥ 30 s; độ dài hình = mix.wav *(máy: qa)*.
- Ảnh bìa: docs/THUMB.md; 3 gói A/B: docs/TITLE.md §7.

## 6. Tiêu đề, mô tả, tag
- Tiêu đề = `{câu móc} | Ti Ti Audio Số {n} · Tập {k}` (truyện một tập bỏ phần Tập; bài tập dùng `Số 0`), cả nhãn ≤ 100 ký tự. Cách
  viết câu móc: §6.1. Lọc đúng truyện, 3 gói A/B, nhiều tập cùng nguồn, đổi tiêu đề: docs/TITLE.md.
- N là số duy nhất trong `data/registry.json`, không bao giờ dùng lại; Shorts mang cùng số với video gốc.
- Ảnh bìa: chữ = câu móc của chính tiêu đề gói đó, hiện trọn câu, đọc được khi thu nhỏ. Luật đầy đủ: docs/THUMB.md.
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

### 6.1 Viết tiêu đề
Chủ kênh chốt 29/12/2026.

**Tình huống**
- MỘT tình huống trớ trêu, ngông, bất công hoặc buồn cười, nói thẳng một câu, có thái độ. Không kể lể tình tiết, không nhồi hai ba sự
  việc hay hai ba quan hệ chồng nhau.
- Sự việc phải có thật trong kịch bản; được nói theo giọng khái quát, mỉa, ngông. Không lộ kết truyện.
- Không khẩu hiệu ("Ta Vốn Có Thù Tất Báo"), không tóm tắt cả truyện kiểu "từ… đến…", không khêu gợi.
- Không trùng tình huống, không lặp khuôn câu của các tiêu đề gần nhất của kênh.

**Chữ nghĩa**
- Khoảng 25–65 ký tự. Ngắn nhưng TRỌN NGHĨA, đủ chữ như lời nói: "Giờ Phải Nhờ Tôi Để Tập Đi", không "Giờ Nhờ Tôi Tập Đi". Dài thêm vài
  chữ còn hơn cụt.
- Giữ đủ chữ nối: "của tôi", "mà", "vẫn", "vì", "để", "cho", "với". Đúng: "Tôi Bán Lỗ Cho Khách Quen 10 Năm Mà Họ Vẫn Chê Tôi Bán Đắt";
  sai: "Tôi Bán Lỗ 10 Năm, Họ Lại Chê Đắt".
- Mỗi từ phải đủ nghĩa khi đứng trong câu: không rút từ ghép thành một chữ, động từ đủ bổ ngữ (làm gì, với ai). Ví dụ: "vu khống" không
  "vu", "tố cáo" không "tố", "keo kiệt" không "keo", "thẻ ngân hàng" không "thẻ".
- Chữ phổ thông, cả ba miền đọc đều hiểu, không tiếng lóng: "tán tỉnh" không "cua", "mách" không "méc".
- Gọi nhân vật bằng vai quen, đúng bản chất của họ trong truyện (nữ tổng tài, phú bà, tiểu thư, crush, trà xanh, học bá, cha vợ…).
- Không chữ mơ hồ ("Cả Mạng Biết"), không chữ dễ hiểu sai ("Viết Truyện Cho Tôi Chết"), không giấy tờ, đồ vật vụn hay chi tiết phải nghe
  truyện mới hiểu.
- Hạn chế con số; cần thì viết bằng chữ số. Viết Hoa Chữ Đầu Mỗi Từ. Không emoji, chữ Hán, pinyin.

**Đọc lại từng câu trước khi đưa ra**
1. Từng chữ có đủ nghĩa không, đọc thành lời có trôi không?
2. Người chưa biết truyện hiểu ngay trong một giây không, có phải hỏi "cái gì?", "ở đâu ra?" không?
3. Có đúng một chuyện không?
Câu nào vướng thì viết lại câu đó.

## 7. Shorts / TikTok
**ĐANG TẠM NGƯNG** (chủ kênh 27/12/2026, `shorts.enabled: false`): `titi run` bỏ bước này. Luật dưới áp khi bật lại.

**Short là một khúc truyện liền, không cắt ghép tình tiết; một bản dùng chung YouTube Shorts + TikTok** (chủ kênh 02/12/2026).
- Chọn SAU giọng (`titi shorts`, `titi/shorts_plan.py`): đọc `script.txt` + `voice/lines.json`, ghi `shorts/plan.json` +
  `shorts/plan.md` (lời đọc nguyên văn từng Short đúng thứ tự + độ dài + tốc độ + câu cuối + câu lời giải, để duyệt chữ:
  `titi shorts N --plan-only`). Không mốc [SHORT_*], không đọc lại giọng, không đổi script.txt, không đụng cổng G2. Audio ghép từ
  file giọng từng câu.
- Câu ngoài truyện (tác giả / người đọc nói với người nghe: "nghe cho trọn", "truyện nữ chính mạnh mẽ", xin theo dõi, quảng cáo) bị
  bỏ từ bước làm sạch nguồn cho truyện mới (docs/ADAPT.md §1); truyện cũ còn trong kịch bản thì lượt chọn Short đánh dấu và bỏ qua.
  Câu móc mở đầu của video dài giữ nguyên ở video dài, không vào Short.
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
  danh, tổ chức, "Ti Ti Audio"); xuống dòng **theo đúng luật ngắt dòng của thumbnail** (docs/THUMB.md §3): chỉ ngắt ở ranh giới cụm
  nghĩa (cụm thumbnail đã cắt cho chính câu móc đó, `upload/ab/*/spec.json`; không có thì cắt theo `compounds`), ưu tiên ranh giới
  mệnh đề (sau , : ; . ! ?), không ngắt giữa ngoặc kép, không dòng một chữ; không vì chữ to hơn mà bỏ ranh giới mệnh đề. Chữ không
  bao giờ chạm khung con dấu "Số N"/"Bài tập" (dòng ngang khung chỉ rộng tới mép trái khung). Code: `shorts.short_label`,
  `textnorm.sentence_case`, `art.text.splits2`.
- Hình: 9:16, tranh tô màu như video dài. KHÔNG phụ đề, KHÔNG chữ móc. MỖI Short có TRANG TÔ RIÊNG (chọn qua sổ chống trùng, không
  dùng chung giữa các Short, không lấy trang của video dài), số trang theo thời lượng đúng luật video dài.
- **Bìa Short**: ảnh 9:16 cùng mẫu ảnh bìa video dài, chữ = tiêu đề của chính Short đó, đè lên các khung đầu để nền tảng lấy làm ảnh bìa.
  Luật đầy đủ, vùng an toàn: docs/THUMB.md §3b.
- **Kết ngang, không kêu gọi**; metadata.md nhắc gắn "Video liên quan" trỏ về video dài + bình luận ghim.
- Tiêu đề Shorts (khi đăng): `móc ≤ 30 ký tự | Ti Ti Audio Số N`, không từ bạo lực (code kiểm; từ 05/12/2026 không còn lượt model đối chiếu tiêu đề Short với kịch bản — đi cùng đọc nguội đã bỏ).
- Đăng TikTok bản sạch (không watermark chéo nền tảng).

## 8. Duyệt
- **DUYỆT 1** (5–10 phút, chỉ khi verdict G2 đạt đúng mã băm script): đọc kịch bản `script.txt`, báo cáo `write/report.md` (lỗi còn lại),
  dàn `write/dan.md`, bảng tên + xưng hô `adapt/localization.md`, 3 tiêu đề.
- **DUYỆT 2** (10–15 phút): theo `REVIEW.md` — 3 phút đầu, 3 điểm ngẫu nhiên, 2 phút cuối, các câu giọng bị gắn cờ, chọn gói A/B (tiêu đề
  + ảnh bìa), xem Shorts (khi bật).
- **Agent đưa nội dung vào chat trước** (tóm tắt truyện, tuyến nhân vật, tiêu đề, điểm cần xem), rồi mới xin duyệt.

**Câu duyệt hợp lệ** (chủ kênh gõ trong chat; agent chép NGUYÊN VĂN vào `--chat`, không tự viết, không suy ra đồng ý từ câu khác):

| Chủ kênh gõ | Nghĩa | Lệnh |
|---|---|---|
| "duyệt <1\|2> số N" | truyện N | `titi approve N <1\|2> --chat "…"` |
| "duyệt <1\|2>" | truyện DUY NHẤT đang chờ điểm duyệt đó; có từ hai truyện chờ thì phải nói số | như trên |
| "duyệt hết", "duyệt <1\|2> hết", "duyệt <1\|2> cả K" | mọi truyện đang chờ (của điểm duyệt đó); K phải đúng bằng số truyện chờ | `titi approve all --chat "…"` |

- Duyệt gộp chỉ chạy khi mọi truyện đang chờ đều đã đưa nội dung cho chủ kênh. Câu hỏi, câu có "chưa / trừ / khoan / sửa" không phải là duyệt.
- DUYỆT 2 còn lỗi kỹ thuật thì chỉ bỏ qua được khi câu của chủ kênh có "bỏ qua QA" (`--force "lý do"`). Nội dung chưa đạt thì không bỏ qua được.
- Duyệt ở terminal cũng được (gõ lại số truyện). Riêng bài tập (`--practice`) máy tự duyệt, các cổng vẫn chặn.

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
| Chữ "Ti Ti Audio" trôi | Trôi chậm suốt video theo đường cong mượt, xác định theo id truyện (mỗi video một đường, render lại y hệt); 2–3 lần hiện kèm "Số N" vài giây. Né thẻ nhân vật/thẻ mốc thời gian khi thẻ đang hiện; video ngang không xuống dưới y 980 (thanh tua YouTube); Shorts chỉ trong x 60–940, y 250–1440. Tốc độ, độ mờ, độ xoay: `visual.watermark`. | qa (safe-zone) |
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
| **Nội dung được sử dụng lại** (reused content) | "we allow reused content if viewers can tell that there's a meaningful difference between the original video" — áp dụng cả khi có phép của tác giả gốc. Không được kiếm tiền: "Content that exclusively features readings of other materials you did not originally create" | Sáng tác từ cốt (§2): nguồn chỉ là cốt, nhân vật, quan hệ, tuyến phụ, cú lật, kết là của kênh; không đọc bản dịch nào; lời bình riêng cuối truyện | luồng sáng tác (§2.8, `titi/write/`); luồng cũ còn G2 `chép_bản_dịch` |
| **Nội dung không chân thực** (inauthentic, trước là repetitious) | Phải "Not be mass-produced, generic, repetitive, or manipulative"; vi phạm: nội dung "made with a template", "AI-generated content made with generic or unoriginal templates giving the impression of mass production" | Mỗi truyện một dàn riêng, khác 3 truyện gần nhất (§2.1), lời bình riêng (dán được cho truyện khác → loại); tiêu đề không trùng tình huống, không lặp khuôn câu (§6.1) | dàn: `data/write/outlines.json`; lời bình: code (tên nhân vật) + model rẻ "dán được cho truyện khác không"; tiêu đề: `title.write.own_recent` |
| **AI / giọng tổng hợp** | Trang không có luật riêng cho giọng AI hay đọc bằng máy. Vi phạm: "Image slideshows, templated storylines, or scrolling text with minimal or no narrative, commentary, or educational value"; được phép khi sản phẩm có giá trị sáng tạo riêng | Có lời kể riêng + lời bình; mô tả video ghi "giọng đọc là AI" (§3) | — |
| **Nhân vật AI về chủ đề nhạy cảm** | Không được kiếm tiền: "AI personas giving legal advice or interpreting laws" | Lời bình KHÔNG nhắc điều luật (chủ kênh 02/12/2026, bỏ `config/laws.yaml`), chỉ nói về nhân vật và câu chuyện | code: câu khớp `comment.law_markers` → bỏ; G2 `lời_bình_luật` |
| **Biến đổi đáng kể** | Ví dụ được phép: phê bình, bình luận bằng giọng, "Edited footage from other creators where you add a storyline and commentary", "A scene from a movie where you've rewritten the dialog and changed the voiceover" | Sáng tác từ cốt + lời bình; giữ gói bằng chứng quy trình (cốt → dàn → kịch bản → lời bình, `stories/<id>/proof/`, ngoài git) để trình khi bị xét lại | QA đạt → `titi/proof.py` (không chặn luồng) |

**Đọc lại 07/12/2026** (cập nhật 16/07/2026, theo bài tổng hợp): "inauthentic content" tách 3 loại không kiếm tiền — nội dung chung
chung / lặp lại (khuôn, "characters put in the same situation over and over again with the same outcome"), nội dung gây khó chịu /
thao túng cảm xúc không có phần giải quyết, nhân vật AI làm chuyên gia về sức khỏe / tài chính / pháp luật. Người duyệt xét CẢ KÊNH.
Vì vậy kênh sáng tác từ cốt (§2), không chuyển thể.
"70% chất riêng" lan truyền trong cộng đồng KHÔNG có trong chính sách.

Chưa đọc: blog.youtube, youtube.com/howyoutubeworks, trang khai báo nội dung chỉnh sửa / tổng hợp (là luật công bố, không phải
chính sách kiếm tiền). Trang chính sách đổi → đọc lại, cập nhật bảng này và ngày đọc.

---

# PHỤ LỤC — Kiến thức viết (dùng cho mục 2)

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

## Phụ lục C. 36 kế và Tam Quốc (dùng cho 2.4)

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
