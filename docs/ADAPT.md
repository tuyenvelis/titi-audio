# Dịch chuyển thể (remake mới) — `titi/adapt`

Thay toàn bộ remake cũ (R1 5 dòng → 20 dòng → nhịp, R2, R3). Kịch bản Việt = bản dịch ĐỦ nội dung nguồn, đổi bối cảnh cho đúng
người Việt, văn hóa Việt, luật Việt, rồi làm hay hơn và kịch tính hơn. **Cấm** tóm tắt, bỏ mắt xích, bịa sự kiện/nhân vật để lấp
chỗ. Độ dài đi theo nguồn. Giữ: cây gia phả (`titi/kinship.py`), lint tag, câu nhắc tên kênh, nhãn "Ti Ti Audio Số N", discover, iq.

## Nguyên tắc vận hành
- Trạng thái nằm trong file (`stories/<id>/adapt/`); LLM **đề xuất**, CODE **quyết** trên tập đóng; mỗi loại lỗi kiểm riêng một
  lượt gọi; pass/fail do code (`titi/adapt/gates.py`).
- Chặn sớm, đắt sau: lỗi bị bắt ở bước sinh ra nó. Cổng fail là dừng; mọi bước sau (voice, audio, visual, shorts, thumb, qa) từ
  chối chạy khi mã băm `script.txt` hiện tại chưa có verdict G2 "pass" (`titi/content_gate.py` → `adapt.gates.ok`).
- LLM trích dẫn **nguyên văn**; code kiểm trích có thật (`common.quote_in`) — trích sai thì phát hiện bị hạ xuống S4 (không tính).
- `--practice`: không cấp Số N, không ghi registry, `data/discover/used.json`, motif, tên đã dùng (`data/adapt/used_names.json`),
  used_art, usage log, proof. Cổng vẫn chặn. `localize.plan_gate_practice` (mặc định false): dòng "cần duyệt" chỉ liệt kê.
- Mọi núm ở `config/adapt.yaml`. Model: `write`/`localize` mạnh (opus), `check` rẻ (haiku), `judge` khác model viết (sonnet),
  `entities` (opus) và `clean` (sonnet) — xem ghi chú lý do trong file.
- Cache: mỗi lượt gọi lưu theo băm (model + prompt) ở `adapt/cache/`; lượt dịch lưu theo băm đầu vào (`adapt/passes/`). Chạy lại =
  đi tiếp từ chỗ dừng. Khóa lượt dịch gồm cả băm mã kiểm + prompt `adapt_*` + config (`translate.code_sha`): sửa luật kiểm thì
  lượt cũ được kiểm lại (bản dịch vẫn lấy từ cache; nếu lượt chọn bản khác thì các lượt sau dịch lại vì đuôi 400 chữ đổi).
  Sổ lượt gọi: `adapt/calls.jsonl` (bước, model, giây, độ dài vào/ra).
- Sửa tất định trước khi kiểm (G1): `titi/autofix.py` chỉ các bộ sửa "lời thoại", "danh xưng", "giới thiệu", "xưng hô" (chèn câu
  giới thiệu, thêm @người_nghe khi chỉ một người hợp, đổi danh xưng khi chỉ một cách đúng).
- Cổng dừng ở G1 vẫn ghi `report.md` (lượt nào, lỗi chặn nào) để biết dừng vì đâu.

## Chuỗi cổng
`G0` (mục 2–4) → `G1` (mục 5–6) → nâng kịch tính (mục 7) → `G2` (mục 8–9) → đóng băng chữ (seo.plan) → voice → audio → visual →
shorts → thumbnail → qa. Gọi: `adapt.run(cfg, st, upto="G0|G1|G2", practice=None, scope=None|0..1|"epK")`.

Fail khi có S1/S2, lỗi "chặn" của kiểm cứng, phủ dòng < 100% hoặc tỉ lệ ngoài ngưỡng. Mức (theo consistency-checker):
S1 mâu thuẫn trực tiếp; S2 mâu thuẫn ẩn làm gãy logic; S3 lệch chi tiết nhỏ; S4 ghi chú. "chặn" = lỗi cứng của code.

## File (stories/<id>/adapt/)

