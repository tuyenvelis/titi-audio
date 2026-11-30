# Hình ảnh

## Hướng cũ — ĐÃ BỎ (30/11/2026)
Truyện audio được nghe, không được xem: chủ kênh bỏ hẳn hướng "hình đi theo câu chuyện" bằng ảnh AI chân thật. Đã gỡ khỏi code,
config, prompt và `titi run`:
- tag `[SHOT: góc | nhân vật | mô tả | đồ vật]` trong kịch bản (parser, lint, autofix, vòng sửa remake, prompt R1/R2/R3) và
  luật tỉ lệ cận cảnh; kịch bản cũ còn `[SHOT]` → lint báo "tag đã bỏ" (lỗi chặn), `titi remake` / autofix tự xóa dòng;
- bước `titi shots` (Z-Image cho SHOT có người, RealVisXL cho SHOT không người, sinh theo lô, bản 9:16 cho Shorts), chân dung gốc
  từng nhân vật, IP-Adapter, nét mặt cố định, trang phục theo cảnh, tuổi/"cùng một người" tự duyệt bằng `claude -p` (`review.json`,
  mục ảnh gắn cờ trong REVIEW.md);
- thư viện nền/chân dung dự phòng (`titi assets gen-bg|gen-char`, `assets/visual/bg|char`), workflow SDXL base / SDXL-Lightning /
  IP-Adapter, Real-ESRGAN, công cụ `tools/material_grid.py`, `tools/ipa_compare.py`, `tools/comfy_try.py`;
- cờ khai báo nội dung tổng hợp bật mặc định vì ảnh chân thật (mô tả giờ ghi "Giọng đọc được tạo bằng AI.").

## Tranh tô màu — `titi visual N` (titi/art/, config/art.yaml)
Người nghe không cần xem minh họa: suốt video là MỘT cuốn sổ lò xo trên mặt bàn gỗ, nhìn từ trên xuống, một trang tranh nét được
tô chậm bằng bút dạ (cầm một bút tô hết các vùng màu đó rồi đổi bút). Không GPU, không ComfyUI, không API, không ảnh AI, **không
vẽ tay/người**. Video < 20 phút: 1 trang; 20–45: 2; > 45: 3 (`art.yaml → pages.by_minutes`).

- **Trang** (`families.py`, `registry.py`): bố cục theo seed, đăng ký trong registry — 5 họ gốc (mandala; florals: vòng hoa / bình
  hoa; stained_glass: Voronoi + 2 vòng Lloyd trong khung tròn/vòm/bo góc, viền dày; landscape: mặt trời/trăng, đồi, cây, nhà, hàng
  rào, mây, chim; pattern: vảy cá, sóng, lục giác, quả trám) + bố cục ghép của `titi/art/compose/` (tự nạp nếu có). Mỗi hình ghi vào
  bản đồ vùng TRƯỚC rồi mới vẽ nét (không flood-fill); nét fineliner rung tay 1–2 px, dày mỏng nhẹ, đầu tròn; nét gốc vẽ 2× độ phân
  giải hiển thị. 55–250 vùng/trang; vùng nhỏ hơn (1,5 × bề ngang bút)² gộp vào vùng kề. Tranh vuông hoặc 4:5.
- **Màu**: 14 bộ bút pastel/tươi (`art.yaml → palettes`), mỗi vùng ±4% HSL; hai vùng kề không cùng màu (tô đồ thị tham lam, ưu
  tiên cùng màu cả nhóm, nền lớn ưu tiên bút sáng); độ sáng trung bình trang tô xong ≥ `color.min_mean_luma` (thiếu → pha sáng).
- **Chống trùng** (`ledger.py`, `data/visual/used_art.json`): vân tay (tên bố cục + băm tham số) + dHash nét. Loại & thử seed khác khi:
  trùng vân tay; dHash gần trang đã dùng (`ledger.dhash_max_dist`); cùng nhóm với 3 trang gần nhất; cùng bộ bút với trang ngay trước.
  Seed gốc = băm(id truyện, số trang) → render lại ra đúng trang cũ; ghi sổ ngay khi chọn.
- **Kế hoạch tô** (`plan.py`, `visual/art/<k>/plan.json`): ranh giới trang ưu tiên mốc AD_BREAK gần điểm chia đều, không có thì
  ranh giới SCENE. Thứ tự theo màu bút (nhóm lớn trước), trong nhóm vùng lớn trước, chi tiết sau, đi theo láng giềng gần nhất. Mỗi vùng
  tô bằng zigzag song song (góc ngẫu nhiên, bút ~14 px ở 1080p), cắt theo bản đồ vùng nên màu không lem qua nét; chỗ chồng nét đậm hơn;
  nét luôn nằm trên (nhân). Tô xong ở ~90% khung, 10% cuối chấm sáng + đồ lại nét rồi cất bút. Đổi bút: dừng 0,5–1 s, nhấc bút, đổi
  màu thân bút. Luôn có chuyển động.
- **Dựng** (`render.py`): numpy + OpenCV + Pillow vẽ từng khung, đẩy khung thô vào ffmpeg (libx264 veryfast, `-tune animation`,
  CRF 24; `visual.gpu_encode` → NVENC). Ghép tăng dần (canvas màu bền, chỉ cập nhật hộp bẩn). Mỗi khung trang một tiến trình,
  song song (`visual.parallel_renders`), nối `-c copy`. Mặc định 1080p 15 fps. Đo trên máy này: ~40–58 khung/s mỗi tiến trình,
  3 tiến trình ~120 khung/s (~8 × thời gian thực); mẫu 10 phút tô thật ~16 MB (~95 MB/giờ, ~210 kb/s), không thấy khối/vệt.
