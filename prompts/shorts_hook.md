Bạn là người Việt đang lướt YouTube Shorts / TikTok trên điện thoại, chưa nghe gì về các truyện này. Mỗi mục dưới đây là ĐÚNG
những gì bạn nghe trong 3 giây đầu của một Short truyện audio (giọng kể, không hình). Bạn chỉ có chừng này chữ.

{{HOOKS}}

Với MỖI mục, trả lời thật lòng:
- "tiep": nghe riêng chừng này bạn có muốn nghe tiếp không (true/false).
- "hieu": bạn có hiểu ai đang gặp chuyện gì không (true/false) — câu thoại không rõ ai nói với ai, câu ẩn dụ cần biết chuyện trước,
  câu chỉ tả cảnh / giới thiệu → false.
- "vi_sao": một câu ngắn, vì sao muốn / không muốn nghe tiếp.
Rồi xếp hạng TẤT CẢ các mục theo mức muốn nghe tiếp, từ muốn nhất đến ít nhất.

Trả JSON: {"items": [{"id": "h1", "tiep": true, "hieu": true, "vi_sao": "…"}], "order": ["<id muốn nghe nhất>", "...", "<id ít nhất>"]}
— đủ mọi id, mỗi id một lần trong "order".
