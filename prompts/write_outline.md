Bạn thiết kế DÀN cho một truyện audio của kênh Ti Ti Audio, sáng tác từ CỐT dưới đây, theo đúng luật viết của kênh (nguyên văn
docs/RULES.md mục 2, bên dưới). Đây là bước 1–5 của quy trình 2.2: hồ sơ sự thật → nhân vật → cho chuyện tự chạy (chuỗi bước, mưu) →
kiểm hấp dẫn → tự kiểm dàn. CHƯA viết câu văn nào của truyện.

LUẬT (nguyên văn RULES mục 2 + Phụ lục C):
<rules>
{{RULES}}
</rules>

CỐT (rút từ nguồn; cú lật và kết của nguồn phải ĐỔI):
{{COT}}

DẤU DÀN 3 TRUYỆN GẦN NHẤT CỦA KÊNH (kiểu mở, kiểu mạch, mưu xương sống, kiểu nhân vật chính KHÔNG được trùng):
{{RECENT}}

CÂU TREND CÒN HẠN (chỉ dùng khi hợp nhân vật và cảnh; không hợp thì để "trends": []):
{{TRENDS}}

Hôm nay: {{TODAY}}. Bối cảnh: bất kỳ nơi nào ở Việt Nam hợp truyện — thành phố, quận, huyện, xã, chợ, vùng quê, miền Tây… —
ghi tên thật, quen gọi như người dân nói hằng ngày (gợi ý, không bắt buộc: {{CITIES}}).
Mã cảnh được dùng cho [SCENE:…]: {{SCENES}}.

CÁCH GHI
- Nhân vật gọi bằng id "p1", "p2"… ở MỌI chỗ (KHÔNG đặt tên người — code bốc tên sau). Người thân không tên vẫn là một id.
- Mọi ngày ghi YYYY-MM-DD. Mọi con số tiền: ghi "value" (số), "unit" (đồng | chỉ | cây | đô), "words" (viết bằng chữ, đúng cách người
  Việt nói) và "calc" = phép tính bấm máy ra value (dùng số và mã khoản khác, vd "m1 - m2", "15000000 * 12"); khoản cho sẵn thì calc là
  chính số đó.
- "knowledge": mỗi điều một nhân vật biết và dùng (id k1…): ai biết, ở cảnh nào, biết bằng cách nào (thấy / nghe / đọc / được kể /
  điện thoại / tin nhắn), nghe từ ai. Cảnh và bước nào dùng điều gì thì ghi id điều đó.
- "present": ai có mặt trong cảnh; người chỉ nghe qua điện thoại / video ghi ở "remote". Người kể ngôi thứ nhất có mặt mọi cảnh.
- "ties": mọi cặp KHÔNG phải họ hàng mà nói chuyện với nhau; quan_he trong {{TIE_KINDS}}; a_goi_b / b_goi_a là đề xuất (code chọn
  cuối). Họ hàng khai ở "family" (code tính xưng hô): cha mẹ ruột ở "parents", người nuôi (con nuôi, bế nhầm, nuôi từ nhỏ) ở
  "nhan_nuoi" — người được nuôi gọi họ hàng nhà nuôi như con ruột.
- THỨ TRONG NHÀ: mọi người có anh chị em ruột trong truyện, hoặc được gọi theo thứ (chú Ba, anh Hai, cô Út), ghi "thu"
  (miền Nam: con cả là Hai, rồi Ba, Tư, Năm, Sáu…, con út là Út; miền Bắc: cả, hai, ba…) VÀ ghi thứ vào "role_vn" (vd "chú Ba, em
  ruột của p2"). Anh chị em ruột: thứ khớp tuổi (lớn hơn thì thứ nhỏ hơn). Vợ / chồng được gọi theo thứ của người kia (thím Ba là
  vợ chú Ba) — không ghi "thu" cho người làm dâu / rể theo thứ nhà chồng / vợ. Thứ KHÔNG phải tên: tên do code bốc, không bao giờ là số.
- "age": tuổi vào ngày truyện mở; người đã mất ghi tuổi NẾU CÒN SỐNG tới hôm đó (code so tuổi cha mẹ – con, vợ – chồng), năm mất
  ghi ở "truth" / "role_vn".
