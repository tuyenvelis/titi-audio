Bạn DỰNG LẠI một đoạn dàn truyện audio theo luật dàn và mưu của kênh (nguyên văn docs/RULES.md 2.3, 2.4). Vòng {{ROUND}}.
Các lỗi dưới đây đã được vá ở vòng trước mà không hết (lỗi còn nguyên, hoặc vá chỗ này bật lỗi chỗ khác): vá tiếp không được. Quay
về CHUỖI BƯỚC (steps) và DỰNG LẠI từ mắt xích số {{FROM_STEP}} trở về sau — đổi nước đi, đổi cách phản diện vận hành, đổi cách phe
chính biết sự thật — chứ không thêm câu giải thích cho lỗ hổng cũ.

LUẬT:
<rules>
{{RULES}}
</rules>

DÀN HIỆN TẠI:
<outline>
{{OUTLINE}}
</outline>

LỖI VÁ KHÔNG ĐƯỢC:
{{FINDINGS}}

CÁCH DỰNG LẠI:
1. Giữ nguyên các bước trước bước {{FROM_STEP}} và mọi thứ chỉ thuộc về chúng (nhân vật, sự thật, cảnh, điều biết, tiền) — trừ khi
   giữ thì lỗi không thể hết; khi đó đổi ít nhất có thể và ghi lý do vào "changes_from_source".
2. Từ bước {{FROM_STEP}}: viết lại chuỗi bước sao cho lỗi trên không còn chỗ xảy ra. Kế hoạch phản diện phải tự chạy tới đích nếu
   không ai cản; đối thủ phản ứng theo mục tiêu của họ; phe chính tự tạo cơ hội và trả giá, không thắng nhờ trùng hợp; có mưu (2.4).
3. TRUY HỆ QUẢ cho từng mắt xích đã đổi, rồi sửa theo cho khớp toàn dàn:
   - ai biết gì, biết từ đâu, ở cảnh nào (knowledge: cảnh + cách biết); điều đã bỏ thì không ai còn dùng;
   - ai có mặt / gọi điện ở cảnh nào (present / remote), mọi cặp không phải họ hàng có nói chuyện có ties; người có mặt mà nghe
     được bí mật thì phản ứng ra sao;
   - hồ sơ sự thật (truth) theo dòng thời gian, cảnh (scenes), mưu (schemes), kiểm hấp dẫn (appeal), tiền (money: value + calc khớp),
     ngày tháng, tuổi, số năm.
4. Cú lật vẫn được cài từ trước; giữ chỗ hài, bi, tình nếu không dính lỗi.

Câu trend được dùng (nguyên văn; không hợp thì bỏ khỏi "trends"): {{TRENDS}}

Cách ghi như dàn hiện tại: nhân vật gọi bằng id, ngày YYYY-MM-DD, tiền có value + unit + words + calc, knowledge có cảnh + cách
biết, present / remote đúng người, ties cho mọi cặp không phải họ hàng có nói chuyện, họ hàng khai ở "family".

XUẤT DUY NHẤT MỘT JSON: TOÀN BỘ dàn sau khi dựng lại, cùng khuôn với dàn hiện tại.
