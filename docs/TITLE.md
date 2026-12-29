# Kỹ năng tiêu đề (titi hook) — chủ kênh 02/12/2026

Tiêu đề là thứ quyết định video có được bấm hay không. Tài liệu này là luật và kỹ năng làm tiêu đề. Code `titi/hooks.py` và
`titi/iq/title_kb.py` làm đúng theo đây. Nó **thay toàn bộ** cách làm cũ: ghép vế, luật cứng "Trọng Sinh", sửa câu chữ một lần.

## 1. Mục tiêu (chủ kênh 02/12/2026: bỏ rào cản, giữ cốt lõi)
1. **Được bấm.** Tiêu đề kể **một tình huống cụ thể**, dễ hình dung, có chuyện xảy ra. Khảo sát ~320 video đối thủ và so tựa
   thắng/thua trong cùng 8 kênh cho thấy tựa thua là câu chung chung hoặc khẩu hiệu. Từ thể loại (trọng sinh…) không quyết định
   thắng thua: có kênh mở tựa bằng "Trọng Sinh" vẫn đứng chót.
2. **Đúng truyện.** Không hứa điều truyện không có.
3. **Nhận diện.** Đuôi tiêu đề là `| Ti Ti Audio Số {n} · Tập {k}`.
   - Truyện một tập thì bỏ `· Tập k`.
   - Truyện bài tập dùng đúng định dạng thật với `Số 0`; dấu "bài tập" chỉ nằm trong metadata.

Từ khóa thể loại, vị trí từ khóa và cách gọi vai **không còn là điều kiện**. Chúng chỉ là điểm cộng nhẹ khi xếp hạng (§5).

## 2. Kho kiến thức tiêu đề — `data/title_kb.json`
Kho được dựng từ tiêu đề đối thủ đã thu (`data/iq/rivals/*.json`). Chạy `titi iq titlekb` để dựng; `titi iq daily` tự dựng lại
sau bước đối thủ.

**Cách tính lift**
- Lượt xem mỗi ngày của một video = lượt xem ở lần chụp mới nhất ÷ số ngày từ lúc đăng (tối thiểu 1 ngày).
- Lift = lượt xem mỗi ngày ÷ trung vị lượt xem mỗi ngày **của chính kênh đó**. Lift cao nghĩa là tiêu đề làm tốt hơn mức thường của kênh.
- Chỉ xét video **trong ngách**: tiêu đề có "truyện" hoặc có một từ khóa của bất kỳ gói thể loại nào.

**Đặc điểm đo trên mỗi tiêu đề** (code, không gọi model)
- Khuôn câu:
  - ngôi thứ nhất "tôi…"
  - `[bất công], tôi [phản đòn]`
  - `[thể loại]: …` hoặc thể loại đứng đầu
  - câu hỏi
  - trích thoại
  - có mốc thời gian, có kết quả
  - kể thẳng
- Độ dài phần móc (bỏ tiền tố `[...]`, bỏ phần sau dấu `|`).
- Vị trí từ khóa thể loại: đầu, giữa, cuối hoặc không có.
- Có con số / vật cụ thể.
- Có vai (mẹ chồng, tổng tài…): lấy từ `core_words` và `title_words` của các gói thể loại.
- Có tên riêng.
- Kiểu viết hoa: IN HOA hết, Hoa Đầu Từ, hay câu thường.
- Dấu câu: `! ? : , …` và ngoặc.

**Kho rút ra**
- Theo từng đặc điểm: số video, lift trung vị, tỉ lệ có mặt trong nhóm 25% lift cao nhất.
- Theo từng gói thể loại:
  - các **khuôn thắng** (lift trung vị ≥ 1, đủ số video), kèm lift và 3 ví dụ thật;
  - **khoảng độ dài phần móc** = p25–p75 của nhóm 25% lift cao nhất;
  - **từ khóa thể loại** = các từ `title_words` của gói có xuất hiện trong dữ liệu, xếp theo số lần;
  - **10 tiêu đề thắng thật**, dùng để xếp hạng mù.
