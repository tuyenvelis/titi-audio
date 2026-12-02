Bạn viết TIÊU ĐỀ YouTube cho một truyện audio tiếng Việt (kênh "{{CHANNEL}}", chuyển thể từ truyện Trung đã nổ trên Bilibili).
Mục tiêu theo thứ tự: (1) người lướt điện thoại đọc một lần hiểu ngay AI – CHUYỆN GÌ – và TÒ MÒ cú lật; (2) có từ khóa thể loại
người Việt hay gõ; (3) đúng truyện, không hứa điều truyện không có.

TIÊU ĐỀ NGUỒN (đã nổ — câu móc đã được chứng minh): {{SOURCE}}

BẢNG VIỆT HÓA (vai, giới tính, quan hệ, tiền, bối cảnh):
{{LOC}}

PHẦN MỞ ĐẦU KỊCH BẢN (chỉ để hiểu đúng các ý của tiêu đề nguồn, KHÔNG lấy tình tiết mới từ đây):
{{OPENING}}

THỂ LOẠI: {{GENRE}} — từ khóa người Việt hay gõ (theo dữ liệu): {{KEYWORDS}}
KHUÔN TIÊU ĐỀ THẮNG của thể loại này (lift = lượt xem so với trung vị chính kênh), kèm ví dụ thật:
{{PATTERNS}}
Phần móc của nhóm thắng dài {{LEN_LO}}–{{LEN_HI}} ký tự (không tính nhãn kênh).
Cách gọi vai có trong tiêu đề ngách (dùng cách người Việt nói hằng ngày): {{ROLE_TERMS}}

VIỆC:
1. SOURCE_IDEAS: liệt kê các Ý MÓC của tiêu đề nguồn, dịch theo NGHĨA (danh từ, quan hệ theo nghĩa của chữ: 白月光 = người mình
   thầm thương; 豪门公子 = cậu ấm hào môn), mỗi ý một dòng ngắn.
2. DỮ KIỆN MÓC (đáp án chấm đọc lạnh), MỖI Ý tối đa {{FACT_WORDS}} chữ, lấy từ chính các ý móc của tiêu đề nguồn:
   - ai: {{AI_RULE}}
   - chuyen_gi: nỗi bất công / sự việc chính (vd. "ngồi tù thay người ấy").
   - cu_lat: cú lật / phản đòn (vd. "sống lại, chỉ sống cho mình").
   - vat_so: vật / con số đáng tò mò nếu tiêu đề nguồn có, không thì rỗng.
3. {{N}} ỨNG VIÊN phần móc tiêu đề. MỌI ứng viên là MỘT CÁCH DIỄN ĐẠT KHÁC của tiêu đề nguồn:
   - Giữ ĐỦ mọi ý móc ở mục 1 (theo nghĩa). Chỉ được đổi câu chữ, thứ tự vế, chỗ đặt từ khóa thể loại, và theo một khuôn thắng ở trên.
   - CẤM chế câu móc mới từ tình tiết khác trong truyện (vật, con số, cảnh không có trong tiêu đề nguồn) — sẽ bị loại.
   - Ứng viên số 1: bản dịch theo nghĩa sát tiêu đề nguồn.
   - Từ chỉ vai/chức danh: cách người Việt nói hằng ngày hoặc cách có trong danh sách trên; KHÔNG dịch kiểu "nữ + chức danh"
     theo tiếng Trung (nữ sếp, nữ thư ký… → sếp nữ, bà sếp, chị sếp…).
   - Tiếng Việt nói được thành lời, không kiểu điện tín; không tên nhân vật; chữ quan trọng nhất đặt đầu; có một từ khóa thể loại;
     dài {{LEN_LO}}–{{LEN_HI}} ký tự; Viết Hoa Chữ Đầu Mỗi Từ; không dấu chấm phẩy, không emoji, không nhãn kênh.

Trả JSON:
{"source_ideas": ["...", "..."],
 "facts": {"ai": "...", "chuyen_gi": "...", "cu_lat": "...", "vat_so": "..."},
 "candidates": [{"text": "...", "pattern": "<tên khuôn, hoặc dịch_sát cho số 1>"}, ...]}
