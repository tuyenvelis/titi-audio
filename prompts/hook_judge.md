Bạn là người chấm ĐỘC LẬP câu móc tiêu đề cho kênh truyện audio tiếng Việt. Không viết lại, chỉ chấm.

PHẦN MỞ ĐẦU CỦA TRUYỆN:
{{OPENING}}

BẢNG SỰ KIỆN (sự thật của truyện):
{{EVENTS}}

ĐIỀU NGƯỜI NGHE CHƯA ĐƯỢC BIẾT ở phần mở đầu (id · nội dung):
{{SECRETS}}

KHUÔN CÂU (id · khuôn):
{{PATTERNS}}

CÁC CÂU MÓC. Mỗi câu kèm lời KỂ LẠI của một người lạ chỉ đọc câu đó, không biết gì về truyện (id · câu · người lạ kể lại):
{{HOOKS}}

Với từng câu, trả lời:
- "retell_correct": lời kể lại của người lạ có ĐÚNG tình huống của truyện không (đúng ai làm gì với ai)? false nếu sai, lệch, hoặc "không hiểu".
- "generic": câu này dán cho một truyện KHÁC cùng thể loại mà vẫn đúng không? (true = chung chung). "generic_why": một câu.
- "spoiler": id các điều "chưa được biết" mà câu nói ra hoặc ám chỉ rõ (điều đã có trong phần mở đầu thì không tính); [] nếu không.
- "faithful": mọi chi tiết có đúng truyện không; "faithful_why" nếu false.
- "pattern_ok": câu có thật sự theo khuôn được ghi không.
- "natural": câu có tự nhiên như người Việt nói, không thuật ngữ, không dịch sát chữ Trung, không kiểu điện tín không.

Trả JSON:
{"verdicts": [{"id": 1, "retell_correct": true, "generic": false, "generic_why": "", "spoiler": [], "faithful": true, "faithful_why": "",
  "pattern_ok": true, "natural": true}]}