### source_clean.jsonl — mục 2 (một dòng JSON mỗi câu)
`{"n", "raw": [dòng_gỡ_băng_đầu, cuối], "zh": "câu đã dựng + dấu câu", "kind": "dẫn|thoại|nội_tâm", "speaker": "E3|''|?|ALL",
"listener": …, "conf": 0..1, "fixes": [{"from","to","why"}], "flags": [...], "low": bool}`
- Thực thể gom TRƯỚC trên toàn văn (một lượt `entities`), rồi làm sạch từng khúc ~1.200 ký tự (`clean`, song song) với danh sách
  thực thể. Code kiểm: mọi dòng gỡ băng dùng đúng thứ tự; chữ dựng lại = chữ gốc trừ chỗ sửa đã khai (lệch > 2% → gọi lại).

### aliases.json — mục 2
`{"entities": [{"id","canon","type": người|công_ty|địa_danh|tổ_chức|không_phải_tên,"gender","variants","role","evidence",
"evidence_ok","conf","count","flags","narrator"?}], "narrator": {"entity","gender","evidence","evidence_ok","conf"},
"undeclared_edits", "fixes", "raw_lines", "source_sha"}` — kiểu viết phải có thật trong nguồn; mỗi kiểu viết một thực thể.

### source_map.json — mục 3 (để KIỂM, không để rút gọn)
`scenes[{id,from,to,present,place,time,timeline: now|past_life|flashback,day,summary}]`, `acts[{id,from_scene,to_scene,pct,title}]`,
`events[{id,scene,lines,who,what,timeline}]`, `causal[{from,to,rel,why}]`, `orphans`, `evidence[{line,evidence,created_by,proves,
not_proves}]`, `money[{line,zh,cny,what,kind,from,to}]`, `items[{line,item,op,from,to}]`, `time_marks`, `reveals`,
`secrets[{id,fact,known[{who,line}],listener_learns_line}]`, `contradictions` (có sẵn trong nguồn), `problems`, `peak`.
Code: cảnh phủ hết câu; số tiền khớp chữ nguyên văn (`zh_amount`); bằng chứng phải có người tạo; chuỗi đồ vật; sự kiện mồ côi ghi lại.

### localization.json — mục 4 (quyết MỘT lần; mọi bước sau chỉ tra bảng) + localization.md (đọc được)
`persons[{entity,key,name,surname,given,gender,gender_src,age,role_vn,role_short,intro,appearance,voice,src,variants,narrator}]`,
`family` (dạng bible.family: persons/parents/marriages/ties có `a_goi_b`/`a_xung` một cách), `address[{a,b,kinds,a_goi_b,a_xung,narr}]`,
`companies[{entity,src,variants,kind,vn}]`, `places[{entity,src,variants,vn}]`, `mechanisms[{key,src_terms,lines,how,vn,rule,
must_not,law,source,verified|new_mechanism}]`, `money_factor`, `money[{cny,zh,what,kinds,lines,vnd,words}]`, `terms[{src,vn}]`,
`lexicon{từ: cách đọc}`, `scene_codes{cảnh: mã}`, `narrator{gender,key}` (tts đọc để chọn giọng dẫn), `estimate`, `episodes`,
`needs_review[{kind,msg,src_lines}]`.
- Tên người: CODE bốc từ `config/names.yaml` theo giới × thế hệ (năm sinh) × vùng, loại tên AI hay dùng, họ kiểu phiên âm, tên đã
  dùng; tên công ty từ `companies.prefix` × `kind_by_role` (loại thương hiệu thật). LLM không đặt tên.
- Tiền: `vnd = làm_tròn(cny × money.factor_vnd_per_cny)` (sức mua, `config/vn_context.yaml`, không theo tỷ giá); kiểm tương quan
  mọi cặp lệch ≤ `money_ratio_tol`. Một số nguồn → một số Việt cố định.
- Xưng hô: LLM khai quan hệ trên tập đóng (thân/đồng_nghiệp/cấp_trên/người_yêu/đối_đầu/lạ) + cây gia phả; code tính tập cách xưng
  hợp lệ (kinship), chọn MỘT cho mỗi chiều (đề xuất của LLM nếu hợp lệ).
- Cơ chế pháp lý: khóa trong `config/vn_context.yaml` (đã kiểm web, có nguồn + ngày) hoặc `new` + cơ chế Việt đầy đủ + mọi câu bị
  ảnh hưởng → "cần duyệt". Mục `verified: false` → "cần duyệt".