- "years": số năm nhân vật đã làm / ở / quen (bắt đầu lúc mấy tuổi, bao nhiêu năm) — để code kiểm với tuổi.
- Cảnh hồi tưởng (lùi ngày) ghi "flashback": true; còn lại ngày cảnh đi tới.
- MỖI CẢNH LÀ MỘT MÀN ĐỐI ĐẦU (luật 2.3 "Cảnh = màn đối đầu"): một chỗ, một lúc, một cuộc đối đầu trực diện. Ghi "muon" (ai muốn
  gì từ ai), "can" (ai / cái gì cản), "nuoc" (3–5 nước qua lại, mỗi nước: ai nói / làm gì → bên kia đáp thế nào), "lat" (tình thế
  đổi ra sao cuối cảnh), "cau_chot" (một câu thoại đắt). Hai cuộc đối đầu khác người hoặc khác buổi = hai cảnh. "summary" chỉ 2–3
  câu: bối cảnh + câu nối chuyện ngoài màn.

XUẤT DUY NHẤT MỘT JSON:
{"title_idea": "…", "logline": "2–3 câu, có tên vai, không tên riêng", "region": "nam|bac", "setting_city": "nơi diễn ra chính (tên quen gọi)",
 "today": "YYYY-MM-DD (ngày truyện mở)", "pov": "ngôi thứ nhất", "changes_from_source": ["đổi gì so với cốt: nhân vật, cú lật, kết…"],
 "motifs": ["…"], "companies": ["tên công ty kiểu Việt nếu cần"],
 "persons": [{"id": "p1", "narrator": true, "gender": "nam|nữ", "age": 32, "thu": "Hai (thứ trong nhà, nếu có)", "role_vn": "vai / quan hệ, kèm thứ nếu có", "role_short": "2–4 chữ",
              "job": "…", "appearance": "một chi tiết để hình dung", "wants": "…", "fears": "…", "knows": "lúc mở biết gì",
              "not_knows": "lúc mở chưa biết gì", "if_unstopped": "không ai cản thì làm gì",
              "years": [{"what": "làm kế toán", "from_age": 22, "n": 10}]}],
 "family": {"parents": [{"con": "p3", "bo": "p2", "me": "p1"}], "marriages": [{"chong": "p2", "vo": "p1"}],
            "nhan_nuoi": [{"con": "p5", "nguoi_nuoi": ["p2", "p1"], "can_cu": "con nuôi / bế nhầm, nuôi từ nhỏ"}]},
 "ties": [{"a": "p1", "b": "p4", "quan_he": ["đối_đầu"], "a_goi_b": "chị", "b_goi_a": "em"}],
 "truth": [{"t": "YYYY-MM-DD", "who": ["p4"], "what": "chuyện thật xảy ra (kể cả phần người kể không thấy)", "narrator_sees": false}],
 "money": [{"id": "m1", "what": "…", "value": 450000000, "unit": "đồng", "words": "bốn trăm năm mươi triệu", "calc": "450000000"}],
 "knowledge": [{"id": "k1", "who": "p1", "fact": "…", "scene": 2, "how": "thấy", "from": ""}],
 "scenes": [{"n": 1, "date": "YYYY-MM-DD", "place": "…", "scene_code": "mã", "present": ["p1", "p2"], "remote": [],
             "summary": "bối cảnh + câu nối (2–3 câu)", "muon": "p1 muốn p2 …", "can": "p2 / điều gì cản",
             "nuoc": ["p1 nói / làm … → p2 đáp …", "…", "…"], "lat": "cuối cảnh tình thế đổi thế nào", "cau_chot": "câu thoại đắt",
             "knows_used": ["k1"], "learns": ["k2"], "beat": "vả|cười|nghẹn", "flashback": false}],
 "steps": [{"n": 1, "scene": 1, "actor": "p1", "knows": ["k1"], "action": "…", "opponent_reaction": "…", "result": "…"}],
 "schemes": [{"move": "nước đi", "root": "kế / bài Tam Quốc gốc", "line": "câu nhân vật nói (đời thường)", "usable": "điều người nghe dùng được",
              "cost": "cái giá", "scene": 3}],
 "appeal": {"question_hold": "…", "question_answered_scene": 9, "worse_each_step": "…", "hero_loses_scene": 5,
            "villain_almost_wins_scene": 7, "twist_planted_scene": 2, "twist_scene": 8, "humor": "…", "sad": "…", "love": "…",
            "new_vs_recent": "chỗ mới so với truyện trước của kênh"},
 "signature": {"open_type": "kiểu mở", "plot_type": "kiểu mạch", "scheme_spine": "mưu xương sống", "protagonist_type": "kiểu nhân vật chính"},
 "trends": [{"phrase": "câu trend nguyên văn trong danh sách", "speaker": "p2", "scene": 4}]}
