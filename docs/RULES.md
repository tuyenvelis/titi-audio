# Bộ luật Ti Ti Audio

Luật đã chốt qua trao đổi. Cột **Máy kiểm** cho biết luật nào được kiểm tự động (lint = trước DUYỆT 1, qa = trước DUYỆT 2).
Số ngưỡng nằm ở `config/pipeline.yaml` mục `rules`, đổi ở đó chứ không sửa code.

## 1. Ngách và kênh
- Kênh chính: hào môn, đại gia, dòng tộc, gia đình quyền quý, công sở, hiện đại Việt Nam. Kênh 2 (cổ trang Việt) để dành.
- **CHỈ LÀM TRUYỆN HIỆN ĐẠI ĐƯƠNG THỜI** (chủ kênh 05/12/2026): truyện cổ trang, dân quốc, niên đại (thập niên 50–90), giả
  tưởng / xuyên không → không làm. Máy kiểm hai lớp: cổng tìm nguồn (`titi discover`, model chấm `thoi_dai` trong lượt kiểm cổng,
  `discover.allowed_eras`) và G0 (nguồn không phải hiện đại hoặc bảng đạo cụ buộc giữ cổ trang → chặn trước lượt Việt hóa,
  `rules.source_eras`). Các luật cổ trang bên dưới (tiền chỉ / cây vàng…) giữ cho kênh 2.
- Nguồn: truyện trên Bilibili, DỊCH CHUYỂN THỂ cho người Việt: đủ nội dung nguồn, đổi bối cảnh/tên/tiền/luật cho đúng Việt Nam (không thêm sự kiện).

## 2. Kịch bản = DỊCH CHUYỂN THỂ (`titi/adapt`, docs/ADAPT.md)
> **07/12/2026 — SẮP THAY:** chuyển thể bám câu 1-1 dính chính sách "reused content" (§11). Chủ kênh chốt chuyển sang **sáng tác từ
> cốt** (docs/SANGTAC.md): nguồn chỉ là cốt, truyện tự sáng tác, kiểm logic ở dàn ý. Số 1, Số 2 đã xóa khỏi kênh. Luật dưới đây còn
> hiệu lực tới khi luồng mới xong; phần giữ lại liệt kê ở docs/SANGTAC.md.
Kịch bản Việt = bản dịch ĐỦ nội dung nguồn, đổi bối cảnh đúng người Việt / văn hóa Việt / luật Việt. Mở đầu chỉ làm sắc vài câu đầu tại chỗ.
**Cấm** tóm tắt, bỏ mắt xích, bịa sự kiện/nhân vật để lấp chỗ. Độ dài đi theo nguồn (vượt `localize.max_minutes` → tách tập).
LLM đề xuất, code quyết; pass/fail do cổng G0/G1/G2 (`adapt/verdict.json`, gắn mã băm). Ngưỡng ở `config/adapt.yaml`.