- **Cách gọi vai có chữ "nữ"** thật sự dùng trong tiêu đề ngách (`role_terms`, vd. nữ tổng tài, nữ giám đốc) — để lọc kiểu dịch
  "nữ + chức danh".
- Thể loại có ít dữ liệu hơn `title.yaml → min_titles` thì dùng số chung của cả ngách.
- Mọi ngưỡng mà code dùng (khoảng độ dài, từ khóa, khuôn) đều lấy từ kho. `config/title.yaml` chỉ giữ số đếm (bao nhiêu ứng
  viên, bao nhiêu tiêu đề thắng…) và model.

**Hướng** (code đo bằng từ khóa, `title_kb.direction_of`, từ trong `title.yaml → directions`): `su_viec` (sự việc + cú lật), `cam_xuc` (có từ cảm xúc mạnh), `cau_hoi_dao_nguoc` (câu hỏi / trái kỳ vọng). Hướng chỉ để tham khảo và học A/B, không còn là luật chọn gói.

**Hướng đang thắng trong ngách** (kho dựng 02/12/2026; 1.509 tiêu đề; lift trung vị, số video trong ngoặc; dưới 5 video là chưa đủ kết luận)
| Gói thể loại | su_viec | cam_xuc | cau_hoi_dao_nguoc | Đang thắng |
|---|---|---|---|---|
| Cả ngách | ×1,04 (1.302) | ×0,85 (38) | ×0,98 (169) | su_viec |
| Trọng sinh | ×1,48 (55) | — (0) | ×0,14 (1) | su_viec |
| Mẹ chồng nàng dâu | ×1,17 (179) | ×1,15 (10) | ×0,98 (39) | su_viec (cam_xuc sát sau) |
| Hào môn | ×1,31 (196) | ×0,80 (7) | ×0,90 (109) | su_viec |
| Thiên kim thật giả | ×0,94 (49) | — (0) | ×1,37 (13) | cau_hoi_dao_nguoc |
| Công sở báo thù | ×1,19 (56) | — (0) | ×0,71 (7) | su_viec |

- `su_viec` thắng ở 4/5 gói. `cau_hoi_dao_nguoc` thắng ở thiên kim thật giả. `cam_xuc` hiếm trong ngách (38 video), chỉ đáng
  kể ở mẹ chồng nàng dâu.
- Bảng này sẽ đổi khi kho dựng lại (`titi iq daily`) và khi có kết quả A/B thật; `titi iq daily` in số mới.

## 3. Cách viết (MỘT lượt model mạnh, `prompts/title_write.md`)
**Đầu vào**
- Lõi truyện từ dàn (không đưa tiêu đề nguồn).
- Bảng Việt hóa, gồm bối cảnh (`localization.json → era`; không có thì là hiện đại).
- Kịch bản tiếng Việt bỏ thẻ (`write.script_chars`). Đây là nguồn sự thật cho mọi tình huống.
- Câu mẫu chủ kênh đã chốt và vài tiêu đề thắng của kênh khác (chép sẵn trong prompt), danh sách vai quen.
- 5 tiêu đề gần nhất của kênh (`data/title_kb.json → own`, `write.own_recent`). Ứng viên **không lặp khuôn câu** của các tiêu đề này.

