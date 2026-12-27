# Hình ảnh

## Hướng cũ — ĐÃ BỎ (30/11/2026)
Truyện audio được nghe, không được xem: chủ kênh bỏ hẳn hướng "hình đi theo câu chuyện" bằng ảnh AI chân thật. Đã gỡ khỏi code,
config, prompt và `titi run`:
- tag `[SHOT: góc | nhân vật | mô tả | đồ vật]` trong kịch bản (parser, lint, prompt remake cũ) và
  luật tỉ lệ cận cảnh; kịch bản cũ còn `[SHOT]` → lint báo "tag đã bỏ" (lỗi chặn), `titi remake` viết lại không có [SHOT];
- bước `titi shots` (Z-Image cho SHOT có người, RealVisXL cho SHOT không người, sinh theo lô, bản 9:16 cho Shorts), chân dung gốc
  từng nhân vật, IP-Adapter, nét mặt cố định, trang phục theo cảnh, tuổi/"cùng một người" tự duyệt bằng `claude -p` (`review.json`,
  mục ảnh gắn cờ trong REVIEW.md);
- thư viện nền/chân dung dự phòng (`titi assets gen-bg|gen-char`, `assets/visual/bg|char`), workflow SDXL base / SDXL-Lightning /
  IP-Adapter, Real-ESRGAN, công cụ `tools/material_grid.py`, `tools/ipa_compare.py`, `tools/comfy_try.py`;
- cờ khai báo nội dung tổng hợp bật mặc định vì ảnh chân thật (mô tả giờ ghi "Giọng đọc được tạo bằng AI.").

## Tranh tô màu — `titi visual N` (titi/art/, config/art.yaml)
Người nghe không cần xem minh họa: suốt video là MỘT cuốn sổ trên một mặt bàn (bộ bàn + sổ lấy từ thư viện, mục Sổ cố định), nhìn từ trên xuống, một trang tranh nét được
tô chậm bằng bút dạ (cầm một bút tô hết các vùng màu đó rồi đổi bút). Không GPU, không ComfyUI, không API, không ảnh AI, **không
vẽ tay/người**. Video < 20 phút: 1 trang; 20–45: 2; > 45: 3 (`art.yaml → pages.by_minutes`).

- **Trang** (`families.py`, `registry.py`): bố cục theo seed, đăng ký trong registry — 5 họ gốc (mandala; florals: vòng hoa / bình
  hoa; stained_glass: Voronoi + 2 vòng Lloyd trong khung tròn/vòm/bo góc, viền dày; landscape: mặt trời/trăng, đồi, cây, nhà, hàng
  rào, mây, chim; pattern: vảy cá, sóng, lục giác, quả trám) + bố cục ghép của `titi/art/compose/` (tự nạp nếu có; khung trang
  bo tròn / bo nhẹ / vòm (chỉ trang dọc) / oval / bát giác — `compose/defaults.py → frames`). Mỗi hình ghi vào
  bản đồ vùng TRƯỚC rồi mới vẽ nét (không flood-fill); nét fineliner rung tay 1–2 px, dày mỏng nhẹ, đầu tròn; nét gốc vẽ 2× độ phân
  giải hiển thị. 55–250 vùng/trang; vùng nhỏ hơn (1,5 × bề ngang bút)² gộp vào vùng kề. Tỉ lệ trang: vuông, 4:5, 3:4, 5:4 (`pages.aspects`, chiều cao ở `families.ASPECT_H`).
- **Màu**: 14 bộ bút pastel/tươi (`art.yaml → palettes`), mỗi vùng ±4% HSL; hai vùng kề không cùng màu (tô đồ thị tham lam, ưu
  tiên cùng màu cả nhóm, nền lớn ưu tiên bút sáng); độ sáng trung bình trang tô xong ≥ `color.min_mean_luma` (thiếu → pha sáng).
- **Chống trùng** (`ledger.py`, `data/visual/used_art.json`): vân tay (tên bố cục + băm tham số) + dHash nét. Loại & thử seed khác khi:
  trùng vân tay; dHash gần trang đã dùng (`ledger.dhash_max_dist`); cùng nhóm với 3 trang gần nhất; cùng bộ bút với trang ngay trước.
  Seed gốc = băm(id truyện, số trang) → render lại ra đúng trang cũ; ghi sổ ngay khi chọn.
