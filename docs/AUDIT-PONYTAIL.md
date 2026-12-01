# Audit toàn repo Ti Ti Audio — cái gì XÓA, GỘP, CẤT (mức ultra)

Ngày 2026-12-01 · chỉ đọc, không sửa file nào trong repo.

**Repo này làm gì:** biến truyện Trung trên Bilibili thành truyện audio tiếng Việt cho YouTube:
tìm nguồn → dịch chuyển thể (titi/adapt) → giọng clone → âm nền + SFX → video tranh tô màu → thumbnail → SEO → theo dõi sau đăng.
**Tải giả định:** một người chạy trên một máy Windows, mỗi lần một truyện. Không có nhiều người dùng cùng lúc, nên tôi không xét lỗi tranh chấp hay tải lớn.

**Cách đo "cần hay thừa":** so từng phần với LUỒNG LÕI chủ kênh đã chốt (a–g). Phần nào luồng lõi không gọi thì là ứng viên XÓA hoặc CẤT.
Mọi kết luận "không ai dùng" đều đã grep cả titi/, tools/, tests/, config/, prompts/, docs/, kể cả chuỗi động (tên prompt dạng chuỗi, `__import__`, `getattr`, import trong hàm).
Đồ thị import đã dựng bằng `ast` cho mọi file .py.

**Kết quả test hiện tại:** `python -m unittest discover tests` → 324 test, OK (1 expected failure), 133 s.

---

## Bảng tóm tắt (đơn vị: dòng)

| Nhóm | Số mục | Dòng bớt khỏi luồng lõi (ước) |
|---|---|---|
| XÓA (code chết / phần đã bỏ) | 22 | ~2.900 |
| GỘP (trùng việc) | 6 | ~180 |
| CẤT ra ngoài luồng (giữ ở legacy/ hoặc ngoài repo) | 6 | ~7.400 (trong đó ~5.400 là fixture JSON) |
| Bug / Risk / thiếu test trong luồng lõi | 9 | — |

Các số dòng là ước lượng từ `wc -l` và khoảng dòng ghi trong từng mục. Có cộng cả test đi kèm.

---

## Must fix (lỗi thật trong luồng lõi)

1. **`--scope ep1/ep2` âm thầm dịch CẢ truyện** (`titi/cli.py:L32-38`, `titi/adapt/__init__.py:L61-66`)
   - **What this is:** `titi remake --scope` cho phép chỉ chuyển thể một phần truyện, và help ghi "0..1 hoặc ep1/ep2".
   - **Problem:** `_scope("ep1")` trả về chuỗi `"ep1"`, còn `_scope_end` chỉ hiểu số. Gõ `--scope ep1` vẫn dịch hết truyện, tốn khoảng 50 lượt gọi model mà không báo gì.
     Luồng lõi lại cần "tách tập khi quá dài": localize đã đề xuất tập (`loc["episodes"]`), nhưng không có cách nào chạy riêng một tập.
   - **Fix:** trong `_scope_end`, nhận `"epN"` thì lấy `loc["episodes"][N-1]["to_scene"]` rồi tra ra dòng `to`. Khoảng 5 dòng. Nếu chưa làm thì xóa chữ "ep1/ep2" khỏi help.
   - **If we skip it:** truyện dài không tách tập được, và người chạy tưởng mình đang dịch một tập.

2. **`--upto G1` chạy luôn tới G2** (`titi/adapt/__init__.py:L50-56`, `titi/cli.py:L645`)
   - **What this is:** cờ `--upto G0|G1|G2` cho biết chạy tới cổng nào thì dừng.
   - **Problem:** `run()` chỉ dừng khi `upto == "G0"`. Luồng mới không còn bước G1 riêng, nên `--upto G1` chạy hết kịch bản, gồm cả các lượt opus đắt.
     Chỗ G1 còn sót: `ARTIFACT["G1"]` (`adapt/gates.py:L16`) trỏ tới `script_faithful.txt`, file mà luồng mới không còn ghi.
   - **Fix:** bỏ `"G1"` khỏi `choices` và khỏi `ARTIFACT`, chỉ để `G0 | G2`. Xóa 2 dòng.
   - **If we skip it:** gõ nhầm là tốn cả lượt dịch.

3. **Clone lại giọng mà truyện cũ vẫn đọc bằng giọng cũ** (`titi/tts.py:L634`)
   - **What this is:** mỗi câu đọc xong được cất trong `voice/lines/<băm>.wav`. Lần chạy sau thấy file có sẵn thì bỏ qua câu đó.
   - **Problem:** mã băm dùng `v.ref`, tức đường dẫn file giọng mẫu, không dùng nội dung file. `titi voices clone` luôn ghi đè cùng một file `assets/voices/private/narrator_ref.wav` (`voice_clone.py:L284`).
     Ví dụ: clone giọng mới rồi chạy `titi voice 12` cho truyện đã đọc. Mọi câu "đã có", nên cả truyện vẫn là giọng cũ.
     Phụ: đường dẫn tuyệt đối nằm trong mã băm, nên đổi ổ đĩa hay dời repo là đọc lại toàn bộ.
   - **Fix:** đưa `ref_sha1` (đã có trong manifest clone, `voice_clone.py:L299`) vào mã băm thay cho đường dẫn. Đổi 1 dòng.
   - **If we skip it:** thành phẩm lẫn giọng, và rất khó nhận ra khi nghe lướt.