| Luật | Máy kiểm |
|---|---|
| Làm sạch nguồn gỡ băng: mọi dòng gốc được dùng, chữ dựng lại = chữ gốc trừ chỗ sửa đã khai; đổi con số không khai = lỗi; tên biến thể gom thành thực thể; chỗ không chắc → "cần xác nhận" | G0 (code kiểm từng khúc) |
| Bảng Việt hóa quyết một lần: tên người do code bốc (`config/names.yaml`, không tên AI hay dùng, không họ phiên âm Trung, không tên đã dùng), tên công ty kiểu Việt, địa danh trong danh sách (khi dùng trong kịch bản: cặp khu – thành phố như "Tây Hồ, Hà Nội" nói đủ một lần lúc bối cảnh xuất hiện, sau đó đang ở Hà Nội chỉ nói "Tây Hồ", ở nơi khác chỉ nói "Hà Nội" — không lặp cả cặp; chủ kênh 02/12/2026); thời tiết theo khí hậu Việt Nam nơi bối cảnh đặt (`config/vn_context.yaml` climate): không tuyết / băng giá (trừ vùng núi cao như Sa Pa khi truyện đặt ở đó) — tuyết của nguồn đổi thành rét đậm, gió mùa đông bắc, mưa phùn (Bắc) hoặc mưa rào, gió lạnh (Nam), giữ sức nặng tình tiết (chủ kênh 03/12/2026); giữ giới tính/vai/quan hệ/đồ vật/thứ tự/cơ chế bằng chứng; mọi lệch → "cần duyệt" | G0 (`plan_gate`) |
| Tiền theo QUY ƯỚC KÊNH 1 tệ = 5.000 đồng (`vn_context.yaml → money.factor_vnd_per_cny`; chủ kênh 03/12/2026 — hệ số theo lương 1.250 bị bỏ vì khoản nhỏ ra số vô lý, 1 tệ tiền công thành "một nghìn hai trăm"), một hệ số cho mọi khoản, người nghe Việt thấy giá trị thật; giữ tương quan giữa các khoản; bảng tiền chốt MỘT lần ở G0 TRƯỚC khi chuyển thể, mỗi số nguồn → một số Việt cố định; kịch bản chỉ được nói số trong bảng | G0 + G1/G2 (lỗi chặn `tiền`) |
| ĐƠN VỊ TIỀN CỦA KÊNH (chủ kênh 05/12/2026): chỉ ba loại. (1) Nội tệ: ĐỒNG (Việt Nam đồng, quy ước 1 tệ = 5.000 đồng ở dòng trên) và VÀNG tính bằng CHỈ VÀNG / CÂY VÀNG (1 cây = 10 chỉ); (2) ngoại tệ nếu nguồn có: chỉ ĐÔ LA (hiểu là đô la Mỹ). Mọi đơn vị khác của nguồn (lạng / lượng / nén / đĩnh bạc hay vàng, văn, quan, tệ, ngoại tệ khác) đều quy đổi sang ba loại này — không còn "lạng bạc", "lượng vàng". Giá trị tự quy đổi cho hợp bối cảnh thời đại, hợp lý, logic, giữ tương quan giữa các khoản; cổ trang dùng vàng (chỉ / cây) cho khoản lớn, đồng cho khoản lẻ; hiện đại dùng đồng (vàng khi đồ vật trong truyện là vàng). Bảng tiền G0 ghi số nguồn → số + đơn vị Việt cố định. Cổ trang: 1 lạng bạc ≈ 1 chỉ vàng, 1 lạng vàng ≈ 1 cây vàng, dưới một chỉ nói bằng đồng (nghìn đồng = một chỉ). Chữ "bạc" chỉ còn trong cách nói chung (tiền bạc, vàng bạc, túi bạc, bạc đãi, thành ngữ); khoản tiền cụ thể ("không đưa bạc", "tính bạc") nói bằng vàng / đồng theo bảng (chủ kênh duyệt bảng p001 05/12/2026) | G0 + G1/G2 (lỗi chặn `tiền`) |
| Luật/thủ tục Việt: mỗi cơ chế tra `config/vn_context.yaml` (đã kiểm web, có nguồn + ngày); cơ chế không tương đương → cơ chế Việt đầy đủ + mọi câu bị ảnh hưởng → cần duyệt; không viết điều `must_not` | G0 + G2 mềm (`thủ_tục_vn`) |
| Dịch theo cảnh (1–3 cảnh/lượt): mọi câu nguồn được phủ (⟦n⟧), chỉ "gộp vì lặp ý" có lý do; tỉ lệ âm tiết Việt / ký tự Hán 0,9–1,8 | G1 (lỗi chặn `phủ_dòng`, `tỉ_lệ`) |
| HAI BƯỚC (chủ kênh 02/12/2026, từ truyện kế tiếp): (1) dịch chuẩn đủ từng câu, đúng nghĩa, đúng người nói → `script_faithful.txt` (không đọc thành audio); (2) viết lại THEO CẢNH bằng lời kể của kênh, chỉ từ bản dịch chuẩn (không tiếng Trung) + "truyện đến đây" + đuôi cảnh trước; gộp lượt gọi (04/12/2026): sự kiện trả kèm lượt dịch chuẩn, bước 1 chỉ kiểm code, "truyện đến đây" một lượt cho cả truyện; giữ đủ sự kiện, nhân quả, bằng chứng, nhân vật, con số, không thêm sự kiện | G2: thiếu sự kiện = lỗi chặn `thiếu_sự_kiện` (code so danh sách sự kiện); câu gần như chép bản dịch quá `two_step.copy_max_share` = S2 `chép_bản_dịch` |
| Lời bình cuối mỗi tập (~1–2 phút, trước câu nhãn + câu kết cố định): góc nhìn riêng về nhân vật và câu chuyện; KHÔNG nhắc điều luật (bộ luật, tội danh, mức án); dán được cho truyện khác → loại | code (`comment.law_markers` → bỏ câu, tên nhân vật, chữ số) + model rẻ (riêng/chung) — không chặn luồng; câu luật lọt vào kịch bản = G2 `lời_bình_luật` |
| Không chữ Hán, không dấu vết TQ (`vn_guard.yaml → cn_traces`: chỉ phiên âm tên Trung, thể chế/đơn vị/địa danh/ứng dụng Trung, cách nói dịch sát như "phong sát", "bạch nguyệt quang"), không tên viết hoa ngoài bảng, từ Latin phải có cách đọc (lexicon), số viết bằng chữ | G2 (lỗi chặn) |
| ĐƯỢC dùng từ Hán-Việt phổ thông và từ khóa thể loại có trong tiêu đề video thắng (trọng sinh, thiên kim, hào môn, tổng tài, trà xanh, tiểu tam, vả mặt, xuyên không, gia tộc, thiếu gia…) ở lời kể, tiêu đề, mô tả, thumbnail. Không lạm dụng: nghĩa tương đương thì ưu tiên thuần Việt; Hán-Việt hiếm / chồng nhiều từ Hán-Việt một câu → lượt kiểm gộp báo `hán_việt_khó` (chủ kênh 02/12/2026) | G2 (S2/S3) |
| Lời gọi tên / xưng hô đứng một mình ("Tú,", "Võ Đức Tú,") phải chung một dòng với câu ngay sau của cùng người nói: prompt dịch + sửa câu; lint `gọi_tên_lẻ` bắt, bước sửa theo câu gộp hai dòng (được xóa dòng lời gọi); còn lại ở cổng = cảnh báo S2 | G2 |
| Trung thành: không thiếu ý, sai ý, thêm ý ngoài bảng, sai người nói (LLM rẻ, trích nguyên văn) | G1 (S1/S2 chặn) |
| Mở đầu: mặc định chỉ làm sắc vài câu đầu tại chỗ; trích một cảnh sau hồi 1 chỉ khi phút đầu không có móc và có đủ truyện; câu mở đầu giống ≥ 80% một câu trong 5 phút sau = lỗi chặn | G2 (code) |
| Không kết bằng khẩu hiệu/bài học (`adapt.yaml → ending.slogan_patterns`); kết bằng hành động/hình ảnh cụ thể → một câu hỏi bình luận → câu nhãn "Đây là Ti Ti Audio, truyện số N." | G2 (lỗi chặn `kết_khẩu_hiệu`) + lint |
| "Kiếp trước" chỉ ở cảnh mà nguồn nói chuyện kiếp trước; người lên tiếng phải có mặt/nói trong cảnh nguồn; không biết bí mật trước mốc biết trong nguồn; không thời gian nhập nhằng ("đêm này"), không khoảng thời gian mâu thuẫn | G2 cứng (`mốc_thời_gian`, `có_mặt`, `biết_sớm`, `thời_gian`) |
| Nhân quả, động cơ, thủ tục VN, dấu vết TQ, nghe hiểu, vòng lặp, giọng AI — mỗi loại một lượt kiểm chỉ đọc | G2 mềm (S1/S2 chặn) |
| Sửa: chỉ cảnh có lỗi, tối đa 3 vòng; 2 vòng S1/S2 không giảm → dừng "lỗi nằm ở bảng Việt hóa". Agent viết không tự kết luận "đã soát đạt" | G2 |
| Kiểm cuốn chiếu (02/12/2026): sau mỗi cảnh code kiểm (dấu vết Trung, tên / tiền ngoài bảng, câu dài, 3 kiểm Việt hóa). Cách cũ: sửa câu lỗi ngay trong cảnh rồi mới viết cảnh sau; hai bước (04/12/2026): cảnh viết song song từ bản dịch chuẩn nên chỉ kiểm + ghi, lỗi sửa một lần theo câu ở lượt kiểm nhóm cùng lỗi model. Ba kiểm Việt hóa: họ nhà thống nhất ("nhà họ X" đúng họ gia đình), đơn vị tiền đúng luật kênh (chỉ đồng, chỉ / cây vàng, đô la; không "lạng / lượng bạc"), đúng thời đại (`vn_guard.yaml → era_markers`, hai chiều: cổ trang không đồ / thể chế hiện đại, hiện đại không đồ / thể chế cổ; chủ kênh 03/12/2026 bỏ danh sách vá mưu phản / rượu độc / nửa nén hương, giữ danh sách dấu vết Trung làm lưới an toàn) | G0 (bảng) + từng cảnh + G2 (chặn) |
| Thời đại (chủ kênh 03/12/2026): G0 chọn thời đại TRƯỚC khi Việt hóa theo bảng đạo cụ (loại, tương đương hiện đại Việt hoặc "không có"). Đạo cụ then chốt "không có" → giữ cổ trang; còn lại → hiện đại, truyện theo đúng tương đương. Cổ trang = cổ trang Việt chung chung: không triều đại / địa danh / thể chế Trung, không đồ hiện đại, tiền là chỉ / cây vàng (khoản lẻ: đồng) theo luật đơn vị tiền của kênh. Discover `viet_hoa` ≤ 2 → nghiêng cổ trang trừ khi bảng chứng minh chuyển được. Bảng đạo cụ thuộc bảng Việt hóa; dịch / viết lại chỉ dùng tương đương trong bảng; tiêu đề, SEO, thumbnail, từ khóa theo thời đại | G0 (`titi/adapt/era.py`) |
| Kiểm thời đại nằm trong lượt kiểm model mỗi cảnh (không thêm lượt gọi): loại `lệch_thời_đại` (đồ / thể chế lệch thời đại cả hai chiều + hành động phi lý với thời đại) luôn S1 chặn, sửa đúng câu | từng cảnh + G2 (chặn) |
| Trượt G2 = sửa tại chỗ đúng câu lỗi trên `script.txt`, ≤ 2 vòng; KHÔNG sinh lại truyện vì trượt cổng. Còn lỗi → dừng, gửi danh sách (dòng, câu, lý do) — cả bài tập (chủ kênh 05/12/2026 "làm như bản thương mại"; bỏ "đạt có cảnh báo (practice)"). Cache theo model + prompt + dữ liệu vào, không theo mã code | G2 |
| Hook: không chào hỏi, không intro kênh trong 40 giây đầu | lint |
| Tối đa 2 vòng lặp mở cùng lúc (không tính L0); vòng đóng trong ~5 phút; L0 mở ở đoạn mở đầu, đóng ở cuối | lint |
| Re-hook ≤ 3 phút; một mức năng lượng ≤ 4 phút; thoại 40–60%; câu dẫn ≤ 35 âm tiết, thoại ≤ 25 | lint (cảnh báo) |
| Không [ENV], không [SFX] (chỉ giọng; chủ kênh 12/2026) | lint (lỗi chặn) |
| Lần ĐẦU nhân vật được nhắc tên hoặc lên tiếng: lời dẫn ở câu đó/câu trước nói tên + vai (`role_short`); người kể tự giới thiệu | lint (lỗi chặn `giới_thiệu`) |
| Cây gia phả (bảng Việt hóa → `bible.family`): code tính quan hệ + danh xưng (`titi/kinship.py`, `config/kinship.yaml`); cây đúng (một bố một mẹ, không vòng, họ khai sinh, tuổi bố mẹ ≥ con + 16…); mẹ kế / cha dượng (vợ/chồng của bố/mẹ, không phải ruột) là họ hàng: con riêng gọi "dì" / "dượng", xưng "con" (chủ kênh 03/12/2026, `step_parents`); người thân của nhân vật (kể cả không tên, như bà nội) phải có trong cây và gọi bằng danh xưng họ hàng ("bà nội", không "mẹ của bố"); nhắc người thứ ba theo vai người nghe (bố nói với con "về thăm bà nội") là hợp lệ; trong cơn giận / khinh ghét người lớn hơn xưng "tao", gọi "mày" với người nhỏ hơn kể cả người nhà (dì ghẻ – con chồng, cha mẹ – con), nguôi giận thì về xưng hô của bảng (chủ kênh 03/12/2026); danh xưng đúng bảng; câu có danh xưng không kèm tên ghi `@người_nghe`; cặp đã là họ hàng trong cây (kể cả mẹ kế – con riêng) KHÔNG có thêm cặp ngoài gia đình (code bỏ, ghi cần duyệt) — một cặp một cách, "cháu" sai quan hệ bị bắt; lời dẫn ngôi thứ nhất nhắc họ hàng chỉ bằng danh xưng của cây hoặc "ông" / "bà" với bề trên (không "cô" cho mẹ kế — Số 1, 05/12/2026); **con ngoài giá thú** (chủ kênh 06/12/2026): con của chồng với người khác (mẹ ruột có trong cây nhưng không cưới bố) gọi vợ của bố "dì", xưng "con", vợ của bố gọi "con", xưng "dì"; nhãn cây "vợ của bố" / "con ngoài giá thú của chồng" — khác "mẹ kế" (vợ cưới sau mẹ ruột, cùng cách gọi "dì"); lời dẫn của con nhắc bà: "dì" / "dì <tên>", không "bà <tên>"; **mẹ nuôi / bố nuôi** chỉ khi nguồn nói rõ nhận nuôi (收养, 领养, 养母, 养父) VÀ đứa trẻ không có máu mủ với vợ/chồng người nuôi (nguồn kể 养母 với con ruột của chồng KHÔNG thành mẹ nuôi; "nuôi lớn" không tạo quan hệ nuôi) — "mẹ nuôi"/"bố nuôi" khi cây không có nhận nuôi = lỗi chặn; nguồn đổi cách gọi (阿姨 → 妈) thì cây ghi mốc (`doi_goi`) và kịch bản đổi từ đúng câu đó, không có mốc thì giữ một cách gọi suốt truyện; anh chị em cùng cha khác mẹ gọi theo vai anh/chị/em như ruột | G0 + lint (lỗi chặn) |
| Xưng hô ngoài gia đình: mỗi cặp có thoại MỘT cách (bảng Việt hóa → `family.ties` + `a_goi_b/a_xung`), theo tuổi + quan hệ, hai chiều đối xứng (`PAIR_OK`); người lớn tuổi đối đầu / xã giao với cô gái trẻ gọi "cô", cô gọi lại "bà" / "ông" (chủ kênh 03/12/2026); trẻ con (mọi thoại của cặp lúc dưới 12 tuổi, `tre_con`) đối đầu nhau xưng "tao", gọi "mày" — không "tôi / cô / anh" kiểu người lớn (Số 1, 05/12/2026) | lint (lỗi chặn `xưng_hô`) |
| Câu nhắc tên kênh 1 lần giữa video (sau phút 8, gần AD_BREAK đầu, ≤ 5 s) — code chèn | lint |
| AD_BREAK ở ranh giới cảnh, cách nhau ≥ 6 phút — code chèn | lint |
| 2–5 Short, mỗi Short một khúc truyện liền mở bằng câu xung đột (luật hook), không khúc chùng, ≤ 179 s — chọn sau giọng (§7) | `titi shorts` (code + lint) |

