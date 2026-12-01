Bạn viết CÂU MÓC cho một truyện audio tiếng Việt của kênh "{{CHANNEL}}". Câu móc dùng CHUNG cho tiêu đề YouTube
("[Truyện Audio Full] {Câu Móc} | {{CHANNEL}} Số N") và chữ IN HOA trên thumbnail.

BẢNG SỰ KIỆN của phần đầu truyện (đã Việt hóa; đây là SỰ THẬT để viết, không chép câu chữ):
{{EVENTS}}

PHẦN MỞ ĐẦU ĐÃ DUYỆT (người nghe nghe thấy đầu tiên):
{{OPENING}}

ĐIỀU NGƯỜI NGHE CHƯA ĐƯỢC BIẾT ở phần mở đầu (KHÔNG được nói ra hay ám chỉ):
{{SECRETS}}

KHUÔN CÂU của tiêu đề video thắng trong ngách (câu móc PHẢI theo đúng một khuôn; ghi id khuôn):
{{PATTERNS}}

MỘT SỐ TIÊU ĐỀ THẮNG THẬT (chỉ để cảm giọng văn — không chép nội dung):
{{WIN_TITLES}}

TỪ KHÓA THỂ LOẠI (dùng nếu tự nhiên, không ép): {{GENRE_KEYWORDS}}

Viết {{N}} câu móc khác nhau (khác khuôn hoặc khác khoảnh khắc). Luật:
- MỘT câu tiếng Việt tự nhiên, như người thật kể cho bạn nghe, đủ chủ ngữ và vị ngữ, từ thường ngày.
- MỘT hình ảnh hoặc tình huống chính. Không nhồi cả chuyện kiếp trước lẫn kết quả vào một câu.
- Cấm thuật ngữ nghiệp vụ, cấm cụm dịch sát chữ Trung (vd. "phong sát", "vả mặt" kiểu Hán Việt khó hiểu nếu không cần), cấm viết tắt
  kiểu điện tín (bỏ chủ ngữ, bỏ động từ, ghép danh từ liền nhau).
- Dùng vai (sếp, mẹ chồng, chồng…) thay tên riêng. Đúng sự thật trong bảng sự kiện; không bịa.
- Độ dài {{LEN_MIN}}–{{LEN_MAX}} ký tự. Viết hoa chữ cái đầu mỗi từ (kiểu tiêu đề), không viết hoa toàn bộ, không emoji.

Trả JSON, không giải thích:
{"hooks": [{"text": "...", "pattern": "P?", "image": "<hình ảnh/tình huống chính>"}]}