4. **Câu móc không bỏ được tên kênh nguồn** (`titi/cli.py:L265`, `titi/ingest.py:L56`, `titi/hooks.py:L63-67`)
   - **What this is:** `titi hook` dịch tiêu đề video nguồn. Trước khi dịch, nó cắt nhãn không phải nội dung, trong đó có tên kênh nguồn.
   - **Problem:** `scout.json` chỉ được ghi `bvid`, `title` và các trường điểm, không có `owner`. Vì vậy `source_title` luôn trả tên kênh rỗng.
     Tiêu đề kiểu "【某某有声】…" chỉ được cắt khi tên đó tình cờ nằm trong `source_strip`.
   - **Fix:** ghi `"owner": v.owner` vào `scout.json`, ở cả hai chỗ. Mỗi chỗ một dòng.
   - **If we skip it:** câu móc, và vì thế cả tiêu đề lẫn thumbnail, có thể mang tên kênh Trung.

5. **Thumbnail cũ còn nằm trong thư mục đăng** (`titi/thumb.py:L708-790`, `titi/qa.py:L156`, `titi/proof.py` `HASH_GLOBS`)
   - **What this is:** `titi thumb` tạo thumbnail mẫu A, ghi vào `upload/thumbnail_*.png`.
   - **Problem:** truyện từng chạy mẫu B thì vẫn còn file `thumbnail_2.png`. Chạy lại khi ComfyUI tắt chỉ ghi A vào `thumbnails.json`, nhưng không xóa file B.
     REVIEW.md vẫn ghi "Chọn 1 trong 3 … upload/thumbnail_*.png", và glob đó còn bắt cả các ảnh xem trước `thumbnail_1_320x180.png`.
   - **Fix:** đi cùng việc xóa mẫu B (mục 9). Chỉ ghi và đọc `upload/thumbnail.png`.
   - **If we skip it:** lúc DUYỆT 2 dễ chọn nhầm ảnh cũ.

---

## Should fix — XÓA / GỘP / CẤT (xếp theo cỡ và mức quan trọng)

6. **CẤT bộ phản ví dụ remake** (`tests/fixtures/remake_errors/*` gồm 27 file, 5.174 dòng; `tests/test_adapt_fixtures.py:L1-225`; `docs/CHECK-COVERAGE.md:L1-158`)
   - **What this is:** mỗi file JSON chứa một lỗi kịch bản mẫu, và test kiểm rằng bộ kiểm bắt được lỗi đó.
   - **Problem:** chủ kênh đã chốt CẤT. Nhiều file nói về phần đã bỏ:
     - `test_adapt_fixtures.py:L5`, `L133` còn nói "plan_gate dừng".
     - Fixture 07b dựa vào `hard.LINT_RULES_G1`, biến này không còn ai đọc (xem mục 16).
     - CHECK-COVERAGE nhắc `g2.run_checks`, `g2.presence`, nay đã ở legacy.
   - **Fix:** chuyển `tests/fixtures/remake_errors/`, `tests/test_adapt_fixtures.py` và `docs/CHECK-COVERAGE.md` sang `legacy/eval/` (unittest không tìm thấy ở đó).
   - **If we skip it:** mỗi lần chạy test phải đọc 5.400 dòng cho luồng đã bỏ, và các test đó báo hỏng sai chỗ.
   - **Tiết kiệm:** ~5.560 dòng.

7. **XÓA `titi/autofix.py`** (`titi/autofix.py:L1-430`, cộng test)
   - **What this is:** tự sửa kịch bản theo luật cố định (vòng LOOP, câu nhắc kênh, số Shorts trùng, tag [SHOT]…). Nó là vòng sửa của remake cũ R1/R2/R3.
   - **Problem:** không file nào trong titi/ hay tools/ import nó. Chỉ test gọi:
     - `tests/test_remake_conv.py:L70-108`
     - `tests/test_story_logic.py:L9`, `L100-104`, `L140-145`, `L150-152`, `L178-186`
     - `tests/test_kinship.py:L188-197`
     Khóa `remake.autofix` (`config/pipeline.yaml:L35`) cũng không ai đọc. Docstring `script.py:L10`, `L24` còn nói "titi remake tự xóa dòng (autofix)", điều này không còn đúng.
   - **Fix:** xóa file và các test trên. Chuyển `BirthOrder` (`test_remake_conv.py:L52-68`, là test kinship) sang `test_kinship.py`, rồi xóa `test_remake_conv.py`.
   - **If we skip it:** 430 dòng phải giữ khớp với lint, mà không bước nào chạy chúng.
   - **Tiết kiệm:** ~540 dòng.

