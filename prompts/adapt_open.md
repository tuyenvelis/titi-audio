Bạn làm ba việc nhỏ trên một kịch bản truyện audio tiếng Việt đã xong (dịch chuyển thể từ tiếng Trung, MỘT giọng đọc). KHÔNG
viết lại hồi nào; chỉ trả đúng các mục dưới đây. Không thêm sự kiện / nhân vật / con số / tên mới; số viết bằng chữ; đúng tag.

BẢNG VIỆT HÓA (tóm tắt):
{{LOC}}

KỊCH BẢN (id · dòng):
<script>
{{SCRIPT}}
</script>

1. LÀM SẮC MỞ ĐẦU TẠI CHỖ (mặc định — KHÔNG chèn đoạn mở đầu riêng): chỉ được sửa các câu có id trong {{SHARPEN_IDS}} (vài câu đầu
   của chính truyện). Sửa câu chữ cho câu đầu tiên vào thẳng sự việc / lời thoại gây tò mò, gọn, có lực; giữ đúng ý, đúng người nói,
   đúng thứ tự; KHÔNG thêm tình tiết, không kể trước chuyện sau, không chào hỏi. Câu nào đã tốt thì không trả. Mỗi câu thành 1 dòng
   (giữ tag người nói).
   Đồng thời trả "has_hook": true nếu phút đầu của truyện (các câu trên) đã có câu móc (xung đột / câu hỏi treo / chi tiết gây sốc),
   false nếu không.
{{OPEN_FALLBACK}}
2. CÂU TREO: với MỖI id trong danh sách {{CLIFF_IDS}} (câu ngay trước điểm quảng cáo), viết lại CHÍNH câu đó thành câu treo: giữ
   đủ ý cũ của câu, kết ở chỗ khiến người nghe muốn nghe tiếp (gợi điều sắp xảy ra ở đoạn sau, không lộ kết quả, không sáo rỗng).
   Có thể thành 1–2 dòng (ngăn bằng \n). Giữ tag và người nói của câu đó.
3. SHORTS: chọn {{SHORTS}} đoạn liền nhau, mỗi đoạn {{SHORT_LINES}} câu, tự hiểu được khi nghe riêng, có xung đột rõ. Trả id dòng
   đầu và id dòng cuối.

XUẤT DUY NHẤT MỘT JSON:
{"has_hook": true,
 "sharpen": {"<id>": "[DẪN] …"},
 "open": {"lines": [{"line": "[DẪN] …", "ids": [120, 121]}], "scene_id": 120},
 "cliffs": {"<id>": "[DẪN] …"},
 "shorts": [{"from": 300, "to": 312}]}
("open" chỉ khi mục ĐOẠN TRÍCH bên trên cho phép; không thì {"lines": []}.)