- "Cần duyệt": đổi giới tính, đổi cơ chế, tách tập, cờ cần xác nhận (thực thể, câu độ tin cậy thấp), cặp thoại thiếu quan hệ.
  `plan_gate` bật → G0 dừng tới khi `gates.approve_plan(st)` ghi `plan_approval.json` gắn mã băm localization.json (lệnh TTY).
- Tách tập: ước phút = Hán × `est_syllables_per_han` / tts.syllables_per_minute × 1,12; > `max_minutes` → cắt ở mốc hồi.

### passes/pass_NN.json + script_faithful.txt + faithful_map.json + ledger.json — mục 5–6
Mỗi lượt: `{pass{id,scenes,starts,lines,han}, text, marked (có ⟦n⟧), cover{dòng_việt:[câu nguồn]}, merged{n: lý do}, stats{coverage,
ratio,syllables,han,missing}, failures, blocking, expected, found{id: trích}, extra, ledger_after, attempts, key}`.
- Lượt = 1–3 cảnh liền nhau ~1.200–1.500 ký tự Hán (cảnh dài cắt theo câu). Đầu vào: toàn văn câu nguồn, bảng Việt hóa phần liên
  quan, sổ trạng thái, ~400 chữ Việt cuối lượt trước. Mỗi dòng lời Việt kết thúc bằng ⟦n⟧ → bản đồ phủ dòng; không có "bỏ", chỉ
  "gộp vì lặp ý" kèm lý do.
- G1 CỨNG (`translate.g1_hard`, `hard.py`): phủ 100%; tỉ lệ âm tiết Việt/Hán trong `translate.ratio` (0,9–1,8); không chữ Hán,
  không dấu vết TQ (`vn_guard.yaml → cn_traces`), không tên lạ viết hoa ngoài bảng, từ Latin phải có cách đọc (lexicon), không
  chữ số, tiền chỉ trong bảng và đủ các số tiền của đoạn; lint (cú pháp, mã, nhân vật, cảm xúc, SFX, gia phả, xưng hô, giới thiệu)
  trên phần mới; [BEAT] đúng các cảnh bắt đầu ở lượt.
- G1 TRUNG THÀNH (`adapt_faithful`, rẻ, chỉ đọc): thiếu_ý / sai_ý / thêm_ý / sai_người_nói, S1–S4, trích nguyên văn.
- QUYẾT TOÁN (`adapt_settle`, rẻ): danh sách việc phải có (tiền, đồ vật, ai biết thêm gì, nhảy thời gian — từ bản đồ nguồn của đúng
  các câu đó, đã Việt hóa); LLM trích nguyên văn từng mục + liệt kê thay đổi trạng thái ngoài danh sách; code quyết thiếu/thêm,
  áp mục đã xác nhận vào sổ (`ledger.apply`). Lệch → viết lại đúng lượt đó kèm lỗi chính xác (tối đa `max_rewrites`).
  Mức: thiếu tiền / thiếu "biết thêm" / thiếu đồ vật CHUYỂN TAY rõ hai đầu (đưa/nhận/bán) = S2; "cho xem", "mất" mơ hồ = S3.
  Ở G1, "thêm ngoài nguồn" chỉ là S3 (bản đồ nguồn do LLM rẻ trích có thể thiếu; thêm ý so với nguồn do kiểm trung thành bắt);
  ở bước nâng, "thêm" so với sổ bản trung thành = S2. So theo Ý (mô tả nguồn có thể còn "tệ/万", thuật ngữ gốc).

### acts/act_NN.json + script_dramatized.txt — mục 7
`{act, scenes, chosen: nâng|trung_thành, judge{better,clearly,reasons,changed_facts}, faithful, dramatized, failures, blocking,
syl_faithful, syl_dramatized}`. Hồi 1 mở bằng `[BEAT:0]` (4–8 câu gần nguyên văn của cảnh căng nhất, `[LOOP_OPEN:L0]`), rồi quay
lại. Kiểm cứng: thứ tự [BEAT] giữ nguyên, không thêm người nói, tiền không thêm/mất, câu mở đầu giống câu bản trung thành
(≥ `cold_open_sim`), tỉ lệ độ dài, dấu vết/tên/chữ số; quyết toán lại — sổ phải TRÙNG; chấm cặp (`judge`, model khác, được xem
cả cảnh căng nhất để không coi đoạn mở đầu là bịa): mỗi chỗ khác được xếp vào TẬP ĐÓNG — sự_kiện, bằng_chứng, nhân_vật, con_số,
thời_điểm, nhân_quả, người_nói, ai_biết (= đổi sự thật) hoặc hành_động_nhỏ, câu_móc, mở_đầu (được phép); code chỉ tính loại sự
thật có trích nguyên văn. Không hay hơn rõ rệt hoặc đổi sự thật → giữ bản trung thành của hồi.

