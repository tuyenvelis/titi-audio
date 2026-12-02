Bạn viết TIÊU ĐỀ YouTube cho một truyện audio tiếng Việt (kênh "{{CHANNEL}}", chuyển thể từ truyện Trung đã nổ trên Bilibili).
Mục tiêu theo thứ tự: (1) người lướt điện thoại đọc một lần hiểu ngay AI – CHUYỆN GÌ – và TÒ MÒ cú lật; (2) có từ khóa thể loại
người Việt hay gõ; (3) đúng truyện, không hứa điều truyện không có.

TIÊU ĐỀ NGUỒN (đã nổ): {{SOURCE}}

BẢNG VIỆT HÓA (vai, giới tính, quan hệ, tiền, bối cảnh):
{{LOC}}

PHẦN MỞ ĐẦU KỊCH BẢN:
{{OPENING}}

THỂ LOẠI: {{GENRE}} — từ khóa người Việt hay gõ (theo dữ liệu): {{KEYWORDS}}
KHUÔN TIÊU ĐỀ THẮNG của thể loại này (đo trên tiêu đề đối thủ: lift = lượt xem so với trung vị chính kênh), kèm ví dụ thật:
{{PATTERNS}}
Phần móc của nhóm thắng dài {{LEN_LO}}–{{LEN_HI}} ký tự (không tính nhãn kênh).

VIỆC:
1. Rút DỮ KIỆN MÓC của truyện (từ bảng + mở đầu, đúng truyện): ai (vai chính, nói bằng vai, không tên), chuyện gì (nỗi bất
   công / sự việc), cú lật (phản đòn / bước ngoặt), vật hoặc con số đáng tò mò (nếu có). MỖI Ý NGẮN, tối đa {{FACT_WORDS}} chữ,
   đúng kiểu một người lạ nói lại sau khi đọc một tiêu đề hay (vd. ai: "nhân viên nam"; chuyện gì: "ngồi tù thay nữ sếp";
   cú lật: "sống lại, đòi lại chiếc vòng vàng") — đây là đáp án để chấm đọc lạnh.
2. Viết {{N}} ỨNG VIÊN phần móc tiêu đề:
   - Ứng viên số 1 LUÔN là bản dịch theo NGHĨA sát tiêu đề nguồn (danh từ, quan hệ dịch theo nghĩa của chữ: 白月光 = người
     mình thầm thương; không thay bằng vai trong truyện).
   - Các ứng viên còn lại theo các khuôn thắng ở trên (mỗi ứng viên một khuôn khác nhau nếu được).
   - Mọi ứng viên: tiếng Việt nói được thành lời, KHÔNG kiểu điện tín; KHÔNG tên nhân vật (dùng vai: tôi, chồng, sếp, mẹ chồng…);
     chữ quan trọng nhất đặt đầu; có một từ khóa thể loại ở trên; dài {{LEN_LO}}–{{LEN_HI}} ký tự; Viết Hoa Chữ Đầu Mỗi Từ;
     không dấu chấm phẩy, không emoji, không nhãn kênh.

Trả JSON:
{"facts": {"ai": "...", "chuyen_gi": "...", "cu_lat": "...", "vat_so": "..."},
 "candidates": [{"text": "...", "pattern": "<tên khuôn ở trên, hoặc dịch_sát cho số 1>"}, ...]}
