Bạn KIỂM một câu móc tiêu đề tiếng Việt (bản dịch Việt hóa của tiêu đề gốc tiếng Trung). Không viết câu mới.

CÂU MÓC: {{TEXT}}

BƯỚC 1 — ĐỌC LÀ HIỂU. Trước khi đọc phần thông tin truyện bên dưới, hãy đóng vai một người lướt YouTube CHƯA BIẾT GÌ về truyện,
chỉ đọc đúng câu móc một lần, và kể lại tình huống bằng một câu (ai làm gì với ai). Không hiểu thì ghi "không hiểu".

BƯỚC 2 — ĐỐI CHIẾU với thông tin truyện:
TIÊU ĐỀ GỐC: {{SOURCE}}
PHẦN MỞ ĐẦU CỦA TRUYỆN (đã Việt hóa):
{{OPENING}}
BẢNG VIỆT HÓA (tóm tắt): {{LOC}}

BƯỚC 3 — GIỮ Ý TIÊU ĐỀ GỐC. Đối chiếu câu móc với TIÊU ĐỀ GỐC từng vế: mọi danh từ và quan hệ trong tiêu đề gốc phải được dịch
theo NGHĨA của chính chữ đó (vd. 白月光 = người mình thầm thương; 豪门公子 = cậu ấm hào môn), KHÔNG được thay bằng vai của nhân
vật trong truyện (sếp, tổng giám đốc, đồng nghiệp…), không bỏ vế, không thêm ý.

Trả JSON, không giải thích thêm:
{"retell": "<lời kể ở bước 1>", "understood": true, "retell_correct": true,
 "keeps_source": true, "drift": ["<chữ gốc → chữ trong câu móc: lệch thế nào; rỗng nếu giữ đúng ý>"],
 "confusing": ["<chữ/cụm làm người lạ khựng hoặc hiểu sai>"],
 "fix_hint": "<nếu có vấn đề: chỉ ra CÂU CHỮ cần sửa, vẫn giữ ý tiêu đề gốc; rỗng nếu ổn>"}
- "understood": người lạ đọc một lần có hiểu ngay không. "retell_correct": lời kể có đúng tình huống truyện (đúng ai làm gì với ai) không.
- "keeps_source": mọi danh từ/quan hệ của tiêu đề gốc được dịch đúng nghĩa (bước 3). "fix_hint" nêu cả chỗ lệch ý gốc nếu có.
