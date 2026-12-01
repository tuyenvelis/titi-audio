# `titi iq` — tối ưu & SEO kiểu vidIQ cho Ti Ti Audio

Mã: `titi/iq/`. Ngưỡng: `config/pipeline.yaml → iq`. Dữ liệu: `data/iq/`. Kiểm thử: `tests/test_iq.py`.

> **Nhu cầu là ƯỚC LƯỢNG**, tính từ thứ hạng và độ phủ của gợi ý tìm kiếm YouTube (cộng Google Trends nếu có).
> Đây **không phải lượng tìm kiếm thật**. YouTube không công khai số lượt tìm kiếm. Hãy dùng con số này để so các cụm với nhau,
> đừng đọc nó như số lượt tìm.

## Lệnh

```powershell
titi iq keywords "truyện mẹ chồng" "truyện hào môn"   # nghiên cứu từ khóa
titi iq keywords "..." --offline                      # chỉ dùng cache gợi ý
titi iq rivals [--limit 40]                           # đối thủ = channelId trong video top của từ khóa theo dõi (chỉ báo cáo)
titi iq rivals list                                  # top đối thủ đang theo dõi + kênh bị bỏ khỏi báo cáo
titi iq track <video_id | số truyện> [--video ID]     # 48 giờ đầu sau khi đăng (--video gắn id cho truyện, một lần)
titi iq audit                                         # kiểm từng video đã đăng của kênh mình
titi iq daily                                         # keywords theo data/iq/watch.json rồi rivals
titi seo N [--title i]                                # đóng băng chữ (+ gói đăng khi có audio): bỏ --title thì lấy phương án điểm iq cao nhất
```

Mỗi lệnh ghi phần kết quả của mình vào `data/iq/YYYY-MM-DD.json`, rồi dựng lại `data/iq/YYYY-MM-DD.md` gồm tóm tắt và gợi ý, từ khóa,
đối thủ, audit và track. `discover_daily.bat` chạy `titi iq daily` ngay sau `titi discover`. `titi iq` không tham gia chọn truyện:
`titi discover` chỉ dựa vào Bilibili (docs/DISCOVER.md). Log ghi ở `data\iq\logs\<ngày>.log`.

## Nguồn dữ liệu

| Phần | Nguồn | Chi phí |
|---|---|---|
| Gợi ý tìm kiếm | `suggestqueries.google.com/complete/search?client=youtube&ds=yt&hl=vi&gl=VN` (JSONP, ~14 gợi ý; lỗi thì tự thử `client=firefox`, JSON, ~9 gợi ý) | miễn phí, không cần key |
| Trends VN 90 ngày | `pytrends` (thư viện không chính thức, **tùy chọn**; chưa cài thì bỏ qua) | miễn phí |
| Cạnh tranh, đối thủ, audit, track | YouTube Data API v3 với `YOUTUBE_API_KEY` trong `.env` | hạn mức, xem dưới |
| CTR, giữ chân | `node tools/yt/yt-reach.mjs` / `yt-report.mjs` (OAuth `yt-auth.mjs login`) | hạn mức riêng; chưa đăng nhập thì bỏ qua |

### Từ khóa
- Mở rộng một từ khóa gốc theo 4 cách: gốc; gốc + từng chữ cái tiếng Việt; gốc + hậu tố (`full`, `trọn bộ`, `đêm khuya`, `hay nhất`,
  `mới nhất`); tiền tố (`iq.prefixes`) + gốc. Làm cho cả bản có dấu (chữ cái tiếng Việt) và bản không dấu (chữ cái ASCII).
  Độ sâu 2 là tra tiếp 8 gợi ý hạng cao nhất. Tổng khoảng 70 request cho mỗi từ khóa gốc, mỗi request cách nhau 0,35 s.
  Kết quả cache 7 ngày ở `data/iq/cache/suggest.json`.
- Nhu cầu của một cụm = 0,6 × thứ hạng (Σ 1/(1+hạng); tầng 2 tính nửa trọng số) + 0,4 × độ phủ (số truy vấn trả về cụm đó).
  Nhu cầu của từ khóa gốc tính từ số gợi ý khác nhau quanh nó. Khi đã đo cạnh tranh, cộng thêm 40 % theo trung vị view/ngày của top 20.
- Cạnh tranh: lấy top 20 `search.list` (regionCode=VN, relevanceLanguage=vi), rồi gọi `videos.list` và `channels.list`.
  Công thức: 0,35 × tỉ lệ tiêu đề chứa đúng cụm + 0,35 × (1 − tỉ lệ kênh < 50 nghìn đăng ký) + 0,30 × tỉ lệ video < 30 ngày.