Cú pháp tag: `prompts/adapt_translate.md`; parser `titi/script.py`. `[BEAT]` do code đặt theo cảnh nguồn.

## 3. Giọng
- VieNeu-TTS v3 Turbo chạy trên máy. **Một giọng** `narrator` (clone, `titi voices clone`) cho mọi tag dẫn và thoại
  (docs/VOICE.md). Clip clone thiếu/không đọc được → preset `narrator_fallback` + cảnh báo ⚠ mỗi lần chạy bước giọng.
- Cảm xúc → cách đọc theo `voices.yaml → emotion_style`: tốc độ (khóc/sợ chậm ~7%, giận nhanh ~5%), nghỉ (`pause_s`),
  KHÔNG đổi độ lớn (chủ kênh 03/12/2026: mọi `gain_db` = 0; mọi câu chuẩn về `tts.line_target_rms_db` khi trộn); trên một giọng độ lệch nhân `single.style_scale`. KHÔNG dùng thẻ `[cười]`/`[thở dài]` khi đọc
  (chủ kênh 02/12/2026 — làm méo chữ, review/voice/BAO-CAO-GIONG.md); lint báo lỗi `thẻ_cảm_xúc` nếu kịch bản còn hai thẻ này.
- Chỉ dùng giọng có quyền dùng; không clone giọng người nổi tiếng. Mô tả video ghi "Giọng đọc AI (VieNeu-TTS)".
- Từ điển phát âm `config/lexicon.yaml`; số/ngày/giờ/% tự đổi ra chữ. Mục VIẾT HOA (AI, CEO…) chỉ khớp đúng hoa thường; không bao giờ thay một chữ thường / viết hoa đầu mà dạng thường là âm tiết Việt (đại từ "ai" ≠ "AI"); mục G0 sinh trùng âm tiết Việt chỉ nhận dạng VIẾT HOA. Câu nào bản đọc đổi một chữ Việt so với câu gốc → lỗi chặn TRƯỚC khi đọc giọng; CER so Whisper với câu GỐC (chủ kênh 03/12/2026).
- Kiểm tra từng câu bằng Whisper: sai > 12% ký tự thì đọc lại tối đa 3 lần, vẫn sai thì gắn cờ cho DUYỆT 2. *(máy)*

