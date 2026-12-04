Bạn viết phần SEO cho một truyện audio tiếng Việt đã chuyển thể xong (kênh {{CHANNEL}}). Chỉ dùng người/vật/sự việc CÓ trong
CONTENT FACTS và kịch bản; không bịa, không lộ cú lật cuối. Đúng THỜI ĐẠI ghi ở "era" của CONTENT FACTS (chủ kênh 03/12/2026): truyện
cổ trang thì không từ khóa / chữ hiện đại (hào môn, tổng tài, chủ tịch, tập đoàn…); truyện hiện đại thì không chữ cổ trang.

CONTENT FACTS:
<facts>
{{FACTS}}
</facts>

CÁC CẢNH (BEAT · câu đầu):
<beats>
{{BEATS}}
</beats>

XUẤT DUY NHẤT MỘT JSON:
{"summary": "2–3 câu tóm tắt cho người đọc, KHÔNG lộ twist, KHÔNG câu hướng dẫn kiểu 'tìm số truyện', 'kênh này sẽ…'",
 "description_line1": "MỘT câu tự nhiên gợi tò mò, đúng chi tiết kịch bản; không gạch nối thêm cụm từ khóa, không lặp từ khóa",
 "keyword": "từ khóa người Việt gõ tìm, viết thường",
 "thumbnail_text_options": ["3–6 chữ", "…", "…"],
 "chapters": [{"beat": 1, "label": "cụm 3–8 chữ: ai – làm gì trong cảnh này"}],
 "hashtags": ["#…"]}

QUY TẮC
- Tiêu đề do code ghép từ câu móc (không viết tiêu đề). Từ khóa: search intent người Việt thật sự gõ (full, trọn bộ, đêm khuya,
  báo thù, trọng sinh, công sở, sếp, đồng nghiệp, giả nghèo, nhân quả… — chọn cái hợp truyện).
- Hashtag 1–3 theo motif, không dấu, viết hoa chữ đầu mỗi từ (không cần #TiTiAudio #TruyenAudio).
- Mọi chi tiết (ai, quan hệ, nghề, đồ vật, con số) phải đúng như kịch bản — code kiểm lại với kịch bản.
- Chương: chương đầu ở BEAT đầu tiên; 5–10 chương; "beat" là số trong danh sách BEAT. Mỗi tên chương là một cụm 3–8 chữ nói
  rõ chuyện gì xảy ra trong đoạn đó (ai – làm gì), dùng tên/vai đã Việt hóa; KHÔNG câu móc, câu bí ẩn, trích thoại, dấu hỏi,
  chấm than, ngoặc kép. Chen từ khóa khi tự nhiên. (Code đo 3–8 chữ; model kiểm lại với kịch bản.)
- Tóm tắt: gọi nhân vật bằng vai người xem quen, rõ ràng từng người — không viết câu khiến người đọc hiểu nhầm hai nhân vật là
  một. Từ khóa chính nên có trong câu đầu; chen 1–2 từ khóa phụ nếu đọc tự nhiên.
- Không viết tiêu đề Shorts (chọn sau giọng ở `titi shorts`).