**Kiểu tiêu đề của kênh** (chủ kênh chốt 29/12/2026: "có thể xem đây là luật viết tiêu đề"; thay kiểu hai vế [việc xảy ra], [diễn biến])
- MỘT tình huống trớ trêu / ngông / bất công / buồn cười, nói thẳng một câu, có thái độ. Khoảng 25–65 ký tự phần móc.
- Vai quen (nữ tổng tài, phú bà, tiểu thư, crush, trà xanh, học bá, cha vợ…). Hạn chế con số, không chi tiết phụ, không chữ mơ hồ.
- Ngắn nhưng trọn nghĩa, đủ chữ như lời nói. Giữ đủ chữ nối ("của tôi", "mà", "vẫn", "để"); không tiếng lóng vùng miền ("cua", "méc", "keo"). Không cắt cụt từ ghép: "vu khống", không "vu". Câu mẫu đã duyệt (Số 23–32) nằm trong `prompts/title_write.md`.
- Căn cứ: 6.411 video của 36 kênh truyện audio, so với trung vị từng kênh (29/12/2026). Tỉ lệ video vượt ≥ 2,5 lần: dưới 65 ký tự 19–24%,
  từ 65 ký tự 15–17%; có con số 13%, không số 22%; có "cả nhà / cả lớp / cả công ty" 38%, không có 20%.
- Tiêu đề nguồn KHÔNG đưa vào lượt viết. Model (`write.model`, Opus 5.5) nhận lõi truyện từ dàn (`hooks.story_core`) và trọn kịch bản.
- 8 ứng viên, ít nhất bốn tình huống khác nhau (`kind`), câu mạnh nhất đứng đầu.

**Soát trước khi đưa chủ kênh / trước khi dùng** (chủ kênh 29/12/2026)
1. Từng chữ đứng một mình có đủ nghĩa không? "Vu", "hại", "tố", "xúi" là từ cụt, phải viết "vu khống", "hãm hại", "tố cáo", "xúi giục".
2. Đọc thành lời có trôi không? Thiếu "của tôi", "mà", "vẫn", "là", "cho" thì thêm vào.
3. Người chưa nghe truyện có hỏi "cái gì?", "ở đâu ra?" không? Có thì bỏ chi tiết đó.
4. Mỗi câu một chuyện; hai ba quan hệ chồng nhau trong một câu thì tách ra.

**Đổi tiêu đề thì đổi HẾT chỗ đổi được** (chủ kênh 29/12/2026: "chỗ nào sửa được thì sửa cho bằng hết")
- Truyện chưa đăng: 3 tiêu đề, 3 ảnh bìa, gói đăng, nhãn tiêu đề trong video; dựng lại xong thì DUYỆT 2 lại.
- Video đã lên YouTube / đã hẹn giờ: xóa thử nghiệm A/B cũ (`Studio.clear_test`; YouTube không cho đổi tiêu đề khi còn thử nghiệm) → tiêu đề
  + ảnh bìa qua API → đặt lại A/B 3 gói (`titi studio abtest N --go`). Nhãn trong video đã tải lên thì không đổi được. Giờ lên giữ nguyên.

**Cấm**
- Khẩu hiệu / giá trị ("ta vốn có thù tất báo").
- Tóm tắt cả truyện kiểu "từ… đến…".
- Câu nén cụt kiểu điện tín.
- Yếu tố khêu gợi / giới tính để câu click.

Mỗi ứng viên kèm `names` (tên người có trong câu).

## 4. Lọc cứng — CHỈ 4 điều (ngoài ra KHÔNG loại ứng viên vì lý do gì khác)
| | Điều | Ai kiểm |
|---|---|---|
| a | Cả tiêu đề, kể cả nhãn `\| Ti Ti Audio Số {n}`, dài ≤ 100 ký tự. | code |
| b | Không sót chữ Hán / pinyin (`vn_guard.yaml → cn_traces`); tên người phải đúng tên đã Việt hóa trong bảng Việt hóa. | code |
| c | Không có sự việc / kết quả không có trong truyện, và mọi CHI TIẾT cụ thể khớp kịch bản: vật (dao/kiếm…), người làm / người chịu, số lượng, quan hệ. | một lượt đối chiếu kịch bản (`prompts/title_facts.md`, `facts.model`) trả cụm lệch + cụm đúng |
| d | Truyện hiện đại không dùng xưng hô cổ (`address.archaic`: ta, ngươi, nàng…); truyện cổ không dùng xưng hô hiện đại (`address.modern`). Từ ghép như "thần y", "anh ta", "chúng ta" không tính (`address.not_address`). | code |

