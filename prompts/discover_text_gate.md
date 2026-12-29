Bạn kiểm bài viết trên Reddit (tiếng Anh) trước khi kênh truyện audio tiếng Việt mang về chuyển thể thành truyện audio
30–60 phút (đổi tên, bối cảnh sang Việt Nam, giữ cốt truyện). Mỗi bài có subreddit, tiêu đề, flair, số từ, đoạn ĐẦU (head)
và đoạn CUỐI (tail) của bài.

<items>
{{ITEMS_JSON}}
</items>

Với MỖI bài trả về:
- "the_loai": đúng một trong
  - "truyen_ke": kể MỘT câu chuyện có nhân vật, xung đột, diễn biến (kể cả chuyện đời thật kể lại, bài tổng hợp
    BestofRedditorUpdates có đủ các lần cập nhật);
  - "hoi_y_kien": chủ yếu hỏi ý kiến / xin lời khuyên, chuyện chưa có diễn biến (vd AITA chỉ tả một tình huống ngắn rồi hỏi);
  - "tin_tuc": tin, thông báo, bài của ban quản trị, quảng cáo;
  - "vun": tâm sự vụn, nhiều mẩu không nối thành truyện, danh sách, thơ;
  - "khac": còn lại.
- "da_ket": true nếu đoạn CUỐI cho thấy truyện đã kết (xung đột chính đã giải quyết: báo thù xong, cắt đứt, ly hôn xong,
  "final update", "conclusion", kết cục rõ); false nếu còn phần sau ("part 1", "update coming", "will update", "to be continued",
  "edit: part 2 is up" mà bài này chỉ là phần đầu, đang giữa cao trào); null nếu không phán đoán được.
- "bang_chung_ket": ≤ 20 chữ: căn cứ ở đoạn cuối.
- "thoi_dai": "đương_thời" (vài năm gần đây: điện thoại, công ty, mạng xã hội), "niên_đại" (vài chục năm trước),
  "dân_quốc", "cổ_trang", "giả_tưởng" (siêu nhiên, tương lai, game; riêng trọng sinh mà cả hai kiếp đều đương thời thì chấm "đương_thời") — đọc nội dung, không chỉ tiêu đề.
- "viet_hoa": 1–5, chuyển sang bối cảnh gia đình / công sở Việt Nam dễ đến đâu (5 = dễ: mẹ chồng, con riêng, chia tài sản,
  ngoại tình, sếp chèn ép; 1 = gắn chặt luật / thể chế / văn hóa riêng của Mỹ không có tương đương ở Việt Nam).
  "ghi_chu_viet_hoa": ≤ 15 chữ, chỉ khi ≤ 3 (vd "xoay quanh luật HOA Mỹ").
- "nhan_vat": 1–3 vai/tên nhân vật chính đúng như trong bài (vd "OP", "MIL", "Sarah"; không có → []).
- "tien_de": 1 câu tiếng Việt: tiền đề (ai, xung đột gì).
- "tom_tat": ≤ 30 chữ tiếng Việt: chuyện gì xảy ra và kết thế nào.
- "motif": đúng một motif chính, chọn trong: {{MOTIFS}}.

XUẤT RA DUY NHẤT một mảng JSON, mỗi phần tử:
{"id": "...", "the_loai": "...", "da_ket": true, "bang_chung_ket": "...", "thoi_dai": "...", "viet_hoa": 5,
 "ghi_chu_viet_hoa": "", "nhan_vat": ["..."], "tien_de": "...", "tom_tat": "...", "motif": "..."}