8. **CẤT style benchmark, chỉ giữ `pick` cho gói thể loại** (`titi/style/benchmark.py:L1-845`, `titi/style/genres.py:L1-218`, `titi/style/cli.py:L1-24`, `prompts/style_{opening,body,genre}.md` 88 dòng, `titi/cli.py:L197-199` + `L668-671`, `titi/thumb_bench.py:L1-96`, `tests/test_style.py` trừ `L136-144`, `docs/STYLE.md`)
   - **What this is:**
     - Đo nhịp kể của các truyện thắng, ghi `data/style/benchmark.json`.
     - Dựng `config/genres/*.md`.
     - `thumb_bench` đo bố cục thumbnail, ghi `data/style/thumb_bench.json`.
   - **Problem:** luồng lõi chỉ đọc DỮ LIỆU, gồm `benchmark.json → thresholds`, `genres/*.md` và `thumb_bench.json`. Phần code duy nhất luồng lõi gọi là `style.genres.pick` (`adapt/localize.py:L215-220`).
     Nhưng `genres.py:L20-21` kéo theo cả `benchmark.py` (845 dòng).
   - **Fix:**
     - Chuyển `pick`, `_key`, `GENRE_DIR`, `style_cfg` và `GENRE_KEYS` (khoảng 45 dòng) sang `titi/adapt/genre.py`.
     - Chuyển phần còn lại của `titi/style/`, cùng `thumb_bench.py`, 3 prompt `style_*`, lệnh `titi style` và `docs/STYLE.md` sang `legacy/style/`.
     - Bỏ `config/style.yaml:L4-36` (`bench`) và `L86-94` (`genre_keywords`: chỉ có người ghi, không có người đọc).
   - **If we skip it:** luồng lõi kéo theo 1.000 dòng benchmark chỉ để chọn một gói thể loại.
   - **Tiết kiệm:** ~1.380 dòng khỏi luồng.

9. **XÓA thumbnail mẫu B (Z-Image/ComfyUI) và bộ Việt hóa prompt ảnh**
   - **Vị trí:**
     - `titi/thumb.py:L25-34`, `L46-54` (phần `gen`), `L485-563`, `L594-595`, `L652-658`, `L727-766`
     - `titi/vnguard.py:L29-165`
     - `config/comfy_workflow_zimage.json`, `config/comfy_workflow_realvis.json`
     - `config/thumb.yaml:L63-85`
     - `config/vn_guard.yaml:L28`, `L39-75`
     - `config/scenes.yaml`: `vn_anchors` (23 cảnh) và `L200-221`
     - `config/characters.yaml` (cả file)
     - `tests/test_vn.py:L40-120`
   - **What this is:** mẫu B dựng ảnh minh họa bằng ComfyUI. vnguard dịch và lọc mô tả tiếng Anh cho ảnh đó.
   - **Problem:** nhu cầu đã chốt là "THUMBNAIL mẫu A linh vật + câu móc". Không có thứ gì khác trong luồng dùng B.
     - `thumb_prompt` (`thumb.py:L532-544`) có docstring "giữ cho titi doctor", nhưng doctor không gọi nó.
     - Help của `titi thumb` (`cli.py:L656`) vẫn tả mẫu C, dù C đã bỏ.
     - `config/characters.yaml` chỉ còn `style_prompt` cho B. `Config.archetypes` (`config.py:L63-65`) không ai gọi.
   - **Fix:**
     - Xóa các khối trên.
     - Giữ `vnguard.guard()` (`L17-26`) vì lint dùng; chuyển nó vào `lint.py`.
     - Giữ `comfy.py` cho `sfx gen`, bỏ `gen_size` (`comfy.py:L43-48`).
     - Sửa `make()` chỉ còn A: bỏ `only`/`use_comfy`, rồi sửa `cli.py:L212`, `L656`, `L528-530`, `L551`.
   - **If we skip it:** mỗi lần chạy vẫn dò ComfyUI, và người duyệt thấy 2–3 thumbnail.
   - **Tiết kiệm:** ~480 dòng.

