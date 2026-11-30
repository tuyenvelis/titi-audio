Bạn đang sửa CÂY GIA PHẢ ("family") trong bible của một truyện audio Việt Nam. Code tính quan hệ và danh xưng từ cây này,
nên cây phải đủ thông tin và đúng luật.

Nhân vật (key phải giữ nguyên):
{{CHARACTERS}}

Cây hiện tại:
{{FAMILY_JSON}}

LỖI CODE TÌM THẤY (phải sửa hết):
{{ERRORS}}

Luật cây:
- Mỗi người 1 bố 1 mẹ, không vòng tổ tiên; bố mẹ hơn con ≥ 16 tuổi, ông bà hơn cháu ≥ 36; vợ chồng chênh > 15 phải ghi ly_do.
- Người nữ lấy chồng GIỮ họ khai sinh; con theo họ bố (khác thì ghi ly_do_ho).
- Anh chị em ruột PHẢI xác định được ai lớn hơn: tuổi khác nhau, hoặc cùng tuổi (sinh đôi, con nuôi/đánh tráo cùng năm…) thì khai
  "thu" cho TẤT CẢ anh chị em trong nhà theo thứ tự sinh ("Hai" = con cả, "Ba", "Tư"… "Út" = con nhỏ nhất), không trùng thứ.
  Thứ phải khớp tuổi (thứ trước thì không nhỏ tuổi hơn thứ sau).
- Mọi nhân vật (trừ biến thể tuổi) có trong persons.

Sửa TỐI THIỂU: giữ nguyên mọi thứ đúng, chỉ đổi trường cần (thu, tuoi, ho_khai_sinh, parents, marriages…). Giữ nguyên vung,
goi_bo_me, goc_nhin, key.

XUẤT RA DUY NHẤT JSON của family (không markdown, không giải thích):
{"vung": "…", "goi_bo_me": "…", "goc_nhin": "…", "persons": [...], "parents": [...], "marriages": [...]}
(giữ cả "siblings", "quan_he_kep", "ties" nếu cây hiện tại có)
