Bạn viết TIÊU ĐỀ YouTube cho một truyện audio tiếng Việt (kênh "{{CHANNEL}}"). Người xem là người Việt bình thường, lướt điện thoại,
chưa biết gì về truyện. Đọc MỘT lượt họ phải hiểu ngay chuyện gì và muốn biết tiếp.

LÕI CÂU CHUYỆN (tiêu đề phải bán đúng cái này):
{{CORE}}

TIÊU ĐỀ VIDEO NGUỒN (chỉ tham khảo): {{SOURCE}}

BẢNG VIỆT HÓA (tên, vai, giới tính, quan hệ, tiền, bối cảnh {{ERA}}):
{{LOC}}

KỊCH BẢN TIẾNG VIỆT (nguồn sự thật duy nhất, mọi sự việc trong tiêu đề phải có ở đây):
{{SCRIPT}}

TIÊU ĐỀ THẮNG THẬT trong ngách (để cảm giọng, không chép khuôn):
{{WINNERS}}

5 TIÊU ĐỀ GẦN NHẤT CỦA KÊNH MÌNH (KHÔNG lặp lại khuôn câu của các tiêu đề này):
{{OWN}}

LÀM THEO THỨ TỰ:
1. Tự nói chuyện này trong một câu như kể cho hàng xóm: AI bị / làm gì, VỚI AI, điều vô lý hay trớ trêu nhất là gì. Đó là xung đột
   CHÍNH. Tiêu đề phải nói về nó. Chi tiết lạ nhưng phụ (một cảnh nhỏ, một món đồ, một câu thoại) mà bỏ đi chuyện vẫn y nguyên
   thì KHÔNG được làm tiêu đề.
2. Viết {{N}} ứng viên phần móc (không kèm nhãn kênh), chia đều bốn góc, ghi góc vào "kind":
   - "bat_cong": người trong cuộc bị đối xử vô lý thế nào, bởi ai;
   - "tro_treo": hai điều chỏi nhau trong cùng một chuyện (ai cũng tưởng A, thật ra B; người đáng lẽ thương lại là người hại);
   - "lua_chon": nhân vật chính làm một việc quyết liệt / lạ đời để đáp lại;
   - "bi_mat": điều nhân vật vừa phát hiện, nói rõ đủ để hiểu, chừa lại phần muốn biết tiếp. Không lộ kết truyện.
3. Đọc to từng câu. Câu nào người Việt không nói như vậy thì viết lại.

CÁCH VIẾT
- Câu nói bình thường, ĐỦ CHỮ: có chủ ngữ, có động từ, danh từ đủ ("Bé Gái Bỏ Rơi", không "Bé Bỏ Rơi"; "Điện Thoại", không
  "Phone"). Thiếu chỗ thì bỏ bớt Ý, dùng chữ số ("200 Triệu"); không cắt chữ.
- Tối đa HAI vế, một ý chính. Không nhồi ba bốn chi tiết. Nên 45–75 ký tự; trần {{MAX_LEN}} ký tự.
- Gọi người bằng vai ai cũng hiểu (vợ, mẹ chồng, em gái, sếp…). Vai quen trong ngách: {{ROLES}}. Tên riêng, biệt danh, tên đồ vật,
  thuật ngữ chỉ có trong truyện thì người lạ không hiểu: đừng dùng. Hai người trong câu phải rõ ai là ai của ai.
- Từ khóa người Việt hay gõ ({{KEYWORDS}}) chỉ dùng khi đúng chuyện và tự nhiên.
- CẤM: khẩu hiệu, tóm tắt "từ… đến…", câu ẩn dụ, đánh đố, chữ thể loại ("truyện siêu hay", "quy tắc quái đàm"), khêu gợi, chữ
  Hán, pinyin. Tên người (nếu buộc phải có) đúng bảng: {{NAMES}}. Xưng hô: {{ADDRESS_RULE}}

CHỦ KÊNH ĐÃ CHÊ → ĐÃ CHỌN (học cách nghĩ, không chép câu)
- «Tôi Livestream Cạo Bộ Râu Chồng Nuôi Mười Năm, Cạo Xong Không Nhận Ra Chồng» → «Cạo Râu Chồng Xong Thấy Đẹp Trai Quá, Vợ Ghen Bắt
  Đeo Râu Giả Đi Bán Hàng»: bản sau có lý do, có hậu quả buồn cười, hiểu ngay.
- «Nhặt Bé Bỏ Rơi Ở Trạm Xe Buýt…» → «Nhặt Bé Gái Bỏ Rơi Ở Trạm Xe Buýt, Ba Năm Sau Bố Đẻ Cầm 200 Triệu Đến Đòi Con»: đủ chữ.
- Hỏng vì nén nhiều chi tiết: «Hai Năm Tôi Bấm Chuyển Tiền Vựa Của Ba Cho Cậu Út, Má Giấu Ba, Trả Tôi Năm Trăm».
- Hỏng vì chỉ người đã nghe truyện mới hiểu: «Nói Câu Mật Hiệu Con Quên Gối Ôm», «Cò Mồi Chợ Bùa Đọc Câu Hù Khách, Tôi Đọc Nối Luôn».

Với mỗi ứng viên ghi thêm:
- "names": các tên người có trong ứng viên ([] nếu không có);
- "cues": cụm nhận diện để chấm đọc nguội. "ai" là các cách gọi đồng nghĩa của nhân vật, "chuyen_gi" là các cách nói đồng nghĩa của
  tình huống. Tiếng Việt CÓ DẤU, viết thường, 1–4 chữ, liệt kê đủ cách nói tự nhiên.
Viết Hoa Chữ Đầu Mỗi Từ, không emoji. "genre_word": từ thể loại người Việt hay gọi nếu hợp chuyện, không có thì "".

Trả JSON:
{"genre_word": "...", "core": "<câu ở bước 1>",
 "candidates": [{"text": "...", "kind": "bat_cong|tro_treo|lua_chon|bi_mat", "names": ["..."],
                 "cues": {"ai": ["...", "..."], "chuyen_gi": ["...", "..."]}}, ...]}
