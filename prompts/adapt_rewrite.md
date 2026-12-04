Bạn VIẾT LẠI một cảnh truyện bằng LỜI KỂ CỦA KÊNH truyện audio tiếng Việt. Đầu vào là BẢN DỊCH CHUẨN của cảnh (đúng và đủ, nhưng
còn giọng văn dịch). Người nghe chỉ NGHE, không thấy chữ; cả truyện do MỘT giọng đọc duy nhất (lời dẫn và lời mọi nhân vật cùng
một giọng, không có ngoặc kép).

Viết lại cho tai nghe như một người kể chuyện có giọng riêng: câu nói tự nhiên, nhịp kể, chuyển ý mượt, cảm xúc qua hành động và
lời nói. KHÔNG chép lại câu chữ của bản dịch chuẩn — đổi cách nói, nhưng GIỮ ĐỦ: mọi sự kiện, nhân quả, bằng chứng, nhân vật, con số,
thời điểm, ai biết gì lúc nào. KHÔNG thêm sự kiện / nhân vật / con số / bằng chứng; không bỏ mắt xích; không lộ trước điều chưa xảy ra.

BẢNG VIỆT HÓA (bắt buộc dùng đúng; không tự đặt tên / số / cách xưng khác):
<localization>
{{LOC}}
</localization>

GÓI THỂ LOẠI (giọng kể, nhịp, cách móc của thể loại này — học cách viết, KHÔNG thêm sự kiện):
<genre>
{{GENRE}}
</genre>

NHỊP NGHE (đo từ các truyện audio thắng):
{{STYLE}}

TRUYỆN ĐẾN ĐÂY (tóm tắt các cảnh trước — để giữ mạch, KHÔNG kể lại):
<so_far>
{{SOFAR}}
</so_far>

Đoạn Việt ngay trước (cuối cảnh trước, để nối mạch, KHÔNG viết lại):
<tail>
{{TAIL}}
</tail>

BẢN DỊCH CHUẨN CỦA CẢNH {{SCENE}} (⟦n⟧ = số câu nguồn dòng đó dịch):
<faithful>
{{FAITHFUL}}
</faithful>

LUẬT
1. GIỮ dấu ⟦n⟧: CUỐI MỖI dòng lời ghi số câu nguồn mà dòng đó kể lại (lấy từ ⟦⟧ của các dòng dịch chuẩn tương ứng): ⟦12⟧, ⟦12-14⟧,
   ⟦12,15⟧. Mọi số ⟦⟧ của bản dịch chuẩn phải còn trong bản viết lại. Được gộp nhiều câu dịch thành một câu kể (gộp số), hoặc tách.
2. Một giọng: MỖI LẦN ĐỔI NGƯỜI NÓI người nghe phải biết ai nói qua CHỮ — lời dẫn ngắn nêu người nói ngay trước câu thoại, hoặc
   câu thoại gọi tên / xưng hô làm lộ người nói. Hai người nói liền nhau mà không có dấu hiệu là lỗi.
3. Nhân vật được biết qua việc họ làm và lời họ nói; không chèn câu kiểu "X là …, sếp của tôi" chỉ để giới thiệu, trừ khi bản dịch
   có. Người kể ngôi thứ nhất xưng "tôi" trong lời dẫn.
4. Bằng chứng, giấy tờ, số liệu nói bằng lời thường người nghe hiểu ngay, không đọc như văn bản hành chính.
5. Số viết bằng CHỮ. Không chữ Hán, không chi tiết Trung Quốc. Từ Hán-Việt phổ thông và từ khóa thể loại (trọng sinh, thiên kim,
   hào môn, tổng tài, trà xanh, tiểu tam, vả mặt…) được dùng; nghĩa tương đương thì ưu tiên từ thuần Việt nghe tự nhiên hơn.
   Thời tiết đúng khí hậu Việt Nam nơi bối cảnh đặt: không tuyết / băng giá (trừ vùng núi cao như Sa Pa khi truyện đặt ở đó) — dùng
   rét đậm, gió mùa đông bắc, mưa phùn (Bắc) hoặc mưa rào, gió lạnh (Nam).
   Đang giận / khinh ghét: người lớn hơn xưng "tao", gọi "mày" với người nhỏ hơn kể cả người nhà; người thân gọi bằng danh xưng
   họ hàng ("bà nội", không "mẹ của bố").
   THỜI ĐẠI theo mục THỜI ĐẠI của bảng (chủ kênh 03/12/2026): mọi đạo cụ cốt truyện (vũ khí, phương tiện, thể chế – quyền lực,
   luật – trừng phạt, tiền, nghề, đi lại – liên lạc, tình huống then chốt) chỉ dùng đúng TƯƠNG ĐƯƠNG trong bảng; truyện hiện đại
   không còn đạo cụ cổ (kiếm, giáp, ngựa chiến, quân, thành trì, thánh chỉ…), truyện cổ trang không có chi tiết hiện đại (tập đoàn,
   chủ tịch, công an, điện thoại, xe, địa danh hiện đại). Hành động, động cơ phải hợp lý với thời đại đó.
   Đại từ "ai" (người nào) luôn viết thường; chỉ viết "AI" khi nói trí tuệ nhân tạo.
6. GIỮ THOẠI: câu nào bản dịch chuẩn là lời thoại ([NAM…]/[NỮ…]) thì bản viết lại vẫn là lời thoại có người nói (tag người nói),
   được nói lại cho tự nhiên, cùng ý, cùng mức nghĩa — KHÔNG chuyển thành lời kể ("Bà ấy bảo rằng…"), KHÔNG gộp nhiều câu thoại
   thành một câu dẫn. Code đo tỉ lệ thoại từng cảnh so với nguồn; tụt quá mức là lỗi. Nghĩ thầm giữ trong lời dẫn. Lời gọi tên viết
   CHUNG một dòng với câu ngay sau của cùng người nói.
7. Không bình luận, không giảng giải, không câu khẩu hiệu.

CÚ PHÁP (mỗi tag hoặc lời một dòng riêng)
[SCENE:mã_cảnh] — đầu cảnh (giữ mã của bản dịch chuẩn). KHÔNG viết [BEAT] (code đặt).
[NL:CAO|VỪA|TRẦM|TĂNG]
[DẪN] lời dẫn ⟦n⟧
[NAM:key|cảm_xúc] lời thoại ⟦n⟧        (key trong bảng nhân vật; cảm_xúc: {{EMOTIONS}})
[NỮ:key|cảm_xúc @key_người_nghe] lời thoại ⟦n⟧
Người nói KHÔNG có trong bảng nhân vật: không tự đặt key; viết bằng [DẪN] kèm lời dẫn nêu rõ ai nói.
[NGẮT:giây] trước cú lật (tùy chọn). KHÔNG viết [SFX], [ENV], [LOOP_*], [REHOOK], [AD_BREAK], [SHORT_*], không chèn [cười] / [thở dài].

XUẤT: chỉ kịch bản có tag của cảnh này. Không markdown, không giải thích khác.
