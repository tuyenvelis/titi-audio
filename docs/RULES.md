# Bộ luật Ti Ti Audio

Luật đã chốt qua trao đổi. Cột **Máy kiểm** cho biết luật nào được kiểm tự động (lint = trước DUYỆT 1, qa = trước DUYỆT 2).
Số ngưỡng nằm ở `config/pipeline.yaml` mục `rules`, đổi ở đó chứ không sửa code.

## 1. Ngách và kênh
- Kênh chính: hào môn, đại gia, dòng tộc, gia đình quyền quý, công sở, hiện đại Việt Nam. Kênh 2 (cổ trang Việt) để dành.
- Nguồn: truyện trên Bilibili, chuyển thể lại cho người Việt. Giữ mạch kể; đổi bối cảnh, tên, chi tiết, lời thoại; thêm ít nhất 1 twist mới.

## 2. Kịch bản
| Luật | Máy kiểm |
|---|---|
| Khung 5 dòng → 20 dòng → nhịp; mỗi nhịp phục vụ một dòng | R3 (LLM) |
| Nhịp nối bằng "nhưng"/"vì vậy", không "rồi thì" | R3 |
| Hook 3 bước trong 40 giây đầu; không chào hỏi, không intro kênh | lint (lời chào) + R3 |
| Tối đa 2 vòng lặp mở cùng lúc (không tính L0); mỗi vòng đóng trong 5 phút; L0 mở ở hook, đóng ở cuối | lint |
| Re-hook không cách nhau quá 3 phút | lint |
| Một mức năng lượng không kéo quá 4 phút | lint |
| Thoại 40–60%; lời dẫn liền không quá 90 giây | lint |
| Câu dẫn ≤ 35 âm tiết, câu thoại ≤ 25 âm tiết; số viết bằng chữ | lint |
| Không dùng sáo ngữ trong `config/banned_phrases.txt` | lint |
| Tối đa 2 nam + 2 nữ thoại nhiều | R1 |
| Việt hóa 100% (tên theo thế hệ, bối cảnh, tiền, phong tục, xưng hô) | R3 |
| Kết: gọi lại hook → đóng L0 → bài học ≤ 3 câu → câu hỏi bình luận → "Đây là Ti Ti Audio, truyện số N." | lint (câu nhãn) + R3 |
| SFX tối đa ~1 cái / 20–30 s, không minh họa từng chữ | lint (≥ 15 s) |
| AD_BREAK ở điểm chuyển cảnh, cách nhau ≥ 6 phút | lint |
| Bible: mỗi nhân vật có `appearance`, mỗi cảnh dùng có `look` (tiếng Anh, đủ cụ thể để vẽ nhất quán), Việt Nam hiện đại (không từ cấm `config/vn_guard.yaml`) | R1 (kiểm schema) |
| Bible liệt kê MỌI nhân vật có thoại hoặc xuất hiện trong SHOT (vai phụ: appearance ngắn); nhân vật ở tuổi khác có biến thể tuổi (`variant_of`) | R1 + lint (nhân vật lạ = lỗi chặn) |
| Mỗi phần có `target_min`, tổng = mục tiêu; R2 viết trong ±15% ngân sách âm tiết của phần; vượt mục tiêu > 20% → tự rút gọn nhịp dài nhất (giữ hook, cú lật, kết) trước R3 | R1/R2 + lint (thời lượng lệch > 20% = lỗi chặn) |
| Cây gia phả `bible.family` (persons, parents, marriages, vùng, cách gọi bố mẹ, góc nhìn kể): LLM chỉ khai cây, **code tính quan hệ + danh xưng** (`titi/kinship.py`, `config/kinship.yaml`); `titi kinship N` → `family.md` xem ở DUYỆT 1 | R1 (kiểm schema) |
| Cây đúng: mỗi người 1 bố 1 mẹ, không vòng tổ tiên, vợ giữ họ khai sinh, con theo họ bố, bố mẹ hơn con ≥ 16, ông bà hơn cháu ≥ 36, vợ chồng chênh > 15 phải có lý do, thứ nhất quán, không vừa nội vừa ngoại, không ai ngoài cây | R1 + lint (lỗi chặn, `rules.kinship`) |
| Danh xưng đúng bảng xưng hô (cậu ≠ chú, mợ ≠ thiếm, dì ≠ cô, bác/chú theo tuổi so với bố); câu có danh xưng không kèm tên phải ghi người nghe `[NỮ:Lan\|khóc @bà_Hồng]`; lời dẫn ngôi thứ ba không dùng danh xưng trần | lint (lỗi chặn) + R3 |
| Anh chị em ruột phải rõ ai lớn hơn (tuổi khác nhau, hoặc cùng tuổi thì khai `thu` cho cả nhà) để xưng anh/chị/em đúng | R1 + lint (lỗi chặn) |
| Vòng sửa (tối đa 3) xử lý mọi lỗi chặn của lint: sửa tất định trước (`titi/autofix.py`), chỉ gọi LLM cho phần còn lại, kèm lỗi chính xác + vòng lặp + tag bắt buộc + bảng xưng hô của nhịp; bản viết lại làm TĂNG lỗi chặn thì bỏ; còn lỗi chặn → dừng ở DUYỆT 1, `titi approve N 1` / `titi run` không cho đi tiếp | remake + cli |
| SHOT góc "cận" ≤ 35% tổng SHOT (`rules.max_closeup_ratio`); xen toàn cảnh, đồ vật, bàn tay, bóng lưng; thừa → tự đổi cận ít tín hiệu cảm xúc sang trung | lint (lỗi chặn) + autofix |
| `[SHOT: góc \| nhân vật \| mô tả \| đồ vật]`: mỗi BEAT ≥ 1; thêm khi nhân vật mới, cú lật, đồ vật then chốt, đỉnh cảm xúc, đổi địa điểm/thời gian; ≤ 90 s không SHOT; hai SHOT ≥ 8 s | lint |
| SHOT nhất quán: người được tả phải nằm trong cột nhân vật, cột "-" thì không tả người; tả trẻ em phải gắn biến thể tuổi | lint (lỗi chặn) |
| SHOT / look / appearance không có chi tiết Trung/Nhật/cổ trang (`vn_guard.yaml → banned`); chi tiết dễ ra ảnh u ám (`warn`), bàn thờ thiếu ảnh thờ | lint (lỗi / cảnh báo) |
| 3–5 đoạn Shorts, 10–18 s hoặc 40–62 s | lint |

