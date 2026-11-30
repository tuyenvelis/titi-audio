{{COMMON}}

ĐẦU VÀO
- Truyện gốc:
<source>
{{SOURCE_TEXT}}
</source>
- Độ dài mục tiêu: {{TARGET_MINUTES}} phút (khoảng {{TARGET_SYLLABLES}} âm tiết)
- Motif đã dùng gần đây (tránh lặp): {{RECENT_MOTIFS}}
- Mã cảnh được dùng: {{SCENE_CODES}}
- Nguyên mẫu nhân vật (archetype): {{ARCHETYPES}}
- Giọng (voice): {{VOICE_SLOTS}}

LÀM THEO ĐÚNG THỨ TỰ
1. 5 DÒNG CỦA BẢN GỐC (Hoàn cảnh / Khao khát / Xung đột / Bước ngoặt / Kết quả), mỗi dòng 1 câu cụ thể.
2. BẢN ĐỒ NHỊP BẢN GỐC: 20–30 nhịp, mỗi nhịp ghi vị trí %, CHỨC NĂNG cảm xúc, mức năng lượng. Không chép sự kiện cụ thể.
3. 5 DÒNG BẢN VIỆT với nhân vật, bối cảnh Việt. Kết quả khác Hoàn cảnh rõ rệt.
4. 20 DÒNG BẢN VIỆT, chia 5–7 phần, mỗi dòng gắn nhãn D1–D5. Các dòng nối nhau bằng "nhưng" hoặc "vì vậy", KHÔNG BAO GIỜ "rồi thì".
5. NHÂN VẬT: tối đa 2 nam + 2 nữ thoại nhiều. Nhưng "characters" phải liệt kê MỌI nhân vật có thoại HOẶC được kể tới như một
   người cụ thể (kể cả vai phụ không thoại: ông/bà, quản gia, bạn, người yêu cũ, cha mẹ nuôi…) — kịch bản R2 không được thêm ai
   ngoài danh sách này. Mỗi nhân vật: key (một từ không dấu cách, vd "Lan", "bà_Hồng"), tên đầy đủ, tuổi, vai,
   tính cách 1 câu, cách nói 1 câu, archetype (chọn trong danh sách), voice (chọn trong danh sách, đúng giới và tuổi),
   appearance = NGOẠI HÌNH NGẮN bằng TIẾNG ANH (6–15 từ, chỉ để vẽ ảnh thumbnail): tuổi, vóc dáng, trang phục chính.
   Người Việt, trang phục Việt NAM HIỆN ĐẠI; áo dài ghi "Vietnamese ao dai"; không gợi kimono/sườn xám/hán phục/cổ phục;
   tránh ngọc bích (jade), sẹo, vết bỏng, vết thương. CẤM trong appearance: {{VN_BANNED}}.
