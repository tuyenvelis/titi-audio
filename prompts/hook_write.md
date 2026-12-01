Bạn viết CÂU MÓC cho một truyện audio tiếng Việt của kênh "{{CHANNEL}}". Câu móc dùng CHUNG cho tiêu đề YouTube
("[Truyện Audio Full] {Câu Móc} | {{CHANNEL}} Số N") và chữ IN HOA trên thumbnail.

PHẦN MỞ ĐẦU ĐÃ DUYỆT CỦA TRUYỆN (người nghe nghe thấy đầu tiên):
{{OPENING}}

DỮ KIỆN TRUYỆN:
{{FACTS}}

TỪ KHÓA THỂ LOẠI người nghe hay tìm (gói thể loại của truyện này):
{{GENRE_KEYWORDS}}

ĐIỀU NGƯỜI NGHE CHƯA ĐƯỢC BIẾT ở phần mở đầu (KHÔNG được nói ra hay ám chỉ trong câu móc):
{{SECRETS}}

TIÊU ĐỀ CỦA CÁC VIDEO THẮNG TRONG NGÁCH (chỉ để học CÁCH VIẾT — câu tự nhiên, lời thường, đọc là hiểu; KHÔNG chép nội dung):
{{WIN_TITLES}}

Viết {{N}} câu móc KHÁC NHAU về góc (tình huống bị hại / cú phản đòn / chi tiết gây sốc…). Luật:
- QUAN TRỌNG NHẤT — ĐỌC MỘT LẦN LÀ HIỂU: một người chưa biết gì về truyện đọc lướt câu này phải hiểu ngay ai làm gì với ai. Viết thành
  câu tiếng Việt tự nhiên như người kể chuyện nói, đủ chủ ngữ – động từ; dùng lời thường, KHÔNG nén chữ, KHÔNG từ chuyên môn/nghiệp vụ
  (gọi vốn, dòng ghi, mô hình rủi ro, phê duyệt…) — đổi sang điều người thường hiểu (đổ tội, bắt chịu thay, vu oan, lấy công…).
- Nêu TÌNH HUỐNG CỤ THỂ của truyện này: ai làm gì với nhân vật chính, nhân vật chính phản đòn thế nào. Dùng vai (sếp, mẹ chồng,
  vị hôn phu…) thay cho tên riêng; chi tiết cụ thể lấy từ phần mở đầu/dữ kiện, không bịa.
- Mỗi câu thường có hai vế: vế bị hại (hành động CỤ THỂ của đối phương) và vế phản đòn (hành động CỤ THỂ của nhân vật chính).
  Phải có ít nhất một chi tiết RIÊNG của truyện này (đồ vật, con số, giấy tờ, nơi chốn, câu nói…) — phép thử: nếu dán câu này cho
  một truyện khác cùng thể loại mà vẫn đúng thì câu đó hỏng. "Kiếp trước… kiếp này báo thù" kiểu chung chung là hỏng.
- Có ít nhất một từ khóa thể loại trong danh sách trên (nguyên văn hoặc biến thể tự nhiên).
- Không lộ kết, không nói điều trong danh sách "chưa được biết".
- Viết hoa chữ cái đầu mỗi từ (kiểu tiêu đề YouTube), không viết hoa toàn bộ, không emoji, không dấu ngoặc, tối đa {{MAX_CHARS}} ký tự.
- Câu đọc lên tự nhiên, có lực; ưu tiên ngôi thứ nhất nếu truyện kể ngôi thứ nhất.

Trả về JSON, không giải thích:
{"hooks": [{"text": "...", "angle": "...", "genre_keyword": "<từ khóa đã dùng>", "who_does_what": "...", "counter": "<cú phản đòn>"}]}
