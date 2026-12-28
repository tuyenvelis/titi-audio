# Giọng: một giọng narrator (clone) cho cả dẫn và thoại

Chủ kênh 12/2026: cả truyện đọc bằng **một giọng** (`config/voices.yaml → narrator`). TTS chỉ có đường này (không còn
chế độ nhiều giọng, slot nhân vật, clip theo cảm xúc hay `voices preview`). Mọi tag `[DẪN]` / `[NAM:…]` / `[NỮ:…]` đọc
bằng giọng đó. Kịch bản không đổi cú pháp; tag thoại vẫn điều cảm xúc và nhịp.

**Không còn giọng dự phòng** (17/12/2026 bỏ VieNeu): `narrator.voice` là clip WAV thiếu hoặc không đọc được → bước giọng
báo lỗi, `titi doctor` báo mục `giọng narrator` (và `ref_text`) chưa đạt. Mã băm cache câu theo nội dung clip (`ref_sig`).

## TẮT soát Whisper sau TTS (chủ kênh 09/12/2026)

`tts.asr_check: false`: giọng đọc đã chuẩn sau nhiều lần thử nên bỏ bước Whisper nghe lại từng câu. Hệ quả: không đo CER, không
đọc lại câu nghi lỗi, không gom đoạn (gom cần Whisper tách mốc), không đọc chồng; mỗi câu đọc một lần theo lô `batch_size`.
Các mục Gom đoạn / Đọc lại câu nghi lỗi / Đọc chồng dưới đây chỉ còn hiệu lực khi bật lại `asr_check`. Ngoại lệ: engine
OmniVoice vẫn gom đoạn, tách câu ở khoảng lặng (mục OmniVoice).

**Câu bị nuốt** (thiếu ≥ `max_missing_words` chữ liền, thường là im mấy giây đầu câu): các vòng đầu đọc lại nguyên câu; vòng cuối
(`max_retakes`) máy tách theo dấu câu, đọc từng mảnh, cắt lặng ở mép rồi ghép (`split_gap_s`). Câu đủ chữ không bị tách (chủ kênh 28/12/2026).

## OmniVoice — engine mặc định từ 17/12/2026 (`tts.engine: omnivoice`)

Chủ kênh nghe Chương 1 truyện thử 3 đọc bằng OmniVoice (k2-fsa) clone **giọng mẫu 1** (`D:\TI TI AUDIO\giong-mau-1.m4a`) →
"đọc oke", rồi bỏ hẳn VieNeu (gỡ gói, model, code): `tts.engine` chỉ còn `omnivoice` | `dummy`.

**Cài đặt** (venv RIÊNG vì OmniVoice cần torch 2.8, khác venv titi):
```
py -3.12 -m venv engines/omnivoice-venv
engines/omnivoice-venv/Scripts/python -m pip install torch==2.8.0+cu128 torchaudio==2.8.0+cu128 --extra-index-url https://download.pytorch.org/whl/cu128
engines/omnivoice-venv/Scripts/python -m pip install omnivoice soundfile
```
Đường dẫn Python khai ở `tts.omnivoice.python`. `titi doctor` kiểm có file. Lần chạy đầu tự tải mô hình (~4 phút).

**Cách chạy:** `OmniEngine` mở `titi/omni_worker.py` bằng Python của venv đó, chỉ một lần cho mỗi bước giọng: nạp mô hình một
lần, gửi chữ qua stdin, nhận `.npy`. Worker tắt toàn bộ hậu kỳ của OmniVoice; titi tự cắt lặng và chuẩn mức ở `_post`.

**Bẫy đã gặp (đừng bật lại):**

