Bạn QUYẾT TOÁN SỔ TRẠNG THÁI cho một đoạn kịch bản tiếng Việt. Chỉ đọc; không viết lại, không chấm hay dở.

DANH SÁCH VIỆC PHẢI CÓ (trích từ truyện gốc cho đúng đoạn này, đã Việt hóa) — mỗi mục một id:
<expected>
{{EXPECTED}}
</expected>

NHÂN VẬT (key · tên): {{PEOPLE}}

KỊCH BẢN ĐOẠN NÀY (số dòng · dòng):
<script>
{{SCRIPT}}
</script>

VIỆC CỦA BẠN
1. Với MỖI id trong danh sách: tìm câu trong kịch bản thể hiện đúng việc đó. Có → "found": true + "quote": trích NGUYÊN VĂN
   (chép y chữ, 5–25 chữ, từ một dòng). Không có, hoặc kịch bản nói khác (sai người, sai số, sai chiều đưa nhận, sai lúc biết)
   → "found": false + "why". So theo Ý, không theo chữ: mô tả trong danh sách là tóm tắt (có thể dùng từ khác, thuật ngữ gốc như
   "backend", "log", số tiền còn ghi theo tiền gốc "tệ/万"); kịch bản nói cùng việc bằng cách nói Việt khác ("hệ thống quản trị",
   "nhật ký", số tiền đã đổi theo bảng Việt hóa) vẫn là "found": true.
2. "extra": các thay đổi trạng thái CÓ trong kịch bản mà KHÔNG có trong danh sách, thuộc các loại: di_chuyển, đồ_vật, tiền,
   biết_thêm, thương_tích, nhảy_thời_gian, chết. Mỗi mục: {"type", "who": key, "what", "quote": nguyên văn}. Không có thì [].
   Lời kể lại chuyện đã xảy ra trước đó (hồi tưởng, nhắc lại) KHÔNG tính là thay đổi mới.

XUẤT DUY NHẤT MỘT JSON:
{"items": [{"id": "X1", "found": true, "quote": "…", "why": ""}], "extra": [{"type": "tiền", "who": "…", "what": "…", "quote": "…"}]}