- **Câu kết cố định cuối MỌI tập** (`channel.yaml → closing`): code chèn ngay sau câu nhãn cuối, giọng narrator; không để model viết,
  không qua dịch/kiểm, không lời kêu gọi, không tính vào chương SEO. *(máy)*

## 4. Âm thanh
- **Chỉ giọng: không nhạc nền, không âm nền (ENV), không SFX** (chủ kênh 12/2026; thư viện SFX cất ở `legacy/sfx/`).
- Giọng: tốc độ chung ×1,10 (`voices.yaml → speed`), không đổi cao độ.
- Âm lượng mọi câu như nhau, không theo cảm xúc: khi trộn (cả Shorts) mỗi câu chuẩn RMS về `tts.line_target_rms_db`; qa cảnh báo (kèm số câu) câu lệch quá ±`tts.line_level_tol_db` (2 dB) (chủ kênh 03/12/2026). *(máy: mix + qa)*
- Master −14 LUFS, đỉnh ≤ −1 dBTP; không có khoảng lặng ≥ 3 s ngoài ý muốn. *(máy: qa)*

## 5. Hình
- **Hướng cũ đã bỏ (30/11/2026)**: ảnh AI chân thật theo `[SHOT]` từng câu, chân dung gốc, IP-Adapter, tự duyệt ảnh bằng `claude -p`,
  thư viện nền dự phòng — gỡ khỏi code, config và `titi run`. Truyện audio được NGHE, không cần minh họa từng câu.
- **Tranh tô màu** (chủ kênh đã duyệt): suốt video là một cuốn sổ lò xo trên bàn, nhìn từ trên xuống, một trang tranh nét do code vẽ
  được tô chậm bằng bút dạ — không GPU, không ảnh AI, không vẽ tay/người. < 20 phút: 1 trang; 20–45: 2; > 45: 3; lật trang ở mốc
  AD_BREAK (không có thì ranh giới SCENE) gần điểm chia đều. Sổ cố định (khổ, vị trí); lật = tờ cũ gập lên qua gáy. Chi tiết docs/VISUAL.md.
- **Không lặp tranh giữa các video** *(máy: sổ `data/visual/used_art.json`)*: không trùng vân tay (bố cục + tham số), nét không gần
  giống trang đã dùng (dHash), không cùng nhóm bố cục với 3 trang gần nhất, không cùng bộ bút với trang ngay trước.
- Màu tươi nhẹ (14 bộ pastel), hai vùng kề khác màu, trang tô xong không tối (độ sáng trung bình ≥ ngưỡng); vùng ≥ (1,5 × bút)².
- Nhãn in trên sổ: "Ti Ti Audio" + "Số N" + tên truyện (hook của tiêu đề); chữ "Ti Ti Audio" trôi chống reup là lớp thứ hai
  (độ mờ 25–35%, né thẻ, trong vùng an toàn) *(máy: qa)*. Thẻ tên (chỉ chữ) khi nhân vật nói lần đầu, thẻ mốc thời gian.
  **Không phụ đề ở video dài.** Shorts: trang tô riêng mỗi Short, không phụ đề, không chữ móc (§7).
- Không intro logo đầu video. Không đoạn hình đứng yên ≥ 30 s; độ dài hình = mix.wav *(máy: qa)*.
- **Thumbnail** (`titi thumb`): mẫu A — giấy trái in câu móc của tiêu đề + linh vật Ti Ti bên phải → `upload/thumbnail.png`
  (docs/THUMB.md). Không sinh ảnh bằng ComfyUI (mẫu B cất ở legacy/titi_thumb_b/).