Đã xóa hẳn: bắt buộc từ khóa thể loại, ràng buộc vị trí từ khóa, ràng buộc `role_terms`, khoảng độ dài phần móc của kho, cấm tên
nhân vật, cấm dấu chấm phẩy, giữ ý lõi, và lọc theo khối chữ thumbnail.

**Trượt lọc cứng — tự sửa, không dừng**
- Lệch chi tiết (điều c) mà lượt đối chiếu chỉ ra được cụm lệch + cụm đúng → **code thay đúng cụm đó** (`hooks.swap_phrase`,
  vd: "Một Dao" → "Bằng Kiếm"), không viết lại câu, không gọi model sửa.
- Các lỗi khác được sửa **đúng chỗ vi phạm**: cắt dài, đổi tên, thay chi tiết sai (`prompts/title_fix.md`,
  `fix.model`). Mỗi lần sửa chỉ được trả đúng các id trượt; trả id khác thì hủy lần sửa. Sửa một vòng, rồi lọc lại một lần.
- Vẫn trượt cả thì dùng ứng viên số 1 đã sửa (ghi cảnh báo). KHÔNG dừng chờ, KHÔNG báo lỗi chặn quy trình.
- Lượt đối chiếu / sửa lỗi mãi thì bỏ kiểm và ghi cảnh báo.
- `titi seo` đối chiếu lại cả 3 gói + tiêu đề Shorts với kịch bản và thay đúng cụm lệch (docs/RULES.md §6); gói đổi chữ thì
  thumbnail gói đó dựng lại, gói khác giữ nguyên.
- Độ dài tiêu đề không phụ thuộc thumbnail: thumbnail tự co giãn cho vừa trọn câu móc (docs/THUMB.md §3a).

## 5. Xếp hạng (không loại ai)
**ĐANG TẮT** (chủ kênh 29/12/2026: "máy có tiêu chuẩn khác nên không chấm được, kết quả mới là thước đo chuẩn nhất"). `title.yaml → cold.enabled`,
`rank.enabled` = false: không đọc nguội, không xếp hạng mù, không điểm cộng. 3 gói A/B lấy theo thứ tự của lượt viết, khác tình huống; máy chỉ còn kiểm
ĐÚNG TRUYỆN (§4). Hay dở do chủ kênh duyệt và số liệu thật sau khi đăng (A/B của YouTube, CTR; §8) quyết. Phần dưới chỉ áp khi bật lại.

**a. Đọc nguội** (MỘT lượt model rẻ, `prompts/title_cold.md`)
- Model không biết truyện, chỉ đọc từng tiêu đề và trả lời: ai, chuyện gì, cú lật.
- Code chấm theo cụm nhận diện của **chính** ứng viên (`cues`):
  - *ai*: câu trả lời "ai" nêu đúng vai;
  - *chuyện gì*: câu trả lời "chuyện gì" + "cú lật" nêu đúng tình huống.

**a2. Đọc nguội phải nêu đúng quan hệ** (chủ kênh 06/12/2026, bài học Số 1; `prompts/title_cold_check.md`, `title.yaml → cold_check`)
- Người đọc nguội phải tự nói đúng **ai làm gì với ai, trớ trêu ở đâu**. MỘT lượt model biết kịch bản đối chiếu câu trả lời đọc nguội.
- Sai vì một CỤM QUAN HỆ MƠ HỒ → code thay ĐÚNG cụm đó (`swap_phrase`, lọc cứng lại §4), rồi đọc nguội lại tiêu đề đã sửa (ghi
  kết quả). Model được báo `du_ky_tu` (cụm sửa dài thêm tối đa bao nhiêu ký tự để cả tiêu đề ≤ 100).
