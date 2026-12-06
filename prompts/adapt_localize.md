Bạn lập BẢNG VIỆT HÓA cho một truyện tiếng Trung sẽ được dịch chuyển thể thành truyện audio {{ERA_TARGET}}. Bảng này quyết
MỘT LẦN cho cả truyện; mọi bước sau chỉ tra bảng.

THỜI ĐẠI ĐÃ CHỌN (code quyết từ bảng đạo cụ, KHÔNG đổi; mọi mục dưới đây theo đúng thời đại này):
{{ERA_BLOCK}}
{{ERA_RULES}}

NGUYÊN TẮC: chỉ đổi thứ người Việt nghe thấy lạ hoặc sai luật Việt Nam; còn lại GIỮ. Mặc định GIỮ giới tính, vai trò, quan hệ,
đồ vật, thứ tự sự kiện và cơ chế bằng chứng. TÊN NGƯỜI và TÊN CÔNG TY do code bốc — bạn KHÔNG đặt tên. Tiền do code quy đổi.

THỰC THỂ NGUỒN (id · tên gốc · loại · giới theo nguồn · vai · số lần nhắc · cờ):
<entities>
{{ENTITIES}}
</entities>
Người kể ngôi thứ nhất: {{NARRATOR}}

CẶP CÓ THOẠI (người nói → người nghe · số câu) — MỖI cặp phải có trong "family" (họ hàng) hoặc "ties":
<pairs>
{{PAIRS}}
</pairs>

CẢNH (code chia theo câu nguồn: id · câu từ–đến · câu mở cảnh):
<scenes>
{{SCENES}}
</scenes>

TOÀN VĂN NGUỒN ĐÃ LÀM SẠCH (số câu · người nói → người nghe · chữ):
<source>
{{SOURCE}}
</source>

SỐ TIỀN code dò được trong nguồn (câu · chữ nguyên văn · số đồng nhân dân tệ) — có thể có số không phải tiền:
<money_found>
{{MONEY_FOUND}}
</money_found>

CƠ CHẾ / THỂ CHẾ code đã dò thấy trong nguồn (khóa vn_context · thuật ngữ · các câu):
<mechanisms_found>
{{MECH_FOUND}}
</mechanisms_found>
Danh mục cơ chế Việt Nam có sẵn (khóa: tên — luật thật, đã kiểm):
<vn_mechanisms>
{{VN_MECH}}
</vn_mechanisms>

TẬP ĐÓNG
- Loại công ty (kind): {{COMPANY_KINDS}}
- Thành phố / khu vực (city): {{CITIES}}
- Quan hệ xưng hô ngoài gia đình (quan_he): thân, đồng_nghiệp, cấp_trên (a là cấp trên của b), người_yêu, đối_đầu, lạ
- Mã cảnh (code): {{SCENE_CODES}}

YÊU CẦU
1. persons: MỌI thực thể loại người (kể cả người chỉ được nhắc). age = tuổi ở hiện tại của truyện (số); người đã mất: tuổi NHƯ NẾU CÒN SỐNG tới hiện tại (cha mẹ luôn hơn con ≥ 16), tuổi lúc mất ghi trong role_vn. gender giữ như nguồn; chỉ
   đổi khi bắt buộc — khi đó ghi "gender_reason" và liệt kê hệ quả. role_vn = vai bằng tiếng Việt Việt Nam (vd "giám đốc chi
   nhánh", "trợ lý tổng giám đốc"); role_short = 1–4 chữ nói được thành lời ("sếp của tôi", "bạn trai của chị Vy" KHÔNG — không
   dùng tên). appearance = 6–15 từ TIẾNG ANH: tuổi, vóc dáng, trang phục chính ({{ERA_LOOK}}). birth_order = thứ tự sinh
   giữa anh chị em ruột theo nguồn (1 = lớn nhất; song sinh: ai ra trước / "anh", "chị" là 1); không có anh chị em ruột thì 0.
2. family: chỉ quan hệ huyết thống/hôn nhân thật trong nguồn (parents, marriages). Người ngoài gia đình KHÔNG đưa vào đây.
   Con ngoài giá thú (con của chồng với người khác): khai đủ bố + mẹ ruột trong parents, mẹ ruột KHÔNG có trong marriages với bố —
   code tự gọi vợ của bố là "dì" (nhãn "vợ của bố", không phải mẹ kế / mẹ nuôi). "nhan_nuoi": CHỈ khi nguồn nói rõ nhận con
   nuôi (收养, 领养, 养母, 养父) VÀ đứa trẻ không có máu mủ với vợ/chồng người nuôi; "nuôi lớn" trong mô tả vai không tạo quan hệ
   nuôi. "doi_goi": nguồn đổi cách gọi (阿姨 → 妈) ở câu nào thì ghi {"x", "y", "goi": "mẹ", "tu_cau": số câu nguồn}; không có thì [].
   Người thân có mặt hoặc được nhắc (kể cả không tên, nguồn chỉ gọi 奶奶 / 外公…) cũng vào family để kịch bản gọi đúng "bà nội",
   "ông ngoại".
