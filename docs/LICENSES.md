# Giấy phép model và công cụ chạy trên máy

Tóm tắt điều kiện dùng cho kênh YouTube kiếm tiền. Đây là ghi chép đọc điều khoản, không phải tư vấn pháp lý — điều khoản gốc
ở link từng mục mới là căn cứ.

| Thành phần | Dùng ở | Giấy phép | Dùng thương mại / ghi chú |
|---|---|---|---|
| VieNeu-TTS v3 Turbo + giọng preset | giọng đọc | Apache-2.0 (model card) | Được, kể cả nội dung kiếm tiền; đồng ý của người đọc chỉ bảo đảm cho giọng preset. Clone giọng khác phải có quyền. |
| MOSS-Audio-Tokenizer-Nano | codec của VieNeu | Apache-2.0 | Được |
| faster-whisper large-v3-turbo | kiểm tra giọng, nhận diện tiếng Trung | MIT (Whisper) | Được |
| **Z-Image Turbo GGUF** (`z_image_turbo-Q5_K_M.gguf`, jayn7, lượng tử từ Tongyi-MAI/Z-Image-Turbo) | **ảnh thumbnail** (`titi thumb`) | Apache-2.0 | Được |
| **Qwen3-4B GGUF** (`Qwen3-4B-Q5_K_M.gguf`, unsloth) | bộ mã hóa chữ của Z-Image (qua `CLIPLoaderGGUF`, type `lumina2`) | Apache-2.0 | Được |
| **ae.safetensors** (VAE Flux/Z-Image, bản Comfy-Org) | VAE của Z-Image | Apache-2.0 | Được |
| **ComfyUI-GGUF** (city96, custom node) | nạp model GGUF | Apache-2.0 | Được; chạy trên máy |
| RealVisXL V5.0 Lightning (`RealVisXL_V5.0_Lightning_fp16.safetensors`, SG161222) | **chỉ dự phòng thumbnail** khi Z-Image lỗi | CreativeML Open RAIL++-M | Được; tuân Attachment A (không mạo danh người thật, không nội dung lừa dối…) |
| ~~SDXL base 1.0~~ | — (đã gỡ cùng hướng ảnh theo SHOT, 30/11/2026) | CreativeML Open RAIL++-M | **Không dùng nữa** |
| ~~SDXL-Lightning 8 bước~~ | — (đã gỡ) | CreativeML Open RAIL++-M | **Không dùng nữa** |
| ~~ComfyUI_IPAdapter_plus~~, ~~IP-Adapter plus-face SDXL~~, ~~CLIP ViT-H-14~~ | — (giữ mặt nhân vật, đã gỡ) | GPL-3.0 / Apache-2.0 / MIT | **Không dùng nữa** |
| ~~Real-ESRGAN x4plus~~ | — (phóng to trong workflow cũ, đã thay bằng Lanczos) | BSD-3-Clause | **Không dùng nữa** |
| ~~Juggernaut XL~~ | — | điều khoản riêng (RunDiffusion) | **Loại**: điều khoản dùng thương mại không rõ ràng |
| ~~FaceDetailer / YOLOv8 face (Ultralytics)~~ | — | AGPL-3.0 | **Không tải**: AGPL, tránh rủi ro nghĩa vụ mã nguồn |
| ~~IP-Adapter FaceID / InstantID / PuLID~~ | — | adapter Apache/MIT nhưng **bắt buộc** model insightface | **Không dùng**: model insightface chỉ cho nghiên cứu phi thương mại |
| Stable Audio Open 1.0 | sinh SFX (ĐÃ BỎ, legacy/sfx/) | Stability AI Community License | Được khi doanh thu năm < 1 triệu USD, **phải đăng ký** tại stability.ai/community-license |
| t5-base | bộ mã hóa chữ cho Stable Audio | Apache-2.0 | Được |
| soundfetch | lấy âm CC0 | MIT | Công cụ; âm lấy về chỉ nhận CC0 |
| NumPy | tranh tô màu (titi/art), âm thanh | BSD-3-Clause | Được |
| OpenCV (`opencv-python-headless`) | tranh tô màu: raster nét, vùng, renderer | Apache-2.0 (OpenCV ≥ 4.5) / MIT (gói wheel) | Được |
| SciPy | tranh tô màu: Voronoi, lấp vùng | BSD-3-Clause | Được |
| Pillow | chữ trên video (thẻ, nhãn sổ, chữ trôi) | MIT-CMU (HPND) | Được |
| Be Vietnam Pro, Playfair Display (`titi/art/fonts/`, từ github.com/google/fonts) | chữ trên video | SIL Open Font License 1.1 | Được, nhúng/render vào video; kèm `OFL-*.txt`, nguồn ở `SOURCES.txt` |
| HyperFrames, GSAP | chỉ còn dựng thumbnail | xem `render/node_modules/*/LICENSE` | GSAP miễn phí cho mọi mục đích (kể cả thương mại) từ 2025 |