- Đã có đủ 3 tiêu đề đọc đúng thì bỏ các tiêu đề đọc sai, không vá cụm (28/12/2026: vá làm câu lủng củng). Thiếu mới sửa như dưới.
- **Sai thì SỬA, không loại** (chủ kênh 06/12/2026, Số 2): bản sửa trượt lọc cứng (vd. vượt 100 ký tự) hoặc không chỉ ra được cụm →
  hỏi lại MỘT lần cho đúng tiêu đề đó kèm `lan_truoc` (cụm, bản sửa, lỗi); lần này bắt buộc đưa cụm, được dài tới nửa tiêu đề.
  Chỉ khi sửa 2 lần vẫn trượt mới bỏ khỏi gói A/B (cảnh báo rõ); mọi ứng viên đều sai thì giữ + cảnh báo.
- Ví dụ Số 1: "Bố ruột bỏ tôi ở công viên giữa đêm rét, người theo bế tôi về lại là **vợ của bố**" — người kể là con riêng (con
  ngoài giá thú), người đọc nguội không biết "vợ của bố" là vợ cả bị chính bố phản bội nên mất chỗ trớ trêu → sửa cụm thành
  "**người vợ bị bố phản bội**".

**b. Xếp hạng mù** (MỘT lượt, `rank.model`, `prompts/title_rank.md`)
- Trộn các ứng viên với 10 tiêu đề thắng thật cùng thể loại. Thứ tự trộn cố định theo truyện.
- Model xếp theo mức muốn bấm, không biết câu nào là của kênh.

**c. Điểm** = điểm nền theo hạng mù (0–100) + điểm cộng nhẹ (`title.yaml → rank.bonus`):

| Điểm cộng | Khi nào | Điểm |
|---|---|---|
| `vai_quen` | có vai quen (`rank.familiar_roles` + cách gọi vai trong kho) | 5 |
| `tinh_huong` | đọc nguội nêu đúng tình huống | 5 |
| `phan_ung` | có phản ứng / đảo ngược (`rank.reaction_words`, hoặc câu hỏi / trái kỳ vọng) | 5 |
| `tu_khoa` | có từ khóa thể loại (gói hoặc chữ thể loại của nguồn) | 3 |
| `vi_tri_tu_khoa` | từ khóa đứng ở vị trí có lift cao nhất trong kho | 2 |

- Không ứng viên nào bị loại ở bước này.
- 3 gói A/B = điểm cao nhất của ba diễn biến khác nhau (`hooks.pick_packs`); gói 1 là điểm cao nhất.
- Lượt đọc nguội / xếp hạng lỗi mãi thì ghi cảnh báo. Thiếu xếp hạng thì điểm nền như nhau.

## 6. Nhiều tập cùng nguồn
- Các tập dùng chung tiêu đề của tập 1 (cùng `scout.json → bvid`), chỉ đổi `· Tập {k}`. Tập ≥ 2 không viết hay chấm lại.
- Thumbnail có thêm huy hiệu "TẬP {k}".
- **Tiêu đề tập 1 lỗi** (kể cả chạm trần lượt gọi): ghi `hooks.json → failed` cho MỌI tập cùng nguồn (không còn `chosen`), các bước
  phụ thuộc tiêu đề (đóng băng chữ, SEO, hình, Shorts, thumbnail, QA, duyệt 2) chuyển ↻ — không tập nào dùng lại tiêu đề cũ; báo ngay.

## 7. Gói A/B (tiêu đề + thumbnail) và thumbnail
Áp cho video dài (Shorts không có A/B); chủ kênh chốt 02/12/2026.
- **Mỗi video có 3 gói.** Mỗi gói gồm 1 tiêu đề và 1 thumbnail, chữ trên thumbnail là câu móc của **chính** tiêu đề đó. Lưu ở
  `upload/ab/goi_1..3/{title.txt, thumbnail.png}`.