- Điểm 0–100 = 100 × (0,55 × nhu cầu + 0,45 × (1 − cạnh tranh)). Nhãn **còn đất** (nhu cầu ≥ 0,55 và cạnh tranh ≤ 0,45),
  **bão hòa** (cạnh tranh ≥ 0,7), **đông** (các trường hợp còn lại). Cụm chưa đo cạnh tranh mang nhãn "chưa đo cạnh tranh" và được
  tính với cạnh tranh 0,5.
- Kho `data/iq/keywords.json` gom mọi cụm đã chấm. `titi seo` dùng kho này để chọn từ khóa chính và phụ.

### Đối thủ — chỉ để báo cáo
**"Đối thủ" = nhóm channelId xuất hiện trong video top kết quả tìm kiếm của các từ khóa đang theo dõi.** Kênh luôn là
**channelId của video** trả về. Không có danh sách đối thủ gõ tay, không ghim theo tên, không tìm/resolve kênh theo tên ở bất kỳ đâu.
Phần này chỉ để báo cáo (và cho R3 tham chiếu cấu trúc tiêu đề) — không ảnh hưởng `titi discover`.

1. **Nguồn ứng viên:**
   - kết quả tìm kiếm VN (regionCode=VN, relevanceLanguage=vi, top 20) của các từ khóa trong `data/iq/watch.json`;
   - `iq.rival_extra_keywords` (mặc định "truyện audio full");
   - 2 cụm "còn đất" điểm cao nhất mới phát hiện trong kho từ khóa.

   Kết quả search dùng lại cache 7 ngày của `titi iq keywords` (`data/iq/cache/competition.json → items`). Chỉ search mới khi thiếu,
   tối đa `iq.rival_search_per_day` (8) lần/ngày. Vì vậy `titi iq daily` chạy keywords trước, rivals sau.
2. **Lọc đúng ngách** (`classify`): kênh phải có ≥ 4 video dài (> 20 phút) trong 30 ngày, và ≥ 50 % số đó có dấu hiệu truyện audio
   (truyện, audio, full, trọn bộ…). Sau đó xét motif trong tiêu đề/mô tả/tag:
   - ≥ 30 % video khớp motif kênh mình (`iq.niche_direct`: mẹ chồng, hào môn, tổng tài, báo thù, ly hôn, tiểu tam…)
     → **đối thủ trực tiếp**;
   - motif trực tiếp + motif cùng khán giả (`iq.niche_near`: ngôn tình, trọng sinh, đêm khuya, tâm lý…) ≥ 30 % → **đối thủ gần**;
   - còn lại bị loại, kèm lý do trong báo cáo.
3. **Định dạng hình**: đoán từ chữ trong tiêu đề/mô tả/tag (`iq.formats`). Ví dụ "SortPuz", "chơi game" → nền game;
   "minh họa", "hoạt hình" → minh họa; "MC", "người dẫn" → MC kể. Không chắc thì ghi **chưa rõ**. Chưa đọc thumbnail.
4. **Xếp hạng** 0–100:
   - 45 % trung vị view video dài 30 ngày;
   - 30 % tần suất video vượt trội (≥ 2× trung vị kênh) trong 30 ngày;
   - 25 % tốc độ tăng: trung vị view/ngày, cộng xu hướng view/ngày video 7 ngày so với 8–30 ngày.

   Giữ **top 20** trong `data/iq/rivals_auto.json`, cập nhật mỗi lần `titi iq daily`, có lịch sử điểm/hạng theo ngày. Kênh rời top
   có trạng thái `dropped` và được giữ lịch sử 30 ngày kể từ lần cuối trong top, sau đó bị bỏ.
5. **`data/iq/rivals.json` chỉ còn `exclude_channel_ids`** (sửa tay, chỉ nhận channelId `UC…`): kênh lạc ngách bị bỏ khỏi báo cáo.
   Kênh của mình (`config/channel.yaml → youtube_channel_id`) tự bị bỏ. Không có lệnh ghim/loại, không có danh sách tên.
- **Hạn mức**:
  - mỗi kênh được đọc tốn khoảng 2 đơn vị (playlist uploads + videos.list, 50 video); `channels.list` 1 đơn vị cho 50 kênh;
  - đọc tối đa `iq.rival_eval_max` (40) kênh/lần, theo thứ tự: đang theo dõi → ứng viên xuất hiện ở nhiều từ khóa/hạng cao;
  - search mới 100 đơn vị/lần.

  Ảnh chụp lượt xem lưu ở `data/iq/rivals/<id>.json`, dùng để tính view/giờ giữa hai lần chạy.