- **Sổ cố định**: một cuốn sổ, khổ giấy và vị trí không đổi suốt video (tranh vuông/4:5 nằm trong cùng khổ). Lật trang ~1,2 s: tờ
  đã tô xong gập lên qua gáy lò xo, đổ bóng lên tờ mới bên dưới, qua 90° thấy mặt sau rồi biến mất; bút nhấc trong lúc lật.
- **Nhãn in trên sổ** (dải ~128 px giữa lò xo và khung tranh, mực nâu sẫm nhân lên giấy, nghiêng 0,35°): "Ti Ti Audio" (chữ cao
  ≥ 40 px) + "Số N" kiểu con dấu; dòng 2 = phần hook của tiêu đề (trước "|"), ≤ 45 ký tự, tự thu nhỏ, không xuống dòng. Tiêu đề lấy
  từ `upload/metadata.json` (sau `titi seo`), chưa có thì tiêu đề trong state. `titi seo` đổi tiêu đề → tự dựng lại video + Shorts.
- **Chữ & thẻ**: thẻ tên (tên + vai, không chân dung) khi nhân vật nói lần đầu, thẻ mốc thời gian ("Năm năm sau") trên mặt bàn bên
  trái; chữ "Ti Ti Audio" trôi chống reup (`titi/watermark.py`: quỹ đạo theo seed, né thẻ, trong vùng an toàn, "thở" độ mờ 25–35%,
  chữ trắng có quầng tối mềm — đọc được ở 480p) + "Số N" 2–3 lần. Phông Be Vietnam Pro / Playfair Display (OFL, `titi/art/fonts/`).
- **Shorts** (`titi shorts`): cùng bộ dựng, khung 9:16, tua nhanh tô trọn trang của khung trang chứa đoạn clip trong đúng thời
  lượng Short; cùng nhãn sổ + chữ trôi; không phụ đề, không thẻ.
- **qa** (không trình duyệt): vùng thẻ/chữ trôi theo thời gian lấy từ `visual/art.json` / `shorts/short_*.art.json`
  (`titi.art.text.overlay_boxes`): chữ trôi không chồng thẻ, trong vùng an toàn; độ dài hình = mix.wav; freezedetect; nhãn đúng tiêu đề.
- Xem thử: `titi art gallery` (lưới trang: nét + bản tô xong), `titi art preview [--family X] [--seed N] [--pages 2]` → `.cache/art_preview/`.
- `visual/art.json` giữ toàn bộ thông số (khung trang, overlay, nhãn) + băm mã nguồn/cấu hình: không đổi thì không render lại.

## Thumbnail — `titi thumb N` (titi/thumb.py, titi/vnguard.py)
- Ảnh nền từ `thumbnail_scene` (R3, tiếng Anh, khoảnh khắc cao trào). Prompt = `characters.yaml → style_prompt` + thumbnail_scene
  (thay cụm rủi ro `vn_guard.yaml → replace_en`, áo dài ghi rõ dáng) + tuổi bằng chữ + appearance ngắn của nhân vật được nhắc (tối đa 2)
  + "Vietnamese people…" + 2 mỏ neo Việt Nam của cảnh cao trào (`scenes.yaml → vn_anchors`, chọn theo seed của truyện; +1 theo chủ đề
  `vn_topics`) + "set in present-day Vietnam" + bố cục (nhân vật lệch trái, khoảng tối bên phải cho chữ).
- Negative chung `vn_guard.yaml → negative` (chữ, Trung/Nhật/cổ trang, vẻ kinh dị/vết, biến dạng, nét vẽ).
- Model (`pipeline.yaml → thumb`): **Z-Image Turbo Q5** (`config/comfy_workflow_zimage.json`: `UnetLoaderGGUF` + Qwen3-4B qua
  `CLIPLoaderGGUF` type `lumina2` + `ae.safetensors`; 8 bước res_multistep → Lanczos về khung đích → tinh chỉnh 5 bước denoise 0,33;
  CFG 1 nên negative không tác dụng) — lỗi (thiếu model / ComfyUI-GGUF…) thì dự phòng **RealVisXL V5 Lightning**
  (`config/comfy_workflow_realvis.json`, CFG 1,5, negative có tác dụng). Xong thì `/free`. Khung 1344×768, cache theo prompt
  (`upload/thumb_base_<băm>.png`). ComfyUI không chạy / `--no-comfy` → nền trơn.
- 3 phương án chữ (3–6 từ, chữ cuối màu nhấn; phương án 2 chữ bên trái dùng ảnh lật ngang; phương án 3 có nhãn "TI TI AUDIO SỐ N").
  Chủ kênh chọn ở DUYỆT 2 — không tự duyệt ảnh bằng LLM.
- Bible chỉ cần `appearance` ngắn mỗi nhân vật (tiếng Anh: tuổi, vóc dáng, trang phục chính); lint/R1 chặn từ cấm Trung/Nhật/cổ trang
  (`vn_guard.yaml → banned`).

## ComfyUI
`start_comfy.bat` bật ComfyUI (mặc định `D:\ComfyUI\ComfyUI_windows_portable`, đổi bằng biến `COMFY_DIR`). Chỉ dùng cho thumbnail và
`titi sfx gen` (Stable Audio Open). Workflow API-format dùng chỗ thay `%PROMPT%` `%NEG%` `"%SEED%"` `"%W%"` `"%H%"` `"%GW%"` `"%GH%"`
`"%CFG%"`. Model và giấy phép: docs/LICENSES.md.
