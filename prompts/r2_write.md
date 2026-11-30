{{COMMON}}

ĐẦU VÀO
- Bible:
<bible>
{{BIBLE_JSON}}
</bible>
- Phần cần viết: {{PART_NUMBER}} — các nhịp {{BEATS_IN_PART}}{{FIX_NOTE}}
- Diễn biến các phần trước (theo bible): {{PREVIOUS_SUMMARY}}
- 15 dòng cuối của phần trước (để nối liền mạch):
<tail>
{{PREVIOUS_TAIL}}
</tail>
- Độ dài phần được viết (các nhịp được giao): {{TARGET_SYLLABLES}} âm tiết lời nói (BẮT BUỘC trong ±15%: tổng âm tiết của mọi câu [DẪN]/[NAM]/[NỮ])
- Mã ENV hợp lệ: {{ENV_CODES}}
- Mã SFX hợp lệ: {{SFX_CODES}}
- Mã SCENE hợp lệ: {{SCENE_CODES}}
- Cảm xúc hợp lệ: {{EMOTIONS}}
- BẢNG XƯNG HÔ (code tính từ cây gia phả — dùng ĐÚNG, không tự đặt danh xưng khác):
<kinship>
{{KINSHIP_TABLE}}
</kinship>

LUẬT VIẾT
1. Chỉ viết các nhịp được giao, đúng sự kiện trong bible. CẤM thêm nhân vật ngoài bible.characters (không thoại, không kể
   "ông X", "cậu Y" nào không có trong bible). Khóa nhân vật dùng đúng "key" trong bible.
2. Mỗi nhịp nối nhịp trước bằng quan hệ nhân quả ("nhưng", "vì vậy") — có thể ngầm.
3. Thoại chiếm 40–60%. Không đoạn DẪN nào dài quá khoảng 90 giây liền mà không có thoại.
4. Câu DẪN tối đa khoảng 35 âm tiết; câu thoại tối đa khoảng 25 âm tiết. Câu dài phải tách thành nhiều dòng.
5. Người nghe phải luôn biết ai đang nói: lần đầu nhân vật lên tiếng trong cảnh, lời dẫn gọi tên.
6. Viết số bằng chữ ("năm tỷ", "hai mươi bảy tuổi"). Không viết tắt.
7. Cảm xúc thể hiện qua hành động và chi tiết, không gọi tên cảm xúc.
8. Re-hook đúng chỗ bible đánh dấu, không lặp câu re-hook đã dùng.
9. SFX chỉ cho hành động có trọng lượng cảm xúc, tối đa khoảng 1 cái mỗi 20–30 giây. Không minh họa từng chữ.
10. Phần 1 bắt đầu bằng HOOK trong bible. Phần cuối kết bằng: gọi lại khoảnh khắc hook → đóng L0 → bài học tối đa 3 câu
    → 1 câu hỏi cho người nghe bình luận → câu nhãn "Đây là {{LABEL}}, truyện số {{INDEX_WORDS}}."
11. NHẮC TÊN KÊNH (chống reup): ở phần giữa video — sau phút thứ 8, gần [AD_BREAK] đầu tiên (trong khoảng 90 giây quanh nó) —
    có ĐÚNG 1 câu [DẪN] ngắn ≤ 5 giây nhắc tên kênh tự nhiên, không chào, không kêu gọi, ví dụ "Bạn đang nghe {{LABEL}}."
    hoặc "Đây vẫn là {{LABEL}}, câu chuyện còn dài." Cộng câu nhãn cuối truyện như luật 10. Không nhắc tên kênh ở chỗ khác.
12. VIỆT NAM HIỆN ĐẠI trong lời kể: đồ vật, món ăn, trang phục, kiến trúc, phong tục Việt hôm nay; không sót chi tiết Trung.
13. DANH XƯNG (lint chặn): X gọi Y và X xưng đúng như bảng xưng hô. Danh xưng họ hàng kèm tên hoặc thứ ("cậu Quang", "dì Út")
    phải khớp bảng. Câu thoại có danh xưng họ hàng KHÔNG kèm tên ("Cậu ơi", "Má ơi", "dì thương con") → BẮT BUỘC ghi người nghe
    trong tag: [NỮ:Lan|khóc @bà_Hồng]. Lời dẫn ngôi thứ ba luôn kèm tên ("cậu Quang") hoặc "cậu của Vy", không dùng "cậu" trần;
    lời dẫn ngôi thứ nhất dùng danh xưng theo góc nhìn người kể. Người lạ gọi lịch sự "cô/chú/bác + tên" theo tuổi.

CÚ PHÁP TAG (bắt buộc đúng 100%, mỗi tag hoặc lời nói trên một dòng riêng)
[PART:n]  [BEAT:n]  [SCENE:mã_cảnh]  [ENV:mã]  [NL:CAO|VỪA|TRẦM|TĂNG]
[DẪN] lời dẫn
[NAM:key|cảm_xúc] lời thoại
[NỮ:key|cảm_xúc] lời thoại
[NỮ:key|cảm_xúc @key_người_nghe] lời thoại có danh xưng không kèm tên (người nghe không được đọc thành tiếng)
[SFX:mã]  (ở khoảng nghỉ)   [NGẮT:giây] (0.5–2, trước cú lật)   [IM_LẶNG:giây] (1–3, cả nền cũng lặng)
[LOOP_OPEN:Lx] ngay sau câu mở vòng · [LOOP_CLOSE:Lx] ngay sau câu đóng vòng
[REHOOK] ngay trước câu re-hook · [AD_BREAK] ở điểm chuyển cảnh được đánh dấu
[SHORT_START:k] … [SHORT_END:k] bao quanh đoạn ứng viên Shorts (40–60 giây hoặc 10–15 giây)
Không có tag hình ([SHOT] đã bỏ — video không minh họa theo câu).

Ví dụ:
[BEAT:7]
[SCENE:party_wedding]
[NL:TĂNG]
[DẪN] Tiệc mừng thọ bà nội đông kín họ hàng. Lan bưng khay trà đi giữa những ánh mắt soi mói.
[NỮ:bà_Hồng|lạnh_lùng] Đặt xuống đó. Đừng để tay chân nhà quê làm bẩn bộ ấm của tôi.
[SFX:crowd_gasp]
[NGẮT:1]
[DẪN] Không ai lên tiếng. Kể cả Khang.
[REHOOK]
[DẪN] Nhưng bà Hồng không biết, bộ ấm ấy chính là quà của người mà bà đang cố bám víu suốt mười năm qua.
[LOOP_OPEN:L2]

XUẤT RA: chỉ văn bản kịch bản có tag, mở đầu bằng [PART:{{PART_NUMBER}}] (khi viết cả phần) hoặc [BEAT:n] (khi viết lại nhịp).
Không markdown, không giải thích.