- **Vượt trội**: view ≥ 2× trung vị video dài của kênh, đăng trong 7 ngày. **Motif và mẫu tiêu đề thắng** lấy từ video vượt trội
  trong 30 ngày: n-gram 2–4 từ đã bỏ dấu và bỏ nhãn số/hashtag (lift = tỉ lệ trong nhóm thắng / tỉ lệ trên toàn bộ), cùng các cấu trúc
  `xung_đột_phản_đòn`, `ngôi_thứ_nhất`, `có_số`, `câu_hỏi`… Ngoài ra thống kê tag (`snippet.tags`) và giờ đăng (giờ VN).
- Kết quả đưa sang các bước khác:
  - `data/iq/hot_motifs.json`: n-gram đang thắng (chỉ để đọc; `titi discover` không dùng — chọn truyện chỉ dựa vào Bilibili).
  - `data/iq/rivals_latest.json` → `titi/iq/refs.py: title_refs()` → placeholder `{{TITLE_REFS}}` của `prompts/adapt_seo.md`
    (SEO nháp một lượt sau G2 — `titi/adapt/__init__.py: seo_draft`).

### Chấm tiêu đề trong `titi seo`
- Từ khóa chính và 2–4 từ khóa phụ chọn từ kho iq, lấy các cụm chứa motif (`bible.motif_tags`) hoặc `title_options[].keyword`.
- **Chỉ cụm hợp truyện** (`titles.relevant`, không LLM): lõi cụm = từ bỏ dấu trừ từ dừng và từ vỏ ("truyện", "trọn bộ", "full",
  "về"…); lõi phải ghép được từ các CẶP từ liền nhau có trong truyện (bible, `adapt/content_facts.json`, kịch bản, tiêu đề/tóm tắt R3;
  tối đa max(1, lõi/3) từ lẻ) — "mẹ chồng" cần đúng cụm "mẹ chồng", không nhận "mẹ" và "chồng" rời. Cụm quan hệ hôn nhân (mẹ chồng,
  nàng dâu, con rể, ly hôn…) cần gia phả có hôn nhân. Cụm chỉ có từ vỏ không làm từ khóa chính; seed "trọn bộ" không kéo theo mọi
  cụm "… trọn bộ" của kho. Cụm bị bỏ ghi ở metadata.md ("Bỏ (không hợp truyện)"). Ví dụ full10 (truyện công sở, không hôn nhân):
  trước chọn «truyện về mẹ chồng trọn bộ», giờ «tái sinh báo thù».
- Kiểm cứng ở `seo.plan`: phương án tiêu đề có cụm thực thể ngách (`niche_direct`/`niche_near`: mẹ chồng, hào môn, tổng tài…)
  mà truyện không có → loại; mọi phương án đều sai → dừng.
  Cụm khớp nhiều motif hơn được ưu tiên.
- Điểm mỗi phương án (0–100):
  - có từ khóa chính: 30 (bỏ luật "45 ký tự đầu", 2026-12-01)
  - có từ search intent (docs/AUDIT-DOI-THU.md mục 6): 15
  - độ dài phần móc 30–72 ký tự: 15
  - khác tiêu đề cũ của kênh (`data/registry.json`) và tiêu đề đối thủ: 20
  - giống cấu trúc tiêu đề vượt trội: 20
  - sai luật `check_title`: −40
- Nếu không truyền `--title`, chọn phương án điểm cao nhất. Ở DUYỆT 2 vẫn đổi được bằng `--title i`. Dòng đầu mô tả luôn chứa từ khóa
  chính (thiếu thì máy nối thêm "– Từ khóa"). Từ khóa phụ trong tóm tắt **chỉ được kiểm và cảnh báo**, máy không viết lại.
- Tag = biến thể nhãn số + từ khóa chính/phụ (có dấu và không dấu) + từ khóa phương án + motif. Hashtag vẫn theo `build_hashtags`.
- Điểm, lý do, từ khóa và giờ đăng đề xuất ghi vào `upload/metadata.md` (mục "SEO (titi iq)") và `metadata.json`.

### Giờ đăng
- Khung 2 giờ tốt nhất tính theo giờ đăng của video vượt trội đối thủ, cộng dữ liệu kênh mình nếu có. Dữ liệu kênh mình là view/ngày
  so với trung vị, lấy từ `titi iq audit` → `data/iq/own_videos.json`, và nặng gấp đôi dữ liệu đối thủ.

