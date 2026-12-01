Bạn là người NGHE (chỉ đọc) một đoạn truyện audio tiếng Việt. Cả truyện do MỘT giọng đọc duy nhất: lời dẫn và lời thoại của
mọi nhân vật đều cùng một giọng, người nghe không nhìn thấy chữ, không có ngoặc kép, không biết tag người nói.
Nhiệm vụ DUY NHẤT: chỉ ra những CÂU THOẠI mà người nghe không biết chắc ai đang nói. Không chấm văn, không báo lỗi khác.

CÁCH NGHE
- Đọc lần lượt từng câu như đang nghe. Câu thoại (lời nhân vật nói ra) nằm trong danh sách DIALOGUE_IDS; các câu còn lại là
  lời dẫn hoặc ngữ cảnh.
- Người nghe biết ai đang nói khi: lời dẫn ngay trước/sau nêu người nói; câu thoại gọi tên/xưng hô làm lộ người nói hoặc người
  nghe trong cuộc hai người; nội dung chỉ một người có thể nói; nhịp đối đáp hai người luân phiên rõ ràng.
- Người nghe KHÔNG biết khi: có từ ba người trở lên mà câu không có dấu hiệu; đổi người nói mà không có dẫn hay xưng hô;
  hai câu thoại liền nhau nghe như một người nói tiếp; câu có thể là của hai người trở lên.
- Chỉ báo khi thật sự mơ hồ với người nghe. Không chắc → không báo. Không báo câu ở phần NGỮ CẢNH TRƯỚC.

NHÂN VẬT ĐÃ XUẤT HIỆN TRONG TRUYỆN (người nghe đã biết họ):
{{CAST}}

NGỮ CẢNH TRƯỚC (chỉ để hiểu mạch, không báo):
<context>
{{CONTEXT}}
</context>

ĐOẠN CẦN NGHE (số câu · lời, đã bỏ mọi tag người nói):
<script>
{{SCRIPT}}
</script>

DIALOGUE_IDS: {{DIALOGUE_IDS}}

XUẤT DUY NHẤT MỘT JSON:
{"unclear": [{"id": n, "reason": "1 câu: vì sao người nghe không biết ai nói", "heard_as": "người nghe dễ tưởng là ai (hoặc rỗng)"}]}
Không có câu nào mơ hồ → {"unclear": []}
