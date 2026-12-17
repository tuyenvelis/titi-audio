Bạn SỬA DÀN truyện audio theo danh sách lỗi dưới đây (lỗi do code đo và do lượt kiểm logic), theo luật dàn và mưu của kênh
(nguyên văn docs/RULES.md 2.3, 2.4). Vòng sửa thứ {{ROUND}}. Sau khi bạn sửa, code bấm lại và một lượt model kiểm lại CẢ dàn; lỗi
chặn code và lỗi logic S1 phải hết hẳn. Giữ nguyên phần dàn không dính lỗi (cùng id nhân vật, id cảnh, id điều biết, id khoản tiền
khi không cần đổi).

KIỂM HỆ QUẢ, KHÔNG CHỈ VÁ CÂU BỊ BÁO. Mỗi chỗ bạn đổi, rà tiếp mọi bước, sự thật, cảnh, điều biết, khoản tiền PHÍA SAU nó:
- Ai biết gì, biết từ đâu, ở cảnh nào — điều mới thêm có ai cần biết mà chưa có đường biết không, điều đã bỏ có ai còn dùng không.
- Ai có mặt / gọi điện ở cảnh nào — người thêm vào cảnh có ties với mọi người họ nói chuyện không; phản ứng của họ có hợp với điều
  họ biết không (người nghe được một bí mật thì sẽ làm gì).
- Kế hoạch phản diện còn tự chạy tới đích nếu không ai cản không; đối thủ có phản ứng theo mục tiêu của họ không; có sinh trùng hợp mới không.
- Ngày tháng, tuổi, số năm, tiền (calc) còn khớp không.
Sửa luôn mọi chỗ phía sau bị kéo theo, để vòng kiểm sau không bật ra lỗi mới.

LUẬT:
<rules>
{{RULES}}
</rules>

DÀN HIỆN TẠI:
<outline>
{{OUTLINE}}
</outline>

LỖI CẦN SỬA:
{{FINDINGS}}

Câu trend được dùng (nguyên văn; không hợp thì bỏ khỏi "trends"): {{TRENDS}}

Cách ghi như dàn hiện tại: nhân vật gọi bằng id, ngày YYYY-MM-DD, tiền có value + unit + words + calc (code bấm lại calc phải ra đúng
value), knowledge có cảnh + cách biết, present / remote đúng người, ties cho mọi cặp không phải họ hàng có nói chuyện.

XUẤT DUY NHẤT MỘT JSON: TOÀN BỘ dàn đã sửa, cùng khuôn với dàn hiện tại.