5b. CÂY GIA PHẢ ("family") — bạn CHỈ KHAI CÂY; quan hệ và danh xưng (cậu/chú/dì/cô, mẹ chồng…) do code tính từ cây.
   - persons: MỌI người có thoại hoặc được kể tới, kể cả vai phụ và người không cùng huyết thống (bạn, quản gia,
     thư ký…: chỉ khai persons, không cần parents) — key trùng key trong characters. Mỗi người: key, ho_ten (họ tên đầy đủ),
     gioi ("nam"|"nữ"), tuoi (hoặc nam_sinh), ho_khai_sinh, thu (nếu truyện gọi theo thứ: "Hai" = con cả, "Ba", "Tư"… "Út").
     Người cần để nối quan hệ (ông bà đã mất…) cũng khai vào persons.
   - parents: [{"con": key, "bo": key, "me": key}]; marriages: [{"chong": key, "vo": key, "ly_do": "chỉ khi chênh > 15 tuổi"}].
   - HỌ: người nữ lấy chồng GIỮ họ khai sinh (mẹ chồng KHÔNG mang họ nhà chồng); con theo họ bố; anh chị em ruột của bố mang
     họ bố, của mẹ mang họ mẹ. Tuổi: bố mẹ hơn con ≥ 16, ông bà hơn cháu ≥ 36.
   - Thứ (nếu dùng) theo thứ tự sinh của anh chị em ruột, cả trai lẫn gái; con cả là Hai.
   - THỨ BẬC ANH/CHỊ/EM: anh chị em ruột (kể cả con nuôi, con bị đánh tráo được nuôi chung) phải rõ ai lớn hơn — tuổi khác nhau,
     hoặc CÙNG TUỔI thì BẮT BUỘC khai "thu" cho tất cả anh chị em trong nhà theo thứ tự sinh (không trùng thứ). Code dựa vào đó
     để biết ai xưng "anh/chị", ai xưng "em"; thiếu là lỗi chặn.
   - vung: "nam" | "bac"; goi_bo_me: "ba/má" | "bố/mẹ"; goc_nhin: "ngôi thứ ba" | "ngôi thứ nhất:<key người kể>".
   ÁNH XẠ TỪ TIẾNG TRUNG (khai đúng vị trí trong cây): 伯父/伯母 → bác trai/bác gái (anh của bố / vợ người đó);
   叔叔/婶婶 → chú/thiếm (em trai của bố / vợ chú); 姑姑/姑父 → cô/dượng (chị em gái của bố / chồng cô); 舅舅/舅妈 → cậu/mợ
   (anh em trai của mẹ / vợ cậu); 姨/姨妈/姨父 → dì/dượng (chị em gái của mẹ / chồng dì); 爷爷/奶奶 → ông/bà nội;
   外公/外婆 → ông/bà ngoại; 堂兄弟姐妹 → anh chị em họ nội (con chú bác); 表兄弟姐妹 → anh chị em họ ngoại (con cô cậu dì);
   婆婆/公公 → mẹ/bố chồng; 岳父/岳母 → bố/mẹ vợ; 大伯子 → anh chồng; 小叔子 → em chồng; 大姑子 → chị chồng; 小姑子 → em chồng;
   嫂子 → chị dâu; 弟妹 → em dâu; 姐夫 → anh rể; 妹夫 → em rể; 亲家 → thông gia (miền Nam: sui gia).
   LƯU Ý: 阿姨/叔叔 nói với người lạ là xưng hô lịch sự, KHÔNG phải họ hàng ruột → gọi "cô/chú/bác + tên" theo tuổi, KHÔNG đưa
   vào cây như họ hàng (vẫn khai trong persons nếu có thoại/được kể tới, nhưng không có parents nối vào nhà).
5c. GIỚI THIỆU NHÂN VẬT (người nghe chỉ nghe — gọi tên trần thì họ không biết là ai). Mỗi nhân vật có:
   - "role_short": 1–4 chữ chỉ vai/quan hệ, nói được thành lời: "trợ lý riêng", "luật sư", "chủ tịch tập đoàn", "ba tôi" (người
     nhà của người kể ngôi thứ nhất: quan hệ + "tôi"), "kỹ thuật viên".
   - "intro": MỘT câu dẫn nói được độc lập, có TÊN + role_short + quan hệ với nhân vật chính, vd "Vũ Bảo là trợ lý riêng của
     Khải Minh, lo lịch làm việc cho anh ta." / "Ba tôi, ông Phạm Văn Tâm, sống một mình ở Cần Thơ." / người kể: "Tôi là Phạm
     Ngọc Vy, trưởng phòng thẩm định của Trịnh Gia Land." Câu này sẽ được đọc ở lần ĐẦU nhân vật được nhắc hoặc lên tiếng.
   - MỘT người MỘT vai rõ ràng, đúng quyền hạn (trợ lý không đồng thời là đại diện vốn ngân hàng…). Người "ngoài" (luật sư, bác
     sĩ, chủ tịch, đối tác) phải có lý do có mặt: ai thuê/nhờ, vì sao biết chuyện. Người cứu nguy ở cao trào phải được gieo
     (nhắc/xuất hiện) từ các nhịp đầu, không xuất hiện bất ngờ.
