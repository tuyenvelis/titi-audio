Dịch TIÊU ĐỀ GỐC của một truyện (video Bilibili tiếng Trung) thành các VẾ câu móc tiếng Việt cho kênh truyện audio "{{CHANNEL}}".
Code sẽ GHÉP các vế (giữ nguyên chữ của từng vế, bỏ nguyên vế nếu không vừa độ dài tiêu đề YouTube) — bạn KHÔNG rút gọn chữ để
nhét vừa; mỗi vế phải tự đứng được.

TIÊU ĐỀ GỐC (đã bỏ nhãn không phải nội dung):
{{SOURCE}}

BẢNG VIỆT HÓA CỦA TRUYỆN (tên, quan hệ, giới tính, tiền, bối cảnh):
{{LOC}}

TỪ KHÓA THỂ LOẠI CỦA TRUYỆN (gói thể loại "{{GENRE_NAME}}"): {{GENRE_WORDS}}

Luật:
- Chia tiêu đề gốc thành các vế theo ý (thường 2–4 vế), giữ thứ tự đọc của tiêu đề gốc. Mỗi vế là một câu/cụm tiếng Việt TỰ NHIÊN,
  ĐỦ chủ ngữ và vị ngữ (người lạ đọc riêng vế đó cũng biết ai làm gì), dịch theo NGHĨA, giữ đúng mức ý của gốc.
- Mọi danh từ và quan hệ dịch theo nghĩa của chính chữ đó, KHÔNG thay bằng vai trong truyện (vd. 白月光 = "người mình thầm thương",
  không phải "nữ sếp"); không phiên âm tên Trung; tiền / giới tính theo bảng.
- Nếu không vế nào có một từ khóa thể loại ở trên, thêm MỘT vế mở đầu NGẮN dùng một từ khóa đó (đặt đầu danh sách).
- Độ ưu tiên: 1 = cao nhất = vế chứa SỰ VIỆC + CÚ LẬT chính; vế mang từ khóa thể loại ưu tiên 2; còn lại 3, 4… (mỗi số một vế).
- Viết hoa chữ cái đầu mỗi từ, không viết hoa toàn bộ, không emoji, KHÔNG dấu chấm phẩy, không dấu chấm cuối vế.

Trả JSON: {"parts": [{"text": "<vế>", "priority": 1}, …] (theo THỨ TỰ ĐỌC), "literal": "<dịch sát nghĩa cả tiêu đề, để đối chiếu>"}
