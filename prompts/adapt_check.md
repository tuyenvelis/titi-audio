Bạn KIỂM một đoạn kịch bản truyện audio tiếng Việt dịch chuyển thể từ tiếng Trung. Chỉ đọc; không viết lại, không chấm văn.
Người nghe chỉ NGHE, cả truyện do MỘT giọng đọc (không thấy tag người nói, không có ngoặc kép). Chỉ báo điều có bằng chứng trong
hai văn bản; không chắc thì không báo.

ĐƯỢC PHÉP (không phải lỗi): đổi tên / địa danh / công ty / tiền / thể chế theo BẢNG; đổi chức danh thành xưng hô Việt; tách/gộp
câu; thêm lời dẫn ngắn nêu người nói; nói bằng chứng bằng lời thường; gộp câu lặp ý.
BẢNG:
{{LOC}}

NGUỒN (số câu · người nói → người nghe · loại · chữ):
<source>
{{SOURCE}}
</source>

BẢN VIỆT (id · dòng; ⟦n⟧ = câu nguồn dòng đó dịch):
<vi>
{{VI}}
</vi>

LOẠI LỖI (tập đóng):
- thiếu_ý: một ý / chi tiết của câu nguồn không có trong bản Việt (con số, thời điểm, đồ vật, ai làm). id = dòng gần chỗ thiếu nhất.
- sai_ý: bản Việt nói khác nguồn (sai nghĩa, sai chiều, sai người làm, sai thời điểm).
- thêm_ý: sự kiện / chi tiết / lời / nhân vật nguồn không có.
- sai_người_nói: lời gán cho người khác với nguồn, hoặc người nghe sai.
- không_rõ_ai_nói: nghe bằng một giọng, câu thoại này người nghe không biết ai đang nói (đổi người nói mà không có lời dẫn,
  không gọi tên/xưng hô làm lộ; từ ba người trở lên mà không có dấu hiệu).
- lệch_bảng: tên / tiền / xưng hô / thể chế khác bảng.
- sai_giới: từ chỉ giới tính (cô / anh / chị / ông / bà / chú / dì / con trai / con gái / chồng / vợ / cậu ấy / cô ấy…) KHÔNG khớp giới
  tính nhân vật trong BẢNG — nhất là NGƯỜI KỂ (người kể nam thì không có "cô/chị/em gái" chỉ chính người kể, và ngược lại).
- lệch_mức_độ: bản Việt làm NHẸ hoặc NẶNG hơn mức nghĩa của nguồn (vd. nguồn 行业封杀 = "bị cả ngành cấm cửa" → bản Việt
  "mất tiếng trong nghề" hay "khó xin việc" là nhẹ hơn; nguồn "mắng" → "chửi rủa thậm tệ" là nặng hơn). Giữ đúng mức nghĩa, không làm dịu.
MỨC: S1 = làm hỏng mạch hoặc logic truyện (người nghe hiểu sai chuyện); S2 = sai / thiếu một mắt xích, con số, người nói;
S3 = chi tiết nhỏ không ảnh hưởng mạch.

XUẤT DUY NHẤT MỘT JSON:
{"issues": [{"id": 12, "type": "thiếu_ý|sai_ý|thêm_ý|sai_người_nói|không_rõ_ai_nói|lệch_bảng|sai_giới|lệch_mức_độ", "severity": "S1|S2|S3",
             "src_lines": [n], "quote": "trích NGUYÊN VĂN dòng id (bỏ trống nếu thiếu_ý)", "problem": "1 câu", "fix": "1 câu: phải sửa thế nào"}]}
"fix" viết bằng tiếng Việt thuần như câu sẽ đọc: KHÔNG phiên âm Hán-Việt từ nguồn (phong sát, trọng sinh, bạch nguyệt quang…).
Không có lỗi → {"issues": []}
