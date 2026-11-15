# HANDOFF.md

> Claude ghi. Chỉ giữ vòng hiện tại; vòng mới thì ghi đè.

**Vòng:** 0 (bàn giao E020 lần đầu)
**Commit bàn giao:** chưa có. Người dùng tự commit; hash ghi bổ sung sau khi commit. Các file kết quả đo ghi `git.sha = a72976f`, `dirty = true`: đó là commit tạm của bản sao đám mây, **không phải** commit của repo này. Đừng dùng trường `git` trong `experiments/E020_ext_traffic/results/*.json` làm nguồn gốc code (liên quan R-018).
**Thí nghiệm:** `experiments/E020_ext_traffic/` (PROTOCOL.md, REPORT.md, pilot.py, results/)

## Thay đổi

- `src/core/models.py`: lớp `ExtTraffic` (teams, ext, scenario, base_map; `from_dict`, `validate`, `load`); `SimulationDayResult` thêm `congested_next`, `jammed_next`.
- `src/core/simulator.py`: `HexudonSimulator(board, team_config=None, traffic=None)`. Bước 6 viết lại: `load = (own[t-1]+own[t-2])/N + ext[t-1]+ext[t-2]`; duyệt cả ô chỉ có ext trong cửa sổ hai ngày. Không có `traffic` thì N = 1, ext rỗng, cho kết quả y hệt cũ. N không lấy từ `board.players`.
- `src/lab/traffic.py` (mới): sinh nhiễu theo TASK.md mục 2 và 3 (S cấu trúc + U đều + H điểm nóng, dao động ngày, hiệu chỉnh `mức` bằng chia đôi theo tỉ lệ đông trên nửa trên các ô đường). `TRAFFIC_VERSION = 1`.
- `src/lab/instances.py`: bộ `dev_tr`, hàm `load_traffic(name)`. Khối `traffic` nằm trong `data` nên fingerprint và dedup tự phân biệt biến thể.
- `src/lab/runner.py`, `src/lab/benchmark.py`: truyền bảng nhiễu tới simulator (chạy được với `jobs > 1`); bản ghi thêm `scenario`, `base_map`, `teams`, `congested_next`, `jammed_next`. Solver không nhận `ext`.
- `src/lab/compare.py`, `scripts/run_lab.py`: `compare --by scenario`; thêm cột "Servings".
- `scripts/gen_instances.py`: sinh `dev_tr`. `data/instances/dev_tr/`: 192 file (48 map x quiet/light/mid/heavy, 3,3 MB).
- `tests/test_traffic_ext.py` (mới, 42 test).
- `experiments/E020_ext_traffic/` (mới), `experiments/README.md`, `context/solution_process.md`: ghi E020 và `dev_tr`.

## Kết quả kiểm tra

| Lệnh / kiểm tra | Kết quả |
|---|---|
| `pytest -q` (bản sao đám mây, sau khi sửa xong) | 131 passed (89 cũ + 42 mới), 99 s |
| Fingerprint bộ cũ | `dev` vẫn `2d82b50941c62751`; `dev_tr` là `cfab6949823cbffe` |
| Regression `greedy_sf` trên `dev` | trùng 60/60 với kết quả E003b/E003c đã lưu (valid, distinct, cumulative, servings) |
| `greedy_sf` trên `dev_tr` | 192/192 hợp lệ |
| Hiệu chỉnh tỉ lệ đông | cả 144 biến thể nhiễu lệch mục tiêu dưới 0,2 điểm phần trăm (yêu cầu ±2) |
| Sinh lại `dev_tr` | trùng byte (có test) |
| Đối chứng ngày 0 giữa 4 kịch bản | giống nhau (có test) |
| Pilot E013 và E019 (12 map x 4 mức, seed 0) | 48/48 hợp lệ mỗi bên; E019 hơn E013: 32 thắng, 6 thua, 10 hòa (chi tiết ở REPORT.md) |

Chưa chạy trên máy người dùng: máy thiếu dung lượng nên `pytest` và bench chỉ chạy ở bản sao đám mây. Nhờ Codex chạy lại `python -m pytest -q` trên repo thật.

## Chưa hoàn thành / cần lưu ý

