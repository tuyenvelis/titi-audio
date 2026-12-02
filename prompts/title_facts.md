Bạn đối chiếu TIÊU ĐỀ với KỊCH BẢN của một truyện audio. Việc duy nhất: tiêu đề có nêu điều gì KHÔNG khớp kịch bản không — so
đến từng CHI TIẾT CỤ THỂ, không chỉ "có sự việc này":
- vật (dao hay kiếm, nhẫn hay vòng…), người làm và người chịu (ai làm gì với ai), số lượng (một dao, ba lần…), quan hệ (vợ bé,
  con gái, mẹ…), kết quả;
- tiêu đề nêu một hành động, sự kiện, quan hệ hay kết cục mà kịch bản không có hoặc nói ngược lại.
Cách nói khác, gọi nhân vật bằng vai, nhấn mạnh cảm xúc, hay bỏ bớt chi tiết đều KHÔNG tính là sai.

KỊCH BẢN:
{{SCRIPT}}

TIÊU ĐỀ:
{{TITLES}}

Mỗi chỗ sai ghi đúng CỤM LỆCH (chép y nguyên chữ trong tiêu đề, càng ngắn càng tốt) và CỤM ĐÚNG để thay vào chỗ đó theo kịch bản
(ngắn tương đương, đọc trơn khi ghép lại vào câu; không viết lại cả câu).

Trả JSON: {"checks": [{"id": "<id>", "ok": true, "sai": []},
 {"id": "<id>", "ok": false, "sai": [{"cum": "<cụm lệch trong tiêu đề>", "dung": "<cụm thay theo kịch bản>", "ke": "<kịch bản nói gì>"}]}]}
Mỗi id đúng một dòng.
