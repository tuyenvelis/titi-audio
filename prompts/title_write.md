Bạn viết TIÊU ĐỀ YouTube cho một truyện audio tiếng Việt (kênh "{{CHANNEL}}", chuyển thể từ truyện Trung đã nổ trên Bilibili).
Mục tiêu theo thứ tự: (1) người lướt điện thoại đọc một lần hiểu ngay AI – CHUYỆN GÌ – và TÒ MÒ cú lật; (2) có từ khóa thể loại
người Việt hay gõ; (3) đúng truyện, không hứa điều truyện không có.

TIÊU ĐỀ NGUỒN (đã nổ — câu móc đã được chứng minh): {{SOURCE}}

BẢNG VIỆT HÓA (vai, giới tính, quan hệ, tiền, bối cảnh {{ERA}}):
{{LOC}}

PHẦN MỞ ĐẦU KỊCH BẢN (chỉ để hiểu đúng các ý của tiêu đề nguồn, KHÔNG lấy tình tiết mới từ đây):
{{OPENING}}

THỂ LOẠI: {{GENRE}} — từ khóa người Việt hay gõ (theo dữ liệu): {{KEYWORDS}}
KHUÔN TIÊU ĐỀ THẮNG của thể loại này (lift = lượt xem so với trung vị chính kênh), kèm ví dụ thật:
{{PATTERNS}}
Phần móc của nhóm thắng dài {{LEN_LO}}–{{LEN_HI}} ký tự (không tính nhãn kênh). Từ khóa thể loại có lift cao nhất khi đặt ở {{KW_POS}}.
Cách gọi vai có trong tiêu đề ngách: {{ROLE_TERMS}}

VIỆC:
1. Ý MÓC của tiêu đề nguồn, dịch theo NGHĨA (白月光 = người mình thầm thương; 豪门公子 = cậu ấm hào môn). Mỗi ý ghi:
   - "rank": "lõi" (sự việc chính hoặc cú lật / phản đòn) hay "phụ" (cảm xúc, câu chốt chung chung, chi tiết trang trí);
   - "slot": "chuyen_gi" (sự việc / nỗi bất công) hay "cu_lat" (cú lật / phản đòn) cho ý lõi; "khac" cho ý phụ;
   - "cues": các NHÓM cụm nhận diện ý — mỗi nhóm là một danh sách các cách nói đồng nghĩa tiếng Việt CÓ DẤU, viết thường, ngắn
     (1–4 chữ), vd. [["ngồi tù thay", "gánh tội thay", "đi tù thay"], ["người mình thầm thương", "người thương", "người mình thương"]].
     Một tiêu đề CÓ ý này khi chứa ít nhất một cụm của MỖI nhóm. Liệt kê đủ cách nói tự nhiên người Việt hay dùng.
2. VAI ĐỐI DIỆN (người còn lại trong quan hệ với nhân vật chính, theo tiêu đề nguồn): "text" + "cues" (một nhóm đồng nghĩa,
   vd. ["người mình thầm thương", "người thương", "người mình thương"]). {{AI_RULE}}
3. "genre_in_source": tiêu đề nguồn có chữ chỉ thể loại không (vd. 重生 → "trọng sinh", 大女主 → "nữ cường"); nếu có ghi vào
   "genre_word" ĐÚNG từ tiếng Việt mà mọi ứng viên sẽ dùng cho chữ đó (lấy từ danh sách từ khóa ở trên nếu có từ tương đương).
4. {{N}} ỨNG VIÊN phần móc tiêu đề — mỗi ứng viên là MỘT CÁCH DIỄN ĐẠT KHÁC của tiêu đề nguồn:
   - Có MỌI ý LÕI (dùng một cụm nhận diện của mỗi nhóm, nguyên văn hoặc cách nói tự nhiên có trong danh sách cues); ý PHỤ được bỏ
     khi không đủ chỗ. Chỉ được đổi câu chữ, thứ tự vế, chỗ đặt từ khóa thể loại, theo khuôn thắng. CẤM chế câu móc mới từ tình
     tiết khác trong truyện.
   - Có ít nhất MỘT từ khóa trong danh sách "từ khóa người Việt hay gõ" ở trên (code kiểm, thiếu là loại) — chữ thể loại của
     nguồn (genre_word, vd. "nữ cường") KHÔNG thay được từ khóa này; nguồn có chữ thể loại thì BẮT BUỘC giữ thêm, đặt ở {{KW_POS}}.
   - Cách gọi hợp bối cảnh {{ERA}}: {{ADDRESS_RULE}}
   - Từ chỉ vai: cách người Việt nói hằng ngày hoặc có trong danh sách trên; không dịch kiểu "nữ + chức danh" (nữ sếp → sếp nữ…).
   - Nói được thành lời, không kiểu điện tín; không tên nhân vật; chữ quan trọng nhất đặt đầu; dài {{LEN_LO}}–{{LEN_HI}} ký tự;
     Viết Hoa Chữ Đầu Mỗi Từ; không dấu chấm phẩy, không emoji, không nhãn kênh. Ứng viên số 1 sát nghĩa tiêu đề nguồn nhất.
   - Mỗi ứng viên gắn MỘT "direction" (hướng); MỖI hướng có ít nhất một ứng viên; mọi hướng vẫn giữ đủ ý lõi, không chế tình tiết:
     · "su_viec": sự việc + cú lật, sát tiêu đề nguồn (ứng viên số 1 thuộc hướng này).
     · "cam_xuc": nhấn cảm xúc gần gũi CÓ THẬT trong nguồn (hy sinh, phản bội, mất mát…); chỉ dùng MỘT từ cảm xúc mạnh khi truyện
       đủ sức nặng — không hứa quá nội dung.
     · "cau_hoi_dao_nguoc": dạng câu hỏi hoặc trái kỳ vọng ("Vì Sao…", "Tưởng… Hóa Ra…") dựa ĐÚNG cú lật của nguồn.
     Lift theo hướng trong ngách (dữ liệu): {{DIRECTION_LIFT}}.
   - KHÔNG dùng yếu tố khêu gợi / giới tính để câu click.

Trả JSON:
{"ideas": [{"text": "...", "rank": "lõi|phụ", "slot": "chuyen_gi|cu_lat|khac", "cues": [["...", "..."], ["..."]]}, ...],
 "opposite": {"text": "...", "cues": ["...", "..."]},
 "genre_in_source": true, "genre_word": "...",
 "candidates": [{"text": "...", "direction": "su_viec|cam_xuc|cau_hoi_dao_nguoc", "pattern": "<tên khuôn, hoặc dịch_sát cho số 1>"}, ...]}
