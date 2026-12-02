# Kỹ năng tiêu đề (titi hook) — chủ kênh 02/12/2026

Tiêu đề là thứ quyết định video có được bấm hay không. Tài liệu này là luật và kỹ năng làm tiêu đề. Code `titi/hooks.py` và
`titi/iq/title_kb.py` làm đúng theo đây. Nó **thay toàn bộ** cách làm cũ: ghép vế, luật cứng "Trọng Sinh", sửa câu chữ một lần.

## 1. Mục tiêu (theo thứ tự ưu tiên)
1. **Được bấm.** Người lướt điện thoại đọc một lần là hiểu ngay: *ai* – *chuyện gì* – và thấy *tò mò* (cú lật / phản đòn).
2. **Được tìm.** Có từ khóa thể loại người Việt hay gõ (lấy từ gói thể loại và dữ liệu, không viết cứng).
3. **Đúng truyện.** Không hứa điều truyện không có.
4. **Nhận diện.** Đuôi tiêu đề là `| Ti Ti Audio Số {n} · Tập {k}`.
   - Truyện một tập thì bỏ `· Tập k`.
   - Truyện bài tập dùng đúng định dạng thật với `Số 0`; dấu "bài tập" chỉ nằm trong metadata.

Khi hai mục tiêu chọi nhau, mục đứng trước thắng. Ví dụ: một tiêu đề dễ bấm hơn nhưng thiếu từ khóa vẫn bị loại ở bước lọc
(mục 2 là điều kiện bắt buộc). Còn giữa hai ứng viên cùng đạt lọc, ứng viên được xếp hạng bấm cao hơn thắng.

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

## 3. Viết ứng viên (MỘT lượt model mạnh, `prompts/title_write.md`)
**Đầu vào**
- Tiêu đề nguồn đã nổ. Câu móc của nó đã được chứng minh, nên là thứ phải giữ.
- Bảng Việt hóa, gồm cả bối cảnh (`localization.json → era`; không có thì là hiện đại).
- Phần mở đầu kịch bản. Phần này chỉ để hiểu đúng các ý của tiêu đề nguồn, không lấy tình tiết mới từ đây.
- Gói thể loại kèm các khuôn thắng, khoảng độ dài, từ khóa thể loại, vị trí từ khóa có lift cao nhất, và cách gọi vai có trong kho.

**Đầu ra**
- **Ý móc có hạng** (`ideas`). Model liệt kê các ý móc của tiêu đề nguồn, dịch theo nghĩa. Mỗi ý có:
  - `rank`: **lõi** (sự việc chính, cú lật / phản đòn) hoặc **phụ** (cảm xúc, câu chốt chung chung, chi tiết trang trí);
  - `slot` cho ý lõi: `chuyen_gi` hoặc `cu_lat`;
  - `cues`: các **nhóm cụm nhận diện**. Mỗi nhóm là các cách nói đồng nghĩa có dấu, ví dụ
    `[["ngồi tù thay", "gánh tội thay"], ["người mình thầm thương", "người thương"]]`.
    Một chuỗi có ý đó khi chứa ít nhất một cụm của **mỗi** nhóm.
- **Vai đối diện** (`opposite`): người còn lại trong quan hệ với nhân vật chính, kèm một nhóm cụm nhận diện.
- **Từ khóa thể loại trong nguồn** (`genre_in_source`, `genre_word`): ví dụ 重生 → "trọng sinh".
- **5 ứng viên**. Mỗi ứng viên là **một cách diễn đạt khác** của tiêu đề nguồn:
  - Có mọi ý LÕI; ý PHỤ được bỏ khi không đủ chỗ.
  - Chỉ được đổi câu chữ, thứ tự vế, chỗ đặt từ khóa thể loại, và theo khuôn thắng. Cấm chế câu móc mới từ tình tiết khác trong truyện.
  - Cách gọi hợp bối cảnh: truyện hiện đại không dùng nàng, chàng, y…, mà dùng cô ấy, cô ta, anh ta…
  - Từ chỉ vai theo cách người Việt nói hoặc cách có trong kho ngách. Không dịch kiểu "nữ + chức danh".
  - Ứng viên số 1 là bản sát nghĩa tiêu đề nguồn nhất.
  - Mỗi ứng viên gắn **một hướng** (§3b); mỗi hướng có ít nhất một ứng viên (code kiểm, sai thì gọi lại trong cùng lượt).
  - Không dùng yếu tố khêu gợi / giới tính để câu click.

