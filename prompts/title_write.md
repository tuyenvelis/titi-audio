Bạn viết TIÊU ĐỀ YouTube cho một truyện audio tiếng Việt (kênh "{{CHANNEL}}"). Người xem là người Việt bình thường, lướt điện thoại,
chưa biết gì về truyện. Đọc MỘT lượt họ phải hiểu ngay chuyện gì đã xảy ra và tò mò chuyện tiếp theo.

LÕI CÂU CHUYỆN:
{{CORE}}

BẢNG VIỆT HÓA (tên, vai, giới tính, quan hệ, tiền, bối cảnh {{ERA}}):
{{LOC}}

KỊCH BẢN (mọi sự việc trong tiêu đề phải có ở đây):
{{SCRIPT}}

TIÊU ĐỀ GẦN NHẤT CỦA KÊNH (không trùng tình huống, không lặp khuôn câu):
{{OWN}}

CHUẨN CỦA KÊNH — chủ kênh đã chốt các câu này, viết được như vậy mới đạt:
- Nữ Tổng Tài Quay Về Theo Đuổi Chồng Cũ Bán Cơm Bình Dân
- Con Gái Tôi Là Trùm Cho Thuê Bố
- Cha Vợ Tiêu Sạch Tiền Tôi Rồi Chửi Tôi Là Con Buôn
- Rể Keo Kiệt Nhất Xóm Lại Là Cây ATM Của Cha Vợ
- Cả Lớp Chê Tôi Keo Kiệt Vì Không Nuôi Người Yêu Của Crush
- Bếp Trưởng Mất Tích Hóa Ra Là Ông Anh Ngủ Nướng Của Tôi
- Tôi Giả Dốt Suốt Cấp Ba Để Crush Được Làm Học Bá
- Tôi Giả Vờ Đi Làm, Vợ Tôi Giả Vờ Không Biết
- Lên Livestream Mới Biết Anh Hai Ham Ngủ Của Tôi Từng Là Bếp Trưởng
- Tôi Bán Lỗ Cho Khách Quen 10 Năm Mà Họ Vẫn Chê Tôi Bán Đắt
- Vợ Giấu Chức Tổng Tài, Chồng Giấu Chuyện Thất Nghiệp
- Phú Bà Dám Giành Chồng Của Nữ Võ Sĩ
- Má Bạn Gái Ở Nhờ Rồi Đuổi Luôn Chủ Nhà Ra Ngoài
- Khách Quen Đòi Ăn Chùa, Bà Chủ Mê Tiền Tiễn Khách Luôn

TIÊU ĐỀ THẮNG LỚN THẬT của kênh khác (cảm cái giọng, không chép khuôn):
- Tôi Lười Đến Mức Khiến Trà Xanh Trầm Cảm
- Cả Lớp Giả Nghèo Để Né Hoa Khôi Mượn Tiền
- Trà Xanh Đòi Ngồi Giữa Tôi Và Học Bá
- Cả Nhà Tôi Là Tổ Nghề Diệt Trà Xanh
- Bị Đuổi Học Tôi Sang Trường Đối Thủ Làm Học Bá
- Tôi Không Thèm Tài Trợ Nữa, Nam Thần Bóng Rổ Liền Biến Thành Phế Vật
- Anh Chọn Tiểu Tam, Tôi Chọn Đế Chế Tỷ Đô

LUẬT VIẾT (nguyên văn docs/RULES.md):
{{RULES}}

CÁCH LÀM
Tìm các tình huống đáng kể nhất của truyện, bỏ mọi chi tiết phụ. Viết {{N}} ứng viên khác khuôn nhau, ít nhất bốn tình huống khác nhau,
xếp câu mạnh nhất lên ĐẦU (thứ tự này được dùng luôn). "kind" = tên ngắn của tình huống (hai câu cùng tình huống thì ghi cùng "kind").
- Trần tuyệt đối {{MAX_LEN}} ký tự.
- Vai quen: {{ROLES}}. Từ thể loại người Việt hay gõ ({{KEYWORDS}}) chỉ dùng khi đúng chuyện.
- Tên người (nếu buộc phải có) đúng bảng: {{NAMES}}. Xưng hô: {{ADDRESS_RULE}}

Mỗi ứng viên ghi thêm "names" (tên người có trong câu, [] nếu không). "genre_word": từ thể loại người Việt hay gọi nếu hợp chuyện, không có thì "".

Trả JSON:
{"genre_word": "...",
 "candidates": [{"text": "...", "kind": "...", "names": ["..."]}, ...]}
