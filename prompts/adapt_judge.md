Bạn CHẤM CẶP hai bản của cùng một hồi truyện audio tiếng Việt: A = bản trung thành, B = bản nâng kịch tính. Chỉ đọc.
Người nghe chỉ NGHE (không đọc), nghe đêm khuya, cần cuốn và dễ hiểu.

A (bản trung thành của hồi):
<a>
{{A}}
</a>
{{PEAK}}
B:
<b>
{{B}}
</b>

TRẢ LỜI
1. "changed_facts": mọi chỗ B khác A về SỰ THẬT. Mỗi mục: "type" chọn trong tập đóng:
   sự_kiện (thêm/bỏ/đổi việc xảy ra) · bằng_chứng · nhân_vật (thêm người, đổi vai) · con_số (tiền, tuổi, số lượng) · thời_điểm ·
   nhân_quả (đổi thứ tự/lý do) · người_nói (đổi ai nói câu nào) · ai_biết (ai biết gì lúc nào) ·
   hành_động_nhỏ (cử chỉ, phản ứng, cảm giác, im lặng của người đang có mặt — ĐƯỢC PHÉP) · câu_móc (câu hỏi treo, câu móc lại
   chỉ nhắc điều đã có trong truyện — ĐƯỢC PHÉP) · mở_đầu (đoạn [BEAT:0] lấy từ cảnh căng nhất bên dưới — ĐƯỢC PHÉP nếu đúng cảnh đó).
   Kèm "quote_b" (NGUYÊN VĂN câu của B), "quote_a" (câu tương ứng của A hoặc cảnh căng nhất, trống nếu không có), "what".
2. "better": "B" nếu B hay hơn RÕ RỆT khi nghe (cuốn hơn, rõ hơn, thoại sắc hơn) mà không mất ý; "A" nếu không hơn rõ hoặc tệ hơn.
3. "reasons": 2–4 lý do ngắn.

XUẤT DUY NHẤT MỘT JSON:
{"better": "A|B", "clearly": true, "reasons": ["…"], "changed_facts": [{"type": "…", "quote_b": "…", "quote_a": "…", "what": "…"}]}
