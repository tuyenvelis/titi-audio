# 20 câu tệ nhất (2 video luyện tập 005 + 006)

Điểm `badness` = 3·min(CER,0,5)/0,12 + 1,5·|ln(tốc độ/trung vị)|/ln1,3 + 1·(lặng giữa câu >0,6 s, lặng đầu/cuối >0,3 s, theo phần vượt) + 1·(z độ phẳng phổ >3)/3 + (z năng lượng >8 kHz >3)/6 + 0,5·(lệch mức RMS so với đích −20+gain_db, z>3 + clipping). Chi tiết ở co_che.md §Đo đạc.

Thời điểm = `timeline.json` lines[].start (final.mp4 ghép mix.wav từ 0 s, không lệch).

| # | truyện | câu (idx/i/dòng) | thời điểm | emotion·speed | tiếng | thời lượng | CER | tiếng/s (×trung vị) | lặng giữa max | đỉnh dBFS | z phẳng/HF | badness |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 005-tap1-luatmoi | 439/509/L510 | 24:27.2 | mỉa_mai·1.089 | 4 | 1.47s | 0.111 | 2.72 (0.55) | 0.40s | -9.6 | 1.6/3.1 | 6.16 |
| 2 | 005-tap1-luatmoi | 88/103/L104 | 04:53.3 | mỉa_mai·1.089 | 10 | 2.74s | 0.123 ⚑ | 3.65 (0.74) | 0.36s | -8.5 | -0.4/2.0 | 4.77 |
| 3 | 005-tap1-luatmoi | 273/314/L315 | 13:51.0 | bình_thường·1.1 | 4 | 0.85s | 0.154 ⚑ | 4.69 (0.96) | 0.04s | -8.4 | -0.0/1.3 | 4.11 |
| 4 | 005-tap1-luatmoi | 294/336/L337 | 15:14.8 | mỉa_mai·1.089 | 7 | 2.14s | 0.057 | 3.27 (0.67) | 0.22s | -8.0 | 0.3/1.3 | 3.74 |
| 5 | 006-tap2 | 294/337/L338 | 18:31.9 | bình_thường·1.1 | 4 | 0.69s | 0.111 | 5.83 (1.18) | 0.04s | -6.4 | 0.4/-1.1 | 3.73 |
| 6 | 005-tap1-luatmoi | 5/9/L10 | 00:20.9 | bình_thường·1.1 | 9 | 2.02s | 0.123 ⚑ | 4.45 (0.91) | 0.18s | -7.8 | 0.9/0.6 | 3.63 |
| 7 | 006-tap2 | 35/41/L42 | 01:31.9 | bình_thường·1.1 | 3 | 0.57s | 0.143 ⚑ | 5.30 (1.08) | 0.02s | -10.0 | -1.6/-1.2 | 3.58 |
| 8 | 005-tap1-luatmoi | 16/22/L23 | 01:02.8 | bình_thường·1.1 | 5 | 1.03s | 0.135 ⚑ | 4.83 (0.98) | 0.04s | -11.6 | -2.1/-1.3 | 3.46 |
| 9 | 006-tap2 | 284/325/L326 | 18:01.4 | bình_thường·1.1 | 9 | 2.10s | 0.107 | 4.30 (0.87) | 0.30s | -6.6 | -0.4/0.8 | 3.46 |
| 10 | 006-tap2 | 69/76/L77 | 03:57.1 | lạnh_lùng·1.0835 | 12 | 2.52s | 0.129 ⚑ | 4.77 (0.97) | 0.06s | -8.1 | 1.1/0.8 | 3.42 |
| 11 | 005-tap1-luatmoi | 184/212/L213 | 08:36.9 | bình_thường·1.1 | 4 | 0.75s | 0.111 | 5.30 (1.08) | 0.06s | -8.0 | 2.7/0.5 | 3.31 |
| 12 | 005-tap1-luatmoi | 35/43/L44 | 02:01.4 | bình_thường·1.1 | 4 | 0.78s | 0.120 | 5.13 (1.05) | 0.00s | -5.4 | 1.5/3.1 | 3.27 |
| 13 | 006-tap2 | 118/134/L135 | 07:06.6 | bình_thường·1.1 | 6 | 1.39s | 0.100 | 4.32 (0.88) | 0.04s | -7.0 | -1.2/-1.2 | 3.25 |
| 14 | 006-tap2 | 584/654/L655 | 33:31.6 | bình_thường·1.1 | 10 | 2.40s | 0.088 | 4.17 (0.85) | 0.28s | -8.3 | -1.5/-1.0 | 3.15 |
| 15 | 006-tap2 | 248/284/L285 | 15:55.3 | bình_thường·1.1 | 7 | 1.71s | 0.083 | 4.09 (0.83) | 0.22s | -6.4 | -0.1/0.2 | 3.13 |
| 16 | 005-tap1-luatmoi | 144/165/L166 | 06:58.8 | bình_thường·1.1 | 6 | 1.36s | 0.100 | 4.42 (0.90) | 0.04s | -8.2 | -2.0/-1.3 | 3.09 |
| 17 | 005-tap1-luatmoi | 381/436/L437 | 20:34.0 | bình_thường·1.1 | 6 | 1.31s | 0.095 | 4.57 (0.93) | 0.02s | -7.2 | 1.4/4.5 | 3.03 |
| 18 | 006-tap2 | 87/97/L98 | 05:00.7 | bình_thường·1.1 | 11 | 2.44s | 0.100 | 4.51 (0.92) | 0.34s | -9.0 | -1.5/-0.7 | 3.00 |
| 19 | 006-tap2 | 504/568/L569 | 29:30.7 | bình_thường·1.1 | 9 | 1.70s | 0.103 | 5.31 (1.08) | 0.08s | -7.3 | 0.6/1.3 | 3.00 |
| 20 | 006-tap2 | 296/339/L340 | 18:36.0 | bình_thường·1.1 | 6 | 1.36s | 0.095 | 4.42 (0.90) | 0.26s | -7.2 | 1.2/-0.5 | 2.99 |

