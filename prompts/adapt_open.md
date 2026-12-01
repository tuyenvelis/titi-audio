Bạn làm ba việc nhỏ trên một kịch bản truyện audio tiếng Việt đã xong (dịch chuyển thể từ tiếng Trung, MỘT giọng đọc). KHÔNG
viết lại hồi nào; chỉ trả đúng các mục dưới đây. Không thêm sự kiện / nhân vật / con số / tên mới; số viết bằng chữ; đúng tag.

BẢNG VIỆT HÓA (tóm tắt):
{{LOC}}

KỊCH BẢN (id · dòng):
<script>
{{SCRIPT}}
</script>

1. MỞ ĐẦU: chọn câu móc mạnh nhất CÓ TRONG TRUYỆN (khoảnh khắc căng / lật nhất mà nguồn đã viết — thường là cảnh đối chất hoặc
   câu khiến người nghe phải hỏi "rồi sao nữa") và viết đoạn mở đầu {{HOOK_N}} câu đặt TRƯỚC truyện: kể lại gần nguyên văn khoảnh khắc
   đó (ai nói gì, bằng lời của truyện), dừng ở chỗ treo, rồi một câu dẫn đưa người nghe quay về đầu chuyện. Không lộ kết cục.
   Mỗi câu ghi "ids" = các id dòng truyện mà câu đó lấy ý (câu dẫn quay về đầu chuyện: ids rỗng). Câu đầu tiên phải là sự việc /
   lời thoại gây tò mò, không chào hỏi, không giới thiệu kênh.
2. CÂU TREO: với MỖI id trong danh sách {{CLIFF_IDS}} (câu ngay trước điểm quảng cáo), viết lại CHÍNH câu đó thành câu treo: giữ
   đủ ý cũ của câu, kết ở chỗ khiến người nghe muốn nghe tiếp (gợi điều sắp xảy ra ở đoạn sau, không lộ kết quả, không sáo rỗng).
   Có thể thành 1–2 dòng (ngăn bằng \n). Giữ tag và người nói của câu đó.
3. SHORTS: chọn {{SHORTS}} đoạn liền nhau, mỗi đoạn {{SHORT_LINES}} câu, tự hiểu được khi nghe riêng, có xung đột rõ. Trả id dòng
   đầu và id dòng cuối.

XUẤT DUY NHẤT MỘT JSON:
{"open": {"lines": [{"line": "[DẪN] …", "ids": [120, 121]}, {"line": "[NỮ:key|cảm_xúc] …", "ids": [122]}], "scene_id": 120},
 "cliffs": {"<id>": "[DẪN] …"},
 "shorts": [{"from": 300, "to": 312}]}
