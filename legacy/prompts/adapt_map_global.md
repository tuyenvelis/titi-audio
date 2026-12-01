Bạn hoàn thiện BẢN ĐỒ NGUỒN của một truyện (đã trích từng đoạn). Chỉ đọc; không viết truyện. Tiếng Việt.

CẢNH (id · câu từ–đến · thời điểm như nguồn · timeline · tóm tắt):
<scenes>
{{SCENES}}
</scenes>

SỰ KIỆN (id · cảnh · timeline · nội dung):
<events>
{{EVENTS}}
</events>

BÍ MẬT / SỰ THẬT ĐƯỢC BIẾT (từ các đoạn; có thể trùng nhau):
<reveals>
{{REVEALS}}
</reveals>

XUẤT DUY NHẤT MỘT JSON:
{"days": [{"scene": 1, "day": 0}],
 "causal": [{"from": "V1", "to": "V5", "rel": "cause|enables|motivates|reveals|prevents", "why": "ngắn"}],
 "secrets": [{"id": "K1", "fact": "…", "reveal_ids": ["R3", "R9"]}],
 "acts": [{"to_scene": 5, "title": "…"}],
 "peak": {"scene": 12, "why": "khoảnh khắc căng nhất truyện"}}

LUẬT
- days: số ngày của từng cảnh timeline "now", tính từ cảnh mở đầu = 0 ("第二天" = +1, "三天后" = +3, cùng tối = giữ nguyên).
  Cảnh past_life/flashback: day = null. Không rõ → giữ ngày cảnh trước.
- causal: nối MỌI sự kiện "now" với nguyên nhân hoặc hệ quả của nó (không phải chỉ vì liền nhau về thời gian). Sự kiện nào thật sự
  không nối được thì để nguyên — code sẽ ghi "mồ côi".
- secrets: gom các reveal cùng một sự thật về một mục.
- acts: 3–5 hồi, cắt ở ranh giới cảnh có bước ngoặt; hồi cuối kết thúc ở cảnh cuối.
- peak: cảnh căng nhất (thường ở 60–85% truyện).