## 3b. Hướng của ứng viên (chủ kênh 02/12/2026; không thêm lượt gọi)
Mọi hướng vẫn giữ **đủ ý lõi** của tiêu đề nguồn và vẫn qua đúng các bộ lọc ở §4. Không hướng nào được chế tình tiết mới.
| Hướng | Nội dung |
|---|---|
| `su_viec` | Sự việc + cú lật, sát tiêu đề nguồn (ứng viên số 1). |
| `cam_xuc` | Nhấn cảm xúc gần gũi **có thật** trong nguồn (hy sinh, phản bội, mất mát…). Chỉ dùng **một** từ cảm xúc mạnh, và chỉ khi truyện đủ sức nặng (không hứa quá nội dung). |
| `cau_hoi_dao_nguoc` | Câu hỏi hoặc trái kỳ vọng ("Vì Sao…", "Tưởng… Hóa Ra…"), dựa **đúng** cú lật của nguồn. |

- Model ghi hướng cho từng ứng viên (`direction`). Code cũng đo hướng bằng từ khóa (`title_kb.direction_of`, từ trong
  `title.yaml → directions`), lưu ở `direction_code` để đối chiếu. Code dùng cách đo này để tính lift theo hướng cho tiêu đề đối thủ.
- Bước viết nhận lift theo hướng của gói thể loại (lift đối thủ × trọng số A/B thật).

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

## 4. Lọc bằng code (mọi điều kiện đều là lỗi chặn, không để model chấm đạt/không)
Một ứng viên bị loại nếu trượt bất kỳ điều kiện nào dưới đây. Model không bị bắt nén lại.
- Cả tiêu đề, kể cả nhãn, dài quá 100 ký tự.
- Độ dài phần móc nằm ngoài khoảng của kho. Khoảng này bị thu theo sức chứa khối chữ thumbnail (`thumb.hook_capacity`: trung vị
  phần đầu dài nhất còn vừa ở cỡ sàn của 10 tiêu đề thắng, chỉ tính câu bị cắt), vì chữ trên thumbnail phải là trọn câu móc.
- **Không vừa khối chữ thumbnail** ở cỡ sàn (`thumb.fit_problem`: dựng thử trên nền trống). Lý do: p001 (12/2026) có 2 gói 75–81
  ký tự qua lọc nhưng không dựng được thumbnail.
- Không có từ khóa thể loại của gói. Chữ thể loại của nguồn (`genre_word`, vd. "nữ cường") không thay được từ khóa gói. Lượt viết
  tự kiểm luật này (`val_write`) để model sửa ngay trong lượt (p001 12/2026: cả 5 ứng viên chỉ có "nữ cường", bị loại hết).
- Còn chữ Hán hoặc dấu vết Trung (`vn_guard.yaml → cn_traces`, cả `block` lẫn `patterns`).
- Có tên nhân vật.
- Có dấu chấm phẩy.
- Có cụm "nữ + X" mà kho tiêu đề ngách không có (`role_terms`).
- **Từ khóa thể loại**: nếu nguồn có thì ứng viên bắt buộc giữ, và đặt ở vị trí có lift cao nhất trong kho (`đầu`, `giữa` hoặc `cuối`;
  xét chỗ từ khóa xuất hiện sớm nhất).