10. **XÓA phần nhiều giọng của tts** (multi, slots, preset, clip tùy chọn, preview)
    - **Vị trí:**
      - `titi/tts.py`: `L68-79` (gộp lại thành `narrator_ref`), `L104-106`, `L115-165`, `L190-194`, `L210-242`, `L250-270`, `L278-285`, `L581-585`, `L613-614`, `L729-780`
      - `titi/cli.py:L422-430`, `L447-450`, `L619-625`, `L661`
      - `titi/config.py:L59-61`
      - `config/voices.yaml:L9-11`, `L17`, `L28-29`, `L54`, `L86-107`
      - `titi/voice_clone.py:L207-208`
    - **What this is:** chế độ mỗi nhân vật một giọng, đổi giọng theo cảm xúc, và giọng dự phòng.
    - **Problem:** nhu cầu là một giọng narrator clone cho mọi truyện. Thiếu khóa `mode`, `single_voice` rơi về multi, nên cấu hình hỏng thì âm thầm đổi giọng.
      - `voices.yaml` còn khóa `whospeaks` mà chỉ `legacy/` đọc.
      - `localize.py:L269` vẫn sinh `voice: NAM_trẻ…` cho từng nhân vật, nhưng không còn ai dùng.
    - **Fix:**
      - Chỉ giữ `_resolve`, `style`, `single_style`, `_voice`, `single_pick`, `narrator`, `for_event`.
      - Xóa lệnh `voices preview` và `optional_clips` trong doctor.
      - Sửa test: `tests/test_voices.py:L13`, `L24-26`, `L54`, `L99-106`, `L133-165`; `tests/test_sound.py:L60-127`; `tests/test_voice_clone.py:L190`, `L292-302`.
    - **If we skip it:** mỗi lần sửa giọng phải đọc cả hai đường, và test chạy ở chế độ multi mà luồng thật không dùng.
    - **Tiết kiệm:** ~330 dòng.

11. **XÓA phần lint chỉ dành cho remake cũ** (`titi/lint.py`)
    - **What this is:** lint là bộ kiểm luật kịch bản. Luồng mới vẫn chạy toàn bộ lint ở bước cuối (`adapt/review.py:L229`).
    - **Problem:** nhiều nhánh chỉ phục vụ kịch bản R1/R2/R3:
      - **`L131-162` vòng lặp và re-hook (32 dòng):** prompt mới cấm viết `[LOOP_*]` và `[REHOOK]` (`prompts/adapt_translate.md:L52`). Vì vậy truyện nào cũng nhận cảnh báo giả: "Không có vòng lớn L0", và "re-hook" cứ mỗi 3 phút. Cảnh báo giả rơi vào báo cáo DUYỆT 1.
      - **`L580-604` `money_check` (25 dòng):** chỉ chạy khi bible có `money`, mà bible của adapt (`localize.bible_view:L487-493`) không có khóa đó. Tiền đã do `hard.money_in_table` kiểm.
      - **`L768-795` `qa_blocking_issues`, `logic_blocking_issues`, `llm_blocking` (28 dòng):** đọc `logic_llm.json` và `qa_llm.json`, do R3 cũ ghi. Không còn ai ghi hai file đó, trừ `tools/e2e_smoke.py:L189`, nơi ghi nhầm SEO_DRAFT vào `qa_llm.json`.
      - **`L343-347` `is_child`:** chỉ autofix dùng.
      - **`L290-294` thời lượng:** cần `bible.target_minutes`, adapt không ghi.
      - **`L350-375` + `L280` `vn_check`:** báo LỖI CHẶN cho mô tả `appearance` tiếng Anh "dùng sinh ảnh thumbnail". Mẫu B bỏ thì không còn ảnh nào sinh từ đó.
      - **`L50-51` `Report.to_dict`:** không ai gọi.
    - **Fix:**
      - Xóa các khối trên.
      - Bỏ config `pipeline.yaml:L184-187` (`max_open_loops`, `loop_close_within_min`, `rehook_max_gap_min`), `L202` (`duration_tolerance`) và `L208-210` (`rules.money`).
      - Sửa test: `test_core.py:L69-75`, `test_story_logic.py:L78-97`, `L188-221`.
    - **If we skip it:** báo cáo duyệt đầy cảnh báo giả, nên người duyệt quen bỏ qua cảnh báo thật.
    - **Tiết kiệm:** ~200 dòng code, ~60 dòng test.

12. **XÓA sổ tiền cũ trong `money.py`** (`titi/money.py:L134-274`)
    - **What this is:** gồm `ledger_amounts`, `fmt`, `check`, `balances`, `fill_words` và `money_md`. Đây là sổ thu chi `bible.money` của remake cũ.
    - **Problem:** chỉ `lint.money_check` (đường chết ở mục 11) và test dùng chúng. `fill_words` và `money_md` thì không ai gọi.
      Luồng mới chỉ cần `words_to_amount` và `find_amounts` (`L29-133`, dùng ở `adapt/hard.py:L189`, `L203`).
    - **Fix:** xóa `L134-274` và `tests/test_story_logic.py:L78-97`.
    - **If we skip it:** 140 dòng số học mà không bước nào chạy.
    - **Tiết kiệm:** ~160 dòng.