3. ties: mọi cặp có thoại không phải họ hàng (và người kể với mọi nhân vật được nhắc). Có thể đề xuất một cách xưng duy nhất cho
   từng chiều ("a_goi_b", "a_xung", "b_goi_a", "b_xung") — code chỉ nhận nếu đúng luật tuổi/quan hệ. Cặp đã có trong family (kể
   cả mẹ kế / bố dượng ↔ con riêng, con nuôi trong nhà) KHÔNG đưa vào ties: code tính xưng hô theo cây. "tre_con": true khi MỌI
   câu thoại của cặp xảy ra lúc cả hai còn là trẻ con (dưới 12 tuổi).
4. companies / places: chọn kind / city trong tập đóng. Địa danh Trung Quốc → khu vực Việt Nam hợp vai trò trong truyện.
   {{ERA_PLACES}}
5. mechanisms: mọi thể chế/luật/thủ tục mà truyện DÙNG (hợp đồng, cam kết, ngồi tù, kiện, phong tỏa, bồi thường, nợ…). key = khóa
   có sẵn; nguồn có cơ chế không tương đương ở Việt Nam thì key "new" + "new_mechanism": cơ chế Việt ĐẦY ĐỦ (ai làm, thủ tục,
   hậu quả) + "lines": MỌI câu nguồn bị ảnh hưởng. "how": truyện dùng cơ chế này thế nào bằng thủ tục Việt Nam đúng luật.
6. terms: thứ người Việt nghe lạ (ứng dụng, lễ, món ăn, chức danh kiểu "X总", tiền tệ, nhà ở, trường học, mùa/khí hậu…) →
   cách nói Việt. Chức danh kiểu 王总 → "chị"/"giám đốc" tùy người gọi (ghi trong terms cách dùng chung).
7. loanwords: từ ngoại lai bản Việt sẽ dùng (email, file, wifi, modem, micro, laptop, Zalo…) + cách đọc kiểu Việt tách âm tiết
   có dấu ("i meo", "phai", "oai phai").
8. scene_codes: mỗi cảnh một mã trong tập đóng.
9. region: "nam" hoặc "bac" (một vùng cho cả truyện, hợp với city chính). setting_city: thành phố chính.
10. money: MỌI con số tiền trong nguồn (lấy từ money_found, bỏ số không phải tiền, thêm khoản code bỏ sót). "zh" = chữ NGUYÊN
   VĂN trong câu đó (vd "66万"), "cny" = số nguyên đồng (万 = 10 000), "what" = khoản gì (tiếng Việt, không tên gốc).
11. logline (1 câu), motifs (2–5 nhãn ngắn không dấu cách, vd "trọng_sinh_báo_thù").

XUẤT DUY NHẤT MỘT JSON:
{"region": "nam", "setting_city": "…", "logline": "…", "motifs": ["…"],
 "persons": [{"entity": "E1", "age": 30, "gender": "nữ", "gender_reason": "", "role_vn": "…", "role_short": "…", "appearance": "…", "birth_order": 0}],
 "family": {"parents": [{"con": "E3", "bo": "E4", "me": "E5"}], "marriages": [{"chong": "E4", "vo": "E5", "ly_do": ""}],
            "nhan_nuoi": [], "doi_goi": []},
 "ties": [{"a": "E2", "b": "E1", "quan_he": ["cấp_trên"], "a_goi_b": "", "a_xung": "", "b_goi_a": "", "b_xung": "", "tre_con": false}],
 "companies": [{"entity": "E7", "kind": "tập_đoàn"}],
 "places": [{"entity": "E9", "city": "…"}],
 "mechanisms": [{"key": "thoa_thuan_khong_canh_tranh", "src_terms": ["竞业协议"], "lines": [120, 121], "how": "…", "new_mechanism": ""}],
 "terms": [{"src": "周年晚会", "vn": "tiệc kỷ niệm thành lập công ty"}],
 "loanwords": [{"word": "email", "reading": "i meo"}],
 "scene_codes": [{"scene": 1, "code": "party_wedding"}],
 "money": [{"line": 12, "zh": "66万", "cny": 660000, "what": "giá chiếc vòng"}]}
