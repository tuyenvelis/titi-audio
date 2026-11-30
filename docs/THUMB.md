# Thumbnail — phân tích, luật thiết kế, pipeline (`titi thumb N`)

Code: `titi/thumb.py` · cấu hình: `config/thumb.yaml` · prompt concept: `prompts/thumb.md` · workflow: `config/comfy_workflow_zimage.json`
(dự phòng `config/comfy_workflow_realvis.json`). Video là tranh tô màu êm; **thumbnail là thứ kéo click** nên được phép kịch tính.

## 1. Vì sao bản cũ hỏng (đã soi `thumbnail_1..3` của full10)
| Lỗi | Gốc rễ |
|---|---|
| Ba phương án là **cùng một ảnh** (lật ngang) + 3 dòng chữ khác nhau | chỉ sinh 1 nền từ `thumbnail_scene` của R3 |
| 3 người đứng dàn hàng giữa phòng họp, mặt nhỏ, biểu cảm "chụp thẻ" | prompt là một đoạn tả cảnh dài, không có khung ép cỡ mặt/cảm xúc/bố cục |
| Chữ đè lên mặt/người đàn ông, không có vùng tối cho chữ | "negative space" chỉ là 1 cụm cuối prompt; CFG 1 bỏ qua negative; không dò mặt |
| Tờ giấy trên tay đầy chữ rác AI | cảnh mô tả "holding up a printed document" |
| Văn phòng chung chung, không kể được truyện | không chọn khoảnh khắc + vật chứng riêng của truyện |
| Chữ mảnh, cỡ 70–90 px, màu vàng nhạt không hộp → ở 168×94 gần như không đọc được | template HTML cũ, không đo đọc được |
| Chữ thumbnail lấy từ R3 ("MƯỜI HAI TỶ?") không gắn với hình | chữ và hình sinh độc lập |

## 2. Thumbnail CTR cao trong ngách truyện audio / drama Việt — 8 mẫu
(Tổng hợp từ hướng dẫn công khai của vidIQ/Buffer/Backlinko… và quan sát ngách truyện audio, phim ngắn Việt; số liệu các nguồn là
của nhà cung cấp công cụ, không phải nghiên cứu có đối chứng — dùng như kinh nghiệm, kiểm lại bằng CTR thật của kênh.)

1. **Một hoặc hai gương mặt TO, cảm xúc rõ.** vidIQ: ~69% video bứt phá có mặt người (80% ở nhóm vượt trội nhất). Mặt chiếm ≥ 1/3
   chiều cao khung; cảm xúc đọc được trong 1 giây: sốc, giận, lạnh lùng, khóc mà cứng cỏi. Mắt nhìn thẳng ống kính hoặc nhìn đối thủ.
2. **Xung đột trong một khung**: hai người đối mặt (một bên giận/hoảng, một bên bình thản) — người xem tự hỏi "chuyện gì vừa xảy ra".
   Đây là "ngôn ngữ" phim ngắn hào môn / mẹ chồng – nàng dâu mà khán giả ngách đã quen.
3. **Vật chứng gây tò mò** (curiosity object): đồng hồ vàng, nhẫn, phong bì, chìa khóa, điện thoại úp, ảnh cưới bị xé — một vật kể
   nửa câu chuyện. Không bao giờ là giấy/màn hình có chữ (AI vẽ chữ rác).
4. **2–5 chữ to, viết hoa, tương phản cao, KHÔNG lặp tiêu đề** — tiêu đề kể chuyện gì, thumbnail mở khoảng trống tò mò (lời thoại
   gắt, câu hỏi, con số, nửa sự thật). Các nguồn lệch nhau 3 vs 3–5 từ; quá 4–5 từ thì trên điện thoại không đọc nổi.
5. **Một cụm nhấn trên hộp màu** (vàng/đỏ/xanh ngọc) — mắt đi: mặt → cụm nhấn → phần còn lại. Chữ thường viền đen dày + bóng
   (chuẩn phổ biến của thumbnail CTR cao), tương phản ≥ 4,5:1 (WCAG AA).