13. **XÓA đường "remake cũ" và các nhánh dự phòng "mô-đun chưa có"**
    - **Vị trí:**
      - `titi/remake.py:L1-16`
      - `titi/cli.py:L47-55`, `L96-103`, `L338-344`, `L672-676`, cờ `--from` ở `L645`
      - `titi/content_gate.py:L3-4`, `L15-19`, `L31-48`
      - `titi/adapt/ledger.py:L1-5`
    - **What this is:** các lớp bọc để chạy khi `titi.adapt`, `lint` hay `art` "chưa có".
    - **Problem:** cả ba mô-đun đều đã có, nên các nhánh `except ImportError` không bao giờ chạy.
      - `remake.py` chỉ còn `cli` (trong nhánh chết) và `tools/e2e_smoke.py:L175` gọi.
      - `adapt/ledger.py` là bí danh mà docstring bảo `hooks.py` cần, nhưng `hooks.py:L53` đã import thẳng từ `adapt.common`.
    - **Fix:** xóa hết. `cmd_remake` gọi thẳng `adapt.run`, và `content_gate.status` chỉ còn 5 dòng gọi `adapt.gates`.
    - **If we skip it:** người đọc tưởng có hai luồng remake.
    - **Tiết kiệm:** ~75 dòng.

14. **GỘP: cổng lint ở DUYỆT 1 và trong `titi run` trùng với cổng nội dung** (`titi/cli.py:L96-103`, `L338-344`; `titi/lint.py:L757-765`, `L798-802`)
    - **What this is:** trước DUYỆT 1 và trước bước voice, code chạy lại `lint.gate_errors`.
    - **Problem:** bước cuối của adapt đã đưa mọi lỗi lint vào verdict G2 (`review.final_checks`). Cổng nội dung (`content_gate.require`) đã chặn khi verdict không đạt, hoặc khi `script.txt` bị sửa (lệch mã băm).
      Lần lint thứ hai không bắt thêm được gì. Sau mục 11 nó chỉ còn chạy lại chính lint đó.
    - **Fix:** xóa `gate_errors`, `format_errors` và hai chỗ gọi trong cli; chỉ dùng `content_gate`. Sửa `tests/test_gates_practice.py:L149-184` (bỏ `mock.patch("titi.lint.gate_errors")`).
    - **If we skip it:** có hai cổng cho cùng một việc, có thể báo hai thông điệp khác nhau.
    - **Tiết kiệm:** ~30 dòng.

15. **XÓA "bí mật hồi 1" trong câu móc** (`titi/hooks.py:L45-60`, `L113-124` phần `secrets`, `L151`; `titi/adapt/common.py` `vn_ids` `L246-~260`)
    - **What this is:** khi kiểm câu móc có "không lộ kết", code đọc bảng bí mật từ `adapt/source_map.json`.
    - **Problem:** bản đồ nguồn đã bỏ, nên không còn ai ghi `source_map.json`. Hàm luôn trả `[]`, và docstring của nó cũng tự nói vậy.
      `vn_ids` chỉ được hàm này dùng. Prompt `hook_check.md` vẫn nhận `{{SECRETS}}` = "(không có)".
    - **Fix:** xóa hàm và tham số `secrets`; bỏ khối bí mật trong prompt.
    - **If we skip it:** mỗi lần chạy hook là một lần đọc file không tồn tại, và code gợi ý một phép kiểm không có thật.
    - **Tiết kiệm:** ~40 dòng.

16. **XÓA rải rác: hàm và hằng không ai gọi** (đã grep cả test, config, chuỗi động)
    - `titi/script.py:L73-88`, `L133-149`: `character_keys`, `to_text`, `render_event`, `beat_blocks`, `replace_beats`. Chỉ `test_core.py:L57-62` dùng.
    - `titi/kinship.py:L590-601`, `L617-623`: `by_term_thu`, `all_with_thu`, `table_text`.
    - `titi/project.py:L75-84`: `Registry.recent_motifs`, `previous`.
    - `titi/config.py:L38-40`, `L59-65`: `visual_root`, `voice_slots`, `archetypes`, kèm khóa `paths.visual` (`pipeline.yaml:L6`).
    - `titi/adapt/__init__.py:L202-207` (`_by_check`) và `L339` (`_ = (read_json, tpl)`).
    - `titi/adapt/hard.py:L207` (`LINT_RULES_G1`: `translate.py:L26` có bản riêng) và `L227-228` (`numbered`).
    - `titi/adapt/common.py:L182-183` (`write_md`), `titi/adapt/localize.py:L446-451` (`_pref`).
    - `titi/util.py:L73-77` (`need_bin`).
    - `titi/visual.py:L97-112` (`refresh_label`), `titi/art/render.py:L32-34` (`_ease_out`), `L590-591` (`load_plan`).
    - `titi/art/page.py:L277-284` (`region_map` chỉ test dùng; `line_alpha`), `titi/art/registry.py:L45-46` (`unregister`).
    - `titi/art/compose/kit.py:L133-134`, `subjects_animals.py:L106-107`, `titi/brand/mascot.py:L88-89`, `L320-325`.
    - `titi/watermark.py:L141-166` và `DEFAULT["avoid"]` `L22-29`: chỉ test dùng (`test_reup.py:L106-108`). `art/text.py` có cách riêng.
    - `titi/discover_heat.py:L96-103` (`wilson_lower`, chỉ test), `titi/discover.py:L63-64` (`data_dir`) và khóa `search_cache_hours` ở `L38`.
    - `titi/iq/rivals.py` `LIST_NOTE`.
    - **Fix:** xóa, và sửa các test tương ứng. Lưu ý: các hàm `g_*`, `b_*`, `s_*` trong `art/compose/*` trông như chết nhưng được đăng ký bằng decorator. GIỮ chúng.
    - **Tiết kiệm:** ~190 dòng.