- **Kế hoạch tô** (`plan.py`, `visual/art/<k>/plan.json`): ranh giới trang ưu tiên mốc AD_BREAK gần điểm chia đều, không có thì
  ranh giới SCENE. **Tô theo từng MẢNG LIỀN** (chủ kênh 02/12/2026 — bút cũ quét một quỹ đạo xéo cố định trên cả vùng nên vùng
  lõm / vùng cùng màu ở xa bị chung một đường bút): mặt nạ mỗi màu bút tách thành các mảng liền (`plan.components`), mỗi mảng là
  lượt tô riêng, giữa hai mảng là nhấc bút. Đường bút KHÔNG BAO GIỜ đi qua điểm ngoài mảng: mỗi hàng chỉ gồm các đoạn nằm trong
  mảng, nối hàng chỉ khi đoạn nối nằm trong mảng (lập trên mặt nạ co 1 px + lưới an toàn cắt đường — cả đường chứ không chỉ điểm
  mẫu ở trong). Hướng nét = trục dài của mảng (PCA) ± `color.stroke_jitter_deg` theo seed, zigzag qua lại (serpentine). Mảng lớn
  chia ô theo lưới khớp hướng nét (`color.cell_marker`), tô hết ô này sang ô kế; mảng hẹp / nhỏ (`narrow_marker`, `small_marker`) tô
  vài nét ngắn. Thứ tự: theo màu bút (màu diện tích lớn trước, như cũ); trong một màu đi mảng gần bút nhất. Bút ~14 px ở 1080p,
  mực cắt theo bản đồ mảng nên không lem; chỗ chồng nét đậm hơn; nét luôn nằm trên (nhân). Cuối mỗi khung trang bút nằm yên ở chỗ
  nghỉ (≤ 0,5 s) để lật trang nối liền. Số trang tính theo độ dài nét thật của từng trang (mục Nhịp tô) nên đổi cách tô không phải đo lại gì. Kiểm: `tests/test_art_strokes.py` (mọi đoạn trong mảng; mỗi khung chỉ thêm mực
  trong mảng đang tô; hai vùng cùng màu ở xa → không pixel nào ở khoảng giữa; seed cố định ra y hệt). Tô xong ở ~90% khung, 10% cuối chấm sáng + đồ lại nét rồi cất bút. Đổi bút: dừng 0,5–1 s, nhấc bút, đổi
  màu thân bút. Luôn có chuyển động.
- **Dựng** (`render.py`): numpy + OpenCV + Pillow vẽ từng khung, đẩy khung YUV 4:2:0 vào ffmpeg (libx264 veryfast, `-tune animation`,
  CRF 24; `visual.gpu_encode` → NVENC, mặc định tắt). Ghép tăng dần (canvas màu bền, chỉ cập nhật hộp bẩn); bút + chữ trôi trộn bằng
  uint8 (`cv2.blendLinear`). Mỗi khung trang chia thành các đoạn thời gian (`plan_chunks`), mọi đoạn chạy chung một bể
  `visual.parallel_renders` tiến trình: đoạn bắt đầu ở khung f0 phát lại tất định nét đã đóng dấu trước f0 (cùng các mốc t, không
  vẽ/mã hoá) → khung giống từng bit với render liền; nối `-c copy`. Mặc định 1080p 15 fps. Đo: ~100 khung/s mỗi tiến trình, 4 tiến
  trình ~150 khung/s (video 5 phút ~30 s, 43 phút ~4,5 phút). Tranh tô thật ~330 kb/s hình + AAC 128 kb/s ≈ 200–210 MB/giờ.
- **Thư viện bàn + sổ** (`art.yaml → book`, `scene.book_spec`): mỗi video MỘT bộ cố định, chọn theo băm id truyện
  (`story.desk_of`; Short k dùng băm + k). Bàn: ván gỗ ghép, gỗ tấm, sàn gỗ ghép ô, đá vân, vải lanh, khăn kẻ ô, mành tre, tấm lót da
  trên ván — mỗi kiểu vài tông trầm. Sổ: gáy lò xo / lò xo đôi / băng vải dán / khâu chỉ, màu kim loại / băng, màu giấy (kem, ngà,
  vàng nhạt, xám ấm — không trắng sáng), bìa cứng lộ viền, 1–4 tờ lót, bo góc, 5 khổ (ngang rộng ≤ 800 vì thẻ tên bên trái; dọc ≤ 1000).
  Nhãn overlay (`text.label_box(fmt, desk, A)`) tính theo đúng khổ của bộ đó.
- **Sổ cố định**: khổ giấy và vị trí không đổi suốt video (tranh mọi tỉ lệ nằm trong cùng khổ). Lật trang ~1,2 s: tờ
  đã tô xong gập lên qua gáy, đổ bóng lên tờ mới bên dưới, qua 90° thấy mặt sau rồi biến mất; bút nhấc trong lúc lật.
- **Nhãn in trên sổ** (dải ~128 px giữa lò xo và khung tranh, mực nâu sẫm nhân lên giấy, nghiêng 0,35°): "Ti Ti Audio" (chữ cao
  ≥ 40 px) + "Số N" kiểu con dấu (truyện bài tập: "Bài tập"); dòng 2 = phần hook của tiêu đề (trước "|") hiện TRỌN, không
  cắt "…" (tiêu đề được 100 ký tự thì nhãn cũng đủ — chủ kênh 06/12/2026, Số 2 từng bị cắt ở 45), CÙNG luật nhãn Short
  (`shorts.short_label`): viết thường kiểu câu, co chữ, không vừa thì xuống 2 dòng theo luật ngắt dòng thumbnail. Tiêu đề lấy từ bản chữ đóng băng `upload/plan.json` (`titi seo` chạy TRƯỚC visual), rồi `metadata.json`, rồi
  state. Đổi tiêu đề sau khi đã dựng → `titi seo` báo phải dựng lại video + Shorts (phút ước tính), cần xác nhận, `titi run` làm lại.