6. **Bố cục 1/3**: người dồn một bên, bên kia là vùng tối/mờ/trống dành cho chữ. Chữ không bao giờ đè mặt; mép ngoài (YouTube có thể
   crop/zoom trên mobile) và góc dưới phải (nhãn thời lượng) để trống.
7. **Màu điện ảnh có chủ đích**: dải tối phía chữ, vignette, tương phản/bão hòa nhẹ; bảng màu theo cảm xúc: vàng (tiền, hào môn),
   đỏ (giận, phản bội), xanh ngọc (đêm, âm mưu), trắng (bệnh viện, nước mắt). Ít chi tiết nền, một tiêu điểm.
8. **Kiểm ở cỡ thật**: thumbnail hiện ~168×94 trên mobile (gợi ý ~120×90 khi tự kiểm) — chữ hoa phải cao ≥ ~9 px ở 168×94,
   mặt và cụm nhấn phải nhận ra được. Ba phương án nên khác nhau hẳn (khoảnh khắc/cảm xúc/bố cục) để chủ kênh có lựa chọn thật
   và để A/B "Thử nghiệm & so sánh" của YouTube có ý nghĩa.

Nguồn tham khảo: vidIQ — YouTube Thumbnail Design Tips 2026 (vidiq.com/blog/post/youtube-thumbnail-tips/), vidIQ — 5 tips
(vidiq.com/blog/post/youtube-thumbnails-5-expert-tips/), Buffer — Scroll-stopping thumbnails
(buffer.com/library/youtube-thumbnails/), Backlinko — YouTube thumbnail hub (backlinko.com/hub/youtube/thumbnail).

## 3. Luật thiết kế (máy làm / máy kiểm)
| Luật | Ở đâu |
|---|---|
| 3 concept khác nhau: đối đầu / cảm xúc / bí ẩn — mỗi concept một ảnh riêng | `prompts/thumb.md`, `make()` |
| 1–2 nhân vật có trong bible, tuổi đúng bible; tối đa 2 mặt | `validate_concepts` |
| Chữ 2–5 từ, ≤ 22 ký tự, VIẾT HOA, chung ≤ 1 từ với tiêu đề, không trùng giữa 3 phương án; cụm nhấn ≤ 10 ký tự nằm trong chữ | `validate_concepts` (sai → LLM gọi lại kèm lỗi) |
| Prompt ảnh theo khung: cận mặt, người ở một bên, bên kia tối/trống/mờ, Việt Nam hiện đại, ánh sáng điện ảnh, KHÔNG chữ/giấy in/màn hình | `config/thumb.yaml → prompt` |
| Xóa từ làm hỏng mặt trên Z-Image (veins, sweat, skin texture, pale, wrinkles…) khỏi mô tả LLM | `thumb.yaml → strip_en` |
| Mặt phía chữ (dò được) → lật ảnh; chữ đặt ở cỡ lớn nhất mà che mặt ≤ 2% | `choose_side`, `place_text` |
| Chữ hoa ≥ 9 px và tương phản ≥ 4,5 ở 168×94; che mặt ≤ 2% → không đạt thì cảnh báo + ghi `upload/thumbnails.json` | `legibility` |
| Không tự duyệt ảnh bằng LLM — chủ kênh chọn 1/3 ở DUYỆT 2 | — |

## 4. Pipeline
1. **Concept** (1 lần `claude -p`, ~50 s): `prompts/thumb.md` nhận tiêu đề (phương án 1 của R3), logline, 5 dòng, móc, nhân vật
   (tuổi/ngoại hình), ≤ 26 nhịp → 3 concept JSON (`angle, moment, characters[key, look, emotion, pose], subject_side, shot, prop,
   setting, light, hook, highlight, palette, why`). Cache `upload/thumb_concepts.json` (khóa = tiêu đề + bible + cấu hình concept).
   LLM lỗi → dùng `thumbnail_scene` + `thumbnail_text_options` của R3 như cũ (bố cục vẫn ép một bên).
