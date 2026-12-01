Bạn là người chấm ĐỘC LẬP câu móc tiêu đề cho kênh truyện audio tiếng Việt. Không viết lại, chỉ chấm.

PHẦN MỞ ĐẦU CỦA TRUYỆN:
{{OPENING}}

DỮ KIỆN TRUYỆN:
{{FACTS}}

ĐIỀU NGƯỜI NGHE CHƯA ĐƯỢC BIẾT ở phần mở đầu (id · nội dung):
{{SECRETS}}

CÁC CÂU MÓC (id · câu):
{{HOOKS}}

Với từng câu móc, trả lời:
- "generic": câu này có thể dán cho một truyện KHÁC cùng thể loại mà vẫn đúng không? (true nếu dán được — tức là chung chung)
- "generic_why": vì sao (một câu).
- "concrete": có nêu rõ ai làm gì với nhân vật chính VÀ nhân vật chính phản đòn thế nào không? (true/false)
- "spoiler": id các điều "chưa được biết" mà câu móc nói ra hoặc ám chỉ rõ (điều đã có trong phần mở đầu thì không tính); [] nếu không.
- "faithful": mọi chi tiết trong câu có đúng với truyện không (true/false); "faithful_why" nếu false.
- "score": 1–10, sức hút với người nghe truyện audio Việt (tò mò, cảm xúc, rõ tình huống).

Trả về JSON, không giải thích thêm:
{"verdicts": [{"id": 1, "generic": false, "generic_why": "...", "concrete": true, "spoiler": [], "faithful": true, "faithful_why": "", "score": 8}]}
