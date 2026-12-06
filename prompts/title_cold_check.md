Bạn đối chiếu câu trả lời của một NGƯỜI ĐỌC NGUỘI (chỉ đọc tiêu đề, không biết truyện) với KỊCH BẢN thật. Người đọc nguội phải
tự nói đúng: AI làm gì VỚI AI (quan hệ thật giữa họ) và TRỚ TRÊU ở đâu.

KỊCH BẢN:
{{SCRIPT}}

TIÊU ĐỀ + CÂU TRẢ LỜI ĐỌC NGUỘI:
{{ITEMS}}

Với MỖI id:
- "dung": true nếu câu trả lời nêu đúng ai – làm gì – với ai và chỗ trớ trêu (cách nói khác vẫn tính đúng).
- false khi người đọc hiểu sai hoặc không nêu được vì một CỤM QUAN HỆ MƠ HỒ trong tiêu đề (vd. tiêu đề Số 1 "…người theo bế tôi về
  lại là vợ của bố": người kể là con riêng, người đọc nguội không biết "vợ của bố" là vợ cả bị chính bố phản bội nên mất chỗ trớ
  trêu → sửa cụm "vợ của bố" thành "người vợ bị bố phản bội"). Khi đó ghi "cum" = cụm mơ hồ chép Y NGUYÊN chữ trong tiêu đề (càng
  ngắn càng tốt) và "sua" = cụm thay nói rõ quan hệ theo kịch bản (ngắn tương đương, đọc trơn khi ghép lại vào câu; không viết lại
  cả câu, không thêm sự việc mới). "sua" dài hơn "cum" KHÔNG quá "du_ky_tu" ký tự (trần 100 ký tự cả tiêu đề) — thiếu chỗ
  thì chọn "cum" dài hơn (gồm cả chữ thừa quanh đó) để thay gọn. "thieu" = người đọc nguội thiếu / hiểu sai điều gì.
- Sai mà KHÔNG do một cụm cụ thể (cả câu mơ hồ) → "dung": false, "cum": "", "sua": "".

Trả JSON: {"checks": [{"id": "<id>", "dung": true, "thieu": "", "cum": "", "sua": ""}]} — mỗi id đúng một dòng.
