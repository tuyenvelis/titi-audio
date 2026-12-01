# Bộ luật Ti Ti Audio

Luật đã chốt qua trao đổi. Cột **Máy kiểm** cho biết luật nào được kiểm tự động (lint = trước DUYỆT 1, qa = trước DUYỆT 2).
Số ngưỡng nằm ở `config/pipeline.yaml` mục `rules`, đổi ở đó chứ không sửa code.

## 1. Ngách và kênh
- Kênh chính: hào môn, đại gia, dòng tộc, gia đình quyền quý, công sở, hiện đại Việt Nam. Kênh 2 (cổ trang Việt) để dành.
- Nguồn: truyện trên Bilibili, DỊCH CHUYỂN THỂ cho người Việt: đủ nội dung nguồn, đổi bối cảnh/tên/tiền/luật cho đúng Việt Nam, rồi nâng kịch tính (không thêm sự kiện).

## 2. Kịch bản = DỊCH CHUYỂN THỂ (`titi/adapt`, docs/ADAPT.md)
Kịch bản Việt = bản dịch ĐỦ nội dung nguồn, đổi bối cảnh đúng người Việt / văn hóa Việt / luật Việt, rồi nâng kịch tính.
**Cấm** tóm tắt, bỏ mắt xích, bịa sự kiện/nhân vật để lấp chỗ. Độ dài đi theo nguồn (vượt `localize.max_minutes` → tách tập).
LLM đề xuất, code quyết; pass/fail do cổng G0/G1/G2 (`adapt/verdict.json`, gắn mã băm). Ngưỡng ở `config/adapt.yaml`.