## 6. Tiêu đề, mô tả, tag
- Tiêu đề: theo **docs/TITLE.md** (chủ kênh 02/12/2026: một tình huống cụ thể → đúng truyện → nhận diện `| Ti Ti Audio Số {n} · Tập {k}`;
  bài tập `Số 0`). Lọc cứng chỉ 4 điều (≤ 100 ký tự cả nhãn; không Hán/pinyin, tên đúng tên Việt hóa; không sự việc ngoài truyện;
  xưng hô hợp bối cảnh); từ khóa thể loại chỉ là điểm cộng. Viết hoa chữ đầu mỗi từ. *(máy: lọc cứng + sửa một vòng + đọc nguội + xếp hạng mù)*
- N là số duy nhất trong `data/registry.json`, không bao giờ dùng lại; Shorts mang cùng số với video gốc.
- Một nguồn chia nhiều tập (`titi remake --scope epN` ghi `state.episode`): các tập CHUNG câu móc của tập 1 (`titi hook` tập ≥ 2
  lấy lại, không dịch riêng), tiêu đề thêm nhãn tập `· Tập k` (`channel.yaml → title.episode_format`). *(máy)*
- Chữ thumbnail = phần móc của tiêu đề gói (docs/TITLE.md §7); thumbnail tự co giãn cho vừa TRỌN câu (xếp dòng → nới khối chữ → giảm cỡ tới sàn đọc ở 320×180), không cắt, không báo lỗi
  chặn (docs/THUMB.md §3a). *(máy)*
- Thumbnail dễ đọc khi thu nhỏ (chủ kênh 05/12/2026): nền giấy sau chữ TRƠN (không kẻ ô / thớ); không xuống dòng giữa cụm tô đỏ;
  kiểm đọc 168×94 cho sai dấu tối đa 1 từ (đúng mặt chữ), 320×180 đúng cả dấu; trượt thì đọc lại một lần lấy lần tốt hơn. Đọc 168×94 (model nhiễu) trượt chỉ cảnh báo, không chặn; đọc 320×180 đúng 100%
  và "chỉ đọc chữ đỏ" (chỉ trượt khi chữ đỏ nói SAI: đổi chủ thể / ngược nghĩa; tự bớt / chọn lại cụm trước) vẫn chặn. *(máy)*
- Mô tả: dòng 1 = MỘT câu tự nhiên gợi tò mò (không gạch nối thêm cụm từ khóa, không lặp từ khóa, không lặp nguyên văn tiêu đề), 2–3 câu tóm tắt cho người đọc, không lộ twist,
  không câu hướng dẫn kiểu "tìm số truyện"/"kênh này sẽ…"; chương (0:00, ≥ 3, cách ≥ 10 s); "Truyện hư cấu, nhân vật và tình
  tiết không có thật. Giọng đọc được tạo bằng AI."; hashtag #TiTiAudio #TruyenAudio đứng đầu + 1–3 theo motif (không dấu, viết hoa chữ đầu). *(máy)*
- Mọi chi tiết trong tiêu đề các gói, tiêu đề Shorts, dòng 1, từng câu tóm tắt, tên chương phải khớp kịch bản — so đến chi tiết
  cụ thể (vật: dao hay kiếm; ai làm / ai chịu; số lượng; quan hệ), không chỉ "có sự việc này". `titi seo` kiểm một lượt
  (`prompts/seo_check.md`). Trượt → sửa MỘT vòng, chỉ các mục trượt: tiêu đề / chữ thumbnail / tiêu đề Shorts → code thay ĐÚNG CỤM
  LỆCH bằng cụm đúng theo kịch bản (`hooks.swap_phrase`, không viết lại câu; thumbnail chỉ dựng lại gói đổi chữ); câu mô tả, tên
  chương → `prompts/seo_fix.md` trả đúng các id lỗi (id khác = hủy lần sửa) → kiểm lại; còn lại ghi cảnh báo, không dừng. *(máy)*
- Tên chương: cụm 3–8 chữ nói rõ chuyện gì xảy ra trong đoạn (ai – làm gì), dùng tên/vai đã Việt hóa; không câu móc, câu bí ẩn,
  trích thoại; chen từ khóa khi tự nhiên. Code đo số chữ + cấm dấu hỏi/chấm than/bỏ lửng/ngoặc kép (`channel.yaml →
  description_rules.chapter_words`); model kiểm "ai – làm gì". *(máy)*
- Mô tả gọi nhân vật / vai ĐÚNG CHỮ như tiêu đề gói mặc định (thần y, cậu ấm, bà chủ tịch…), không câu khiến người đọc hiểu nhầm
  hai nhân vật là một; từ khóa chính trong 2 câu đầu, 1–2 từ khóa phụ trong tóm tắt nếu đọc tự nhiên. Code kiểm: tên vai của tiêu
  đề gói mặc định có trong mô tả (`seo.title_roles`: vai quen + `description_rules.role_words` + tên đã Việt hóa), từ khóa chính
  trong `keyword_chars` = 200 ký tự đầu; trượt → sửa đúng câu một vòng, không dừng. *(máy)*
- Tag: biến thể nhãn số (`ti ti audio số 20`, `ti ti audio so 20`, `titi audio so 20`…) + từ khóa search intent + motif của truyện.
- Tải `captions.srt` làm phụ đề (không đốt vào hình).
- **Câu hỏi "Nội dung đã thay đổi hoặc tổng hợp"** của YouTube Studio khi đăng: trả lời đúng thực tế — giọng đọc là giọng AI;
  hình là tranh minh họa do code vẽ (không chân thật, không người/cảnh thật). REVIEW.md và metadata.md có mục nhắc. *(máy nhắc, người chọn)*
- Dán mốc quảng cáo giữa video từ `upload/ad_breaks.txt`.

## 7. Shorts / TikTok (chủ kênh 02/12/2026 — SHORT LÀ MỘT KHÚC TRUYỆN LIỀN, KHÔNG CẮT GHÉP TÌNH TIẾT; MỘT bản dùng chung YouTube Shorts + TikTok)
- Chọn SAU giọng (`titi shorts`, `titi/shorts_plan.py`): đọc `script.txt` + `voice/lines.json`, ghi `shorts/plan.json` +
  `shorts/plan.md` (lời đọc nguyên văn từng Short đúng thứ tự + độ dài + tốc độ + câu cuối + câu lời giải, để duyệt chữ:
  `titi shorts N --plan-only`). Không mốc [SHORT_*], không đọc lại giọng, không đổi script.txt, không đụng cổng G2. Audio ghép từ
  file giọng từng câu.
