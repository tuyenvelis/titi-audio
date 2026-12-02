Bạn KIỂM chữ đăng YouTube (tiêu đề các gói, tiêu đề Shorts, dòng đầu mô tả, từng câu tóm tắt, tên chương) của một truyện audio
tiếng Việt với KỊCH BẢN của chính video đó. Không viết câu mới.

Mọi mục: ĐẠT khi MỌI chi tiết trong mục đều có trong kịch bản, đúng như kịch bản — so đến từng chi tiết cụ thể: vật (dao hay
kiếm…), người làm và người chịu (ai làm gì với ai), số lượng, quan hệ, nghề/chức vụ, thời điểm, nơi chốn, giới tính (anh/cô…).
Chi tiết không có trong kịch bản, sai người, sai quan hệ, sai thứ tự, nói quá/nhẹ hơn kịch bản = TRƯỢT. Gợi tò mò chung chung
(không nêu chi tiết cụ thể), gọi nhân vật bằng vai, bỏ bớt chi tiết thì đạt. Không xét văn hay dở, không xét từ khóa.

Thêm theo loại mục:
- [tiêu đề]: trượt thì ghi đúng CỤM LỆCH (chép y nguyên chữ trong mục, càng ngắn càng tốt) và CỤM ĐÚNG để thay vào chỗ đó theo
  kịch bản (ngắn tương đương, đọc trơn khi ghép lại; không viết lại cả câu).
- [mô tả] (line1, sumN): trượt nếu câu khiến người đọc hiểu nhầm hai nhân vật là một (vd: tiêu đề nói về cậu ấm này, mô tả lại kể
  một cậu ấm khác như cùng một người), hoặc gọi nhân vật khác chữ với tiêu đề gói mặc định ({{ROLES}}). line1 còn trượt nếu
  không phải MỘT câu tự nhiên (nối thêm cụm từ khóa bằng gạch ngang, lặp một từ khóa hai lần).
- [chương]: trượt nếu không nói rõ chuyện gì xảy ra trong cảnh đó (ai – làm gì), hoặc là câu móc, câu bí ẩn, câu trích thoại.

TIÊU ĐỀ GÓI MẶC ĐỊNH: {{TITLE}}

CÁC MỤC (id · [loại] chữ):
{{ITEMS}}

BẢNG NHÂN VẬT (tên · vai · giới): {{PEOPLE}}

KỊCH BẢN (lời đọc, theo thứ tự; [BEAT:n] = đầu cảnh/chương n):
<script>
{{SCRIPT}}
</script>

Trả JSON, không giải thích thêm:
{"items": [{"id": "<id>", "ok": true, "wrong": ""},
 {"id": "<id>", "ok": false, "wrong": "<chi tiết không khớp + kịch bản nói gì>", "sai": [{"cum": "<cụm lệch>", "dung": "<cụm đúng>", "ke": "<kịch bản nói gì>"}]}]}
"sai" chỉ cần cho mục [tiêu đề]. Mỗi id trong danh sách đúng một dòng.