| Luật | Máy kiểm |
|---|---|
| Làm sạch nguồn gỡ băng: mọi dòng gốc được dùng, chữ dựng lại = chữ gốc trừ chỗ sửa đã khai; đổi con số không khai = lỗi; tên biến thể gom thành thực thể; chỗ không chắc → "cần xác nhận" | G0 (code kiểm từng khúc) |
| Bảng Việt hóa quyết một lần: tên người do code bốc (`config/names.yaml`, không tên AI hay dùng, không họ phiên âm Trung, không tên đã dùng), tên công ty kiểu Việt, địa danh trong danh sách; giữ giới tính/vai/quan hệ/đồ vật/thứ tự/cơ chế bằng chứng; mọi lệch → "cần duyệt" | G0 (`plan_gate`) |
| Tiền theo SỨC MUA (`vn_context.yaml → money.factor_vnd_per_cny`), không theo tỷ giá; giữ tương quan giữa các khoản; mỗi số nguồn → một số Việt cố định; kịch bản chỉ được nói số trong bảng | G0 + G1/G2 (lỗi chặn `tiền`) |
| Luật/thủ tục Việt: mỗi cơ chế tra `config/vn_context.yaml` (đã kiểm web, có nguồn + ngày); cơ chế không tương đương → cơ chế Việt đầy đủ + mọi câu bị ảnh hưởng → cần duyệt; không viết điều `must_not` | G0 + G2 mềm (`thủ_tục_vn`) |
| Dịch theo cảnh (1–3 cảnh/lượt): mọi câu nguồn được phủ (⟦n⟧), chỉ "gộp vì lặp ý" có lý do; tỉ lệ âm tiết Việt / ký tự Hán 0,9–1,8 | G1 (lỗi chặn `phủ_dòng`, `tỉ_lệ`) |
| Không chữ Hán, không dấu vết TQ (`vn_guard.yaml → cn_traces`), không tên viết hoa ngoài bảng, từ Latin phải có cách đọc (lexicon), số viết bằng chữ | G1 + G2 (lỗi chặn) |
| Trung thành: không thiếu ý, sai ý, thêm ý ngoài bảng, sai người nói (LLM rẻ, trích nguyên văn) | G1 (S1/S2 chặn) |
| Sổ trạng thái (tiền, đồ vật chuyển tay, ai biết gì, nhảy thời gian) phải khớp bản đồ nguồn; bản nâng phải TRÙNG sổ bản trung thành | G1 + nâng (quyết toán) |
| Nâng kịch tính: ĐƯỢC mở đầu bằng khoảnh khắc căng nhất của chính truyện, câu móc, vòng lặp, câu treo, gọt lặp lời, thoại sắc, phản ứng nhỏ; CẤM đổi/thêm sự kiện, bằng chứng, nhân vật, con số, thứ tự nhân quả; không hay hơn rõ rệt (chấm cặp, model khác) → giữ bản trung thành | nâng (code + chấm cặp) |
| Không kết bằng khẩu hiệu/bài học (`adapt.yaml → ending.slogan_patterns`); kết bằng hành động/hình ảnh cụ thể → một câu hỏi bình luận → câu nhãn "Đây là Ti Ti Audio, truyện số N." | G2 (lỗi chặn `kết_khẩu_hiệu`) + lint |
| "Kiếp trước" chỉ ở cảnh mà nguồn nói chuyện kiếp trước; người lên tiếng phải có mặt/nói trong cảnh nguồn; không biết bí mật trước mốc biết trong nguồn; không thời gian nhập nhằng ("đêm này"), không khoảng thời gian mâu thuẫn | G2 cứng (`mốc_thời_gian`, `có_mặt`, `biết_sớm`, `thời_gian`) |
| Nhân quả, động cơ, thủ tục VN, dấu vết TQ, nghe hiểu, vòng lặp, giọng AI — mỗi loại một lượt kiểm chỉ đọc | G2 mềm (S1/S2 chặn) |
| Sửa: chỉ cảnh có lỗi, tối đa 3 vòng; 2 vòng S1/S2 không giảm → dừng "lỗi nằm ở bảng Việt hóa". Agent viết không tự kết luận "đã soát đạt" | G2 |
| Hook: không chào hỏi, không intro kênh trong 40 giây đầu | lint |
| Tối đa 2 vòng lặp mở cùng lúc (không tính L0); vòng đóng trong ~5 phút; L0 mở ở đoạn mở đầu, đóng ở cuối | lint |
| Re-hook ≤ 3 phút; một mức năng lượng ≤ 4 phút; thoại 40–60%; câu dẫn ≤ 35 âm tiết, thoại ≤ 25 | lint (cảnh báo) |
| Không [ENV]; [SFX] chỉ mã trong `config/sfx_whitelist.yaml`, câu liền trước/sau kể đúng việc đó; thưa | lint (lỗi chặn) |
| Lần ĐẦU nhân vật được nhắc tên hoặc lên tiếng: lời dẫn ở câu đó/câu trước nói tên + vai (`role_short`); người kể tự giới thiệu | lint (lỗi chặn `giới_thiệu`) |
| Cây gia phả (bảng Việt hóa → `bible.family`): code tính quan hệ + danh xưng (`titi/kinship.py`, `config/kinship.yaml`); cây đúng (một bố một mẹ, không vòng, họ khai sinh, tuổi bố mẹ ≥ con + 16…); danh xưng đúng bảng; câu có danh xưng không kèm tên ghi `@người_nghe` | G0 + lint (lỗi chặn) |
| Xưng hô ngoài gia đình: mỗi cặp có thoại MỘT cách (bảng Việt hóa → `family.ties` + `a_goi_b/a_xung`), theo tuổi + quan hệ | lint (lỗi chặn `xưng_hô`) |
| Câu nhắc tên kênh 1 lần giữa video (sau phút 8, gần AD_BREAK đầu, ≤ 5 s) — code chèn | lint |
| AD_BREAK ở ranh giới cảnh, cách nhau ≥ 6 phút — code chèn | lint |
| 3–5 đoạn Shorts, 10–18 s hoặc 40–62 s | lint |
| Giọng dẫn theo giới người kể ngôi thứ nhất (`localization.json → narrator.gender`) | voice |

Cú pháp tag: `prompts/adapt_translate.md` (bản trung thành) và `prompts/adapt_dramatize.md` (bản nâng); parser `titi/script.py`.

## 3. Giọng
- VieNeu-TTS v3 Turbo chạy trên máy. Một giọng dẫn + giọng nhân vật theo slot (NỮ/NAM × trẻ/trung niên/già).
- Mặc định dùng **giọng preset của VieNeu** (Apache-2.0, được dùng thương mại) — không cần clip mẫu. Mỗi slot có 2 giọng:
  nhân vật thứ 2 cùng slot lấy giọng thứ 2; hết giọng thì đổi cao độ theo `pitch_variants`.