Cú pháp tag: `prompts/r2_write.md`.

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
- **Không nhạc nền.** Chỉ SFX + âm thanh môi trường (ENV).
- ENV chạy suốt cảnh, mức theo năng lượng (CAO −19 … TRẦM −24 dB so với giọng), crossfade 1,5 s khi đổi cảnh, tắt hẳn trong `[IM_LẶNG]`.
- SFX ở khoảng nghỉ, không đè câu thoại; mức theo nhóm (impact > accent > transition > ui).
- Mỗi mã có 3–5 biến thể; trong một truyện xoay vòng không lặp; ENV mở đầu không trùng truyện trước. *(máy: qa)*
- Master −14 LUFS, đỉnh ≤ −1 dBTP; không có khoảng lặng ≥ 3 s ngoài ý muốn. *(máy: qa)*
- Nguồn âm: Freesound CC0, Pixabay, Sonniss GDC, gói đã mua (repo private). Cấm CC BY-NC, BBC SFX, âm trích phim/game.

## 5. Hình
- **Hình đi theo câu chuyện**: mỗi truyện có bộ hình riêng sinh từ `[SHOT]` của kịch bản (`titi shots`, sau DUYỆT 1), đổi hình
  đúng tại diễn biến, không cắt theo đồng hồ. **Không ảnh nào dùng lại giữa các truyện.** Ảnh là chất liệu, motion graphics
  là cách trình bày.
- Chất liệu duy nhất: chân thật điện ảnh (`characters.yaml → style_prompt`); SHOT có người → Z-Image Turbo, SHOT không
  người → RealVisXL Lightning (+ IP-Adapter 0,5 khi có người); tuổi ghi rõ trong prompt, Claude tự duyệt tuổi (±8) và
  "cùng một người" (≥ 6/10), không đạt → sinh lại (docs/VISUAL.md). **Không chữ trong ảnh
  sinh**, **không phụ đề** (cả video dài lẫn Shorts).
- **Việt Nam hiện đại tận gốc**: mô tả nguồn sạch (lint), mỏ neo Việt Nam theo cảnh (`scenes.yaml → vn_anchors`), negative chung
  (`vn_guard.yaml`, CFG 1,5), tự duyệt từng ảnh bằng `claude -p` (Read): dính Trung/Nhật/cổ trang, chữ, vẻ kinh dị/vết, biến dạng,
  lệch mô tả → sinh lại tối đa 2 lần, còn lỗi thì gắn cờ DUYỆT 2 (`visual/shots/review.json`). *(máy)*
- Nhân vật nhất quán trong truyện: chân dung gốc mỗi nhân vật (seed cố định) + IP-Adapter giữ khuôn mặt; trang phục, vóc dáng
  theo `appearance` trong bible.
- Hai SHOT cùng địa điểm: hòa tan ~1 s; đổi SCENE: dip-to-black 0,45 s. Trong một SHOT camera luôn trôi chậm (đẩy/lia theo năng
  lượng); nhấn camera ở re-hook và sau `[NGẮT]`. Shorts: bản 9:16 của các SHOT trong đoạn, camera đổi mỗi ~3 s.