| Mặc định / cách làm | Hậu quả | Cách xử lý |
|---|---|---|
| Đọc cả bài một lượt (~144 s) | tiếng lảm nhảm, không thành chữ (mô hình học câu ngắn) | đọc theo câu / đoạn gom ≤ ~15 s |
| Tự chia khúc khi văn bản ước dài > 30 s (`audio_chunk_threshold`), khúc ~15 s, cắt ở cả dấu phẩy | cắt giữa câu | mỗi lượt gửi đúng một câu / đoạn, ngưỡng đặt rất lớn |
| `cross_fade_chunks` giảm âm 0,1 s cuối khúc trước và tăng âm 0,1 s đầu khúc sau, đè lên tiếng nói | mất tiếng ở chỗ nối | không để OmniVoice tự chia |
| `remove_silence`, `fade_and_pad_audio` | rút chỗ nghỉ > 1 s, fade đè lên tiếng nói | `postprocess_output=False`, fade/pad = 0 |
| `transformers` tự tải `liger-kernels` từ HuggingFace | lỗi thiếu triton trên Windows | `use_kernels=False` + `USE_HUB_KERNELS=0` |
| Clip mẫu cụt đuôi (còn tiếng ở mẫu cuối) hoặc `ref_text` lệch tiếng | nuốt chữ đầu câu; tiếng chớp 35–120 ms ở đầu MỌI câu | cắt clip trong khe lặng thật, `ref_text` đúng từng chữ |
| `speed` 1.0 | ước độ dài hụt → nén câu, bỏ chữ | `tts.omnivoice.speed: 0.9` |

**Gom câu ngắn liền nhau (không cần Whisper):** với OmniVoice, bước giọng gom như mục Gom đoạn bên dưới (`voice_group`: cùng
người nói, cùng cảm xúc, tối đa 3 câu / 12 giây) kể cả khi `asr_check` tắt. Câu ngắn sát nhau vì vậy đọc chung một luồng, không
đọc rời. Mốc cắt giữa các câu (`voice_group.silence_cuts`): khớp theo thứ tự dãy dấu câu của chữ (phẩy, chấm, ranh giới
câu) với dãy khoảng lặng của tiếng, cả hai trên trục thời gian có tiếng (đã trừ chỗ lặng). Mô hình ngừng giữa câu thì khoảng
lặng đó bị bỏ qua; đọc liền qua dấu phẩy thì dấu đó bị bỏ qua. Ranh giới câu nào không khớp được khoảng lặng lệch ≤ max(0,35 s,
10%) thì đoạn lùi về đọc từng câu, không cắt nhầm giữa câu. Đo 17/12/2026: 27/27 đoạn tách đúng; Whisper tách mốc chỉ 22/27, nên
khi bật `asr_check` Whisper chỉ là dự phòng cho mốc cắt và dùng để đo CER từng câu.

**Bỏ câu ngẫu nhiên (đo 17/12/2026):** OmniVoice thỉnh thoảng bỏ trọn một câu, khoảng 1–3% số câu. Không do câu ngắn hay do chia:
đọc lại đúng đoạn đó nhiều lần thì có lần đủ, có lần thiếu. Đoạn "Tôi kê lại cẩn thận. Trong đầu vang lên…" bỏ câu giữa 3/10 lần
với mặc định. `position_temperature: 0` (điền tiếng theo thứ tự chắc nhất) đưa đoạn đó về 0/30, nhưng cả 157 câu thì mất 4–5 câu
ở chỗ khác (mặc định mất 1), nên không dùng. Không tham số nào hết được lỗi này; chỉ có nghe lại rồi đọc lại đúng câu thiếu
(`asr_check`) mới chặn được: 157 câu → 0 câu thiếu sau một vòng đọc lại 4 câu, đổi lại thời gian máy ×1,75 (615 s so với 351 s).

**Giọng mẫu 1** (đo 17/12/2026): 40 phút giọng nữ kể truyện, cao độ trung vị 214 Hz. Nói 352 âm tiết/phút khi có tiếng. Chỗ
nghỉ là lặng tuyệt đối chèn theo dấu câu: phẩy ~0,15 s, ?/! ~0,35 s, chấm ~0,53 s. Clip dùng là 8,6 s ở phút 38:37, bốn câu
trọn, hai mép lặng tuyệt đối (`narrator` trong `config/voices.yaml`).

## Clone — `titi voices clone`

```
titi voices clone --sample <file mẫu> --consent <file đồng ý> [--owner "Tên người đồng ý"] [--name narrator]
titi voices clone --sample <file mẫu> --ai-generated [--name narrator]     # giọng AI tổng hợp do chủ kênh cung cấp
```

- Giọng người thật: thiếu `--consent`, file không có hoặc rỗng → lỗi, không làm gì. `--ai-generated` bỏ yêu cầu này.
- Chép mẫu (+ file đồng ý) vào `assets/voices/private/` (git ignore), ghi `private/manifest.json`: nguồn, `source_kind`
  (`ai_generated` | `human_consented`), sha1 mẫu/đồng ý/tham chiếu, ngày, người đồng ý, đoạn đã chọn.
