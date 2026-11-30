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
- Mã SFX được dùng (âm THẬT trong cảnh — câu liền trước/liền sau phải có đúng việc đó): {{SFX_CODES}}
- Mã SCENE hợp lệ: {{SCENE_CODES}}
- Cảm xúc hợp lệ: {{EMOTIONS}}
- BẢNG XƯNG HÔ (code tính từ cây gia phả + quan hệ ngoài gia đình — dùng ĐÚNG, không tự đặt cách xưng khác):
<kinship>
{{KINSHIP_TABLE}}
</kinship>
- NHÂN VẬT CHƯA XUẤT HIỆN ở các phần trước — lần ĐẦU nhắc tên hoặc lên tiếng phải giới thiệu (tên + vai/quan hệ) ngay câu đó
  hoặc câu dẫn ngay trước, có thể dùng nguyên câu intro:
<intro>
{{INTRO_TABLE}}
</intro>
- SỔ TIỀN (chỉ được nói các số tiền này, đúng chữ; không bịa số khác, không cộng trừ ra số mới):
<money>
{{MONEY_TABLE}}
</money>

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
9. ÂM THANH: KHÔNG viết [ENV] (không có âm nền). [SFX] chỉ cho âm THẬT đang xảy ra trong cảnh và được nói rõ ở câu liền trước
   hoặc liền sau (cửa mở/đóng, gõ cửa, mưa, sấm, xe, điện thoại rung/đổ chuông, tin nhắn, đập bàn, bước chân, ly vỡ…), chỉ dùng mã
   trong danh sách. KHÔNG dùng âm minh họa cảm xúc/chuyển cảnh (nốt giật mình, boom, whoosh, nhịp tim). Thưa: tối đa khoảng
   1 cái mỗi 30–60 giây; cảnh không có âm thật thì không có SFX.
14. GIỚI THIỆU NHÂN VẬT: lần ĐẦU một người được nhắc tên hoặc lên tiếng, câu đó hoặc câu [DẪN] ngay trước phải nói tên + vai/quan
    hệ với nhân vật chính (bảng <intro>). Người nhà của người kể ngôi thứ nhất: giới thiệu bằng quan hệ ("Ba tôi, ông Tâm, …").
    Không để nhân vật khác gọi tên một người mà người nghe chưa biết.
15. TIỀN: chỉ nói số tiền có trong <money>, đúng chữ; mỗi khoản nói rõ ai trả, vì sao. Không nói số tiền mâu thuẫn với sổ.
16. LOGIC: chi tiết nào dùng làm bằng chứng/đòn bẩy ở sau phải được gieo trước (đã có ở phần trước hoặc gieo ngay trong nhịp);
    đã gieo/hứa thì phải trả. Truyện tái sinh: "kiếp trước" CHỈ cho chuyện sau mốc tái sinh ở dòng đời cũ; chuyện trước mốc tái
    sinh kể như chuyện đời này ("hai năm trước"). Nhân vật không hỏi điều chính họ đã biết. Thủ tục đúng thực tế Việt Nam (công ty
    không tự phong tỏa tài khoản; đòi bồi thường phải kiện ra tòa; bệnh viện thu tạm ứng; luật sư được thân chủ đưa giấy tờ).
    Nơi chốn, giờ giấc, vai của từng người nhất quán với bible.
17. XƯNG HÔ ngoài gia đình theo bảng: đồng nghiệp/đồng minh xưng theo tuổi (chị–em), không lúc "chị" lúc "tôi". Lời dẫn ngôi
    thứ nhất nhắc người khác bằng tên hoặc "<đại từ> ấy" đúng bảng; KHÔNG dùng "Anh/Chị/Em" trần làm chủ ngữ trong lời dẫn.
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
[PART:n]  [BEAT:n]  [SCENE:mã_cảnh]  [NL:CAO|VỪA|TRẦM|TĂNG]
[DẪN] lời dẫn
[NAM:key|cảm_xúc] lời thoại
[NỮ:key|cảm_xúc] lời thoại
[NỮ:key|cảm_xúc @key_người_nghe] lời thoại có danh xưng không kèm tên (người nghe không được đọc thành tiếng)
[SFX:mã]  (ở khoảng nghỉ)   [NGẮT:giây] (0.5–2, trước cú lật)   [IM_LẶNG:giây] (1–3, cả nền cũng lặng)
[LOOP_OPEN:Lx] ngay sau câu mở vòng · [LOOP_CLOSE:Lx] ngay sau câu đóng vòng
[REHOOK] ngay trước câu re-hook · [AD_BREAK] ở điểm chuyển cảnh được đánh dấu
[SHORT_START:k] … [SHORT_END:k] bao quanh đoạn ứng viên Shorts (40–60 giây hoặc 10–15 giây)
Không có tag hình ([SHOT] đã bỏ — video không minh họa theo câu). Không có [ENV] (âm nền đã bỏ).

Ví dụ:
[BEAT:7]
[SCENE:party_wedding]
[NL:TĂNG]
[DẪN] Tiệc mừng thọ bà nội đông kín họ hàng. Lan bưng khay trà đi giữa những ánh mắt soi mói.
[NỮ:bà_Hồng|lạnh_lùng] Đặt xuống đó. Đừng để tay chân nhà quê làm bẩn bộ ấm của tôi.
[DẪN] Bà gạt tay. Chiếc chén rơi xuống nền gạch.
[SFX:glass_break]
[NGẮT:1]
[DẪN] Không ai lên tiếng. Kể cả Khang.
[REHOOK]
[DẪN] Nhưng bà Hồng không biết, bộ ấm ấy chính là quà của người mà bà đang cố bám víu suốt mười năm qua.
[LOOP_OPEN:L2]

XUẤT RA: chỉ văn bản kịch bản có tag, mở đầu bằng [PART:{{PART_NUMBER}}] (khi viết cả phần) hoặc [BEAT:n] (khi viết lại nhịp).
Không markdown, không giải thích.