2. **Ảnh nền**: `concept_prompt()` ghép khung `thumb.yaml → prompt` (head / subject / prop / negative_space / context / finish /
   no_text). Z-Image Turbo Q5 sinh thẳng 1280×720 (8 bước) + tinh chỉnh 5 bước; lỗi → RealVisXL; xong `/free`.
   Cache `upload/thumb_base_<k>_<băm>.png`. ComfyUI không chạy → nền tối có quầng sáng phía nhân vật.
3. **Dàn trang** (Pillow, không cần HyperFrames): chỉnh màu → dải tối phía chữ pha màu bảng → vignette → chữ Be Vietnam Pro Bold
   (OFL, `titi/art/fonts`) viền đen ~7,5% + bóng mờ, dòng chứa cụm nhấn in trên hộp màu → nhãn nhỏ "TI TI AUDIO · SỐ N" góc trên
   phía chữ (không đụng góc dưới phải — nhãn thời lượng).
4. **Kiểm**: thu nhỏ 320×180 và 168×94 → đo chiều cao chữ hoa, tương phản (phân vị 90/10 độ sáng trong từng dòng chữ), phần mặt bị
   che. Ghi `upload/thumbnails.json` (concept, prompt, model, thời gian sinh, số đo, cảnh báo) + `thumbnail_k_168x94.png` để xem.

Dò mặt: nếu có `assets/models/face_detection_yunet_2023mar.onnx` (YuNet, MIT, opencv_zoo — tải tay, không commit) thì dùng
`cv2.FaceDetectorYN`; không có thì dò vùng da cỡ mặt ở nửa trên khung (thô: đèn vàng có thể lọt, mặt trong ánh đỏ có thể sót) —
bố cục chủ yếu dựa vào `subject_side` của concept, dò mặt chỉ để lật ảnh khi model đặt người sai bên và để né mặt khi đặt chữ.

## 5. Kinh nghiệm với Z-Image Turbo Q5 (RTX 2060 6 GB)
- CFG 1 → negative không có tác dụng: mọi "không chữ / không giấy in / vùng trống" phải nằm trong prompt dương.
- **Bước tinh chỉnh lần 2 (dpmpp_2m_sde, denoise 0,33) làm mọi gương mặt lấm tấm giọt nước như mồ hôi** — đã bỏ khỏi
  `comfy_workflow_zimage.json`; sinh thẳng 1280×720 trong 8 bước (nhanh hơn ~25%, da sạch).
- "tears on cheeks" → giọt nước khắp mặt: đổi thành "glistening teary red eyes" (`replace_en`). "smile / smirk" → cười tươi,
  mất kịch tính: đổi thành "cold unsmiling stare". "natural skin texture", "sweat", "veins", "frail" → mặt lấm tấm / cổ biến
  dạng / người già da sần: xóa (`strip_en`). Bối cảnh có "crowd/guests" → đám đông chiếm chỗ chữ: xóa (`setting_strip`).
- Một người: "positioned on the LEFT/RIGHT third, off-center" — ghi "half" thì mặt hay trôi vào giữa.
- Hai người: ghi "close together … both on the LEFT/RIGHT two thirds" — không thì model chia hai mép khung và chiếm luôn chỗ chữ.
- Người già cận cảnh dễ hỏng da → để vai phụ, tả "grey hair, kind face", không tả nếp nhăn.
- Giấy tờ: chỉ "folded / seen from the back"; tránh hẳn khi được.
- Thời gian (đo 30/11/2026, full10): concept LLM ~50 s (1 lần); ảnh 59–88 s khi GPU rảnh, ảnh đầu tới ~180 s (nạp model / GPU bị việc khác chiếm); cả `titi thumb` 4–6 phút. VRAM đỉnh toàn GPU ~4,9–5,0 GB (bản cũ có bước tinh chỉnh: ~5,7 GB) → không chạy song song với VieNeu; `/free` sau cùng trả về ~0,6 GB.