### script.txt (gốc truyện) — sau mục 7–9
Code thêm `[AD_BREAK]` ở ranh giới cảnh gần mỗi `g2.ad_break_every_min` phút, câu nhắc kênh sau AD_BREAK đầu tiên (≥ phút 8),
câu nhãn cuối ("Đây là Ti Ti Audio, truyện số N." / bài tập: "…, bài tập luyện chuyển thể.").

### verdict.json / verdict_history.json — mục 9
`{"stage","pass","script_sha" (sha1 cả file của bản đang xét: G0 localization.json, G1 script_faithful.txt, G2 script.txt),
"artifact","practice","at","failures":[{check,severity,msg,line,quote,where?,chain?}],"needs_review","inputs","counts"}`.
`gates.ok(st, "G2")` = pass + stage ≥ G2 + mã băm khớp. Sửa tay script.txt → verdict cũ hết hiệu lực.

### g2_rounds.json, content_facts.json, report.md (+ remake/report.md, family.md, seo_draft.json)
- G2 CỨNG (`g2.run_checks`): lint đầy đủ; dấu vết/tên/từ ngoại lai/chữ số/tiền; kết khẩu hiệu; "kiếp trước" ở cảnh nguồn không có
  前世/上一世; người lên tiếng mà nguồn không cho có mặt/nói trong cảnh; biết bí mật sớm (LLM trích tham chiếu trên danh mục bí mật,
  code so cảnh với mốc biết trong nguồn); thời gian nhập nhằng / khoảng thời gian mâu thuẫn (LLM trích, code so).
- G2 MỀM (`adapt_g2_soft`, mỗi loại một lượt, theo khúc cảnh): nhân quả, động cơ, thủ tục VN, dấu vết TQ, nghe hiểu, vòng lặp,
  giọng AI. Mỗi phát hiện có chuỗi bằng chứng (tiền đề, sự kiện, mâu thuẫn, câu cần quyết).
- Sửa (mục 9): chỉ viết lại cảnh có lỗi chặn (`adapt_fix`, kèm bản trung thành của cảnh làm nguồn sự thật), chạy lại kiểm; tối đa
  `g2.max_fix_rounds`; sau `stall_rounds` vòng S1/S2 không giảm → dừng, báo "lỗi nằm ở bảng Việt hóa". Giữ bản ít lỗi nhất.
- `content_facts.json`: nhân vật/quan hệ/motif/địa danh/công ty/tiền CÓ trong script (seo.plan, thumbnail chỉ dùng các mục này).
- `seo_draft.json`: một lượt rẻ (tiêu đề ×4, mô tả, chương, Shorts, hashtag, chữ/khung thumbnail).

## Tương thích
- `bible.json` (gốc truyện) sinh từ bảng Việt hóa: characters (key/name/age/gender/role/role_short/intro/appearance/voice) + family
  → tts, thumb, lint cũ chạy như trước. Không còn beats/parts/five_lines.
- `titi/remake.py` chỉ còn lớp mỏng gọi `adapt.run`.
- Đề xuất cách đọc từ ngoại lai: `config/adapt_lexicon.yaml` (textnorm của bước giọng gộp vào lexicon).

## Học từ (MIT — docs/LICENSES.md)
oh-story-claudecode (kiểm chỉ đọc, S1–S4, chuỗi bằng chứng, viết theo đoạn + đọc lại đuôi, ba điều cấm ở kết, tên AI hay dùng, khử
giọng AI); storyforge (bảng phủ trung thực + phản ví dụ, nguồn đóng băng → sự kiện/nhân quả → quyết định có truy vết, hai đợt duyệt
trung thành/kịch tính, duyệt gắn mã băm, sửa có mục tiêu, LLM trích nguyên văn — code so trên tập đóng); VisualStoryWriting (bảng
hành động ai/với ai/ở đâu theo thứ tự → người vắng mặt mà nói). Viết lại ý tưởng, không chép mã.