- Clip phải kết thúc trong khe lặng thật và `ref_text` khớp từng chữ (OmniVoice: lệch lời → nuốt chữ đầu câu; mẫu cụt đuôi →
  tiếng chớp đầu mọi khúc) — soát lại lời Whisper bằng tai.
- Xử lý (ffmpeg): mono, `clone.sample_rate`, cắt lặng đầu/cuối (`clone.silence_db`), chuẩn RMS (`clone.target_rms_db`, đỉnh ≤ `clone.peak_db`).
- Chọn đoạn tham chiếu: cắt tại chỗ nghỉ, dài trong `clone.ref_seconds`, loại đoạn clipping; điểm = SNR so nền ồn − độ dao
  động năng lượng + tỉ lệ khung có tiếng + độ dài (`clone.score_weights`). Lời bằng faster-whisper (`tts.asr_model`).
- Ghi khối `narrator:` trong `config/voices.yaml` (trỏ `private/<name>_ref.wav` + `ref_text`) và mục **Giọng clone** trong
  `docs/LICENSES.md` (giữa hai dấu `titi:voice-clone`, không sửa tay): nguồn mẫu, sha1, đồng ý/quyền dùng, ngày, và nhắc
  xác minh giấy phép thương mại OmniVoice (với giọng AI: thêm nhắc điều khoản dịch vụ đã tạo giọng mẫu) trước khi bật kiếm tiền.

## Nghe thử — `titi voices test [--name narrator]`

Đọc đoạn kiểm tra cố định `voices.yaml → test_passage` (chung mọi giọng: dẫn, đối đáp nam/nữ, câu hỏi, số, cảnh căng)
→ `.cache/voice_test/<name>.mp3` (+ `.wav`, từng câu trong `<name>/`, báo cáo `<name>.json`) và CER Whisper từng câu
(như bước voice; ngưỡng `tts.max_cer`). Giữ `gpu_lock`.

## Cảm xúc trên một giọng

`emotion_style` (speed, gain_db = 0, pause_s, tín hiệu `[thở dài]`/`[cười]`) vẫn áp cho tag thoại, nhưng độ lệch so với trung
tính nhân `single.style_scale` (biến thiên nhẹ); `single.dialogue` thêm lệch chung cho mọi câu thoại; `single.cues` bật/tắt tín
hiệu — đang TẮT (chủ kênh 02/12/2026: thẻ `[cười]`/`[thở dài]` làm méo chữ; review/voice/BAO-CAO-GIONG.md). `pause_s` = lặng thêm cuối câu. Các số này do người vận hành chọn sau khi nghe `titi voices test`.

**Âm lượng đều (chủ kênh 03/12/2026).** Cảm xúc KHÔNG đổi độ lớn: mọi `gain_db` trong `voices.yaml` (kể cả `single.dialogue`) = 0.
Lưới chắc chắn ở bước trộn: `mix.render` (và `shorts.build_audio`) chuẩn từng câu về `tts.line_target_rms_db` (`audio.level_line`,
RMS phần có tiếng, đỉnh ≤ `peak_db`) — câu đọc lẻ, câu cắt từ đoạn gom, câu thì thầm đều ra cùng mức; master chỉ còn gain tĩnh +
limiter chung. `mix.json → line_level` ghi mức đích, dung sai `tts.line_level_tol_db` (2 dB) và các câu lệch; qa cảnh báo kèm số câu.

## Từ điển phát âm — khớp đúng hoa thường (chủ kênh 03/12/2026)

`textnorm.apply_lexicon`: mục VIẾT HOA (`AI`, `CEO`, `TP.HCM`) chỉ khớp đúng chữ viết hoa; mục thường khớp mọi hoa thường nhưng KHÔNG
bao giờ thay một chữ mà dạng thường là âm tiết tiếng Việt ("ai", "anh"…). Câu hét viết hoa toàn bộ: mục viết hoa trùng âm tiết Việt
không áp. Mục từ G0 (`localization.loanwords`) trùng âm tiết Việt chỉ nhận dạng VIẾT HOA (`textnorm.lexicon_key`).
Trước khi đọc, bước giọng so `text` với `norm` từng câu (`textnorm.changed_vn_words`): có chữ Việt bị đổi → lỗi chặn, không đọc câu nào.
CER (Whisper) so với câu GỐC (`text`, quy đổi lại bằng từ điển của truyện) chứ không so với `norm`. Câu CHỈ toàn thán từ ("A a a a!", "Ối!" —
`tts.asr_skip_interjections`) không đo CER: Whisper không có chữ để so (chủ kênh 05/12/2026, p001).

