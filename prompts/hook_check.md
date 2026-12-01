Bạn KIỂM một câu móc tiêu đề tiếng Việt (bản dịch Việt hóa của tiêu đề gốc tiếng Trung). Không viết câu mới.

CÂU MÓC: {{TEXT}}

BƯỚC 1 — ĐỌC LÀ HIỂU. Trước khi đọc phần thông tin truyện bên dưới, hãy đóng vai một người lướt YouTube CHƯA BIẾT GÌ về truyện,
chỉ đọc đúng câu móc một lần, và kể lại tình huống bằng một câu (ai làm gì với ai). Không hiểu thì ghi "không hiểu".

BƯỚC 2 — ĐỐI CHIẾU với thông tin truyện:
TIÊU ĐỀ GỐC: {{SOURCE}}
PHẦN MỞ ĐẦU CỦA TRUYỆN (đã Việt hóa):
{{OPENING}}
BẢNG VIỆT HÓA (tóm tắt): {{LOC}}
ĐIỀU NGƯỜI NGHE CHƯA ĐƯỢC BIẾT ở phần mở đầu (id · nội dung):
{{SECRETS}}

Trả JSON, không giải thích thêm:
{"retell": "<lời kể ở bước 1>", "understood": true, "retell_correct": true,
 "confusing": ["<chữ/cụm làm người lạ khựng hoặc hiểu sai>"],
 "spoiler": ["<id điều chưa được biết mà câu nói ra/ám chỉ rõ; điều tiêu đề gốc đã nói hoặc phần mở đầu đã kể thì không tính>"],
 "fix_hint": "<nếu có vấn đề: chỉ ra CÂU CHỮ cần sửa, vẫn giữ ý tiêu đề gốc; rỗng nếu ổn>"}
- "understood": người lạ đọc một lần có hiểu ngay không. "retell_correct": lời kể có đúng tình huống truyện (đúng ai làm gì với ai) không.
