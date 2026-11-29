# Thư viện âm thanh

Cấu trúc: `assets/sfx/env/<mã>/*.wav` (nền, stereo, ≥ 60 s) và `assets/sfx/fx/<mã>/*.wav` (điểm nhấn, mono, ≤ 2–6 s).
Danh mục mã + mô tả + từ khóa tìm: `config/sfx_manifest.yaml`. `titi sfx status` liệt kê mã còn thiếu kèm từ khóa.

## Lấy âm tự động (CC0) → nghe → chọn
```powershell
titi sfx fetch lobby -n 8        # hoặc: titi sfx fetch all  (chỉ các mã còn thiếu biến thể)
titi sfx review lobby            # → assets/sfx/_inbox/lobby/review.wav: giọng đọc "Số 1" rồi ứng viên 1, "Số 2"…
titi sfx accept lobby 1,3,5      # nhập ứng viên đã chọn (dạng 2-4 cũng được)
titi sfx reject lobby            # bỏ phần còn lại (giữ dấu để lần sau không tải lại)
```
- Dùng [soundfetch](https://github.com/Losera/soundfetch) (MIT, beta, cài từ git, ghim commit `ea25a14`):
  `pip install "soundfetch @ git+https://github.com/Losera/soundfetch@ea25a1483b4ca386b1c2b65f4208db1ce2f96034"`.
- Nguồn: Openverse + Freesound (FX và ENV) + Internet Archive (chỉ ENV). **Chỉ giấy phép CC0**: lọc ở bước tìm và kiểm lại
  `license`/`license_url` từng kết quả trước khi tải.
- Freesound cần `FREESOUND_API_KEY=...` trong `.env` (xin ở freesound.org/apiv2/apply). Không có key thì bỏ qua Freesound;
  link Freesound mà Openverse trả về thường bị CDN chặn (403), có key thì tải qua API Freesound được.
- Lọc độ dài: ENV ≥ 30 s, FX 0,2–6 s (`pipeline.yaml → sfx_fetch`). Internet Archive không cho biết độ dài → đo sau khi tải,
  sai thì xóa. Trùng URL với hàng chờ hoặc thư viện → bỏ.
- Hàng chờ: `assets/sfx/_inbox/<mã>/cand_NN.*` + `manifest.json` (nguồn, tác giả, giấy phép, độ dài, từ khóa). Không commit.
- `accept` chạy qua `sfxlib.import_files` (lọc trầm, cắt lặng, chuẩn mức) và ghi `provider`, `url`, `license`, `license_url`,
  `creator` vào `sources.json` của mã — đủ để truy nguồn khi bị khiếu nại bản quyền.
- Internet Archive hay trả cả bộ sưu tập lớn; file lấy ra có khi không đúng cảnh → luôn nghe `review.wav` trước khi chọn.

## Quy trình thêm âm (thủ công)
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