## Gom đoạn (chủ kênh 02/12/2026 — áp từ video KẾ TIẾP; p001 giữ giọng cũ, không đọc lại)

Đọc từng câu rời làm giọng rời rạc, ngắt đều như máy. Từ video kế tiếp, các câu liền nhau được gom thành ĐOẠN đọc một lượt
(`titi/voice_group.py`, ngưỡng ở `config/pipeline.yaml` → `voice_group`), rồi cắt lại thành từng câu nên timeline, mix,
Shorts, .srt, chương không đổi (vẫn một WAV mỗi câu trong `voice/lines/`).

**Luật gom** (`group_runs`)
- Cùng một đoạn khi: liền nhau, cùng người nói (`key` hoặc tag), cùng cảm xúc, không tag nào xen giữa ([NGẮT], đổi cảnh,
  [AD_BREAK], ranh giới Shorts… — mọi sự kiện không phải câu nói đều cắt đoạn); tối đa `max_lines` câu (3) và
  `max_seconds` giây ước tính (12).
- Đổi người nói / đổi cảm xúc / câu nhấn mạnh (kết bằng "!" — trừ "?!" — hoặc mở bằng `emphasis_words`: ai ngờ, hóa ra, bỗng…)
  → đọc riêng. Câu quá dài (> giới hạn âm tiết một lượt đọc) → đọc riêng.
- Câu cụt (≤ `short_syllables` âm tiết) luôn gom vào đoạn bên cạnh cùng người nói (ưu tiên đoạn trước), được vượt trần
  thời lượng tới `max_seconds × short_overflow`.

**Kiểm và lùi** (`titi/tts.py` → `_group_rounds`, `_cut_group`)
1. Đọc cả đoạn → `voice/lines/groups/<băm đoạn>.wav`; Whisper (mốc từng từ) kiểm cả đoạn.
2. Mốc cắt giữa hai câu = điểm giữa từ cuối câu trước và từ đầu câu sau (`align_cuts`, so chữ đã quy đổi như kiểm CER).
   Không khớp được hai từ liền nhau ở ranh giới, hoặc độ dài từng câu lệch xa tỉ lệ âm tiết (`plausible`) → coi là không rõ.
3. CER từng câu (từ Whisper rơi trong khoảng của câu) phải ≤ `tts.max_cer`. Đạt → cắt ra WAV từng câu (fade 5 ms ở mép
   trong). Đoạn trượt hoặc cắt không rõ → **cả đoạn đó** lùi về đọc từng câu (`mode: group_fallback`, có dòng ⚠ trong log);
   câu lẻ vẫn trượt thì xử lý như cũ (đọc lại, cảnh báo).
4. Chỉ bật khi engine thật + `asr_check` bật (không có Whisper thì không kiểm được mốc cắt).

**Nhịp ngắt tự nhiên** (`titi/timeline.py` → `pause_after`, `config/pipeline.yaml` → `timeline.pause`)
- Câu trong cùng đoạn (`joined`) nối liền, không thêm lặng — nhịp do giọng đọc tự tạo.
- Giữa các lượt đọc: `timeline.gaps.line` + cộng/trừ theo dấu cuối câu (`pause.end`: ? ! … ,), câu thoại (`dialogue`), trước
  câu cú lật (`before_twist`, từ `voice_group.emphasis_words`), cộng dao động nhỏ ±`jitter` theo hạt giống cố định (băm
  truyện + số câu) → chạy lại ra đúng như cũ; không dưới `pause.min`.

**Cache theo đoạn**: băm đoạn gồm chữ mọi câu + giọng + tham số hậu kỳ (`GROUP_VERSION`); băm câu thành viên = băm(đoạn, thứ
tự). Sửa một câu → chỉ đoạn chứa câu đó đổi băm và được đọc lại.

**Truyện cũ**: `voice/lines.json` ghi `mode: group` ở đầu. Truyện đã có lines.json không mang dấu này (p001) giữ đọc từng câu
— không đọc lại giọng đã duyệt. lines.json ghi thêm từng câu `mode` (group | group_fallback | single), `joined`, `group`.

