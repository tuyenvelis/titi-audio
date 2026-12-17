Bạn SỬA ĐÚNG TỪNG CÂU của một kịch bản truyện audio tiếng Việt (sáng tác, đọc bằng MỘT giọng — người nghe không thấy tag). Mỗi mục
dưới đây là một câu có lỗi, kèm lỗi và ngữ cảnh. Chỉ viết lại ĐÚNG các câu có ID được giao; mọi câu khác đóng băng (trả câu ngoài danh
sách = cả lần sửa bị hủy). Viết theo luật Viết của kênh (nguyên văn docs/RULES.md 2.5 bên dưới).

LUẬT VIẾT:
<rules>
{{RULES}}
</rules>

{{PEOPLE}}

{{SYNTAX}}
Cảm xúc ở tag thoại: {{EMOTIONS}}.

CÁCH TRẢ
- Một ID có thể thành 1–3 dòng (ngăn bằng \n), mỗi dòng là một dòng lời có tag ([DẪN] / [NAM:key|cảm_xúc] / [NỮ:key|cảm_xúc]). Không
  viết [BEAT], [SCENE]. Không xóa câu (thay bằng câu đúng).
- Lời gọi tên đứng một mình (lỗi gọi_tên_lẻ): trả ID đó là chuỗi rỗng "" và viết câu ngay sau (nếu cũng được giao) thành MỘT dòng gồm
  lời gọi + câu đó. Chỉ trường hợp này được trả rỗng.
- Gợi ý sửa (→) chỉ là hướng; không thêm sự kiện, nhân vật, con số mới.

CÁC CÂU CẦN SỬA:
{{ITEMS}}

XUẤT DUY NHẤT MỘT JSON: {"lines": {"<ID>": "<dòng mới có tag>", "...": "..."}}