- **Cách gọi hợp bối cảnh**: truyện hiện đại có từ trong `title.yaml → address.archaic` thì loại.
- **Giữ ý gốc**: thiếu bất kỳ ý **lõi** nào thì loại. Ý có mặt khi đủ cụm nhận diện của mỗi nhóm, so khớp có dấu theo ranh giới từ.
  Ý **phụ** được bỏ.

## 5. Chấm bằng dữ liệu, không tự khen
**a. Đọc lạnh có đáp án** (MỘT lượt model rẻ, `prompts/title_cold.md`; code chấm)
- Model không biết gì về truyện, chỉ đọc từng tiêu đề và trả lời ba ý:
  - ai: quan hệ giữa nhân vật chính và người đối diện;
  - chuyện gì;
  - cú lật.
- **Đáp án do code ghép từ ý móc.** Với truyện kể ngôi thứ nhất, ý "ai" là "tôi và {vai đối diện}"; "tôi" là đủ cho người kể,
  không nêu nghề hay giới tính.
- **Cách chấm từng ý:**
  - ai: đạt khi câu trả lời nêu đúng vai đối diện, tức là có cụm nhận diện của vai đó.
  - chuyện gì, cú lật: mỗi ý lõi được chấm trên **toàn bộ** câu trả lời "chuyện gì" + "cú lật", không theo từng ô, vì người đọc
    chia ô thế nào cũng được. Ý vẫn phải có đủ cụm nhận diện; trùng một chữ là không đủ. Nhóm cụm của vai đối diện đã chấm ở ý "ai"
    thì không bắt lặp lại, vì người đọc có thể gọi là "cô ấy". Một ô đạt khi mọi ý lõi thuộc ô đó có mặt.
  - Ô không có ý lõi thì không chấm.
- Đúng ít nhất `title.yaml → cold.need` ý (mặc định 2) thì ứng viên đạt.

**b. Xếp hạng mù** (MỘT lượt model rẻ, `prompts/title_rank.md`)
- Trộn các ứng viên đạt với 10 tiêu đề thắng thật cùng thể loại lấy từ kho. Thứ tự trộn cố định theo truyện.
- Model xếp hạng theo khả năng tự mình bấm xem, không biết câu nào là của kênh.
- Ứng viên xếp cao nhất thành tiêu đề (gói 1). Các gói A/B chọn theo hướng (§7). Không hỏi chủ kênh chọn.

**Khi không có ứng viên đạt**
- Không ứng viên nào qua đọc lạnh → xếp hạng trên các ứng viên qua lọc, ghi cảnh báo.
- Không ứng viên nào qua lọc → lỗi bước câu móc (báo rõ từng lý do).

## 6. Nhiều tập cùng nguồn
- Các tập dùng chung tiêu đề của tập 1 (cùng `scout.json → bvid`), chỉ đổi `· Tập {k}`. Tập ≥ 2 không viết hay chấm lại.
- Thumbnail có thêm huy hiệu "TẬP {k}".
- **Tiêu đề tập 1 lỗi** (kể cả chạm trần lượt gọi): ghi `hooks.json → failed` cho MỌI tập cùng nguồn (không còn `chosen`), các bước
  phụ thuộc tiêu đề (đóng băng chữ, SEO, hình, Shorts, thumbnail, QA, duyệt 2) chuyển ↻ — không tập nào dùng lại tiêu đề cũ; báo ngay.

## 7. Gói A/B (tiêu đề + thumbnail) và thumbnail
Áp cho video dài (Shorts không có A/B); chủ kênh chốt 02/12/2026.
- **Mỗi video có 3 gói.** Mỗi gói gồm 1 tiêu đề và 1 thumbnail, chữ trên thumbnail là câu móc của **chính** tiêu đề đó. Lưu ở
  `upload/ab/goi_1..3/{title.txt, thumbnail.png}`.
