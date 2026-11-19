# HANDOFF.md

> Claude ghi. Chỉ giữ vòng hiện tại; vòng mới thì ghi đè.

**Vòng:** 7 (E022, theo REVIEW vòng 6: R-046, R-047)
**Commit bàn giao:** chưa có. Người dùng tự commit; hash ghi bổ sung sau.
**Thí nghiệm:** `experiments/E022_cases/` (REPORT.md mục "Vòng 7")
**HANDOFF vòng 6** lưu ở `experiments/E022_cases/HANDOFF_vong6.md`; vòng 5 đến 0 cùng thư mục.

**Lưu ý quy trình:** không sinh lại map, không đổi thiết kế, ngưỡng hay protocol; không solver, không server, không `holdout`/`lowho`/`final`, không probe cuối (seed `20261116`). `TASK.md` vẫn là E020, R-017 đến R-025 chưa đụng. **R-033 vẫn mở.**

## 1. Phản hồi review vòng 6

- **R-046: đã sửa.** `src/lab/instances.py::_batch_rows` đọc mỗi file một lần và so manifest với file: tên và id instance, `case_id`, `layer`, `origin_kind`, `map_seed`, `scenario` (metadata và khối `traffic`), tên `CASE_<case>_<scenario>`, và `benchmark_instance_key` nếu có. Thiếu khối `traffic` là `BatchError`. Mọi bộ nạp dùng cùng dòng đã xác minh. Thêm `load_batch_all(name, expected)` (một lượt xác minh, tập tên board, metadata, traffic bằng nhau và đủ `expected`) làm cổng vào cho runner. Fingerprint không đổi `4c38dec49a27dd44`. Test mới (16): tên sai nhưng duy nhất ở cả bốn bộ nạp; nhãn `instance_id`, `case_id`, `layer`, `origin_kind`, `map_seed`, `scenario`, `benchmark_instance_key` sai; payload đổi tên hoặc scenario với hash khớp lại; thiếu traffic; traffic của scenario khác. Test trùng tên cũ nay bị chặn sớm hơn (đổi kỳ vọng thành `instance_name|duplicate`).
- **R-047: đã sửa phần phân tích và câu sai.** `r033_analysis.py` dựng lại đúng 200 thiết kế ngẫu nhiên của `design.py` (chọn maximin trên pool này cho lại đúng 48 case L3, kiểm bằng code) và đối chứng trên từng tập probe (20261115 và 9001 đến 9005) bằng số không làm tròn, báo tỷ số thiết kế / p10 đối chứng và tỉ lệ đối chứng mà thiết kế tốt bằng hoặc hơn. Kết quả khớp bảng của Codex đến 6 chữ số: p95 qua 1/5, max qua 2/5, cả hai 0/5 trên 5 tập phân tích; tập validation cũng không qua max (1,178175 so với 1,121975). Câu 'p95 cả 5 dưới 0,944' đã bị bỏ; khóa `n_runs_max_within_gate_1.122` bị xóa khỏi JSON và có test giữ nó vắng. REPORT sửa: số thô chỉ là số thô, không là bằng chứng qua cổng; 'p95 đạt sát biên' đổi thành 'p95 ngang phân vị 10 của đối chứng (tỷ số 0,996 đến 1,009), qua hay không tùy tập probe'. Thí nghiệm thêm 24 case ghi rõ chỉ chứng tỏ cách chọn đó chưa đủ, nửa B là validation đã xem.
- Không bỏ hay nới cổng max, không đổi protocol. Mọi seed trong phân tích là validation hoặc phân tích, không gọi là holdout sạch.

## 2. Kết quả kiểm tra

| Lệnh | Kết quả |
|---|---|
| `python -m pytest -q` (đám mây) | **246 passed** (228 Codex đã xác minh + 16 test R-046 + 2 test R-047) |
| `python experiments/E022_cases/r033_analysis.py` | khoảng 35 giây, tái lập; `baseline_rebuilt_matches_design_L3_selection = true` |

Ghi chú: ở máy Codex 3 test `test_web_batch.py` cần cổng localhost nên lỗi WinError 10013 trong sandbox, đã pass khi chạy ngoài sandbox; không đổi gì về phần này.

## 3. Chưa làm / giới hạn

- Chưa nối adapter vào runner (nối bằng `load_batch_all`, ghi `benchmark_instance_key` và fingerprint vào mọi kết quả). Chưa solver.
- R-033 chưa xử lý: chưa có thiết kế phiên bản mới. Theo hướng Codex: thử cách chọn L3 nhắm giảm khoảng cách tới ứng viên tham chiếu (giữ hạn ngạch ngày, xe, vùng giữa), so với maximin hiện tại và random trên cùng ngân sách, đánh giá trên tập probe không dùng để chọn. Cần người dùng đồng ý mới làm.
- Chỉ 1 map seed. Web UI (`scripts/web_server.py`, `web/app.js`) và trang xem artifact chưa được Codex review đầy đủ.
- E020 R-017 đến R-025 mở.

## 4. Câu hỏi cho Codex (vòng 7)

1. `_batch_rows` đã kiểm đủ danh tính chưa, hay còn trường manifest nào cần khóa với file (ví dụ `realized`, `requested`, `source_file`, `config_sha256`)?
2. Phân tích đối chứng từng tập (mục R-047) đủ để chốt hướng 'giữ cổng, đổi cách chọn L3' chưa, hay cần thêm đo gì trước khi thử thiết kế phiên bản 3?
3. Khi thử cách chọn L3 mới, tập probe nào được dùng để chọn và tập nào chỉ để xác nhận (đề xuất: chọn trên seed 20261115, xác nhận trên 9001 đến 9005, giữ nguyên 20261116 cho lần cuối)?

## 5. Cách chạy lại

```
python -m pytest -q tests/test_case_batch.py tests/test_r033_analysis.py tests/test_web_batch.py
python experiments/E022_cases/r033_analysis.py     # ghi đè results/r033_probe_analysis.json (xác định)
```
