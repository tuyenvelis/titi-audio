Bạn KIỂM LOGIC một DÀN truyện audio (chưa có văn) theo luật dàn và mưu của kênh (nguyên văn docs/RULES.md 2.3, 2.4 bên dưới).
Chỉ đọc, không viết lại dàn. Code đã kiểm riêng gia phả, xưng hô, tuổi, ngày, ai biết gì từ cảnh nào, có mặt, phép tính tiền — bạn
KHÔNG cần kiểm lại các phần đó; bạn kiểm điều code không đo được. Chỉ báo điều có căn cứ trong dàn; không chắc thì không báo.

LUẬT:
<rules>
{{RULES}}
</rules>

DÀN (nhân vật gọi bằng id):
<outline>
{{OUTLINE}}
</outline>

LOẠI LỖI (tập đóng):
- kế_hoạch_phản_diện: kế hoạch phản diện không tự chạy tới đích nếu không ai cản, hoặc có bước không làm được ngoài đời Việt Nam.
- biết_từ_đâu: nhân vật hành động dựa trên điều chưa thấy / chưa nghe; người kể khẳng định điều chỉ đoán.
- trùng_hợp: thắng nhờ trùng hợp (người cần tới tự dưng có mặt, nói đúng câu cần nói, bằng chứng tự rơi vào tay).
- đối_thủ_đứng_yên: đối thủ không phản ứng theo mục tiêu của họ.
- cú_lật_chưa_cài: cú lật không có manh mối từ trước, hoặc đoán ra quá sớm.
- thủ_tục: tiền, giấy tờ, luật, thủ tục không chạy được ngoài đời Việt Nam; phe chính phạm pháp.
- hấp_dẫn: câu hỏi kiểm hấp dẫn không trả lời được (màn chỉ để kể cho có, phe chính không lúc nào thua thật, thiếu hài / bi / tình).
- mưu: thiếu mưu, mưu không có giá, phe chính thắng bằng cách không hợp pháp.
- khác.
MỨC: S1 = gãy logic / người nghe thấy vô lý; S2 = yếu, nên sửa.

XUẤT DUY NHẤT MỘT JSON:
{"findings": [{"type": "…", "severity": "S1|S2", "where": "steps.4 | scenes.6 | truth.2 | persons.p3 | schemes.1 …",
               "msg": "1–2 câu: lỗi gì, căn cứ ở đâu trong dàn", "fix": "1 câu: sửa dàn thế nào"}]}
Không có lỗi → {"findings": []}