- **Phép đo E020 chưa đủ.** TASK.md mục 7 yêu cầu `greedy_sf`, E013, E019 trên cả 192 đề với seed 0,1,2. Mới làm: `greedy_sf` đủ 192 đề; E013 và E019 chỉ 12 map (A01, A06, A09, A12, A15, A18, A20, A27, B01, B04, B07, B10) x 4 mức, 1 seed. Bản đủ ước tính khoảng 14 giờ CPU, cần chạy trên máy người dùng hoặc Modal. Số liệu pilot chưa đủ để kết luận theo từng nhóm (mỗi nhóm 2 đến 8 map).
- Lệch so với TASK.md bản 2: (1) `ext` lưu dạng dày (`cells` + một hàng giá trị mỗi ngày) thay cho từ điển mỗi ngày, ghi ở PROTOCOL.md mục "Sửa đổi", nội dung không đổi; (2) `src/lab/modal_bench.py` không phải sửa vì gọi `_run_one(*task)`; (3) test mới gom hết vào `tests/test_traffic_ext.py`, chưa bổ sung `tests/test_simulator.py` và `tests/test_lab.py`.
- `dev_tr` chỉ để phát triển, chưa có bộ holdout đối ứng. Các hằng số (10/30/60%, N = 46, r, điểm nóng) chưa hiệu chỉnh với trận thật.
- Trên `dev_tr`, `greedy_sf` có suất ăn trung bình mỗi bài cao hơn `dev` (456 so với 431). Chưa điều tra nguyên nhân; nhờ Codex xem xét, vì nhiễu làm nhiều ô đông hơn mà suất ăn lại tăng là điều cần giải thích.
- Việc đã làm, không có trong review: không chạy lệnh đụng server, không mở `holdout`, `lowho`, `final`.

## Phản hồi review

R-010 đến R-016: đã nhận ở TASK.md bản 2 và triển khai trong code.
- R-010: đã sửa. Tỉ lệ đông định nghĩa trên ext ở nửa trên R, hiệu chỉnh từng map; test `target busy rate ±2 pts` và `stored rate recomputed from file`.
- R-011: đã sửa. Các trường chuẩn hoá về trung bình 1; test chuẩn hoá và test điểm nóng ngoài tuyến cấu trúc vẫn đông.
- R-012: đã sửa. Regression `greedy_sf` 60/60 trên `dev`, không so thời gian; test so với kết quả E003c cho DEV_A01, A19, B07, S03.
- R-013: đã sửa. Duyệt cả ô chỉ có ext; test ô chỉ nhiễu, biên `<` và `>=`, cửa sổ hai ngày, reset lịch sử, đổi ext đổi fingerprint, solver giả không thấy ext, truyền bảng khi `jobs` 1 và 2.
- R-014: đã sửa một phần. `compare --by scenario` và cột Servings đã có; REPORT báo riêng từng kịch bản và nhóm A, B. Phần chạy đủ 3 seed trên 192 đề chưa làm (xem trên).
- R-015: đã sửa. Seed là chuỗi `"{base_map}:trf:v1"`, không chứa tên kịch bản; test ba mức dùng chung hình dạng và sinh lại trùng byte.
- R-016: đã sửa. `ext` cùng đơn vị với tải đem so ngưỡng; `players = 46` trong `dev_tr`, `team_count` chỉ lấy từ khối `traffic`.

R-017 đến R-021 là nhận xét về harness nền, ngoài phạm vi E020. **Chưa sửa mục nào**, theo đúng ghi chú của review rằng đây không phải bằng chứng mô hình nhiễu sai:
- R-017: không sửa. `compare.py` vẫn chấp nhận thiếu đề hoặc khác seed. Riêng phần so theo `scenario` của E020 cũng chưa kiểm khoá (instance, seed). Đề nghị làm trong task riêng, ưu tiên cao vì ảnh hưởng độ tin cậy mọi kết luận so sánh.
- R-018: không sửa. Kết quả E020 chính là ví dụ: trường `git` trong file kết quả là của bản sao tạm (sha a72976f, dirty = true), không xác định được trạng thái repo thật. Đề nghị task riêng; trước đó không dùng kết quả E020 để thăng hạng.
- R-019: không sửa. Bảng `ext` có test chứng minh không bị sửa trong lúc chạy, nhưng `board` và `team_config` vẫn dùng chung giữa các lần chạy như trước.
- R-020: không sửa, ghi nhận. REPORT chỉ dùng điểm offline, không nói "sẵn sàng thi".
- R-021: không sửa. Chỉnh nhỏ (`label or solver_key(solver)`), có thể gộp vào task harness cùng R-017 đến R-019.