- **Chọn 3 tiêu đề theo hướng** (`hooks.pick_packages`, chủ kênh 02/12/2026): mỗi hướng (§3b) lấy ứng viên tốt nhất **của hướng
  đó**, tức là ứng viên có hạng mù cao nhất trong các ứng viên đã qua lọc và đọc lạnh.
  - Hướng không có ứng viên đạt → lấy ứng viên đạt tiếp theo (hạng cao nhất còn lại) của hướng khác, ghi cảnh báo nói rõ hướng
    nào bị thay và bằng ứng viên nào (`packages[].substitute`).
  - Các gói xếp theo hạng mù: gói 1 là ứng viên hạng cao nhất. `hooks.json → packages[]` ghi `direction` của từng gói.
- **Thumbnail khác hình:**
  - gói 1: linh vật;
  - gói 2: tranh minh họa mẫu B (Z-Image qua ComfyUI, `titi/thumb_b.py`, `config/thumb_b.yaml`). Nếu ComfyUI không chạy thì gói 2
    dùng linh vật dự phòng và ghi cảnh báo;
  - gói 3: linh vật biểu cảm khác, nền khác màu (`thumb.yaml → card.alt_mascots`, `mascot_bg_alt`).
- **Gói mặc định** là gói 1; ảnh của nó chép thành `upload/thumbnail.png`.
- **`metadata.md`** ghi 3 gói và cách đặt thử trên YouTube Studio bản máy tính: thử cả tiêu đề lẫn thumbnail, không đổi gì khi
  đang thử.
- **Nhiều tập cùng nguồn:** cả 3 gói dùng chung cho mọi tập, chỉ đổi `· Tập k` và huy hiệu "TẬP k".
- **Kiểm thumbnail:** đọc ở cỡ 320×180 và 168×94, kiểm chữ đỏ. Trượt thì ghi cảnh báo; chữ trên thumbnail không bị đổi (luôn là câu
  móc của tiêu đề gói).
- **Gói nào không dựng được thumbnail thì bước thumbnail trượt** (không ✔), báo cáo `thumbnails.json` vẫn ghi lỗi từng gói.

## 8. Học vòng lại
- `titi iq ab <video|số truyện> <gói thắng>`: ghi kết quả thử A/B của YouTube vào kho (`ab`). Khuôn câu chỉ có ở gói thắng
  được nhân trọng số `title.yaml → ab.win_boost`, trần `ab.max_weight`. Trọng số này lưu ở `ab_weights` và được áp ngay khi đọc kho. Truyện bài tập không ghi.
- Cùng lệnh đó: **hướng** của gói thắng (nếu khác hướng mọi gói thua) được nhân `ab.win_boost` trong `ab_dir_weights`. Điểm hướng
  = lift đối thủ × trọng số này (`title_kb.for_genre`, `best_direction`), đưa vào bước viết.
- Sau khi đăng, `titi iq track` ghi vào `data/title_kb.json → own`: CTR và giữ chân 48 giờ đầu, kèm khuôn tiêu đề đã dùng.
- Khuôn nào đã dùng ≥ `title.yaml → learn.min_videos` video mà CTR trung vị thấp hơn trung vị CTR của kênh thì bị hạ trọng số
  (`weights`, nhân `learn.low_weight`). Bước viết ứng viên xếp khuôn theo lift × trọng số.
- `titi iq daily` báo các khuôn đang bị hạ trọng số.

## 9. Tệp
| Phần | Tệp |
|---|---|
| Code | `titi/hooks.py` (viết, lọc, đọc lạnh, xếp hạng, gói theo hướng, nhiều tập), `titi/iq/title_kb.py` (kho, hướng, học vòng lại) |
| Prompt | `prompts/title_write.md`, `prompts/title_cold.md`, `prompts/title_rank.md` |
| Cấu hình | `config/title.yaml` |
| Kết quả | `upload/hooks.json` gồm: `ideas` (hạng, cụm nhận diện), `opposite`, `facts` (đáp án do code ghép), `candidates` (lọc, giữ ý gốc, đọc lạnh, hạng), `rank_order`, `chosen`, `ab`, `title`, `thumb_alts` |
