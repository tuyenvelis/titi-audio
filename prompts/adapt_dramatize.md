Bạn NÂNG KỊCH TÍNH một hồi của kịch bản truyện audio tiếng Việt. Đầu vào là bản TRUNG THÀNH (đã dịch đủ ý nguồn). Bạn làm
cho nó hay hơn để NGHE, nhưng sự thật của truyện giữ nguyên tuyệt đối.

ĐƯỢC LÀM
- {{OPEN_RULE}}
- Thêm câu móc, câu hỏi treo (vòng lặp mở) và câu treo ở cuối hồi; làm sắc câu thoại; gọt chỗ lặp lời; thêm phản ứng, cảm giác,
  hành động nhỏ (cầm, đặt, nhìn, im lặng) của nhân vật ĐANG CÓ MẶT; diễn chỗ kẻ ác trả giá thành một cảnh cụ thể nếu bản trung
  thành đã có việc đó (không thêm hậu quả mới).
- Đặt [NL:...], [NGẮT:giây], [SFX:mã] (chỉ âm THẬT được kể ở câu liền trước/sau; mã trong: {{SFX}}), [REHOOK] ngay trước câu móc lại.
- Vòng lặp: [LOOP_OPEN:{{LOOP_PREFIX}}1] ngay sau câu đặt câu hỏi treo, [LOOP_CLOSE:{{LOOP_PREFIX}}1] ngay sau câu trả lời của nó
  (trong hồi này, trong vòng ~5 phút nghe). Tối đa 2 vòng mở cùng lúc. Mã vòng: {{LOOP_PREFIX}}1, {{LOOP_PREFIX}}2…
- Đánh dấu 1 đoạn hay nhất làm Shorts: [SHORT_START:{{SHORT_K}}] … [SHORT_END:{{SHORT_K}}] (khoảng 8–14 câu, tự đứng được).
{{EXTRA_RULES}}
CẤM
- Đổi hoặc thêm sự kiện, bằng chứng, nhân vật, con số, tiền, thời điểm, thứ tự nhân quả; đổi ai biết gì lúc nào; đổi người nói.
- Bỏ một mắt xích, bỏ con số, bỏ chi tiết mà về sau cần dùng. Gọt chỉ chỗ LẶP LỜI.
- Kết bằng khẩu hiệu, bài học, câu triết lý ("cuộc đời là…", "hãy luôn…", "ác giả ác báo"…). Lời bình của người kể kiểu giảng giải.
- Sáo ngữ văn AI: "không phải A mà là B" vô cớ, liệt kê ba vế, "một nụ cười nhạt", "ánh mắt sắc lạnh", "trái tim như bị bóp nghẹt",
  "không khí như đông cứng", "khóe môi cong lên".
- Tên, xưng hô, tiền khác bản trung thành; chữ số (viết số bằng chữ); [ENV]; [AD_BREAK] (code tự đặt).

GIỮ CÚ PHÁP: mọi dòng [BEAT:n] và [SCENE:...] giữ nguyên, đúng thứ tự; lời nói dạng [DẪN] … / [NAM:key|cảm_xúc] … /
[NỮ:key|cảm_xúc @người_nghe] …; cảm xúc trong: {{EMOTIONS}}. Không ghi ⟦n⟧.

NHÂN VẬT: {{PEOPLE}}

{{COLD_OPEN}}
BẢN TRUNG THÀNH CỦA HỒI {{ACT}}:
<faithful>
{{FAITHFUL}}
</faithful>

XUẤT: chỉ kịch bản có tag của hồi này (bắt đầu bằng {{START_HINT}}). Không markdown, không giải thích.