## Chữ + lý do

1. **005-tap1-luatmoi #439 @ 24:27.2** — «Rồi sao nữa chị?»  
   say: «[cười] Rồi sao nữa chị?»  
   file: `D:\TI TI AUDIO\titi-audio\.cache\practice\stories\005-tap1-luatmoi\voice\lines\37a6deb34a3fbffd.wav`  
   Vì sao: CER 0.111 (Whisper nghe sai ~11% ký tự); câu rất ngắn (4 tiếng) — VieNeu dễ nuốt/biến âm, CER nhạy; tốc độ lệch 0.55× trung vị truyện; có tín hiệu [cười] (tiếng cười sinh ra kéo dài câu, Whisper chép thành chữ); chữ gửi TTS khác kịch bản: «[cười] Rồi sao nữa chị?»; năng lượng >8 kHz cao (z=3.1, nghi xì/sibilance)

2. **005-tap1-luatmoi #88 @ 04:53.3** — «Trước giờ đầu óc tôi úng nước, được chưa anh?»  
   say: «[cười] Trước giờ đầu óc tôi úng nước, được chưa anh?»  
   file: `D:\TI TI AUDIO\titi-audio\.cache\practice\stories\005-tap1-luatmoi\voice\lines\8de588f6121907ce.wav`  
   Vì sao: CER 0.123 > max_cer 0.12 (flag, vẫn nằm trong video); tốc độ lệch 0.74× trung vị truyện; có tín hiệu [cười] (tiếng cười sinh ra kéo dài câu, Whisper chép thành chữ); chữ gửi TTS khác kịch bản: «[cười] Trước giờ đầu óc tôi úng nước, được chưa anh?»

3. **005-tap1-luatmoi #273 @ 13:51.0** — «Tùng sầm mặt lại.»  
   say: «Tùng sầm mặt lại.»  
   file: `D:\TI TI AUDIO\titi-audio\.cache\practice\stories\005-tap1-luatmoi\voice\lines\a899986768a9d08b.wav`  
   Vì sao: CER 0.154 > max_cer 0.12 (flag, vẫn nằm trong video); câu rất ngắn (4 tiếng) — VieNeu dễ nuốt/biến âm, CER nhạy

4. **005-tap1-luatmoi #294 @ 15:14.8** — «Chị Giang đừng vội, chưa xong đâu.»  
   say: «[cười] Chị Giang đừng vội, chưa xong đâu.»  
   file: `D:\TI TI AUDIO\titi-audio\.cache\practice\stories\005-tap1-luatmoi\voice\lines\040612584f0cdbf2.wav`  
   Vì sao: CER 0.057 (Whisper nghe sai ~6% ký tự); tốc độ lệch 0.67× trung vị truyện; có tín hiệu [cười] (tiếng cười sinh ra kéo dài câu, Whisper chép thành chữ); chữ gửi TTS khác kịch bản: «[cười] Chị Giang đừng vội, chưa xong đâu.»

