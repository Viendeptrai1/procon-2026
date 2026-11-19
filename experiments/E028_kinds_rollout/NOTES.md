# E028: ghi chép trong lúc làm

## 2026-11-19: code và test

- `src/solvers/route_planner.py`: thêm `kinds_rollout` (mặc định `False`), `kinds_screen_days`, `kinds_budget`, và
  thuộc tính `kinds_info` để ghi vào hồ sơ kết quả. So với file trước: sửa 2 dòng (chữ ký hàm, cuối docstring),
  thêm 104 dòng, không đổi dòng logic cũ nào.
- `tests/test_kinds_rollout.py`: 5 test phủ 6 yêu cầu (a)–(f) của PROTOCOL; qua 5/5 trên máy dev.
- `tools/jpbench/jpbench/repo.py` ghi `kinds_info` vào hồ sơ. Lượt chạy E028 dùng `tools/jpbench/run_e028.sh`
  (`--team repo`), có log tiến độ và chạy tiếp được khi bị ngắt.
- `src/lab/benchmark.py` **chưa** sửa, vì bản trong thư mục làm việc còn dấu xung đột merge. Ghi `kinds_info` cho
  `run_lab.py bench` sẽ làm sau, trên bản sạch của nhánh.

## Chẩn đoán trước pilot (case_batch, không dùng để quyết định)

Chạy E019 + `kinds_rollout`, tham số champion, ngân sách mặc định:

| Map | Đội hình gốc → chọn | Rollout của các đội hình vào chung kết | Trận | E019 |
|---|---|---|---|---|
| K069_heavy | [0,0,0,1] → giữ | 0 xe: 16/68/123 · gốc: 16/102/165 | 16/100/162, trùng E019 | 16/100/162 |
| K012_heavy | [0,0,0,1] → [1,0,0,0] | xe 0: 16/112/245 · gốc: 16/109/217 | 16/111/264 | 16/111/266 |

Chọn đội hình mất 1,8–3,0 s trên ngân sách 30 s, nên k có thể tăng sau pilot.

**Quan sát:** planner E019 chơi đội hình 0 xe tiếp tế rất kém (K069: 68/112 loại theo ngày), trong khi Sendai đạt
110–112/112. Nguyên nhân có thể là E019 định giá xăng theo từng ngày (λ = bước trong ngày × số xe tuần tra / bình),
nên khi không có xe tiếp tế, các xe tiêu xăng như thể sẽ được nạp lại và cạn giữa trận. E028 vì vậy đo phần "chọn
đội hình", nhưng ít có khả năng chọn 0 xe. Ý tưởng "0 xe tiếp tế + chia xăng theo cả trận" để cho một thí nghiệm
riêng sau E028 (đề xuất E028b), không gộp vào E028.
