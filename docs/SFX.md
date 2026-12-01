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

## Sinh âm bằng Stable Audio Open (ComfyUI, chạy trên máy)
```powershell
start_comfy.bat
titi sfx gen lobby -n 4          # → _inbox/lobby/cand_NN.flac, rồi review / accept như trên
```
- Model: `ComfyUI/models/checkpoints/stable-audio-open-1.0.safetensors` (4,85 GB) + bộ mã hóa chữ
  `ComfyUI/models/text_encoders/t5-base.safetensors` (892 MB, google-t5/t5-base). Workflow node chuẩn:
  `config/comfy_audio_workflow.json` (CheckpointLoaderSimple, CLIPLoader `stable_audio`, ConditioningStableAudio,
  EmptyLatentAudio, KSampler 50 bước, VAEDecodeAudio, SaveAudio) với chỗ thay `%PROMPT%` `%NEG%` `"%SEED%"` `"%SECONDS%"`.
- Prompt tiếng Anh tự tạo từ `keywords` của mã trong `sfx_manifest.yaml` + kiểu âm (ENV: field recording liên tục ~45 s;
  FX: một tiếng rời ~4 s; đổi riêng từng mã bằng `gen_seconds`). Negative: không nhạc, không giọng nói. Tối đa 47 s.
- Model giỏi hiệu ứng/âm nền, kém nhạc và giọng hát; chỉ hiểu tiếng Anh. Luôn nghe `review.wav` trước khi nhận.

**Giấy phép**
- **Stable Audio Open 1.0: Stability AI Community License.** Dùng thương mại được khi doanh thu năm (gộp cả công ty liên kết)
  **< 1 triệu USD**; dùng cho mục đích thương mại thì **phải đăng ký** tại stability.ai/community-license (chủ kênh tự đăng ký).
  Vượt ngưỡng → giấy phép chấm dứt, cần bản Enterprise. Âm sinh ra thuộc về người dùng (đầu ra không phải "sản phẩm phái sinh");
  ghi "Powered by Stability AI" chỉ bắt buộc khi phân phối lại model/dịch vụ dùng model. Chính sách sử dụng cấm vi phạm quyền
  sở hữu trí tuệ, mạo danh và đánh lừa người xem rằng nội dung do người làm.
- **t5-base: Apache 2.0.**
- `sources.json` ghi `provider: stable_audio_open`, seed, prompt và đường dẫn giấy phép cho mỗi file nhận vào.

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

## Luật dùng (máy áp dụng khi trộn) — chốt 11/2026 theo góp ý chủ kênh
Góp ý trên bản thử 10 phút: *"nền ồn, vô nghĩa, nhiều tiếng đùng đoàng, quá to; chỉ cần tiếng động cần thiết — mở cửa,
mưa, sấm, xe, điện thoại rung, gõ cửa, gõ bàn…; chỗ chuyển cảnh có tiếng đùng đùng không rõ là gì"*.

- **Âm nền (ENV) BẬT LẠI từ 12/2026** (lệnh chủ kênh "giọng và âm thanh", chi tiết `docs/AUDIO.md`): mỗi `[SCENE:…]` có ENV
  theo `config/scenes.yaml → env` (`[ENV:mã]` trong cảnh ghi đè; mã thiếu âm → `room_tone`), luôn dưới giọng và tự hạ khi có lời
  (ducking theo timeline câu), đổi cảnh crossfade mềm, kẹp đỉnh nền; mức nền chọn một lần bằng `tools/mix_levels.py`
  (`nho`/`vua`/`ro` → `mix.env_level`). Bộ kiểm chuyển cảnh trong `mix.json → transitions` bắt mọi bước nhảy năng lượng
  (tiếng "đùng"). `[NL]`, `[AD_BREAK]`, `[LOOP_*]`, `[REHOOK]` không chèn âm gì; `[IM_LẶNG]` tắt cả nền.
- Nghe nhanh cả thư viện để loại file dở: `python tools/sfx_listen.py` → `.cache/sfx_listen/{fx,env}.mp3` + `index.md`
  (mỗi file: giọng đọc "số N, mã" + 5 giây âm), rồi `titi sfx reject <mã>` cho file cần bỏ.
- **Chỉ SFX trong danh sách cho phép: `config/sfx_whitelist.yaml`** (`allowed`). Đó là tiếng động cụ thể đang thật sự
  xảy ra trong truyện — cửa mở/đóng/gõ cửa, gõ/đập bàn, ly vỡ, rót trà, giấy, bút, tiền, bàn phím, vali, chuông/rung/tin
  nhắn/cúp máy điện thoại, bước chân, cái tát, xe đỗ/cửa xe/phanh/nổ máy, mưa táp kính, sấm, đồng hồ, máy đo tim, chuông chùa.
  Lấy danh sách bằng code: `from titi.sfxlib import whitelist, banned`.
- **Bị bỏ** (`banned`): `sting`, `reveal_boom`, `whoosh_soft`, `heartbeat`, `crowd_murmur`, `crowd_gasp`, `cry_sob` — âm
  kịch tính/trừu tượng, âm nền, tiếng người giả. Tag ngoài danh sách: timeline bỏ (không chừa 0,7 s nghỉ), ghi vào
  `timeline.json → sfx_dropped` và `audio/mix.json → sfx_dropped`. Mã được phép mà thư viện chưa có âm: bỏ + ghi lý do
  (không làm hỏng bước audio).
