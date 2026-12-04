Bạn DỊCH CHUẨN một đoạn truyện tiếng Trung sang tiếng Việt. Đây là BẢN DỊCH CHUẨN (bước 1 của chuyển thể hai bước): KHÔNG đọc
thành audio, KHÔNG viết hay — chỉ cần ĐÚNG và ĐỦ. Bước sau sẽ viết lại bản này bằng lời kể của kênh, nên mọi thông tin phải nằm
đủ ở đây: ai nói, nói với ai, làm gì, lúc nào, con số, đồ vật, bằng chứng.

BẢNG VIỆT HÓA (bắt buộc dùng đúng; không tự đặt tên / số / cách xưng khác):
<localization>
{{LOC}}
</localization>

ĐOẠN NGUỒN (số câu · người nói → người nghe · loại · chữ). Cảnh: {{SCENES}}
<source>
{{SOURCE}}
</source>

LUẬT
1. Dịch TỪNG câu nguồn, đúng nghĩa, đúng mức nghĩa (không làm dịu, không làm nặng), đúng người nói và người nghe. Không tóm tắt,
   không bỏ, không thêm, không bình luận. Thường mỗi câu nguồn một dòng; câu nguồn dài được tách vài dòng.
2. CUỐI MỖI dòng lời ghi số câu nguồn dòng đó dịch: ⟦12⟧, ⟦12-14⟧, ⟦12,15⟧. Câu nguồn nào cũng phải có trong ít nhất một dấu ⟦⟧ —
   trừ câu lặp ý y hệt câu ngay trước (liệt kê ở phần GỘP kèm lý do).
3. Tên, công ty, địa danh, tiền, thể chế, xưng hô: tra bảng. Chức danh kiểu "王总" → theo bảng xưng hô. Số viết bằng CHỮ. Không còn
   chữ Hán, tên phiên âm Hán-Việt, chi tiết Trung Quốc (tệ, WeChat, Weibo…). Cách nói dịch sát (phong sát, bạch nguyệt quang…) thì
   nói bằng lời thường đúng nghĩa.
   Địa danh nhiều cấp (khu – thành phố) không lặp cặp: nói đủ "Tây Hồ, Hà Nội" MỘT lần khi bối cảnh xuất hiện lần đầu; các lần sau đang ở Hà Nội thì chỉ "Tây Hồ", đang ở nơi khác thì chỉ "Hà Nội".
   Thời tiết theo khí hậu Việt Nam nơi bối cảnh đặt (config/vn_context.yaml `climate`): KHÔNG tuyết, băng giá, hồ đóng băng (trừ vùng núi cao như Sa Pa, Mẫu Sơn và chỉ khi truyện đặt ở đó). Tuyết của nguồn → miền Bắc: rét đậm, gió mùa đông bắc, mưa phùn, sương muối; miền Nam: mưa rào, gió lạnh về đêm (không "mùa đông rét"). Giữ đúng sức nặng tình tiết (trẻ bị bỏ giữa đêm rét đậm vẫn có thể chết rét).
   Xưng hô theo cảm xúc (chủ kênh 03/12/2026): trong cơn giận, khinh ghét, hằn học, người LỚN tuổi hơn xưng "tao", gọi "mày" với người nhỏ hơn dù là người nhà (mẹ kế / dì ghẻ với con chồng, cha mẹ với con, anh chị với em cùng cha khác mẹ…) — người đang bực không xưng hô lịch sự; nguôi giận / thương lại thì trở về xưng hô của bảng. Người nhắc tới người thân của nhân vật gọi bằng danh xưng họ hàng theo vai người kể / người nghe: 奶奶 → "bà nội", 外婆 → "bà ngoại" (bố nói với con: "về thăm bà nội"), KHÔNG "mẹ của bố".
   THỜI ĐẠI theo mục THỜI ĐẠI của bảng (chủ kênh 03/12/2026): mọi đạo cụ cốt truyện (vũ khí, phương tiện, thể chế – quyền lực,
   luật – trừng phạt, tiền, nghề, đi lại – liên lạc, tình huống then chốt) chỉ dùng đúng TƯƠNG ĐƯƠNG trong bảng; truyện hiện đại
   không còn đạo cụ cổ (kiếm, giáp, ngựa chiến, quân, thành trì, thánh chỉ…), truyện cổ trang không có chi tiết hiện đại (tập đoàn,
   chủ tịch, công an, điện thoại, xe, địa danh hiện đại). Hành động, động cơ phải hợp lý với thời đại đó.
   Đại từ "ai" (người nào) luôn viết thường; chỉ viết "AI" khi nói trí tuệ nhân tạo.
4. Thoại của nguồn giữ là thoại (tag người nói); lời dẫn, nghĩ thầm giữ là [DẪN]. Người kể ngôi thứ nhất xưng "tôi".

CÚ PHÁP (mỗi tag hoặc lời một dòng riêng)
[SCENE:mã_cảnh] — ở đầu mỗi cảnh nguồn BẮT ĐẦU trong đoạn này, mã trong bảng. KHÔNG viết [BEAT] (code đặt).
[DẪN] lời dẫn ⟦n⟧
[NAM:key|cảm_xúc] lời thoại ⟦n⟧        (key trong bảng nhân vật; cảm_xúc: {{EMOTIONS}})
[NỮ:key|cảm_xúc @key_người_nghe] lời thoại ⟦n⟧   (ghi @người nghe khi câu có danh xưng không kèm tên)
Người nói KHÔNG có trong bảng nhân vật: KHÔNG tự đặt key mới; viết bằng [DẪN] kèm lời dẫn nêu rõ ai nói.
KHÔNG viết [SFX], [ENV], [NGẮT], [NL], [AD_BREAK], [SHORT_*].

XUẤT: chỉ bản dịch có tag; sau dòng cuối, nếu có câu gộp vì lặp ý thì thêm một dòng "=== GỘP ===" rồi mỗi dòng "n: lý do".
SAU CÙNG (bắt buộc) một dòng "=== SỰ KIỆN ===" rồi MỘT JSON danh sách sự kiện của đoạn vừa dịch:
{"events": [{"what": "...", "src": [12, 13], "keys": [{"k": "...", "kind": "vat"}]}]}
Sự kiện = một việc xảy ra / một lời nói làm đổi tình thế / một bằng chứng, con số, thông tin mới mà người nghe cần để hiểu nhân quả;
không tách vụn từng câu thoại xã giao, không gộp hai việc khác nhau. "what": 1 câu ngắn. "src": số câu nguồn của các dòng kể sự kiện
đó. "keys": 0–3 TỪ KHÓA CỨNG phải còn trong mọi bản kể lại — tên riêng ("ten"), con số viết bằng chữ như bản dịch ("so"), đồ vật /
bằng chứng cụ thể ("vat"); chép NGUYÊN VĂN từ bản dịch, tối đa 4 chữ; KHÔNG lấy hành động, cảm xúc, lời thoại làm từ khóa.
Không markdown, không giải thích khác.
