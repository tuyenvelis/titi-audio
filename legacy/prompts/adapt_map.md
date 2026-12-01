Bạn lập BẢN ĐỒ NGUỒN cho một đoạn truyện tiếng Trung (đã làm sạch, mỗi câu có số). Bản đồ dùng để KIỂM bản dịch về sau
(không để rút gọn). Chỉ trích những gì CÓ trong đoạn; không suy diễn thêm, không bịa. Tiếng Việt cho phần mô tả.

THỰC THỂ (chỉ dùng các id này; "ALL" = đám đông; người kể ngôi thứ nhất là {{NARRATOR}}):
<entities>
{{ENTITIES}}
</entities>

ĐOẠN (số câu · người nói → người nghe · loại · chữ):
<lines>
{{LINES}}
</lines>

XUẤT DUY NHẤT MỘT JSON:
{"scenes": [{"from": n, "to": n, "continues_previous": false, "present": ["E1"], "place": "nơi chốn (chữ Hán như nguồn hoặc mô tả)",
             "time": "mốc thời gian như nguồn nói (vd 周年晚会当晚 / 第二天 / 上一世)", "timeline": "now|past_life|flashback",
             "summary": "1 câu tiếng Việt"}],
 "events": [{"lines": [n, n], "who": ["E1"], "what": "1 câu tiếng Việt: ai làm gì với ai", "timeline": "now|past_life|flashback"}],
 "money": [{"line": n, "zh": "chữ nguyên văn chứa số tiền (vd 66万)", "cny": 660000, "what": "khoản gì", 
            "kind": "giá|tiết_kiệm|vay|nợ|bồi_thường|thu_nhập|chuyển|phạt|khác", "from": "E?|", "to": "E?|"}],
 "items": [{"line": n, "item": "tên đồ vật bằng tiếng Việt (vd vòng vàng)", "op": "có|đưa|nhận|mất|bán|cho_xem|hủy", "from": "E?|", "to": "E?|"}],
 "reveals": [{"line": n, "fact": "sự thật/bí mật (tiếng Việt, ngắn)", "who_learns": ["E1"], "listener_learns": true}],
 "evidence": [{"line": n, "evidence": "bằng chứng gì (hóa đơn, ghi âm, email…)", "created_by": "E?|", "proves": "chứng minh được gì",
               "not_proves": "KHÔNG chứng minh được gì (nếu nguồn cho thấy)"}],
 "time_marks": [{"line": n, "zh": "nguyên văn", "clock": "hh:mm|"}],
 "contradictions": [{"lines": [n, n], "note": "chỗ mâu thuẫn CÓ SẴN trong nguồn"}]}

LUẬT
- Trong mọi mô tả tiếng Việt (summary, what, fact…) gọi người bằng id (E1…), KHÔNG viết tên chữ Hán hay phiên âm.
- scenes: chia theo đổi nơi chốn / đổi thời điểm / nhảy về kiếp trước. Các cảnh nối liền nhau và phủ HẾT các câu {{FIRST}}–{{LAST}}.
  Câu đầu đoạn tiếp tục cảnh của đoạn trước → "continues_previous": true.
- present: ai CÓ MẶT trong cảnh (kể cả không nói). Người chỉ nói qua điện thoại/tin nhắn KHÔNG tính có mặt.
- events: mọi việc có ý nghĩa với cốt truyện, theo thứ tự, không bỏ mắt xích. Chuyện kiếp trước / hồi tưởng ghi timeline tương ứng.
- money: MỌI con số tiền. "cny" là số nguyên đồng nhân dân tệ (万 = 10 000).
- reveals: khi một nhân vật (hoặc người nghe truyện) BIẾT thêm một sự thật quan trọng.