17. **XÓA các công cụ một lần đã xong hoặc đã hỏng** (`tools/patches/cli_discover.py:L1-96`, `tools/thumb_compare.py:L1-44`, `tools/e2e_smoke.py:L1-254`)
    - **`cli_discover.py`:** bản vá cho `titi/cli.py`. Bản vá đã nằm trong `cli.py:L275-297`, nên chạy lại chỉ báo "đã áp". `docs/DISCOVER.md:L18` còn nhắc tới nó.
    - **`thumb_compare.py`:** so A/B/C, mà B và C bỏ. Không ai import.
    - **`e2e_smoke.py`:**
      - Dựa trên remake cũ: gọi `titi.remake`, đặt `pipeline["remake"]["target_minutes"]` (`L168`), ghi `qa_llm.json` (`L189`).
      - Không ghi verdict G2, nên `qa` sẽ bị cổng nội dung chặn.
      - Nếu muốn giữ một bài thử toàn luồng, viết lại sau khi gọn; còn không thì xóa.
    - **Tiết kiệm:** ~394 dòng.

18. **XÓA cổng điểm trong `titi go`; cân nhắc xóa luôn `titi scout`** (`titi/cli.py:L224-246`, `L257-262`, `L641-642`; `titi/bilibili.py:L150-151`, `L159-171`, `L175-220`; `titi/ingest.py:L56`; `config/pipeline.yaml:L47-63`; `tests/test_core.py:L155-164`)
    - **What this is:** `titi go` chấm "độ win" rồi từ chối khi điểm là "BỎ" hoặc "CÂN NHẮC". `titi scout` in điểm và ghi `data/scout_log.json`.
    - **Problem:**
      - Nhu cầu đã chốt: `titi discover` chọn nguồn, rồi `titi go` vào thẳng bước dịch.
      - `cmd_discover --auto` đã phải gọi `force=True` để vượt cổng này (`cli.py:L293-294`).
      - `scout_log.json` chỉ có người ghi, không có người đọc.
      - Điểm trong `scout.json` cũng không ai đọc. Chỉ `title` được dùng, cộng `owner` khi sửa mục 4.
    - **Fix:**
      - Tối thiểu: xóa `L257-262`, bỏ `--yes` và `--force`, và ghi `scout.json = {bvid, title, owner}`.
      - Nếu bỏ `titi scout`: xóa thêm `cmd_scout`, `bilibili.score` và `report`, nhánh `with_channel`, khối `bilibili.score` trong yaml, và `test_score`.
    - **Tiết kiệm:** 10 dòng (tối thiểu) đến khoảng 115 dòng.

19. **CẤT `titi/proof.py` ra khỏi QA** (`titi/proof.py:L1-72`, `titi/qa.py:L130-132`, `titi/cli.py:L148-153`, `L649`, `config/pipeline.yaml:L298-300`, `tests/test_reup.py:L137-157`, `tests/test_gates_practice.py:L43`, `L94-96`)
    - **What this is:** đóng gói bằng chứng chống reup (mã băm, kịch bản) rồi `git commit` riêng.
    - **Problem:**
      - Chủ kênh chốt CẤT. QA đang tự gọi nó (`qa.py:L130-132`) mỗi khi QA đạt, nên QA có tác dụng phụ là commit git.
      - STATE ghi rằng proof đẩy chữ kịch bản vào repo công khai.
    - **Fix:** xóa 3 dòng trong qa.py, chuyển `proof.py` và lệnh `titi proof` sang `legacy/`, rồi bỏ config và test kèm.
    - **Tiết kiệm:** ~115 dòng khỏi luồng.

20. **GỘP: chọn tiêu đề nhiều phương án đã thành vô ích** (`titi/seo.py:L270-301`, `L304-312`; `titi/cli.py:L654` `--title`; `prompts/adapt_seo.md` phần `title_options`)
    - **What this is:** `seo.plan` nhận 4 phương án tiêu đề từ `seo_draft` và cho titi iq chấm điểm để chọn. `--title N` là bước chọn tay.
    - **Problem:**
      - Theo nhu cầu, tiêu đề = câu móc dịch từ tiêu đề nguồn. `cmd_run` (`cli.py:L327-329`) luôn tạo câu móc trước `plan`, nên `picked` luôn có, `choose = 0`.
      - Vì vậy 4 phương án và điểm iq không bao giờ được chọn, chỉ còn dùng để lấy từ khóa.
      - `plan` lại raise khi `title_options` rỗng (`L271-273`), dù không cần chúng.
    - **Fix:**
      - Tiêu đề = `full_title(hook)`. Từ khóa lấy từ `seo_iq.analyze` như cũ.
      - Bỏ `--title`, nhánh `choose` và `entity_errors` cho phương án.
      - Prompt `adapt_seo` chỉ cần `summary`, `description_line1`, `hashtags` và `keyword`.
    - **Tiết kiệm:** ~30 dòng code, cộng một phần prompt, cộng bớt token của một lượt sonnet mỗi truyện.