- **Chọn 3 tiêu đề theo điểm, khác diễn biến** (§5c): gói 1 là ứng viên điểm cao nhất. `hooks.json → packages[]` ghi điểm, điểm cộng, khuôn và
  hướng do code đo (`direction`, dùng cho học A/B).
- **Thumbnail khác hình:**
  - gói 1: linh vật;
  - gói 2: tranh minh họa mẫu B (Z-Image qua ComfyUI, `titi/thumb_b.py`, `config/thumb_b.yaml`). ComfyUI chưa chạy thì `titi thumb`
    tự bật (`comfy.start`, chờ tới `comfy.start_wait_s`); không lên được mới dùng linh vật dự phòng và ghi cảnh báo. Ảnh cũ
    chỉ được giữ khi chữ không đổi VÀ lần trước đạt sạch (không trượt kiểm, không dự phòng);
  - gói 3: linh vật biểu cảm khác, nền khác màu (`thumb.yaml → card.alt_mascots`, `mascot_bg_alt`).
- **Gói mặc định** là gói 1; ảnh của nó chép thành `upload/thumbnail.png`.
- **`metadata.md`** ghi 3 gói và cách đặt thử trên YouTube Studio bản máy tính: thử cả tiêu đề lẫn thumbnail, không đổi gì khi
  đang thử.
- **Nhiều tập cùng nguồn:** cả 3 gói dùng chung cho mọi tập, chỉ đổi `· Tập k` và huy hiệu "TẬP k".
- **Kiểm thumbnail:** đọc ở cỡ 320×180 và 168×94, kiểm chữ đỏ. Trượt thì ghi cảnh báo; chữ trên thumbnail không bị đổi (luôn là câu
  móc của tiêu đề gói).
- **Mọi gói đều ra thumbnail:** câu dài thì bố cục tự co giãn (docs/THUMB.md §3a), không gói nào bị bỏ vì chữ không vừa.

## 8. Học vòng lại
- `titi iq ab <video|số truyện> <gói thắng>`: ghi kết quả thử A/B của YouTube vào kho (`ab`). Khuôn câu chỉ có ở gói thắng
  được nhân trọng số `title.yaml → ab.win_boost`, trần `ab.max_weight`. Trọng số này lưu ở `ab_weights` và được áp ngay khi đọc kho. Truyện bài tập không ghi.
- Cùng lệnh đó: **hướng** của gói thắng (nếu khác hướng mọi gói thua) được nhân `ab.win_boost` trong `ab_dir_weights`. Điểm hướng
  = lift đối thủ × trọng số này (`title_kb.for_genre`, `best_direction`), in trong `titi iq daily` để tham khảo.
- Sau khi đăng, `titi iq track` ghi vào `data/title_kb.json → own`: CTR và giữ chân 48 giờ đầu, kèm khuôn tiêu đề đã dùng.
- Khuôn nào đã dùng ≥ `title.yaml → learn.min_videos` video mà CTR trung vị thấp hơn trung vị CTR của kênh thì bị hạ trọng số
  (`weights`, nhân `learn.low_weight`). Bước viết ứng viên xếp khuôn theo lift × trọng số.
- `titi iq daily` báo các khuôn đang bị hạ trọng số.

## 9. Tệp
| Phần | Tệp |
|---|---|
| Code | `titi/hooks.py` (viết, lọc cứng, sửa ứng viên trượt, đọc nguội, xếp hạng + điểm, nhiều tập), `titi/iq/title_kb.py` (kho, hướng, học vòng lại) |
| Prompt | `prompts/title_write.md`, `prompts/title_facts.md`, `prompts/title_fix.md`, `prompts/title_cold.md`, `prompts/title_cold_check.md`, `prompts/title_rank.md` |
| Cấu hình | `config/title.yaml` |
| Kết quả | `upload/hooks.json` gồm: `candidates` (kind, lọc cứng, đối chiếu, bản trước khi sửa, đọc nguội, điểm), `rank_order`, `ranked`, `packages`, `chosen`, `title`, `warnings` |