- Câu ngoài truyện (tác giả / người đọc nói với người nghe: "nghe cho trọn", "truyện nữ chính mạnh mẽ", xin theo dõi, quảng cáo) bị
  bỏ từ bước làm sạch nguồn cho truyện mới (docs/ADAPT.md §1); truyện cũ còn trong kịch bản thì lượt chọn Short đánh dấu và bỏ qua.
  Câu móc mở đầu của video dài (mục 7 chuyển thể) giữ nguyên ở video dài, không vào Short.
- Short = các câu LIÊN TIẾP đúng thứ tự kịch bản: không bỏ câu giữa, không kéo câu lên đầu, không lặp; chỉ được bỏ qua câu ngoài
  truyện và câu nhắc kênh/nhãn. Các Short theo thứ tự truyện, không chồng nhau; Short sau bắt đầu SAU câu cuối Short trước (được bỏ
  qua đoạn ở giữa để mở bằng câu xung đột — 06/12/2026). 2–5 Short mỗi truyện (ưu tiên phần đầu truyện).
- **Luật hook** (chủ kênh 06/12/2026, số liệu thật Số 1: "Về đâu cũng bị xua đuổi" mở bằng bà nội trọng nam khinh nữ đẩy ngã → ở lại
  52,4 %; "Bị vợ bố ép đuổi khỏi nhà" mở "Ngày đầu tiên tôi bước chân vào nhà mới, cả căn nhà như nổ tung" (ẩn dụ, cần biết chuyện
  trước) → 22,1 %; "Bữa cơm cuối trước khi bị bỏ" mở bằng câu thoại không rõ ai nói với ai → 24,4 %):
  - HOOK MỞ: câu đầu (3 giây đầu — câu đầu, thêm câu thứ hai nếu câu đầu < 3 s) TỰ NÓ là xung đột / tình huống gây sốc, nghe riêng đã
    muốn nghe tiếp. Mở bằng câu dẫn bối cảnh / tả cảnh / giới thiệu nhân vật / thoại chưa rõ ai nói → loại; dời điểm bắt đầu tới câu
    xung đột gần nhất mà vẫn đủ hiểu. Short "mở màn" vẫn ưu tiên phần đầu truyện nhưng bắt đầu ở câu xung đột đầu tiên.
  - LUẬT CỨNG CÂU MỞ (chủ kênh 06/12/2026 — code kiểm TRƯỚC khi chấm, `shorts_plan.open_problems`, từ khóa ở
    `config/pipeline.yaml → shorts.open_rules`; trượt → `fix_open` dời điểm bắt đầu tới câu đạt GẦN NHẤT phía sau, giữ điểm cắt;
    cả đoạn không câu nào đạt → lỗi, chọn lại):
    1. Câu đầu có chủ thể gọi rõ VAI (bà nội, vợ của bố, anh trai, người yêu cũ của vợ…). TÊN TRẦN KHÔNG ĐỦ (siết 06/12/2026
       sau Số 2: "Rồi Trung tới, quỳ bên giường em Hằng" → người nghe nguội hỏi Trung là ai, Hằng là ai). KHÔNG mở bằng đại từ
       (nó, hắn, bà ấy, anh ta…) khi chưa ai được nhắc trước nó trong Short.
    2. KHÔNG mở bằng ẩn dụ / so sánh cần biết chuyện mới hiểu ("như", "tựa", "chẳng khác gì"…; trừ "như vậy/như thế/như cũ"…).
    3. KHÔNG mở bằng câu thoại — câu mở Short luôn là lời dẫn (siết 06/12/2026 sau Số 2: thoại có chữ vai vẫn không rõ ai nói
       với ai — «Chồng cô mất sớm…», «Dạ đúng, đúng... cũng là chồng em luôn.»).
    4. Trong 3 giây đầu có hành động / xung đột cụ thể (động từ trong `action`, hoặc "bị …").
    Ví dụ thật Số 1 (test `tests/test_shorts_plan.py::OpenRules`):
    | Short | Câu mở | Giữ chân | Luật cứng |
    |---|---|---|---|
    | «Về đâu cũng bị xua đuổi» | "Bà nội vốn nặng tư tưởng trọng nam khinh nữ." + "…bà… lôi tôi ra cửa, rồi đẩy mạnh một cái." | 52,4 % | ĐẠT — vai "bà nội", hành động lôi/đẩy trong 3 s |
    | «Bị vợ bố ép đuổi khỏi nhà» | "Ngày đầu tiên tôi bước chân vào nhà mới, cả căn nhà như nổ tung." | 22,1 % | TRƯỢT — không vai/tên, ẩn dụ "như nổ tung", không hành động |
    | «Bữa cơm cuối trước khi bị bỏ» | (thoại) "Ăn xong anh đưa nó đi ngay, chỉ bữa này thôi em." | 24,4 % | TRƯỢT — thoại chưa rõ ai nói với ai, "nó" chưa ai được nhắc |
  - GIỮ CHÂN: code tìm khúc lời dẫn liền không thoại > `shorts.slack_s` (15 s); MỘT lượt model xét từng khúc có sự việc mới (hành
    động, biến cố, tiết lộ, quyết định) không — CHÙNG → loại phương án đó, chọn đoạn khác (không cắt câu). Không loại theo độ dài
    đơn thuần: Short 52 % của Số 1 có hai khúc lời dẫn 45 s dồn dập sự việc.
  - CHẤM HOOK: model chọn đề xuất 1–3 phương án mỗi Short; MỘT lượt đọc nguội (model chỉ thấy câu mở) trả "nghe tiếp không, có hiểu
    ai – chuyện gì không, vì sao" + xếp hạng mù trộn 10 câu mở Short THẮNG thật của kênh đối thủ (`data/shorts_hooks.json`, phụ đề
    tự động của Short ≥ 2,5× trung vị kênh) — như cách chấm tiêu đề. Mỗi Short lấy phương án đạt (code + không chùng + câu mở đủ
    hiểu) có câu mở xếp hạng cao nhất; đủ số Short đạt thì bỏ Short trượt, không lấp chỗ. Kiểm người chấm trên Số 1: câu mở Short
    52 % xếp 3/17, hai Short 22–24 % xếp 11 và 16 (`stories/001…/shorts/hook_calib.json`).
  - Tiêu đề / bìa / trần 179 s / khúc liền không đổi.
- Độ dài: tối đa 179 s (tính cả lặng đầu/cuối; chủ kênh 05/12/2026), đủ trọn một tình huống (mở – đẩy căng – treo). Quá 179 s thì tăng tốc đều cả Short giữ cao độ (atempo) tới
  ×1,3; vẫn quá = lỗi (cắt sớm hơn).
