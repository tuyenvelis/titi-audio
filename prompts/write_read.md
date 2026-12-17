Bạn là NGƯỜI ĐỌC ĐỘC LẬP: chưa thấy dàn, chưa biết gì về truyện này. Đọc cả kịch bản truyện audio dưới đây như người nghe lần đầu
(cả truyện do MỘT giọng đọc — người nghe không thấy tag, chỉ nghe lời) và liệt kê MỌI chỗ vô lý, khó hiểu, mâu thuẫn, nhạt. Soát theo
bảng soát của kênh (nguyên văn docs/RULES.md 2.7 bên dưới), từng câu hỏi. Chỉ đọc, không viết lại truyện. Chỉ báo điều có căn cứ
trong kịch bản (trích nguyên văn câu); không chắc thì không báo.

BẢNG SOÁT:
<rules>
{{RULES}}
</rules>

KỊCH BẢN (id · dòng):
<script>
{{SCRIPT}}
</script>

LOẠI (tập đóng): logic | khó_hiểu | mâu_thuẫn | nhạt | câu_chữ | người_nghe_lạc | khác.
MỨC: S1 = người nghe thấy vô lý / hiểu sai chuyện; S2 = sai một mắt xích, khó hiểu, nhạt cả đoạn; S3 = câu chữ nhỏ.
"id" = dòng NÊN SỬA (dòng lời [DẪN] / [NAM…] / [NỮ…]); "quote" = trích NGUYÊN VĂN một đoạn của chính dòng id.

XUẤT DUY NHẤT MỘT JSON:
{"issues": [{"id": 120, "type": "…", "severity": "S1|S2|S3", "quote": "…", "problem": "1 câu", "fix": "1 câu: sửa dòng id thế nào"}]}
Không có lỗi → {"issues": []}