Nguyên tắc chung của kênh: không ảnh giống người thật, không mạo danh; khi đăng trả lời đúng câu hỏi "nội dung đã thay đổi/tổng hợp" của YouTube Studio (giọng AI; hình video là tranh do code vẽ, không chân thật).

## Mã nguồn tham khảo (chỉ học ý tưởng — viết lại, không chép mã)

Dùng cho bước dịch chuyển thể (`titi/adapt`, docs/ADAPT.md). Bản sao để đọc ở `.cache/ref/` (không commit).

| Repo | Giấy phép | Dòng bản quyền | Ý tưởng dùng lại |
|---|---|---|---|
| [zenstory-ai/oh-story-claudecode](https://github.com/zenstory-ai/oh-story-claudecode) | MIT | Copyright (c) 2025-2026 oh-story-claudecode | kiểm nhất quán chỉ đọc, mức S1–S4, chuỗi bằng chứng (tiền đề/sự kiện/mâu thuẫn/câu cần quyết), các loại kiểm (thuộc tính/quan hệ, đồ vật chuyển tay, thủ tục, ai biết gì lúc nào, mùa, nhân quả, tiền/ngày bảo toàn); viết theo đoạn + đọc lại ~400 chữ cuối; ba điều cấm ở kết; danh sách tên AI hay dùng; tách "tác giả biết"/"người nghe biết"; file trạng thái là nguồn sự thật; ba lớp khử giọng AI |
| [yuanbw2025/storyforge](https://github.com/yuanbw2025/storyforge) | MIT | Copyright (c) 2026 yuanbw2025 | bảng phủ trung thực (cứng/mềm/chưa có) + phản ví dụ bắt buộc; nguồn đóng băng → sự kiện/nhân quả → quyết định chuyển thể có truy vết; hai đợt duyệt riêng (trung thành, kịch tính); duyệt gắn mã băm; sửa có mục tiêu; LLM trích nguyên văn, code so trên tập đóng (đồ vật, sổ biết, sống/chết) |
| [m-damien/VisualStoryWriting](https://github.com/m-damien/VisualStoryWriting) | MIT | Copyright (c) 2025 Damien Masson | bảng hành động theo thứ tự {ai, với ai, ở đâu} → người ở hai nơi, người vắng mặt mà nói |

<!-- titi:voice-clone:start -->
## Giọng clone

Mục này do `titi voices clone` tự ghi — không sửa tay (chạy lại lệnh clone để cập nhật).

| Giọng | Nguồn mẫu | sha1 mẫu | Đồng ý / quyền dùng | Ngày clone |
|---|---|---|---|---|
| narrator | giọng AI tổng hợp, do chủ kênh cung cấp | `0d98d316950e5f0063b7726fd98ede2f1f988adf` | giọng AI tổng hợp, do chủ kênh cung cấp (không phải giọng người thật — không cần giấy đồng ý) | 2026-12-09 |

Nhắc trước khi bật kiếm tiền:
- (a) Điều khoản của dịch vụ đã tạo giọng mẫu (giọng AI) phải cho phép dùng và clone giọng cho mục đích thương mại — kiểm và lưu bản điều khoản vào assets/voices/private/.
- (b) Giấy phép thương mại của VieNeu-TTS (model + giọng clone) phải được XÁC MINH lại trên model card trước khi bật kiếm tiền.
<!-- titi:voice-clone:end -->
