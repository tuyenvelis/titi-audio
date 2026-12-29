# Ti Ti Audio — hướng dẫn cho Claude Code

- **Mọi luật bắt đầu từ `docs/RULES.md`**: bảng đầu tệp chỉ mỗi chủ đề ghi ở đâu, ngưỡng nào, prompt nào, code nào. Đọc nó và
  `docs/PIPELINE.md` trước khi sửa gì. Mỗi luật chỉ ghi đầy đủ ở MỘT chỗ, nơi khác chỉ trỏ tới; đổi luật thì sửa đúng chỗ đó, không
  tạo tệp luật mới, không chép luật vào prompt (prompt lấy nguyên văn qua `titi/write/rules.py`).
- Ngưỡng luật nằm ở `config/pipeline.yaml` → `rules`; mã cảnh/âm/giọng/nguyên mẫu ở `config/*.yaml`. Đổi config, không hard-code.
- Prompt LLM ở `prompts/`. Cú pháp tag kịch bản ở `prompts/adapt_translate.md`, parser ở `titi/script.py` — sửa cái này phải
  sửa cái kia. `[BEAT]` do code đặt theo cảnh nguồn.
- Remake = dịch chuyển thể (`titi/adapt`, docs/ADAPT.md) là LUỒNG CŨ, ngừng cho truyện mới (RULES §2.1), chỉ chạy khi gõ `--chuyen-the`. Luồng sáng tác §2.8 ở `titi/write/` (mặc định của
  `titi go` / `titi remake`; prompt `prompts/write_*.md` lấy luật nguyên văn từ RULES §2 qua `titi/write/rules.py`).
  Code cũ: G0 (bảng Việt hóa) → G2 (kịch bản), pass/fail do code; bước sau cổng tự từ chối.
- Mọi bước chạy trên máy (OmniVoice, Whisper, ComfyUI cho thumbnail, titi/art cho hình). Ngoại lệ duy nhất: gọi LLM — mặc định qua Claude Code
  (`claude -p`, gói đã đăng nhập, không key); provider API dự phòng thì key trong `.env` (không commit, không in ra).
- MỌI THỨ MỘT CHỖ (chủ kênh 27/12/2026): quy trình chỉ đọc/ghi trong `D:\TI TI AUDIO\titi-audio`; chỗ của từng thứ: docs/PIPELINE.md
  §Vị trí tệp. Ngoại lệ duy nhất: `D:\TI TI AUDIO\.titi-llm`. Agent cũng để tệp tạm / bản nghe gửi chủ kênh ở `.cache/tmp`, không ở thư mục
  Temp của hệ thống. Thử nghiệm xong thì xóa; không giữ truyện cũ, bản thử, cache không còn dùng.
- Sau khi sửa code: `python -m unittest discover tests`. Sửa template hình: build một cảnh, chụp vài khung kiểm tra trước khi render cả video.
- Không commit `stories/`, `.cache/`, `assets/**` (giọng mẫu, SFX thương mại, ảnh sinh), `config/pipeline.local.yaml`.
- DUYỆT 1/2 làm NGAY TRONG CHAT. Câu nào là duyệt và lệnh tương ứng: docs/RULES.md §8. Agent chỉ chép NGUYÊN VĂN câu chủ kênh vào
  `--chat`, không tự viết câu, không suy ra đồng ý từ câu khác, không tự duyệt, không tự kết luận "đã soát đạt".
- SAI CÂU NÀO SỬA CÂU ĐÓ (docs/RULES.md §2.6): cấm sinh lại cả cảnh/lượt/hồi để sửa lỗi kịch bản.
- Trả lời người dùng bằng tiếng Việt.

## VẬN HÀNH (áp cho mọi lệnh titi và mọi tác vụ con)
1. Lỗi: tự xử lý trước (thử lại có chờ tăng dần, đổi model dự phòng, rút gọn hoặc chia nhỏ việc). Không xử lý được thì báo chủ
   kênh NGAY (bước nào, lỗi gì, đã thử gì) và làm tiếp các việc không phụ thuộc. Bước kiểm phụ lỗi mãi thì bỏ qua và ghi cảnh
   báo; bước tạo sản phẩm thì phải xong hoặc báo rõ vì sao không xong.
2. Tiến độ: mọi bước in tiến độ ngay khi chạy (mỗi lượt gọi model một dòng kèm thời gian), không chạy qua `| tail`. Quá 5 phút
   không có tiến độ mới là kẹt: báo ngay đang kẹt ở đâu rồi tự xử lý.
3. Hạn mức: hết hạn mức thì báo ngay "chờ tới mấy giờ", tự chạy tiếp từ chỗ dở khi có lại (cache theo bước).
4. Tác vụ con: mỗi tác vụ có ước tính thời gian và lượt gọi; trần an toàn = 2× ước tính (tối thiểu 15 phút). Lệnh DỪNG của chủ
   kênh dừng mọi tác vụ con và tiến trình nền. Mỗi lần báo cáo liệt kê tác vụ con đang chạy (việc, đã chạy bao lâu, lượt gọi).
5. Quyền: agent không tự approve (docs/RULES.md §8); không commit thay chủ kênh những gì chủ kênh chưa duyệt khi lệnh yêu cầu duyệt; push lên GitHub
   sau mỗi lần commit để chủ kênh kiểm được.
6. Không tự thêm cơ chế, cổng, cấu hình hay bước mới ngoài lệnh. Thấy cần thì đề xuất, chờ chủ kênh duyệt.
7. SONG SONG khi vẫn giữ chất lượng (chủ kênh 18/12/2026: "cho nhiều agent làm việc liên tục"): việc chỉ gọi model của các
   truyện KHÁC NHAU (discover, go/remake tới DUYỆT 1) chạy song song; việc dùng GPU (giọng, ComfyUI) và các cảnh trong CÙNG một
   truyện (cảnh sau nối đuôi cảnh trước) giữ tuần tự. Agent sửa CODE song song thì mỗi agent một git worktree (nhánh riêng), không
   hai agent sửa cùng tệp, xong mới merge vào main; tuyệt đối không commit tệp mà phiên mình không sửa (git add theo từng tệp,
   không `git add -A` / `commit -a`). Mỗi lần báo cáo liệt kê mọi agent / tác vụ đang chạy (mục 4).
