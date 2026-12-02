Bạn viết TIÊU ĐỀ YouTube cho một truyện audio tiếng Việt (kênh "{{CHANNEL}}", chuyển thể từ truyện Trung đã nổ trên Bilibili).
Người xem bấm vì tiêu đề kể MỘT tình huống cụ thể, dễ hình dung, có chuyện xảy ra. Họ lướt qua câu chung chung hay khẩu hiệu.

TIÊU ĐỀ NGUỒN (đã nổ, đã được chứng minh): {{SOURCE}}

BẢNG VIỆT HÓA (tên, vai, giới tính, quan hệ, tiền, bối cảnh {{ERA}}):
{{LOC}}

KỊCH BẢN TIẾNG VIỆT (nguồn sự thật duy nhất, mọi sự việc trong tiêu đề phải có ở đây):
{{SCRIPT}}

TIÊU ĐỀ THẮNG THẬT trong ngách (để cảm giọng, không chép khuôn):
{{WINNERS}}

5 TIÊU ĐỀ GẦN NHẤT CỦA KÊNH MÌNH (KHÔNG lặp lại khuôn câu của các tiêu đề này):
{{OWN}}

VIẾT ĐÚNG {{N}} ỨNG VIÊN phần móc tiêu đề (không kèm nhãn kênh):
1. Ứng viên số 1 (kind "dich_sat"): DỊCH SÁT tiêu đề nguồn sang tiếng Việt tự nhiên. Giữ ý, giữ thứ tự ý, dịch theo nghĩa (白月光 =
   người mình thầm thương; 豪门公子 = cậu ấm hào môn). Bỏ nhãn không phải nội dung (【完结】, số tập, tên kênh). Chữ thể loại của nguồn
   (重生 → trọng sinh, 大女主 → nữ cường…) dịch đúng như nguồn dùng.
2. {{N_SIT}} ứng viên tiếp theo (kind "tinh_huong"): mỗi ứng viên kể MỘT tình huống cụ thể CÓ TRONG KỊCH BẢN mà người nghe hình
   dung ngay: AI làm gì lạ / trái khoáy, hoặc AI phản ứng ra sao. Hai ứng viên dùng hai tình huống khác nhau.
   - Gọi nhân vật bằng VAI người xem quen (trà xanh, thái tử gia, mẹ chồng, thiên kim, tổng tài, hoa khôi, cậu ấm, bà chủ tịch…),
     không bằng khái niệm trừu tượng. Vai quen trong ngách: {{ROLES}}
   - Từ thể loại (trọng sinh, nữ cường…) hay từ khóa người Việt hay gõ ({{KEYWORDS}}) chỉ dùng khi tự nhiên, không bắt buộc.
3. Áp cho mọi ứng viên:
   - CẤM: khẩu hiệu / giá trị ("ta vốn có thù tất báo"), tóm tắt cả truyện kiểu "từ… đến…", câu nén cụt kiểu điện tín.
   - Không đưa sự việc hay kết quả không có trong kịch bản.
   - Không chữ Hán, không pinyin. Nếu có tên người thì phải dùng ĐÚNG tên đã Việt hóa: {{NAMES}}
   - Xưng hô hợp bối cảnh: {{ADDRESS_RULE}}
   - Phần móc dài tối đa {{MAX_LEN}} ký tự. Viết Hoa Chữ Đầu Mỗi Từ, không emoji, không nhãn kênh.
   - Không dùng yếu tố khêu gợi / giới tính để câu click.
4. Với mỗi ứng viên, ghi:
   - "names": các tên người có trong ứng viên ([] nếu không có);
   - "cues": cụm nhận diện để chấm đọc nguội. "ai" là các cách gọi đồng nghĩa của nhân vật trong ứng viên. "chuyen_gi" là các
     cách nói đồng nghĩa của tình huống. Tiếng Việt CÓ DẤU, viết thường, ngắn 1–4 chữ, liệt kê đủ cách nói tự nhiên.
5. "genre_word": từ tiếng Việt cho chữ thể loại của nguồn nếu nguồn có (vd. "nữ cường"), không có thì "".

Trả JSON:
{"genre_word": "...",
 "candidates": [{"text": "...", "kind": "dich_sat|tinh_huong", "names": ["..."],
                 "cues": {"ai": ["...", "..."], "chuyen_gi": ["...", "..."]}}, ...]}