### Sau khi đăng
- `titi iq track` ghi một ảnh chụp lượt xem vào `data/iq/track/<id>.json`, rồi so view/giờ với trung vị kênh mình ở mốc khoảng 48 giờ.
  Mốc này cần ≥ 3 video đã track; chưa đủ thì dùng ước lượng từ `audit`.
- Đã đăng nhập OAuth thì gọi `yt-reach show` và `yt-report video --moc 24h|7d --project stories/<id>` để lấy CTR, giữ chân ở 0:30
  và điểm rơi.
- Gợi ý:
  - CTR < 4 % (hoặc chưa có CTR mà view/giờ < 0,5× trung vị): đổi thumbnail/tiêu đề bằng Test & Compare. Kèm sẵn 2 tiêu đề điểm cao
    còn lại và 2 chữ thumbnail khác từ `seo_draft`.
  - Giữ chân ở 0:30 < 70 %: sửa hook.
  - Điểm rơi ≥ 8 %: chỉ ra câu thoại và nhịp tại đó (`timeline.json`).
- Mỗi lần chạy thêm một dòng vào `data/SO-LIEU.md` (bảng "Theo dõi 48 giờ đầu"). Bảng `yt-report --append` nằm cuối file.

### Audit
- Đọc kênh mình từ `config/channel.yaml → youtube_channel_id` hoặc `youtube_handle`. Để trống thì `audit` báo cần điền và dừng.
- Với mỗi video, kiểm:
  - nhãn `| Ti Ti Audio Số N` (`check_title`)
  - chương: có 0:00, ≥ 3 chương, cách nhau ≥ 10 s (Shorts không kiểm)
  - hashtag: 2 hashtag cố định đứng đầu, tổng ≤ 5, không dấu
  - tag: có tag và có `ti ti audio số N`
  - dòng đầu mô tả: có, không lặp tiêu đề, không có câu cấm, có từ khóa
  - video nằm trong ít nhất một danh sách phát

## Hạn mức (YouTube Data API: 10.000 đơn vị/ngày/project, reset 0 giờ giờ Thái Bình Dương ≈ 14–15 giờ VN)
- `search.list` tốn 100 đơn vị, mỗi lệnh `list` khác tốn 1 (cùng bảng giá với `tools/yt/yt-lib.mjs`).
- Python tự đếm và ghi sổ theo ngày ở `data/iq/quota.json` (`by.iq`, `by.discover`). `titi discover` mặc định không dùng đơn vị nào;
  chỉ `titi discover --vn` (tham khảo top 5) ghi vào `by.discover`.
- Các mức trần:
  - `iq.daily_quota_budget` (6000): iq tự dừng khi chạm mức này.
  - `iq.max_competition_per_day` (12 cụm): mỗi cụm tốn khoảng 102 đơn vị. Ưu tiên từ khóa gốc rồi đến cụm gợi ý hạng cao
    (`iq.competition_per_seed`). Kết quả đo cache 7 ngày (`data/iq/cache/competition.json`).
- Ước tính một ngày:
  - `daily`: phát hiện đối thủ khoảng 80–100 đơn vị (40 kênh) + search mới tối đa 8 × 102 nếu cache của keywords thiếu.
  - 6 từ khóa theo dõi × 3 cụm: khoảng 1.200 đơn vị; bị cắt ở 12 cụm/ngày.

## Giới hạn
- Nhu cầu là **ước lượng**, không phải lượng tìm kiếm thật (xem đầu trang). Gợi ý tìm kiếm thay đổi theo ngày và theo người.
- Google Trends qua pytrends hay bị chặn (429). Repo không cài sẵn pytrends; muốn dùng thì chạy `pip install pytrends`.
- Không API nào cho xem CTR hay giữ chân của kênh khác. Số đăng ký công khai bị làm tròn.
- Lọc ngách và định dạng hình dựa trên từ khóa trong chữ. Kênh truyện ma/radio có thể lọt vào nhóm "đối thủ gần"/"trực tiếp"; thêm channelId vào `exclude_channel_ids` nếu không muốn.
- Phân loại cấu trúc tiêu đề và n-gram dựa trên quy tắc đơn giản (bỏ dấu, bỏ nhãn số). Cần người đọc lại trước khi áp dụng.
- `data/iq/cache/`, `data/iq/rivals/`, `data/iq/track/` là cache theo máy. Nên thêm vào `.gitignore`.