- Không intro logo đầu video. Thẻ nhân vật (chân dung gốc + tên + vai) khi nhân vật nói lần đầu; thẻ mốc thời gian khi lời dẫn
  mở bằng "… năm sau/trước"; màu theo năng lượng; mưa/bụi theo SCENE.
- Thumbnail: sinh từ SHOT cao trào của chính truyện (khung rộng, chừa chỗ chữ), 3 phương án chữ.
- Thư viện nền `assets/visual` chỉ là dự phòng khi ComfyUI lỗi.
- Không đoạn hình đứng yên ≥ 30 s. *(máy: qa)*

## 6. Tiêu đề, mô tả, tag
- Tiêu đề ≤ 100 ký tự, phần móc trong 45 ký tự đầu (từ khóa search intent: full, trọn bộ, đêm khuya, mẹ chồng độc ác,
  con dâu phản công, giả nghèo, sủng vợ, gia đấu, thế gia, nghìn tỷ, báo thù, nhân quả), kết thúc bằng `| Ti Ti Audio Số N`;
  viết hoa chữ đầu mỗi từ, không viết hoa toàn bộ. 4 phương án, ≥ 2 kể ngôi thứ nhất xung đột → phản đòn. *(máy)*
- N là số duy nhất trong `data/registry.json`, không bao giờ dùng lại; Shorts mang cùng số với video gốc.
- Chữ thumbnail không trùng chữ tiêu đề. *(máy: cảnh báo)*
- Mô tả: dòng 1 = móc tiêu đề + từ khóa chính (không lặp nguyên văn tiêu đề), 2–3 câu tóm tắt cho người đọc, không lộ twist,
  không câu hướng dẫn kiểu "tìm số truyện"/"kênh này sẽ…"; chương (0:00, ≥ 3, cách ≥ 10 s); "Truyện hư cấu, nhân vật và tình
  tiết không có thật. Lồng tiếng và hình ảnh được tạo bằng AI."; hashtag #TiTiAudio #TruyenAudio đứng đầu + 1–3 theo motif (không dấu, viết hoa chữ đầu). *(máy)*
- Tag: biến thể nhãn số (`ti ti audio số 20`, `ti ti audio so 20`, `titi audio so 20`…) + từ khóa search intent + motif của truyện.
- Tải `captions.srt` làm phụ đề (không đốt vào hình).
- **Khai báo nội dung tổng hợp — bắt buộc:** hình chân thật + giọng AI → YouTube Studio → "Nội dung đã thay đổi hoặc tổng
  hợp" → **Có**. Bật mặc định (`channel.synthetic_disclosure`): metadata mang cờ, REVIEW.md có mục kiểm, `titi qa` cảnh báo
  khi metadata thiếu cờ hoặc mô tả thiếu dòng "được tạo bằng AI". *(máy nhắc, người bật)*
- Dán mốc quảng cáo giữa video từ `upload/ad_breaks.txt`.

## 7. Shorts / TikTok
- Cắt từ `[SHORT_START/END]`, 9:16, không phụ đề, **kết ngang, không kêu gọi** (điều hướng bằng bình luận ghim).
- Tiêu đề Shorts: `móc ≤ 30 ký tự | Ti Ti Audio Số N`.
- Đăng TikTok bản sạch (không watermark chéo nền tảng).

## 8. Duyệt
- **DUYỆT 1** (5–10 phút): hook, Việt hóa, twist mới, nhân vật, tag đúng (máy đã kiểm cú pháp).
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
- Giữ cả file dự án gốc: `script.txt`, `voice/lines/*.wav`, `visual/shots/*.png` — reup không có các file này.

**Khi bị reup**:
- **YouTube**: YouTube Studio → **Bản quyền** (Copyright) → **Yêu cầu gỡ bỏ mới** (New removal request) → dán link video vi phạm,
  chọn video gốc của kênh, mốc thời gian trùng, cam kết. Đính kèm/nhắc bằng chứng nếu được hỏi (proof/manifest.json, SHA256SUMS).
- **Copyright Match**: khi kênh vào YPP, YouTube Studio → Bản quyền → tab **Kết quả trùng khớp** tự quét các bản đăng lại video
  dài của kênh; bật và xử lý (liên hệ / yêu cầu gỡ / lưu trữ) từ đó.
- **TikTok**: báo cáo vi phạm bản quyền qua biểu mẫu Intellectual Property của TikTok (Copyright infringement report), kèm link
  video gốc trên kênh và link vi phạm; bằng chứng như trên.
- Chữ trôi + câu nhắc tên kênh giúp chứng minh nguồn gốc nhanh và làm bản reup khó cắt sạch.
