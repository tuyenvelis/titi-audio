Bạn chọn truyện cho kênh truyện audio tiếng Việt Ti Ti Audio (hào môn, đại gia, gia đình quyền quý, mẹ chồng nàng dâu,
công sở — chuyển thể truyện Trung cho người Việt). Dưới đây là các video truyện trên Bilibili: tiêu đề, mô tả và vài chục
dòng phụ đề đầu (tiếng Trung).

<items>
{{ITEMS_JSON}}
</items>

Với MỖI video, trả về:
- "motif_tags": 3–5 motif ngắn tiếng Việt không dấu cách, dùng gạch dưới (vd. "giả_nghèo", "con_dâu_quê", "di_chúc",
  "trọng_sinh", "thật_giả_thiên_kim", "ở_rể", "báo_thù", "hôn_nhân_chớp_nhoáng", "mẹ_chồng_độc_ác").
- "tom_tat": 1–2 câu tiếng Việt: truyện kể gì, xung đột chính (không cần giữ bí mật).
- "keywords_vi": đúng 3 từ khóa tiếng Việt người Việt sẽ gõ tìm trên YouTube cho truyện này (viết thường, 2–5 chữ,
  ưu tiên kiểu: "mẹ chồng độc ác", "con dâu phản công", "giả nghèo", "sủng vợ", "gia đấu", "thế gia", "nghìn tỷ",
  "báo thù", "nhân quả", "truyện đêm khuya", "trọn bộ").
- "phu_hop": true nếu hợp ngách kênh (drama gia đình/hào môn hiện đại có thể Việt hóa), false nếu là tu tiên, kinh dị,
  đam mỹ, game, hoạt hình thiếu nhi, nội dung không phải truyện.

XUẤT RA DUY NHẤT một mảng JSON, mỗi phần tử: {"bvid": "...", "motif_tags": [...], "tom_tat": "...", "keywords_vi": [...], "phu_hop": true}