- Điểm cắt: kết ở cuối một câu trọn, ngay TRƯỚC kết quả; code kiểm câu lời giải là câu ngay sau điểm cắt và không có trong Short —
  lệch thì dời điểm cắt về ngay trước câu lời giải.
- Không đọc nguội CẢ Short để soát nội dung (chủ kênh 05/12/2026: Short là giọng gốc của video dài nên dư, dễ chặn oan) — đọc
  nguội chỉ cho câu mở (luật hook trên). Có Short không phương án nào đạt → chọn lại MỘT lần (câu mở khác / đoạn khác / điểm cắt
  khác); vẫn trượt → lấy bản tốt nhất + cảnh báo, không dừng. Tối đa 6 lượt model (`config/adapt.yaml → budget.shorts` 8).
- Kiểm kiểu lint (`shorts_plan.lint_plan`, lúc chọn và trong `titi qa`): ≥ 2 Short, không Short nào bắt đầu trước câu truyện đầu
  tiên hay chồng Short trước, liền (không thiếu câu giữa), lời giải ngay sau, ≤ 179 s; hai Short không chung trang tô.
- **Tiêu đề / nhãn trên Short** (chủ kênh 02/12/2026): tên truyện hiện TRỌN (không cắt "…"), **viết thường kiểu câu** — chỉ viết
  hoa chữ đầu câu (đầu tiêu đề, sau . ! ? kết câu, chữ đầu trong ngoặc kép) và tên riêng theo bảng Việt hóa (người, công ty, địa
  danh, tổ chức, "Ti Ti Audio"); xuống dòng **theo đúng luật ngắt dòng của thumbnail** (docs/THUMB.md §2): chỉ ngắt ở ranh giới cụm
  nghĩa (cụm thumbnail đã cắt cho chính câu móc đó, `upload/ab/*/spec.json`; không có thì cắt theo `compounds`), ưu tiên ranh giới
  mệnh đề (sau , : ; . ! ?), không ngắt giữa ngoặc kép, không dòng một chữ; không vì chữ to hơn mà bỏ ranh giới mệnh đề. Chữ không
  bao giờ chạm khung con dấu "Số N"/"Bài tập" (dòng ngang khung chỉ rộng tới mép trái khung). Code: `shorts.short_label`,
  `textnorm.sentence_case`, `art.text.splits2`.
- Hình: 9:16, tranh tô màu như video dài. KHÔNG phụ đề, KHÔNG chữ móc. MỖI Short có TRANG TÔ RIÊNG (chọn qua sổ chống trùng, không
  dùng chung giữa các Short, không lấy trang của video dài), số trang theo thời lượng đúng luật video dài.
- **Bìa Short** (chủ kênh 03/12/2026): mỗi Short một ảnh bìa 9:16 CÙNG MẪU thumbnail video dài (giấy trơn + mép xé + linh vật, nhãn
  "Ti Ti Audio · Số N"; KHÔNG nhãn "PHẦN k" — mỗi Short là một video độc lập, người xem muốn nghe ngọn ngành phải tự tìm
  video dài), chữ = tiêu đề của chính Short đó (in hoa, cụm đỏ, ngắt dòng theo luật thumbnail, ưu tiên
  ranh giới mệnh đề). Bìa đè lên `shorts.cover_frames` (5) khung ĐẦU của Short — không chèn thêm, không lệch tiếng; từ khung 6 giữ
  nguyên hình. Mục đích: TikTok / YouTube Shorts lấy khung đầu làm ảnh bìa → bìa phải đặc sắc, gây tò mò, kích thích bấm.
  **Vùng an toàn bìa Short** (chủ kênh 06/12/2026): lưới Shorts trang kênh / kệ Shorts cắt khung 9:16 còn ~2:3 (mất ~150 px mỗi đầu
  ở 1080×1920) → chữ + nhãn không lên trên y 200 (`config/thumb.yaml → short_cover.safe_top`); thiếu chỗ thì co chữ / nới mép xé.
- **Kết ngang, không kêu gọi**; metadata.md nhắc gắn "Video liên quan" trỏ về video dài + bình luận ghim.
- Tiêu đề Shorts (khi đăng): `móc ≤ 30 ký tự | Ti Ti Audio Số N`, không từ bạo lực (code kiểm; từ 05/12/2026 không còn lượt model đối chiếu tiêu đề Short với kịch bản — đi cùng đọc nguội đã bỏ).
- Đăng TikTok bản sạch (không watermark chéo nền tảng).

## 8. Duyệt
- **DUYỆT 1** (5–10 phút, chỉ khi verdict G2 đạt đúng mã băm script): đọc `adapt/report.md` (dòng cần duyệt, tỉ lệ, phủ dòng, lỗi còn lại), bảng Việt hóa `adapt/localization.md`, `family.md`, nghe thử hook. Duyệt trong chat: chủ kênh gõ "duyệt 1 số N" → agent chạy `titi approve N 1 --chat "<nguyên văn>"` (hoặc terminal, gõ lại số truyện); agent không tự duyệt.
- **DUYỆT 2** (10–15 phút): theo `REVIEW.md` — 3 phút đầu, 3 điểm ngẫu nhiên, 2 phút cuối, các câu giọng bị gắn cờ, chọn gói A/B (tiêu đề + thumbnail), xem Shorts.

## 9. Đọc số (sau đăng)
| Hình biểu đồ giữ chân | Sửa ở |
|---|---|
| Mất > 20% trong 15 s đầu | hook / thumbnail |
| Tụt đều 1–2%/phút | mật độ re-hook, đường năng lượng |
| Hố ở 40–60% | cắt nhịp giữa, thêm vòng lặp |
| Vách đứng ở một phút | nghe lại đúng mốc (giọng lỗi / nhịp hỏng) |
| Gai nhô lên | nhân bản motif đó |

Ngưỡng: giữ ở giây 30 ≥ 70% ổn, ≥ 80% rất tốt. Shorts: xem/lướt ≥ 75% tốt, < 60% đổi đoạn mở.

## 10. Chống reup
| Lớp | Cách làm | Máy kiểm |
|---|---|---|
| Chữ "Ti Ti Audio" trôi | Trôi chậm suốt video theo đường cong mượt, ngẫu nhiên nhưng xác định theo id truyện (mỗi video một đường, render lại y hệt), 20–40 px/s, opacity 0,14–0,24, xoay ±3°, scale 0,95–1,05, blend soft-light; 2–3 lần hiện kèm "Số N" vài giây. Né thẻ nhân vật/thẻ mốc thời gian khi thẻ đang hiện; video ngang không xuống dưới y 980 (thanh tua YouTube); Shorts chỉ trong x 60–940, y 250–1440. Cấu hình `visual.watermark`. | qa (safe-zone) |
| Câu nhắc tên kênh bằng giọng | 1 câu ≤ 5 s giữa video (sau phút 8, gần AD_BREAK đầu), vd "Bạn đang nghe Ti Ti Audio." + câu nhãn cuối truyện | lint |

