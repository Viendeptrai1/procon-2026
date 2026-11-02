# E014: Chọn xe nào làm xe tiếp nhiên liệu, báo cáo

- **Trạng thái: rejected.** Dev A + B 20 W / 19 L / 9 T, p = 1,0. Champion giữ nguyên E013. Không mở holdout.
- Ứng viên: champion cộng `pick_refuel=true`, commit `a8cc8b5`. Kết quả thô ở [results/](results/).

## Kết quả

| Phần | W / L / T | p |
|---|---|---|
| **dev A + B** | **20 / 19 / 9** | 1,0 |
| — A nhiên liệu 160–282 / 283–406 / 407–530 | 7/5/0 · 4/4/4 · **2/6/4** | |
| — B 60–149 / 150–240 | 3/3/0 · 4/1/1 | |
| mock | 3 / 2 / 3 | 1,0 |
| practice | 4 / 3 / 1 | 1,0 |
| Hợp lệ; `depot_fallback_days` | 100%; 0 | |
| `capped_days` (dev) | **79** (champion: 0) | |
| Thời gian chọn xe khi chạy tuần tự | 0,7–3,7 giây, tối đa 9,7% cửa sổ chọn xe | |

- Số phần / trần chặt: dev A 0,757 → 0,758, B 0,834 → 0,836. Loại theo ngày: A 0,9997 → 0,9996, B 0,9990 → 0,9993. Mọi chênh lệch đều nằm trong vùng nhiễu.
- 9 đề hòa nghĩa là cả 3 seed cùng chọn đúng xe như quy tắc cũ (xe cuối), nên kế hoạch giống hệt.
- Các trận thua đều rất mỏng (thường dưới 3 phần trên trung bình 3 seed).
- **Chạm chốt thời gian:** 79 ngày ở ứng viên, không ngày nào ở champion. Không ảnh hưởng tới kết luận, vì ứng viên đã bị bác bỏ theo điểm số. Nguyên nhân chưa được kiểm (có thể máy đang bận lúc chạy); cần đo lại nếu ý tưởng này được mở lại.

So với dự đoán:

1. W ≥ L: đúng, nhưng chỉ hơn 1. Số phần thay đổi trong ±0,005: đúng.
2. Loại theo ngày không đổi: đúng.

## Kết luận

- Chọn xe tiếp nhiên liệu theo ngày 1 làm ngày 1 ngang đội dẫn đầu (Q06 57, Q09 55), nhưng lợi thế đó không còn khi tính cả trận.
- Vị trí xuất phát của xe tiếp nhiên liệu và của các xe tuần tra ảnh hưởng tới mọi ngày sau. Một tiêu chí chỉ nhìn ngày 1 không đo được điều đó.
- Không mở lại trừ khi có tiêu chí nhìn nhiều ngày (ví dụ chạy planner rẻ cho 2–3 ngày đầu).
- Code giữ tham số `pick_refuel`, mặc định tắt.
