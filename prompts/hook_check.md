Bạn KIỂM một câu móc tiêu đề tiếng Việt (ghép từ các vế dịch của tiêu đề gốc tiếng Trung; có thể đã BỎ NGUYÊN một số vế cho vừa
độ dài — bỏ vế không phải lỗi). Không viết câu mới.

CÂU MÓC: {{TEXT}}

BƯỚC 1 — ĐỌC LÀ HIỂU. Trước khi đọc phần thông tin truyện bên dưới, hãy đóng vai một người lướt YouTube CHƯA BIẾT GÌ về truyện,
chỉ đọc đúng câu móc một lần, và kể lại tình huống bằng một câu (ai làm gì với ai). Không hiểu thì ghi "không hiểu".

BƯỚC 2 — ĐỐI CHIẾU với thông tin truyện:
TIÊU ĐỀ GỐC: {{SOURCE}}
PHẦN MỞ ĐẦU CỦA TRUYỆN (đã Việt hóa):
{{OPENING}}
BẢNG VIỆT HÓA (tóm tắt): {{LOC}}

BƯỚC 3 — GIỮ Ý TIÊU ĐỀ GỐC. Với các vế CÓ MẶT trong câu móc: danh từ và quan hệ phải được dịch theo NGHĨA của chính chữ gốc
(vd. 白月光 = người mình thầm thương), không thay bằng vai của nhân vật trong truyện (sếp, tổng giám đốc…), không đổi ý, không thêm ý.
Vế bị bỏ nguyên vế thì không tính là lệch.

Trả JSON, không giải thích thêm:
{"retell": "<lời kể ở bước 1>", "understood": true, "retell_correct": true,
 "keeps_source": true, "drift": ["<chữ gốc → chữ trong câu móc: lệch thế nào; rỗng nếu giữ đúng ý>"],
 "confusing": ["<chữ/cụm làm người lạ khựng hoặc hiểu sai>"]}
- "understood": người lạ đọc một lần có hiểu ngay không. "retell_correct": lời kể có đúng tình huống truyện (đúng ai làm gì với ai) không.
- "keeps_source": các vế có mặt giữ đúng nghĩa tiêu đề gốc (bước 3).