**Sao lưu** (bằng chứng chỉ có giá trị khi còn file gốc khớp băm):
- Sau DUYỆT 2 mỗi truyện, chép nguyên thư mục `stories/<id>/` ra **ổ ngoài** và **một nơi cloud** (Google Drive / OneDrive). Ví dụ:
  `robocopy "D:\TI TI AUDIO\titi-audio\stories" "E:\TiTiAudio-backup\stories" /E /XO` (chỉ chép file mới/đổi).
- Giữ cả file dự án gốc: `script.txt`, `voice/lines/*.wav`, `upload/thumbnail_*.png` — reup không có các file này.

**Khi bị reup**:
- **YouTube**: YouTube Studio → **Bản quyền** (Copyright) → **Yêu cầu gỡ bỏ mới** (New removal request) → dán link video vi phạm,
  chọn video gốc của kênh, mốc thời gian trùng, cam kết. Đính kèm/nhắc bằng chứng nếu được hỏi (file dự án gốc ở trên).
- **Copyright Match**: khi kênh vào YPP, YouTube Studio → Bản quyền → tab **Kết quả trùng khớp** tự quét các bản đăng lại video
  dài của kênh; bật và xử lý (liên hệ / yêu cầu gỡ / lưu trữ) từ đó.
- **TikTok**: báo cáo vi phạm bản quyền qua biểu mẫu Intellectual Property của TikTok (Copyright infringement report), kèm link
  video gốc trên kênh và link vi phạm; bằng chứng như trên.
- Chữ trôi + câu nhắc tên kênh giúp chứng minh nguồn gốc nhanh và làm bản reup khó cắt sạch.

## 11. Chính sách kiếm tiền (YouTube)
Nguồn chính thức đã đọc ngày 02/12/2026: "Chính sách kiếm tiền trên kênh YouTube" —
https://support.google.com/youtube/answer/1311392?hl=vi (bản tiếng Anh `?hl=en`). Các mốc cập nhật ghi trên trang: 15/7/2025 (đổi
tên "repetitious content" thành "inauthentic content"), 10/3/2025, 3/3/2022. Trích ngắn bản tiếng Anh; diễn giải tiếng Việt kèm theo.

| Chính sách | Trang nói | Kênh làm gì | Máy kiểm |
|---|---|---|---|
| **Nội dung được sử dụng lại** (reused content) | "we allow reused content if viewers can tell that there's a meaningful difference between the original video" — áp dụng cả khi có phép của tác giả gốc. Không được kiếm tiền: "Content that exclusively features readings of other materials you did not originally create" | Không đọc lại nguyên văn bản dịch: chuyển thể hai bước — bản dịch chuẩn KHÔNG đọc thành audio, kịch bản là bản viết lại bằng lời kể của kênh (Việt hóa tên, tiền, luật, bối cảnh) + lời bình riêng cuối mỗi tập | G2 `chép_bản_dịch` (tỉ lệ câu gần như chép ≤ `two_step.copy_max_share`), lời bình (docs/ADAPT.md) |
| **Nội dung không chân thực** (inauthentic, trước là repetitious) | Phải "Not be mass-produced, generic, repetitive, or manipulative"; vi phạm: nội dung "made with a template", "AI-generated content made with generic or unoriginal templates giving the impression of mass production" | Mỗi truyện một bảng Việt hóa, gói thể loại, lời bình riêng (dán được cho truyện khác → loại); tiêu đề không lặp khuôn của các video gần nhất (docs/TITLE.md) | lời bình: code (tên nhân vật) + model rẻ "dán được cho truyện khác không"; tiêu đề: `title.write.own_recent` |
| **AI / giọng tổng hợp** | Trang không có luật riêng cho giọng AI hay đọc bằng máy. Vi phạm: "Image slideshows, templated storylines, or scrolling text with minimal or no narrative, commentary, or educational value"; được phép khi sản phẩm có giá trị sáng tạo riêng | Có lời kể riêng + lời bình; mô tả video ghi "Giọng đọc AI (VieNeu-TTS)" (§3) | — |
| **Nhân vật AI về chủ đề nhạy cảm** | Không được kiếm tiền: "AI personas giving legal advice or interpreting laws" | Lời bình KHÔNG nhắc điều luật (chủ kênh 02/12/2026, bỏ `config/laws.yaml`), chỉ nói về nhân vật và câu chuyện | code: câu khớp `comment.law_markers` → bỏ; G2 `lời_bình_luật` |
| **Biến đổi đáng kể** | Ví dụ được phép: phê bình, bình luận bằng giọng, "Edited footage from other creators where you add a storyline and commentary", "A scene from a movie where you've rewritten the dialog and changed the voiceover" | Viết lại thoại + lời kể bằng giọng của kênh, thêm lời bình; giữ gói bằng chứng quy trình (bản dịch chuẩn → bản viết lại → lời bình, `stories/<id>/proof/`, ngoài git) để trình khi bị xét lại | QA đạt → `titi/proof.py` (không chặn luồng) |

**Đọc lại 07/12/2026** (cập nhật 16/07/2026, theo bài tổng hợp): "inauthentic content" tách 3 loại không kiếm tiền — nội dung chung
chung / lặp lại (khuôn, "characters put in the same situation over and over again with the same outcome"), nội dung gây khó chịu /
thao túng cảm xúc không có phần giải quyết, nhân vật AI làm chuyên gia về sức khỏe / tài chính / pháp luật. Người duyệt xét CẢ KÊNH.
Kết luận chủ kênh: chuyển thể hai bước vẫn là đọc lại truyện người khác → bỏ, chuyển sang sáng tác từ cốt (docs/SANGTAC.md).
"70% chất riêng" lan truyền trong cộng đồng KHÔNG có trong chính sách.

Chưa đọc: blog.youtube, youtube.com/howyoutubeworks, trang khai báo nội dung chỉnh sửa / tổng hợp (là luật công bố, không phải
chính sách kiếm tiền). Trang chính sách đổi → đọc lại, cập nhật bảng này và ngày đọc.