21. **XÓA nhập SFX từ dự án cũ edit-bds** (`titi/sfxlib.py:L5`, `L158-172`; `titi/cli.py:L468-471`, `L662`; khóa `legacy:` trong `config/sfx_manifest.yaml`, 24 dòng)
    - **Problem:** STATE ghi các file đó đã được nhập. Không test nào gọi phần này. `docs/REUSE-FROM-EDIT-BDS.md` còn nhắc tới `render/…`, thư mục không còn tồn tại.
    - **Tiết kiệm:** ~45 dòng, cộng xóa doc đó (25 dòng).

22. **GỘP: `discover.main` và `auto_go` trùng `cli.cmd_discover`** (`titi/discover.py:L4`, `L790-835`)
    - **Problem:** hai đường làm cùng một việc. `discover_daily.bat` gọi `python -m titi.discover run`.
    - **Fix:** đổi file .bat thành `python -m titi discover %*` rồi xóa khối `main`, `auto_go`, `__main__`. Xóa luôn cờ ẩn `--no-yt` (`cli.py:L643`), không ai đọc.
    - **Tiết kiệm:** ~47 dòng.

23. **GỘP các helper trùng nhau**
    - `median`: `iq/common.py:L159-161` giống hệt `discover_heat.py:L25-27`. Giữ một bản.
    - `VideoInfo` dựng hai lần: `bilibili.py:L158` và `discover.py:L343`. Tách thành `B.video_info(d)`.
    - Link video: `discover.link` (`L71-72`) và `bilibili.py:L214` dựng cùng một URL.
    - `report.md` ghi hai bản giống nhau: `adapt/report.md` và `remake/report.md` (`adapt/__init__.py:L329-330`). Chỉ giữ một.
    - **Tiết kiệm:** ~15 dòng.

24. **XÓA khóa config không ai đọc**
    - `config/pipeline.yaml:L30-39`: cả khối `remake`. Chỉ `qa_blocking_checks` còn được `lint.qa_blocking_issues` đọc, và hàm đó chết (mục 11). Còn `target_minutes` thì chỉ e2e_smoke đọc.
    - `config/thumb.yaml`: `L9` (`hooks.fix_rounds`), `L56` (`card.stroke_dark_bg`), `L83` (`setting_strip`); `L5` (`size`): `compose` cứng `1280×720` (`thumb.py:L398`).
    - `config/vn_guard.yaml:L39` (`extra_people_warn`).
    - `config/sfx_manifest.yaml:L15` (`sources_banned`).
    - `config/voices.yaml` (xem mục 10).
    - **Tiết kiệm:** ~25 dòng.

25. **CẤT thư mục `brand/`** (`brand/build.mjs` 181, `brand/gen_bg.py` 108, 12 ảnh `bg/*.jpg`, ảnh avatar và banner A/B/C, `preview.png`)
    - **Problem:** không code, doc hay test nào tham chiếu. `build.mjs` cần `render/node_modules`, mà thư mục đó không còn. `thumb._logo` đọc ảnh từ `assets/brand/`, không đọc `brand/`.
    - **Fix:** chỉ giữ `avatar_final.png` và `banner_final.png` (chuyển vào `assets/brand/`). Phần còn lại đưa ra ngoài repo.
    - **Tiết kiệm:** ~290 dòng code, cộng ảnh nhị phân.

26. **Xác nhận `legacy/`: không còn ai import** (`legacy/titi_adapt/*`, 1.090 dòng; `legacy/prompts/*`, 306 dòng)
    - Đồ thị import cho thấy không file nào trong titi/, tools/ hay tests/ import `legacy.*`. Chỉ có import nội bộ giữa các file trong legacy.
    - `legacy/titi_adapt/` không có `__init__.py`, và các file dùng import tương đối (`from .ledger …`), nên chúng không chạy được như hiện tại. Đây là kho đọc, không phải code sống.
    - Chỉ có `config/voices.yaml:L86-91` (`whospeaks`) còn trỏ vào legacy (mục 10).