5. **006-tap2 #294 @ 18:31.9** — «Cuộc gọi kết thúc.»  
   say: «Cuộc gọi kết thúc.»  
   file: `D:\TI TI AUDIO\titi-audio\.cache\practice\stories\006-tap2\voice\lines\639e468b9674bf7d.wav`  
   Vì sao: CER 0.111 (Whisper nghe sai ~11% ký tự); câu rất ngắn (4 tiếng) — VieNeu dễ nuốt/biến âm, CER nhạy

6. **005-tap1-luatmoi #5 @ 00:20.9** — «Tôi cầm micro, nhìn thẳng vào chị ấy.»  
   say: «Tôi cầm mi crô, nhìn thẳng vào chị ấy.»  
   file: `D:\TI TI AUDIO\titi-audio\.cache\practice\stories\005-tap1-luatmoi\voice\lines\24dbfe220b97501b.wav`  
   Vì sao: CER 0.123 > max_cer 0.12 (flag, vẫn nằm trong video); chữ gửi TTS khác kịch bản: «Tôi cầm mi crô, nhìn thẳng vào chị ấy.»

7. **006-tap2 #35 @ 01:31.9** — «Tùng cúi đầu.»  
   say: «Tùng cúi đầu.»  
   file: `D:\TI TI AUDIO\titi-audio\.cache\practice\stories\006-tap2\voice\lines\512bc4f84c10d771.wav`  
   Vì sao: CER 0.143 > max_cer 0.12 (flag, vẫn nằm trong video); câu rất ngắn (3 tiếng) — VieNeu dễ nuốt/biến âm, CER nhạy

8. **005-tap1-luatmoi #16 @ 01:02.8** — «Tùng nhếch môi nhìn tôi.»  
   say: «Tùng nhếch môi nhìn tôi.»  
   file: `D:\TI TI AUDIO\titi-audio\.cache\practice\stories\005-tap1-luatmoi\voice\lines\08b3fab989d6425f.wav`  
   Vì sao: CER 0.135 > max_cer 0.12 (flag, vẫn nằm trong video); câu rất ngắn (5 tiếng) — VieNeu dễ nuốt/biến âm, CER nhạy

9. **006-tap2 #284 @ 18:01.4** — «Anh Lộc lật lại tập giấy, chậm rãi nói.»  
   say: «Anh Lộc lật lại tập giấy, chậm rãi nói.»  
   file: `D:\TI TI AUDIO\titi-audio\.cache\practice\stories\006-tap2\voice\lines\8cb4d7e22d74d58d.wav`  
   Vì sao: CER 0.107 (Whisper nghe sai ~11% ký tự)

10. **006-tap2 #69 @ 03:57.1** — «File sai được tạo ra trên máy tính của Phạm Quốc Tùng.»  
   say: «phai sai được tạo ra trên máy tính của Phạm Quốc Tùng.»  
   file: `D:\TI TI AUDIO\titi-audio\.cache\practice\stories\006-tap2\voice\lines\530e00b92ed26586.wav`  
   Vì sao: CER 0.129 > max_cer 0.12 (flag, vẫn nằm trong video); chữ gửi TTS khác kịch bản: «phai sai được tạo ra trên máy tính của Phạm Quốc Tùng.»

11. **005-tap1-luatmoi #184 @ 08:36.9** — «tôi nhận file gốc.»  
   say: «tôi nhận phai gốc.»  
   file: `D:\TI TI AUDIO\titi-audio\.cache\practice\stories\005-tap1-luatmoi\voice\lines\d0352a1275bcc923.wav`  
   Vì sao: CER 0.111 (Whisper nghe sai ~11% ký tự); câu rất ngắn (4 tiếng) — VieNeu dễ nuốt/biến âm, CER nhạy; chữ gửi TTS khác kịch bản: «tôi nhận phai gốc.»