- **Mức SFX** (khóa `mix.*`, mặc định trong `titi/mix.py → MIX_DEFAULTS`):
  - lọc trầm 4 cực ở 100 Hz (`sfx_highpass_hz`) — không còn tiếng "ầm/đùng";
  - RMS của 400 ms to nhất (kiểu momentary — tiếng gõ/sập có đuôi dài nên không lấy RMS trung bình) = mức giọng
    (`tts.line_target_rms_db`, −20 dBFS) + `sfx_rel_db` (**−12 dB**) + `gain_db` riêng của mã (−3 dB cho sập cửa, đập
    bàn, ly vỡ, tát, sấm) → ≈ −32 dBFS trước master, tức luôn thấp hơn giọng ≥ 12 dB sau master;
  - đỉnh ≤ `sfx_peak_db` (**−16 dBFS** trước master; đỉnh giọng ≈ −6) — vượt thì hạ cả tiếng, không cắt đỉnh;
  - dài ≤ `max_s` của mã (mặc định `sfx_max_s` 4 s), fade-in 5 ms, fade-out 150 ms;
  - đặt vào khoảng nghỉ ngay sau câu có tag; không ducking (SFX đã nhỏ hơn giọng 12 dB).
- **Master** (`audio.master`): một độ lợi tĩnh lên `mix.master_lufs` (−14 LUFS) + bộ giới hạn nhìn trước (alimiter, lấy
  mẫu ×4 để xấp xỉ đỉnh thật) chặn ở `mix.master_tp` (−1,5 dBTP). Không dùng `loudnorm` nữa: thiếu khoảng đỉnh là
  loudnorm tự rơi về chế độ động (nén/bơm). `audio/mix.json → master` ghi LUFS, đỉnh thật, độ lợi và % mẫu bị giới hạn.
- Biến thể: trong truyện xoay vòng hết mới lặp; không lặp liền file vừa dùng (`assets/sfx/usage_log.json`).

## Giọng (hậu kỳ từng câu, `titi/tts.py → _post`) — đo trên bản thử 10 phút `001-thu-that`
| nguồn "giọng méo" nghi ngờ | đo được | xử lý |
|---|---|---|
| Âm nền giả (e2e sinh nhiễu nâu khi thư viện thiếu ENV) dưới giọng | ngoài câu thoại RMS −22,1 dBFS (giọng −16,0) — nền chỉ thấp hơn giọng 6 dB; năng lượng < 120 Hz ngoài câu −23,2 dBFS (gần hết là ầm trầm), trong câu −27,5 dBFS | bỏ ENV hẳn |
| `loudnorm` rơi về chế độ động | trước master: −21,64 LUFS, đỉnh mẫu −5,07 dBFS → cần +7,64 dB nhưng trần −1,5 dBTP → chế độ động; độ lợi thực áp lên giọng chỉ +4,7 dB, dao động 3,1…5,1 dB giữa các câu, trong một câu trung vị 0,5 dB / p90 1,75 dB (bơm) | `audio.master`: độ lợi tĩnh + giới hạn đỉnh thật |
| Đổi cao độ bằng `asetrate` (nhân vật thứ 3 cùng slot ×0,94, `NỮ_già` ×0,97) | 11/196 câu (Khang = Hải Đăng ×0,94): F0 ×0,941 **và formant ×0,947** → giọng "méo mặt"; rubberband giữ formant cũng chỉ còn ×0,960 | bỏ đổi cao độ: nhân vật vượt số giọng của slot lấy `spare_voices` (preset cùng giới chưa dùng); `NỮ_già` bỏ pitch 0,97; đổi cao độ chỉ còn là đường lui (rubberband giữ formant) |
| Kẹp đỉnh `np.clip(±0,99)` sau chuẩn mức | 0/196 câu chạm (đỉnh cao nhất −1,7 dBFS) — không phải nguyên nhân | thay bằng hạ cả câu khi đỉnh > `tts.line_peak_db` (−1 dBFS) |
| Cảm xúc `thì_thầm` −7 dB rồi chuẩn hóa | 2 câu, đỉnh −11,7 dBFS, CER 0 — không méo | giữ |
| Tín hiệu VieNeu `[thở dài]`/`[cười]` | không có câu nào trong bản thử dùng (khóc/vui = 0 câu) | giữ, nghe lại khi có |

**Tốc độ ×1,1** (`config/voices.yaml → speed: 1.10`, nhân với `emotion_style.speed`): VieNeu v3 Turbo không có tham số
tốc độ gốc → đổi tốc độ sau khi đọc. So trên 18 câu VieNeu thật (6 giọng): méo khứ hồi ×1,1→÷1,1 (log-mel, dB) và CER
Whisper của bản ×1,1 (bản gốc 0,018):

| cách | méo khứ hồi | CER ×1,1 (max) |
|---|---|---|
| `atempo` (WSOLA, ffmpeg) — **chọn** (`tts.stretch: atempo`) | 3,19 | **0,017** (0,114) |
| rubberband mặc định | 3,17 | 0,034 (0,209) |
| rubberband khung ngắn + giữ formant | 3,02 | 0,033 (0,154) |
| rubberband mixed/soft | 3,81 | 0,028 (0,143) |
| rubberband smooth/independent | 6,63 | 0,032 (0,143) |

Phổ ngang nhau, nhưng rubberband (vocoder pha) làm Whisper nghe sai gấp đôi → atempo rõ chữ hơn cho giọng nói.

**VRAM**: đọc + chấm Whisper chạy trong tiến trình con (`tts.subprocess`, mặc định bật) → xong bước giọng tiến trình chính
giữ 0 MiB VRAM. **Từ điển phát âm**: `config/lexicon.yaml` (từ mượn/viết tắt → cách đọc Việt, chỉ cho TTS).