27. **Docs lỗi thời** (liệt kê; sửa chữ, không cần số dòng chi tiết)
    - `CLAUDE.md:L5-6` và `docs/RULES.md:L42`: còn nói `prompts/adapt_dramatize.md` (bản nâng). File này đã ở `legacy/prompts/`.
    - `docs/RULES.md:L8`, `L11` ("rồi nâng kịch tính"), `L24` (sổ trạng thái, bản đồ nguồn), `L76` (thumbnail Z-Image từ R3).
    - `README.md:L7`: luồng "R1 bible → R2 viết → R3 QA + tự sửa".
    - `docs/VOICE.md:L36` (quay về multi), `L50-56` (whospeaks ở `titi/adapt/`).
    - `docs/IQ.md:L52`, `L95` (R3); `docs/PIPELINE.md:L5` (`scout_log`); `docs/DISCOVER.md:L18` (patch).
    - `docs/VISUAL.md:L6-7` (autofix xóa [SHOT]); `docs/REUSE-FROM-EDIT-BDS.md` (cả file).
    - `docs/AUDIT-DOI-THU.md` mục 2: "mỗi truyện 4 phương án" (mâu thuẫn với mục 20). `docs/THUMB.md` và `thumb.yaml:L2-3`, `L63`: còn B/C.
    - `docs/STATE.md`:
      - Mục 1 dòng 2 còn "approve plan".
      - Mục 2 còn `style`, `proof`, `thumb_bench`, `thumb_compare`, `e2e_smoke`.
      - Mục 4 còn "whospeaks chưa nối", dù file đã sang legacy.
    - `titi/script.py:L1`: "cú pháp ở prompts/r2_write.md", file không tồn tại. `titi/project.py:L6`: `lint.json`, `qa_llm.json` ← R3.

---

## Missing test (luồng lõi)

28. **`titi/resilience.py` và `titi/hooks.py` chưa có test nào**
    - **Problem:** hai phần này là "tự xử lý lỗi" mà chủ kênh bắt giữ. `titi run` dựa vào `resilience.note` và `report` để làm tiếp việc không phụ thuộc, nhưng không test nào chạy được nhánh "việc hỏng → làm việc khác → thử lại cuối" (`cli.py:L358-392`).
    - **Fix:** viết một test cho `cmd_run`: giả cho `visual` hỏng lần đầu rồi đạt ở lần thử lại, và kiểm `shorts` và `qa` chạy sau. Một test cho `hooks.propose` với LLM giả: kiểm lỗi mãi thì vẫn ra câu móc và có ghi cảnh báo.

29. **Test hiện tại: 324 test, ĐẠT** (1 expected failure — lỗ hổng 10b đã ghi). Test `test_llm` mà STATE mục 6 báo hỏng nay đã đạt (commit e9a436e viết lại). Lưu ý: sau khi CẤT `test_adapt_fixtures` (mục 6) thì expected failure đó đi theo.

---

## Nice to have

30. **`titi/adapt/localize.py:L269`** vẫn tạo `voice` cho từng nhân vật, và `table_md` in cột "giọng". Bỏ cả hai sau mục 10 (~3 dòng).
31. **ÂM NỀN ENV:** chủ kênh đã bỏ hẳn ENV, và người điều phối đang tự gỡ (mix, sfxlib, sfxgen, preflight, lint, config, `tools/mix_levels.py`, `tests/test_mix_env.py`, `docs/AUDIO.md`). Báo cáo này không đề xuất gì thêm cho ENV, và tôi KHÔNG đếm số dòng ENV. Còn lại: `tools/sfx_listen.py` (106) giữ tới khi có danh sách loại SFX, xong thì xóa.
32. **`tools/yt/yt-lib.mjs`:** `CONFIG_DIR`, `CLIENT_SECRETS`, `hasKey`, `hasToken`, `parseChannel`, `cell` được `export` nhưng không file nào import. Chỉ cần bỏ chữ `export`.

---

**Verdict:** sửa trước mục 3 (cache giọng sau khi clone lại) và mục 1 (tách tập không chạy được). Sau đó xóa theo thứ tự 7 → 11 → 13 → 14 → 9 → 10 → 6 → 8: mỗi bước nhỏ, chạy test sau mỗi bước.

**Lean: khoảng −3.100 dòng code/test/config trong luồng lõi; CẤT thêm khoảng −7.400 dòng** (5.400 là JSON phản ví dụ, 1.380 style, 115 proof, 290 brand…). **−0 thư viện phụ thuộc** (không thư viện nào chỉ phần đã bỏ dùng; `pytrends` vốn đã là tùy chọn).

**Not checked:**
- Chưa đọc kỹ từng dòng `titi/art/*` (phần dựng tranh, khoảng 6.000 dòng). Chỉ quét hàm không ai gọi và đồ thị import.
- Chưa đọc kỹ `titi/iq/*`, `titi/discover*.py` hay `mix.py` ngoài phần dò code chết.
- Không chạy lệnh gọi model, không chạy voice, visual hay thumb thật. Các bug 1–5 rút ra từ đọc code, chưa chạy lại.
- Một phần dò tìm (iq/discover, tts/voices, thumb/style/proof) do 3 tác tử con chỉ-đọc làm; tôi đã kiểm lại mẫu (`vnguard`, `thumb.py`, `tts.py:L634`, `scout.json`).
- Số dòng "tiết kiệm" là ước lượng, có thể lệch khoảng ±10%.