12. **005-tap1-luatmoi #35 @ 02:01.4** — «Chị Giang hạ giọng.»  
   say: «Chị Giang hạ giọng.»  
   file: `D:\TI TI AUDIO\titi-audio\.cache\practice\stories\005-tap1-luatmoi\voice\lines\bc1a930a3c097df5.wav`  
   Vì sao: CER 0.120 (Whisper nghe sai ~12% ký tự); câu rất ngắn (4 tiếng) — VieNeu dễ nuốt/biến âm, CER nhạy; năng lượng >8 kHz cao (z=3.1, nghi xì/sibilance)

13. **006-tap2 #118 @ 07:06.6** — «Bạn đang nghe Ti Ti Audio.»  
   say: «Bạn đang nghe Ti Ti Audio.»  
   file: `D:\TI TI AUDIO\titi-audio\.cache\practice\stories\006-tap2\voice\lines\f4719165b8aac4e0.wav`  
   Vì sao: CER 0.100 (Whisper nghe sai ~10% ký tự); câu rất ngắn (6 tiếng) — VieNeu dễ nuốt/biến âm, CER nhạy

14. **006-tap2 #584 @ 33:31.6** — «Đây là Ti Ti Audio, bài tập luyện chuyển thể.»  
   say: «Đây là Ti Ti Audio, bài tập luyện chuyển thể.»  
   file: `D:\TI TI AUDIO\titi-audio\.cache\practice\stories\006-tap2\voice\lines\ac24ec1744d32011.wav`  
   Vì sao: CER 0.088 (Whisper nghe sai ~9% ký tự)

15. **006-tap2 #248 @ 15:55.3** — «Chị Giang khựng lại, giọng nhỏ đi.»  
   say: «Chị Giang khựng lại, giọng nhỏ đi.»  
   file: `D:\TI TI AUDIO\titi-audio\.cache\practice\stories\006-tap2\voice\lines\9ccbb607e23c1343.wav`  
   Vì sao: CER 0.083 (Whisper nghe sai ~8% ký tự)

16. **005-tap1-luatmoi #144 @ 06:58.8** — «Bạn đang nghe Ti Ti Audio.»  
   say: «Bạn đang nghe Ti Ti Audio.»  
   file: `D:\TI TI AUDIO\titi-audio\.cache\practice\stories\005-tap1-luatmoi\voice\lines\f4719165b8aac4e0.wav`  
   Vì sao: CER 0.100 (Whisper nghe sai ~10% ký tự); câu rất ngắn (6 tiếng) — VieNeu dễ nuốt/biến âm, CER nhạy

17. **005-tap1-luatmoi #381 @ 20:34.0** — «Giọng chị ấy chợt dịu xuống.»  
   say: «Giọng chị ấy chợt dịu xuống.»  
   file: `D:\TI TI AUDIO\titi-audio\.cache\practice\stories\005-tap1-luatmoi\voice\lines\b795e668c9f51bda.wav`  
   Vì sao: CER 0.095 (Whisper nghe sai ~10% ký tự); câu rất ngắn (6 tiếng) — VieNeu dễ nuốt/biến âm, CER nhạy; năng lượng >8 kHz cao (z=4.5, nghi xì/sibilance)

18. **006-tap2 #87 @ 05:00.7** — «Điện thoại rung lên, tin nhắn của ngân hàng vừa đến.»  
   say: «Điện thoại rung lên, tin nhắn của ngân hàng vừa đến.»  
   file: `D:\TI TI AUDIO\titi-audio\.cache\practice\stories\006-tap2\voice\lines\098953e107fb787a.wav`  
   Vì sao: CER 0.100 (Whisper nghe sai ~10% ký tự)

19. **006-tap2 #504 @ 29:30.7** — «Tôi cúi xuống liếc tờ giấy in trên bàn.»  
   say: «Tôi cúi xuống liếc tờ giấy in trên bàn.»  
   file: `D:\TI TI AUDIO\titi-audio\.cache\practice\stories\006-tap2\voice\lines\34d073179e576a47.wav`  
   Vì sao: CER 0.103 (Whisper nghe sai ~10% ký tự)

20. **006-tap2 #296 @ 18:36.0** — «Anh Lộc, tiền chuyển chưa ạ?»  
   say: «Anh Lộc, tiền chuyển chưa ạ?»  
   file: `D:\TI TI AUDIO\titi-audio\.cache\practice\stories\006-tap2\voice\lines\ae9761ba530b5921.wav`  
   Vì sao: CER 0.095 (Whisper nghe sai ~10% ký tự); câu rất ngắn (6 tiếng) — VieNeu dễ nuốt/biến âm, CER nhạy
