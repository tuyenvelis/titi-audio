# Bộ phản ví dụ remake — đã cất (audit mục 6, 12/2026)

Mỗi file trong `fixtures/remake_errors/` chứa một lỗi kịch bản mẫu, và `test_adapt_fixtures.py` kiểm rằng bộ kiểm bắt được lỗi đó.
`CHECK-COVERAGE.md` là bảng độ phủ cũ: nhiều chỗ còn nói về `plan_gate`, `g2.run_checks` và `g2.presence`, đều đã bỏ.

unittest không tìm thấy thư mục này. Muốn chạy tay thì dùng lệnh:
`python -m unittest legacy/eval/test_adapt_fixtures.py`
Test có thể hỏng ở những phần đã bỏ.