- Cảm xúc → cách đọc theo `voices.yaml → emotion_style`: tín hiệu `[thở dài]`/`[cười]` (thưa, ~1/2–1/3 câu), tốc độ
  (khóc/sợ chậm ~7%, giận nhanh ~5%), độ lớn (thì thầm nhỏ hơn ~7 dB). Clip mẫu theo cảm xúc là tùy chọn (`clips:`).
- Chỉ dùng giọng có quyền dùng; không clone giọng người nổi tiếng. Mô tả video ghi "Giọng đọc AI (VieNeu-TTS)".
- Từ điển phát âm `config/lexicon.yaml`; số/ngày/giờ/% tự đổi ra chữ.
- Kiểm tra từng câu bằng Whisper: sai > 12% ký tự thì đọc lại tối đa 3 lần, vẫn sai thì gắn cờ cho DUYỆT 2. *(máy)*

## 4. Âm thanh
- **Không nhạc nền, không âm nền (ENV).** Chỉ SFX tiếng động cụ thể đang xảy ra trong truyện, trong `config/sfx_whitelist.yaml`;
  boom/sting/whoosh/nhịp tim/xì xào bị bỏ. *(máy: timeline + mix; kịch bản: lint chặn `[ENV]` và mã ngoài danh sách, autofix xóa)*
- SFX ở khoảng nghỉ, nhỏ hơn giọng 12 dB (RMS 400 ms), lọc trầm 100 Hz, đỉnh ≤ −16 dBFS trước master; không ducking.
- Mỗi mã có 3–5 biến thể; trong một truyện xoay vòng không lặp. *(máy: qa)*
- Giọng: tốc độ chung ×1,10 (`voices.yaml → speed`), không đổi cao độ.
- Master −14 LUFS, đỉnh ≤ −1 dBTP; không có khoảng lặng ≥ 3 s ngoài ý muốn. *(máy: qa)*
- Nguồn âm: Freesound CC0, Pixabay, Sonniss GDC, gói đã mua (repo private). Cấm CC BY-NC, BBC SFX, âm trích phim/game.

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
  **Không phụ đề** (cả video dài lẫn Shorts). Shorts: cùng sổ, tua nhanh tô trọn trang trong đúng thời lượng Short.
- Không intro logo đầu video. Không đoạn hình đứng yên ≥ 30 s; độ dài hình = mix.wav *(máy: qa)*.
- **Thumbnail** (`titi thumb`): ảnh Z-Image Turbo Q5 từ `thumbnail_scene` của R3 (khoảnh khắc cao trào) + tuổi/ngoại hình ngắn của
  nhân vật được nhắc + mỏ neo Việt Nam của cảnh cao trào (`scenes.yaml → vn_anchors`) + negative chống Trung/Nhật/cổ trang/kinh dị
  (`vn_guard.yaml`); Z-Image lỗi → RealVisXL dự phòng; xong thì `/free`. 3 phương án chữ, chủ kênh chọn ở DUYỆT 2 — **không** tự duyệt
  ảnh bằng LLM. ComfyUI không chạy → nền trơn.

## 6. Tiêu đề, mô tả, tag
- Tiêu đề ≤ 100 ký tự, câu móc theo khuôn câu tiêu đề thắng (config/title_patterns.md), qua phép thử đọc là hiểu (docs/THUMB.md §2) (từ khóa search intent: full, trọn bộ, đêm khuya, mẹ chồng độc ác,
  con dâu phản công, giả nghèo, sủng vợ, gia đấu, thế gia, nghìn tỷ, báo thù, nhân quả), kết thúc bằng `| Ti Ti Audio Số N`;
  viết hoa chữ đầu mỗi từ, không viết hoa toàn bộ. 4 phương án, ≥ 2 kể ngôi thứ nhất xung đột → phản đòn. *(máy)*
- N là số duy nhất trong `data/registry.json`, không bao giờ dùng lại; Shorts mang cùng số với video gốc.
- Chữ thumbnail không trùng chữ tiêu đề. *(máy: cảnh báo)*
- Mô tả: dòng 1 = móc tiêu đề + từ khóa chính (không lặp nguyên văn tiêu đề), 2–3 câu tóm tắt cho người đọc, không lộ twist,
  không câu hướng dẫn kiểu "tìm số truyện"/"kênh này sẽ…"; chương (0:00, ≥ 3, cách ≥ 10 s); "Truyện hư cấu, nhân vật và tình
  tiết không có thật. Giọng đọc được tạo bằng AI."; hashtag #TiTiAudio #TruyenAudio đứng đầu + 1–3 theo motif (không dấu, viết hoa chữ đầu). *(máy)*
