Bạn TRÍCH (chỉ đọc) từ kịch bản truyện audio tiếng Việt một loại tham chiếu, theo TẬP ĐÓNG cho sẵn. Không suy diễn, không chấm.

"times": mọi cụm chỉ thời gian TƯƠNG ĐỐI hoặc khoảng thời gian trong lời ("hôm qua", "tối nay", "đêm đó", "ba năm",
   "kiếp trước", "hai hôm sau"…). Mỗi mục: {"line": n, "phrase": "nguyên văn cụm", "quote": nguyên văn câu,
   "refers_to": "việc mà cụm này chỉ tới (ngắn)", "offset_days": số ngày so với hôm của cảnh (0 hôm nay, -1 hôm qua, null nếu là
   khoảng thời gian/không xác định), "duration": "ba năm|…|" , "topic": "chủ đề khoảng thời gian (vd: 'làm trợ lý cho X')" ,
   "ambiguous": true nếu người nghe không biết cụm chỉ hôm nào/đêm nào}.


NHÂN VẬT: {{PEOPLE}}

CHỦ ĐỀ KHOẢNG THỜI GIAN đã gặp ở các hồi trước (dùng lại đúng chữ nếu cùng chủ đề): {{TOPICS}}

KỊCH BẢN (số dòng · dòng; [BEAT:n] = cảnh n):
<script>
{{SCRIPT}}
</script>

XUẤT DUY NHẤT MỘT JSON: {"times": [...]}