- **Chữ & thẻ**: thẻ tên (tên + vai, không chân dung) khi nhân vật nói lần đầu, thẻ mốc thời gian ("Năm năm sau") trên mặt bàn bên
  trái; chữ "Ti Ti Audio" trôi chống reup (`titi/watermark.py`: quỹ đạo theo seed, né thẻ VÀ dải nhãn in trên sổ
  (`text.label_box`, cả video), trong vùng an toàn, "thở" độ mờ 25–35%,
  chữ trắng có quầng tối mềm — đọc được ở 480p) + "Số N" 2–3 lần. Phông Be Vietnam Pro / Playfair Display (OFL, `titi/art/fonts/`).
- **Shorts** (`titi shorts`, docs/RULES.md §7): mỗi Short một khúc truyện liền (`shorts/plan.json`); audio ghép từ file giọng từng
  câu đúng thứ tự kịch bản, nghỉ + tốc độ theo plan (atempo ≤ ×1,3), master cùng độ lớn video dài. Hình cùng bộ dựng, khung 9:16;
  MỖI Short trang tô RIÊNG chọn qua sổ chống trùng (`shorts.short_pages` → `art.story.prepare`, số trang theo thời lượng như video
  dài; plan ở `shorts/art/<k>/`); nhãn sổ hiện trọn tên truyện (viết thường kiểu câu, xuống dòng theo luật thumbnail — docs/RULES.md
  §7 "Tiêu đề / nhãn trên Short") + chữ trôi; không thẻ, KHÔNG phụ đề, KHÔNG chữ móc. 5 khung đầu = bìa Short cùng mẫu thumbnail
  (docs/THUMB.md §3b) để nền tảng lấy làm ảnh bìa.
- **qa** (không trình duyệt): vùng thẻ/chữ trôi theo thời gian lấy từ `visual/art.json` / `shorts/short_*.art.json`
  (`titi.art.text.overlay_boxes`, gồm cả dải nhãn sổ): chữ trôi không chồng thẻ / nhãn sổ, trong vùng an toàn; độ dài hình = mix.wav; freezedetect; nhãn đúng tiêu đề.
- Xem thử: `titi art gallery` (lưới trang: nét + bản tô xong), `titi art preview [--family X] [--seed N] [--pages 2]` → `.cache/art_preview/`.
- `visual/art.json` giữ toàn bộ thông số (khung trang, overlay, nhãn) + băm mã nguồn/cấu hình: không đổi thì không render lại.

## Thumbnail — `titi thumb N` (titi/thumb.py)
Xem docs/THUMB.md: mẫu A (giấy + câu móc + linh vật), dàn chữ Pillow, kiểm đọc 320×180 và 168×94. Không dùng ComfyUI.

## ComfyUI
`start_comfy.bat` bật ComfyUI (`titi thumb` tự gọi khi ComfyUI chưa chạy; mặc định `engines\ComfyUI_windows_portable` trong repo, đổi bằng biến `COMFY_DIR`). Chỉ dùng cho
thumbnail mẫu B (gói A/B số 2, Z-Image). Workflow API-format dùng chỗ thay `%PROMPT%` `%NEG%` `"%SEED%"` `"%W%"` `"%H%"` `"%GW%"` `"%GH%"`
`"%CFG%"`. Model và giấy phép: docs/LICENSES.md.


## Nhịp tô (chủ kênh 02/12/2026)
- Tốc độ bút nằm trong khoảng tự nhiên `art.yaml → color.speed_units_s`. Độ dài giọng quyết định **số trang**, tính bằng TRANG THẬT (chủ kênh 02/12/2026 — bỏ độ dài trang "điển hình" cố định): chọn trang lần lượt, mỗi trang dựng kế hoạch tô rồi tính thời gian tô ở tốc độ giữa khoảng theo độ dài nét thật của nó (`plan.plan_seconds`, cộng đổi bút / nhấc bút / nghỉ / hoàn thiện); thêm trang khi tổng sau khi thêm gần độ dài giọng hơn (`plan.add_page`, so theo tỉ lệ), chỉ có trần `pages.max_pages`. Phần lệch còn lại chia đều cho các trang (khung tỉ lệ độ dài nét) nên tốc độ mọi trang như nhau và gần giữa khoảng tự nhiên. Không kéo giãn tốc độ.
- Biến thiên theo seed (`plan.rhythm`): vùng to tô nhanh, chi tiết chậm; các đoạn dồn nhanh hoặc chậm với độ dài ngẫu nhiên; nghỉ ngắn có độ dài khác nhau. Không lặp theo chu kỳ đều.
- Không đồ lại viền ở cuối tranh; chỉ còn vài chấm sáng rồi cất bút. QA vẫn chạy freezedetect.
