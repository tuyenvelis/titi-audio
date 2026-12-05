# SFX: nguồn Sonniss #GameAudioGDC (nghe duyệt 12/2026)

SFX đang cất ở `legacy/sfx/` (chủ kênh 02/12/2026). Tài liệu này ghi nguồn và giấy phép cho đợt chọn lại tiếng
từ Sonniss. **Chưa áp vào video.** Chủ kênh nghe `review/sfx/` rồi chọn; chỉ khi đó mới nhập vào `assets/sfx/`.

## Nguồn

- Trang chính thức: https://sonniss.com/gameaudiogdc (bộ 2015–2024; GDC 2026 ở https://gdc.sonniss.com/).
- Tải từ mirror chính trang Sonniss liệt kê: `https://ftpmirror.your.org/pub/misc/sonniss*/individual/` (từng file
  WAV theo gói, bộ 2015–2020). `downloads.sonniss.com` chặn tải tự động bằng Cloudflare challenge nên không dùng.
- File gốc lưu ngoài repo: `D:\TI TI AUDIO\_sfx_src\` (theo `<năm>/<gói>/<file>.wav`), kèm `_tools/index.jsonl`
  (mục lục tên file) và `licenses/` (bản PDF đi kèm bộ).
- Tên file gốc, gói, năm của từng ứng viên ghi ở `review/sfx/index.md`.

## Giấy phép (tóm tắt điều khoản chính)

Bản áp dụng: **#GameAudioGDC Bundle License v2.0, hiệu lực 27/08/2026**, https://sonniss.com/gdc-bundle-license/.
Trang ghi rõ: bản công bố vào ngày tải mới là bản có hiệu lực; bản PDF cũ nằm trong bộ (đã lưu ở
`_sfx_src/licenses/`) không thay thế. Ngày tải đợt này: 05/12/2026.

Được phép:
- Dùng trên **không giới hạn số dự án, trọn đời**, cho dự án cá nhân và **thương mại**.
- **Không cần ghi công** tác giả.
- Được **chỉnh sửa** (cắt, chỉnh mức, lọc, ghép).
- Phát công khai khi tiếng đã **đồng bộ trong sản phẩm của mình** (video, podcast, game, app…). Video YouTube có
  kiếm tiền của kênh thuộc trường hợp này.
- Chia sẻ file cho người trong nhóm đang làm dự án của mình.

Cấm:
- **Phân phối lại / bán / cấp phép lại file âm** dưới dạng tiếng động, kể cả đã sửa hoặc thiết kế lại, kể cả gộp vào
  thư viện, sample pack, asset pack, template. ⇒ Không commit file âm vào repo, không đăng file âm lên đâu.
- Sửa tiếng rồi **nhận là tác giả** bản ghi gốc.
- Dùng tiếng để **huấn luyện / phát triển AI** (kể cả mô hình sinh âm). ⇒ Không đưa các file này vào bất kỳ bước
  huấn luyện hay tinh chỉnh model nào.

Khác: luật Anh, tòa án Anh. Bản quyền bản ghi vẫn thuộc chủ sở hữu từng gói.

## Ứng viên từ thư viện cũ

Nếu `review/sfx/index.md` có ứng viên lấy từ `D:\TI TI AUDIO\_archive\sfx.zip` thì cột nguồn ghi `archive`; giấy
phép theo `sources.json` cũ của file đó (CC0 / Stable Audio Open / gói thương mại edit-bds).