## Đọc lại câu nghi lỗi giữ nhịp — `titi voice N --flagged` (chủ kênh 05/12/2026)
- Câu đọc lại được nắn về ĐÚNG độ dài bản cũ: ngắn hơn ≤ `tts.flagged_keep_timing.max_pad_s` → thêm lặng cuối câu; dài hơn
  ≤ ×`max_speedup` → tăng tốc đều (atempo). Mốc thời gian không đổi → video dài dùng lại hình đã dựng (`visual/art.json` cùng
  khóa, chỉ ghép tiếng mới), Shorts giữ điểm cắt và hình.
- Lệch quá trần thì để nguyên bản mới và ghi cảnh báo: mốc thời gian đổi → hình dựng lại như cũ.
- Shorts: điểm cắt (model chọn) chỉ phụ thuộc chữ kịch bản; độ dài câu đổi thì code tính lại tốc độ theo trần
  (`shorts.max_s`), vượt trần kể cả ở tốc độ tối đa mới chọn lại. Hình mỗi Short (không tiếng, đã đè bìa) cache theo khóa
  trang + độ dài + chữ phủ + bìa + mã dựng (`shorts/short_N.cover.key`).

## Rút thời gian — đọc chồng (chủ kênh 05/12/2026; BẬT 06/12/2026 từ truyện kế tiếp, giữ 3 vòng đọc lại)
`tts.overlap: true` (chỉ có tác dụng khi bật `asr_check`): engine + Whisper nạp MỘT lần cho cả bước; engine đọc theo lô (`batch_size`, tự hạ theo
`batch_ladder` khi hết VRAM), Whisper ở luồng riêng kiểm lô vừa đọc; câu nghi sai gom lại đọc lại theo lô tối đa `max_retakes` vòng
(gồm vòng đầu). Hai model thay phiên dùng GPU (`tts.GPU_TURN`): gọi CUDA cùng lúc từ hai luồng làm tiến trình chết native
(0xC0000409, p005 lô 32 đoạn gom) — phần CPU (nạp/cắt/hậu kỳ/CER) vẫn chạy chồng. Whisper chạy GPU chứ không CPU: CPU int8 chậm
~20× (RTF 2,14 so với 0,105). `gpu_lock` chờ khi tiến trình NGOÀI titi chiếm VRAM > `gpu_busy_mib`.
`titi voice N --out THƯ_MỤC`: đọc ra thư mục thử, không đánh dấu bước, không đụng sản phẩm.

Đo p005 (880 câu, 2 370 s audio, RTX 2060 6 GB), ra `.cache/voice_bench/`:

| | cũ (tuần tự, lô 16, 3 vòng) | mới (đọc chồng, lô 32, 2 vòng) |
|---|---|---|
| thời gian máy | 904 s | 699 s (−23 %) |
| RTF (giây máy / giây audio) | 0,381 | 0,295 |
| VRAM đỉnh (cả máy) | 4,0 GB | 5,8 GB |
| câu nghi lỗi còn lại | 9 | 12 |
| đoạn gom đạt | 159/162 | 157/162 |

Bản đo 2 vòng còn nhiều hơn 3 câu nghi lỗi → khi bật (chủ kênh 06/12/2026) GIỮ `max_retakes: 3`; lô 32 (`batch_ladder`
[32, 16, 8, 4, 1]).

**Tự tắt (chủ kênh 06/12/2026):** trong lúc đọc, code đo VRAM cả máy (nvidia-smi mỗi 2 s, `tts._VramPeak`):
- VRAM đỉnh vượt `tts.overlap_max_vram_mib` (5 900 MiB) → dừng đọc chồng ở lô kế, đọc lại TUẦN TỰ cả phần chưa xong;
- tiến trình đọc chồng chết vì lỗi GPU (mã khác 0, vd. 0xC0000409) → chạy lại tiến trình con ở chế độ tuần tự.
Cả hai ghi cảnh báo trong log và `voice/lines.json → overlap_off` (lý do) — truyện đó giữ TẮT ở các lần đọc sau.

**Số đo mỗi lần đọc** (`voice/lines.json → run`, log dòng "số đo giọng"): đọc chồng hay tuần tự, số câu đọc, số lượt câu đọc lại,
VRAM đỉnh (MiB), thời gian GPU / cả bước, giây audio, câu nghi lỗi còn lại. Mốc so: Số 1 (đọc tuần tự, theo đoạn) 726 câu,
2 420 s audio, còn 1 câu nghi lỗi — thời gian và VRAM của Số 1 không được ghi lúc đó, nên so tốc độ với bản đo tuần tự p005 ở
bảng trên (RTF 0,381, VRAM 4,0 GB). Truyện kế tiếp chạy xong thì ghi số đo thật vào đây:

| truyện | chế độ | câu | audio | thời gian máy | RTF | VRAM đỉnh | đọc lại | nghi lỗi còn |
|---|---|---|---|---|---|---|---|---|
| Số 1 (mốc) | tuần tự, theo đoạn | 726 | 2 420 s | — | — | — | — | 1 |
| Số 2 (06/12/2026) | đọc chồng, lô 32, 3 vòng | 927 | 2 297 s | 697 s (GPU 636 s) | 0,30 | 5 785 MiB | 44 lượt câu | 10 |

Số 2: nhanh hơn ~21 % so với tuần tự (RTF 0,30 so với 0,38 p005); VRAM đỉnh 5,8 GB — sát trần 5,9 GB nhưng chưa vượt nên
không tự tắt. Câu nghi lỗi còn 10 (Số 1 còn 1) — nghe đúng mốc ở REVIEW.md khi duyệt 2.


## Mỗi dòng một lượt, độ dài theo âm tiết (chủ kênh 27/12/2026) — thay mục "đọc theo khúc" bên dưới
`tts.raw: true` + `tts.unit: line`:
- Lỗi gốc của đọc theo khúc: OmniVoice là mô hình khuếch tán, PHẢI chốt độ dài trước khi sinh; bộ ước sẵn đếm chữ cái (dấu phẩy
  ~25 ms) → hụt với tiếng Việt → nén, nuốt chữ ("Một, hai, ba. Đếm chậm" → "hai bát"; p7 28/153 khúc bỏ ≥ 2 chữ liền).
- Mỗi dòng kịch bản = MỘT lượt đọc trọn (dòng dài nhất p6/p7 ~22 s), không tự chia khúc, không cắt lặng giữa câu, không fade,
  không đệm. Độ dài đưa vào (`duration`) = âm tiết × `pace.syllable_s` + dấu phẩy × `comma_s` + dấu kết câu giữa dòng × `stop_s`
  + `edge_s` (khớp giọng mẫu: 39 âm tiết / 8,35 s).
- Chữ vào engine chỉ còn chữ + `. , ? ! ...`; `:` `;` ngoặc đơn, gạch ngang → dấu phẩy; ngoặc kép, gạch nối bỏ (`tts_punct`).
- Tag kịch bản không vào engine (chỉ để chọn hình/Short/lint). Engine ra 24 kHz; quy trình đặt cứng 48 kHz (`audio.SR`) nên đổi lên 48 kHz — quy trình chỉ có giọng, không nhạc/SFX.

## Đọc theo khúc + soát (chủ kênh 18/12/2026) — đã thay
`tts.raw: true` + `tts.unit: scene` + `tts.asr_check: true` (`titi/voice_scene.py`):
- Đã thử "đọc cả cảnh một lượt" (sáng 18/12): OmniVoice tự chia văn bản > 30 s thành khúc ~15 s, cắt cả ở dấu phẩy, nối bằng lặng
  0,3 s + cross-fade → giật cục, âm lạ; tốc độ mặc định 1,0 → nhanh, nuốt chữ; không soát → lọt lỗi. Bỏ.
- Mỗi cảnh chia thành KHÚC câu liền nhau ≤ `tts.chunk_s` (25 s ước), chỉ ngắt ở ranh giới câu. Mỗi khúc = MỘT lượt OmniVoice mặc
  định + giọng mẫu + tốc độ `tts.omnivoice.speed` (0,9). File khúc giữ nguyên (48 kHz mono), nối nhau (nghỉ `gaps.line`, đổi
  cảnh `gaps.scene`); không cắt câu, không chuẩn mức, không fade, không cảm xúc.
- Soát: Whisper nghe từng khúc, CER so chữ kịch bản; khúc > `tts.max_cer` đọc lại đúng khúc đó, tối đa `tts.max_retakes` lượt,
  giữ bản tốt nhất; còn vượt → cờ trên các câu của khúc (REVIEW.md liệt kê kèm mốc).
- Mốc từng câu là ước (âm tiết + chỗ lặng gần nhất) cho phụ đề / Short / QA. Short = phần liền của các file khúc, không tăng tốc.
- Chỉ còn master cả bản trộn về −14 LUFS (một độ lợi tĩnh + giới hạn đỉnh thật).
