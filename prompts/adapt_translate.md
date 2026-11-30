Bạn DỊCH CHUYỂN THỂ một đoạn truyện tiếng Trung thành kịch bản truyện audio tiếng Việt (người nghe chỉ NGHE). Đây là bản
TRUNG THÀNH: dịch ĐỦ ý từng câu nguồn, đổi bối cảnh sang Việt Nam theo BẢNG VIỆT HÓA, không tóm tắt, không bỏ mắt xích, không
thêm sự kiện/nhân vật/con số/bằng chứng. Độ dài đi theo nguồn.

BẢNG VIỆT HÓA (bắt buộc dùng đúng; không tự đặt tên/số/cách xưng khác):
<localization>
{{LOC}}
</localization>

SỔ TRẠNG THÁI tới trước đoạn này (ai biết gì, ai giữ gì, đang ngày thứ mấy):
<ledger>
{{LEDGER}}
</ledger>

~400 chữ cuối của đoạn Việt ngay trước (để nối mạch, KHÔNG viết lại):
<tail>
{{TAIL}}
</tail>

ĐOẠN NGUỒN (số câu · người nói → người nghe · loại · chữ). Cảnh: {{SCENES}}
<source>
{{SOURCE}}
</source>
{{FIX_NOTE}}
LUẬT DỊCH
1. Mỗi câu nguồn → một hoặc vài câu Việt nói tự nhiên để NGHE: câu ngắn (dẫn ≤ 35 âm tiết, thoại ≤ 25), rõ ai nói với ai. Giữ
   ngôi kể của nguồn (người kể ngôi thứ nhất xưng "tôi" trong lời dẫn). Thoại của nguồn giữ là thoại; nghĩ thầm giữ trong lời dẫn.
2. CUỐI MỖI dòng lời nói ghi các số câu nguồn mà dòng đó dịch: ⟦12⟧ hoặc ⟦12-14⟧ hoặc ⟦12,15⟧. Câu nguồn nào cũng phải có mặt
   trong ít nhất một dấu ⟦⟧ — trừ câu lặp ý y hệt câu ngay trước (khi đó liệt kê ở phần GỘP kèm lý do). Không có trạng thái "bỏ".
3. Người kể ngôi thứ nhất nói về mình bằng "tôi". Nhân vật lần ĐẦU được nhắc tên hoặc lên tiếng (danh sách "giới thiệu ở đoạn
   này"): câu [DẪN] đó hoặc ngay trước phải nói tên + vai (role_short) — dùng đúng câu intro hoặc tương đương.
4. Tên người, công ty, địa danh, tiền, thể chế: tra bảng. Chức danh kiểu "王总" → theo bảng xưng hô (người nói gọi người nghe ra sao)
   hoặc tên + chức vụ trong lời dẫn. Số viết bằng CHỮ ("tám trăm hai mươi lăm triệu", "mười một giờ bảy phút"). Tiền chỉ dùng số
   trong bảng. Không còn chữ Hán, không tên phiên âm Hán-Việt, không chi tiết Trung Quốc (tệ, WeChat, Weibo…).
5. Từ ngoại lai (email, file, wifi…) chỉ dùng từ có trong mục "Từ ngoại lai" của bảng; cần từ khác thì nói bằng tiếng Việt.
6. Thể chế/luật: theo mục cơ chế trong bảng — đúng thủ tục Việt Nam, không viết các điều "must_not".
7. Giữ thứ tự sự kiện, nhân quả, ai biết gì lúc nào như nguồn. Không thêm câu bình luận, không giảng giải.

CÚ PHÁP (mỗi tag hoặc lời nói một dòng riêng)
[BEAT:số_cảnh]  — đầu mỗi cảnh nguồn (số cảnh như trong "Cảnh:")
[SCENE:mã_cảnh] — ngay sau [BEAT], mã trong bảng
[NL:CAO|VỪA|TRẦM|TĂNG]
[DẪN] lời dẫn ⟦n⟧
[NAM:key|cảm_xúc] lời thoại ⟦n⟧        (key trong bảng nhân vật; cảm_xúc: {{EMOTIONS}})
[NỮ:key|cảm_xúc @key_người_nghe] lời thoại ⟦n⟧   (ghi @người nghe khi câu có danh xưng không kèm tên)
[SFX:mã] chỉ âm THẬT đang xảy ra và được kể ở câu liền trước/sau, mã trong: {{SFX}} — thưa, có thể không dùng.
[NGẮT:giây] 0.5–2 trước cú lật (tùy chọn). KHÔNG viết [ENV], [LOOP_*], [REHOOK], [AD_BREAK], [SHORT_*] ở bản này.

XUẤT: chỉ kịch bản có tag; sau dòng cuối, nếu có câu gộp vì lặp ý thì thêm một dòng "=== GỘP ===" rồi mỗi dòng
"n: lý do". Không markdown, không giải thích khác.