- Tag: biến thể nhãn số (`ti ti audio số 20`, `ti ti audio so 20`, `titi audio so 20`…) + từ khóa search intent + motif của truyện.
- Tải `captions.srt` làm phụ đề (không đốt vào hình).
- **Câu hỏi "Nội dung đã thay đổi hoặc tổng hợp"** của YouTube Studio khi đăng: trả lời đúng thực tế — giọng đọc là giọng AI;
  hình là tranh minh họa do code vẽ (không chân thật, không người/cảnh thật). REVIEW.md và metadata.md có mục nhắc. *(máy nhắc, người chọn)*
- Dán mốc quảng cáo giữa video từ `upload/ad_breaks.txt`.

## 7. Shorts / TikTok
- Cắt từ `[SHORT_START/END]`, 9:16, không phụ đề, **kết ngang, không kêu gọi** (điều hướng bằng bình luận ghim).
- Tiêu đề Shorts: `móc ≤ 30 ký tự | Ti Ti Audio Số N`.
- Đăng TikTok bản sạch (không watermark chéo nền tảng).

## 8. Duyệt
- **DUYỆT 1** (5–10 phút, chỉ khi verdict G2 đạt đúng mã băm script): đọc `remake/report.md` (dòng cần duyệt, tỉ lệ, phủ dòng, lỗi còn lại), bảng Việt hóa `adapt/localization.md`, `family.md`, nghe thử hook. `titi approve` chỉ chạy trong terminal, gõ lại số truyện; agent không tự duyệt.
- **DUYỆT 2** (10–15 phút): theo `REVIEW.md` — 3 phút đầu, 3 điểm ngẫu nhiên, 2 phút cuối, các câu giọng bị gắn cờ, SFX, chọn tiêu đề/thumbnail, xem Shorts.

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
| Gói bằng chứng | Khi QA tổng đạt: `stories/<id>/proof/` = bible, kịch bản, timeline, `manifest.json` + `SHA256SUMS.txt` (băm SHA-256 + thời điểm tạo mọi file giọng/ảnh/video); commit git riêng thư mục proof (không commit video/ảnh nặng). Làm lại: `titi proof <id>` | máy |

**Sao lưu** (bằng chứng chỉ có giá trị khi còn file gốc khớp băm):
- Sau DUYỆT 2 mỗi truyện, chép nguyên thư mục `stories/<id>/` ra **ổ ngoài** và **một nơi cloud** (Google Drive / OneDrive). Ví dụ:
  `robocopy "D:\TI TI AUDIO\titi-audio\stories" "E:\TiTiAudio-backup\stories" /E /XO` (chỉ chép file mới/đổi).
- Đẩy repo git (có các commit proof) lên một remote riêng tư (GitHub private) để mốc thời gian commit nằm ngoài máy.
- Giữ cả file dự án gốc: `script.txt`, `voice/lines/*.wav`, `upload/thumbnail_*.png` — reup không có các file này.

**Khi bị reup**:
- **YouTube**: YouTube Studio → **Bản quyền** (Copyright) → **Yêu cầu gỡ bỏ mới** (New removal request) → dán link video vi phạm,
  chọn video gốc của kênh, mốc thời gian trùng, cam kết. Đính kèm/nhắc bằng chứng nếu được hỏi (proof/manifest.json, SHA256SUMS).
- **Copyright Match**: khi kênh vào YPP, YouTube Studio → Bản quyền → tab **Kết quả trùng khớp** tự quét các bản đăng lại video
  dài của kênh; bật và xử lý (liên hệ / yêu cầu gỡ / lưu trữ) từ đó.
- **TikTok**: báo cáo vi phạm bản quyền qua biểu mẫu Intellectual Property của TikTok (Copyright infringement report), kèm link
  video gốc trên kênh và link vi phạm; bằng chứng như trên.
- Chữ trôi + câu nhắc tên kênh giúp chứng minh nguồn gốc nhanh và làm bản reup khó cắt sạch.