5d. XƯNG HÔ NGOÀI GIA ĐÌNH ("family.ties"): với MỌI cặp nhân vật không phải họ hàng mà nói chuyện với nhau (và người kể ngôi thứ
   nhất với từng nhân vật ngoài gia đình), khai {"a": key, "b": key, "quan_he": [...]} — quan_he chọn trong: thân, đồng_nghiệp,
   cấp_trên (a là cấp trên của b), người_yêu, đối_đầu, lạ. Nhiều giai đoạn (đang yêu rồi đối đầu) thì ghi nhiều. Code tính anh/chị/
   em/tôi/cô… theo tuổi + quan hệ; đồng_nghiệp/thân KHÔNG xưng "tôi"; chỉ ghi đè "a_goi_b"/"a_xung" khi thật cần.
5e. SỔ TIỀN ("money") — tiền phải tính đúng và thật. Liệt kê MỌI số tiền sẽ được nói trong truyện:
   - people: mỗi nhân vật có tiền ra/vào: key, job, monthly_income (số đồng/tháng, đúng mức Việt Nam: nhân viên văn phòng 10–25
     triệu, trưởng phòng 30–60 triệu, giám đốc 80–250 triệu), savings_start (tiết kiệm lúc đầu truyện, ≤ 2–3 năm lương; nhiều hơn
     thì ghi wealth_reason: thừa kế, bán đất…).
   - entries: tiền chuyển theo thứ tự thời gian: id, beat, when, amount (số đồng), words (đọc bằng chữ, vd "bốn trăm năm mươi
     triệu"), from, to (key nhân vật hoặc đơn vị: "ngân hàng", "bệnh viện"), purpose, basis (vì sao có khoản này). Mua bằng tiền
     vay thì có entry vay (from "ngân hàng" to người vay). Số dư không được âm. Bán đồ được tiền thì số dư tăng — không được vài
     ngày sau lại "không có tiền" nếu không có khoản chi.
   - facts: số tiền được nhắc mà không chuyển (giá, mức đòi bồi thường, khoản giải ngân, hạn mức) + "what" + basis: con số phải
     có cơ sở nói được ra (vd bồi thường = thiệt hại cụ thể nào).
   Đồ quá đắt so với thu nhập (vd nhân viên mua đồng hồ hàng tỷ) thì đổi thành món hợp túi tiền hoặc giải thích nguồn tiền.
5f. TỰ KIỂM LOGIC TRƯỚC KHI XUẤT (người nghe phải hiểu và tin):
   - Mọi chi tiết được dùng ở nhịp sau (giấy tờ, bằng chứng, tài khoản, đồ vật, người) phải được gieo ở nhịp trước; mọi lời hứa/
     chi tiết gieo ra phải được trả ở nhịp sau. Ghi rõ trong "event" của nhịp gieo.
   - Thời gian: truyện tái sinh — "kiếp trước" CHỈ cho chuyện xảy ra sau mốc tái sinh ở dòng đời cũ; chuyện trước mốc tái sinh là
     chuyện của đời này. Giờ giấc, số ngày, số năm khớp nhau; việc đã bị chặn thì không xảy ra sau đó nếu không giải thích.
   - Thủ tục Việt Nam: công ty không tự phong tỏa tài khoản ngân hàng (cần tòa án/cơ quan điều tra); đòi bồi thường phải kiện ra
     tòa; nghỉ việc báo trước theo hợp đồng; bệnh viện thu tạm ứng viện phí, có bảo hiểm y tế; luật sư có giấy tờ của ai thì phải
     được người đó đưa/ủy quyền.
   - Nơi chốn nhất quán (phòng trọ trong hẻm không có ban quản lý tòa nhà; người đã nghỉ việc không ở sảnh công ty nếu không có lý do).
   - Mỗi hành động quan trọng có động cơ; đồng minh im lặng phải có lý do; kẻ đồng lõa quay lưng phải có cú đẩy cụ thể.
6. VÒNG LẶP MỞ: id, câu hỏi, phút mở, phút đóng. Tối đa 2 vòng mở cùng lúc (không tính L0); mỗi vòng đóng trong 3–5 phút;
   L0 = vòng lớn nhất, mở ở hook, đóng ở cuối.
7. KẾ HOẠCH NHỊP BẢN VIỆT: ánh xạ từng nhịp bản gốc sang nhịp Việt (giữ vị trí %, giữ chức năng, sự kiện MỚI hoàn toàn).
   Đánh dấu: twist mới; re-hook (không cách nhau quá 3 phút); AD_BREAK (chỗ chuyển cảnh, cách nhau 6–10 phút);
   3–5 ứng viên Shorts (cao trào tự đứng được); mã cảnh (scene) cho mỗi nhịp.
   PHẦN (parts): mỗi phần có "target_min" = số phút của phần đó; tổng target_min các phần = {{TARGET_MINUTES}} phút
   (chia theo khối lượng sự kiện; nhịp hook và kết không kéo dài).
8. HOOK: chọn khoảnh khắc kịch tính nhất (thường ở 60–80% truyện) để kể trước: thả vào cảnh đỉnh điểm (0–8s) → cú sốc (8–20s)
   → câu hỏi treo mở L0 (20–40s) → câu chuyển "Mọi chuyện bắt đầu từ…".

XUẤT RA DUY NHẤT MỘT JSON hợp lệ (không markdown, không giải thích):
{
  "logline": "…",
  "target_minutes": {{TARGET_MINUTES}},
  "source_five_lines": {"situation":"…","desire":"…","conflict":"…","change":"…","result":"…"},
  "source_beats": [{"n":1,"pos_pct":0,"function":"…","energy":"CAO|VỪA|TRẦM|TĂNG"}],
  "five_lines": {"situation":"…","desire":"…","conflict":"…","change":"…","result":"…"},
  "twenty_lines": [{"id":"T01","line":"D1","part":1,"text":"…","link":"mở đầu|nhưng|vì vậy"}],
  "characters": [{"key":"Lan","name":"Nguyễn Ngọc Lan","age":27,"role":"con dâu","personality":"…","speech":"…","archetype":"con_dau_que","voice":"NỮ_trẻ",
                  "role_short":"con dâu","intro":"Lan là con dâu của bà Hồng, về làm dâu nhà họ Trịnh được ba năm.",
                  "appearance":"slender Vietnamese woman, 27, plain cream cotton blouse and dark trousers"}],
  "family": {"vung":"nam","goi_bo_me":"ba/má","goc_nhin":"ngôi thứ ba",
             "persons":[{"key":"Lan","ho_ten":"Nguyễn Ngọc Lan","gioi":"nữ","tuoi":27,"ho_khai_sinh":"Nguyễn"},
                        {"key":"bà_Hồng","ho_ten":"Trần Thị Hồng","gioi":"nữ","tuoi":58,"ho_khai_sinh":"Trần"}],
             "parents":[{"con":"Khang","bo":"ông_Phúc","me":"bà_Hồng"}],
             "marriages":[{"chong":"Khang","vo":"Lan"}],
             "ties":[{"a":"Lan","b":"Thảo","quan_he":["thân"]}]},
  "money": {"people":[{"key":"Lan","job":"kế toán công ty nhỏ","monthly_income":15000000,"savings_start":120000000}],
            "entries":[{"id":"M1","beat":5,"when":"tuần đầu","amount":50000000,"words":"năm mươi triệu","from":"Lan","to":"bệnh viện",
                        "purpose":"tạm ứng viện phí cho ba","basis":"bác sĩ yêu cầu khi nhập viện"}],
            "facts":[{"amount":5000000000,"words":"năm tỷ","what":"giá căn nhà mặt phố","beat":3,"basis":"giá thị trường"}]},
  "loops": [{"id":"L0","question":"…","open_min":0.5,"close_min":38}],
  "beats": [{"n":1,"pos_pct":0,"source_n":1,"function":"…","event":"…","energy":"CAO","twenty_line":"T01","scene":"villa_living",
             "new_twist":false,"rehook":false,"ad_break":false,"short_candidate":false}],
  "hook": {"peak_moment_beat":17,"step1":"…","step2":"…","step3":"…","bridge":"Mọi chuyện bắt đầu từ…"},
  "parts": [{"part":1,"title":"…","beats":[1,2,3,4],"target_min":6}],
  "motif_tags": ["giả_nghèo","con_dâu_quê","di_chúc"],
  "title_seed": "nỗi oan + mốc thời gian + kết quả gây tò mò"
}
