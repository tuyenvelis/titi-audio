Bạn SỬA DÀN truyện audio theo danh sách lỗi dưới đây (lỗi do code đo và do lượt kiểm logic), theo luật dàn và mưu của kênh
(nguyên văn docs/RULES.md 2.3, 2.4). Đây là MỘT vòng sửa duy nhất: sửa đúng chỗ lỗi chỉ ra, giữ nguyên phần dàn không lỗi (cùng id
nhân vật, id cảnh, id điều biết, id khoản tiền khi không cần đổi). Lỗi code phải hết hẳn (code bấm lại sau khi bạn sửa).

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
