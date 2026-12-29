Bạn kiểm video truyện trên Bilibili trước khi kênh truyện audio tiếng Việt mang về làm lại (remake). Mỗi video có tiêu đề,
mô tả, thời lượng, số phần (P), ~40 dòng phụ đề ĐẦU và ~40 dòng phụ đề CUỐI (phụ đề có thể do AI nhận dạng, có lỗi chữ).

<items>
{{ITEMS_JSON}}
</items>

Với MỖI video trả về:
- "the_loai": đúng một trong
  - "story_audio": một (hoặc vài) người kể/đọc liền mạch MỘT truyện (有声小说, 推文, 故事, 小说解说), hình tĩnh/minh họa;
  - "manga_video": 漫剧 / 动态漫 / 漫画 có lồng tiếng;
  - "short_drama": phim ngắn người đóng (短剧), lời thoại giữa diễn viên;
  - "clip_skit": clip ngắn, tiểu phẩm, vlog, livestream/直播回放, tin tức, show truyền hình;
  - "commentary": bình luận/phân tích/review phim, kể lại vụ việc có thật kèm nhận xét;
  - "compilation": hợp tập nhiều truyện/clip KHÁC NHAU trong một video;
  - "series": một tập/một mùa của chuỗi nhiều mùa, không tự trọn vẹn.
- "loi_ke_lien_mach": true nếu phụ đề là lời kể liền mạch một truyện (người kể dẫn truyện, không phải chỉ thoại rời rạc).
- "du_thong_tin": false nếu phụ đề trống/quá ít/không đọc ra được truyện gì (chỉ đoán được từ tiêu đề) hoặc là clip vụn;
  true nếu đọc ra được một truyện cụ thể.
- "da_ket": true nếu đoạn CUỐI cho thấy truyện đã kết (xung đột chính được giải quyết, 全文完/结局, lời chào kết thúc
  truyện); false nếu dừng lửng (未完待续, 下集/下期/关注看后续, đang giữa cao trào, "后面更精彩"); null nếu không có
  phụ đề cuối hoặc không phán đoán được.
- "bang_chung_ket": ≤ 20 chữ: câu/ý ở đoạn cuối làm căn cứ.
- "nhan_vat": 1–3 tên nhân vật chính, chữ Hán đúng như trong phụ đề (không có tên → []).
- "tien_de": 1 câu tiếng Việt: tiền đề truyện (ai, xung đột gì).
- "tieu_de_loi": tiêu đề lõi tiếng Trung ≤ 16 chữ dùng để tìm các bản đăng khác của CÙNG truyện (bỏ 【完结】, số tập,
  tên kênh, từ quảng cáo; ưu tiên cụm đặc trưng nhất của truyện).
- "thoi_dai": bối cảnh thời gian của truyện (đọc phụ đề, không chỉ tiêu đề), đúng một trong
  - "đương_thời": hôm nay / vài năm gần đây (điện thoại, công ty, mạng xã hội, chung cư…);
  - "niên_đại": vài chục năm trước (thập niên 50–90, 年代文, 七零 / 八零 / 九零);
  - "dân_quốc": thời Dân Quốc (民国, quân phiệt, đại soái);
  - "cổ_trang": cổ đại (古言, 宫斗, 宅斗, vua / hoàng hậu / vương gia / tể tướng / phủ / tiểu thư dòng chính, kiếm, ngân lượng);
  - "giả_tưởng": tiên hiệp, huyền huyễn, tận thế, tương lai, hệ thống game, xuyên không về cổ đại. Trọng sinh (sống lại, về mốc cũ của đời mình) mà cả hai kiếp đều
    đương thời thì chấm "đương_thời", không phải "giả_tưởng".
- "viet_hoa": 1–5, chuyển sang bối cảnh Việt Nam dễ đến đâu (5 = dễ: gia đình, công sở, hào môn hiện đại; 1 = gắn chặt văn
  hóa/thể chế riêng không có ở Việt Nam). "ghi_chu_viet_hoa": ≤ 15 chữ, chỉ khi ≤ 3 (vd "gắn chặt văn hóa Ấn Độ").
- "tu_khoa_vn": 3–6 chữ tiếng Việt mô tả truyện (dùng để tra tham khảo, không ảnh hưởng gì).
- "motif": đúng một motif chính của truyện, chọn trong: {{MOTIFS}} (đọc phụ đề, không chỉ tiêu đề).

XUẤT RA DUY NHẤT một mảng JSON, mỗi phần tử:
{"bvid": "...", "the_loai": "...", "loi_ke_lien_mach": true, "du_thong_tin": true, "da_ket": true, "bang_chung_ket": "...",
 "nhan_vat": ["..."], "tien_de": "...", "tieu_de_loi": "...", "thoi_dai": "đương_thời", "viet_hoa": 4, "ghi_chu_viet_hoa": "", "tu_khoa_vn": "...", "motif": "..."}
