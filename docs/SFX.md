# Thư viện âm thanh

Cấu trúc: `assets/sfx/env/<mã>/*.wav` (nền, stereo, ≥ 60 s) và `assets/sfx/fx/<mã>/*.wav` (điểm nhấn, mono, ≤ 2–6 s).
Danh mục mã + mô tả + từ khóa tìm: `config/sfx_manifest.yaml`. `titi sfx status` liệt kê mã còn thiếu kèm từ khóa.

## Quy trình thêm âm
1. Tìm theo từ khóa trong manifest trên Freesound (**lọc License = Creative Commons 0**), Pixabay Sound Effects, hoặc bộ Sonniss GDC.
2. Tải về một thư mục, nghe lọc (bỏ file có nhạc, có giọng nói rõ chữ, có tiếng ồn lạ).
3. `titi sfx import <mã> <file hoặc thư mục> --source "Freesound CC0 #id"` — máy lọc trầm < 40 Hz, cắt lặng đầu/cuối, cắt độ dài
   tối đa theo nhóm, đưa về mức chuẩn của nhóm, chặn đỉnh −1 dBFS, ghi nguồn vào `sources.json`.
4. Mỗi mã cần 3–5 biến thể để xoay vòng không lặp.

## Thư viện cũ (edit-bds)
`titi sfx import-legacy <đường dẫn sfx/ của edit-bds>` lấy các tiếng dùng được cho truyện theo trường `legacy` trong manifest:
cửa đóng sầm, gõ cửa, mở cửa/kẽo kẹt, chuông/rung điện thoại, tin nhắn, cúp máy, ly vỡ, đập bàn, sấm, nhịp tim, tiếng ồ,
sting, boom, giấy, xé giấy, bấm bút, đồng hồ, chuông, đếm tiền, tiếng đám đông. Các tiếng UI/hài (boing, bruh, pop…) không dùng.
**Đó là gói âm thương mại → giữ repo private, không chia sẻ thư mục `assets/sfx/`.**

## Luật dùng (máy áp dụng khi trộn)
- ENV mọi cảnh, mức theo năng lượng, crossfade 1,5 s, tắt trong `[IM_LẶNG]`.
- SFX chỉ ở chỗ có tag, đặt vào khoảng nghỉ; mức theo nhóm (`mix.sfx_db_by_class`).
- Biến thể: trong truyện xoay vòng hết mới lặp; không lặp liền file vừa dùng; ENV mở đầu khác truyện trước (`assets/sfx/usage_log.json`).
