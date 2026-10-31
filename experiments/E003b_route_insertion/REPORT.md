# E003b: Xếp lộ trình cả ngày bằng chèn rẻ nhất, báo cáo

- **Trạng thái: accepted.** Champion mới: `planner` ([RoutePlannerSolver](../../src/solvers/route_planner.py)).
- **Commit đo:** `c3c51ae` (sạch) cho mọi bộ, kể cả holdout. Fingerprint: practice `a8ca2020c80d9330`, mock `687e21d900f38b56`, dev `2d82b50941c62751`, holdout `447779938e8baec4`.
- Holdout mở 1 lần cho mỗi cấu hình, ghi trong [HOLDOUT_LOG](../HOLDOUT_LOG.md). Đây là lần thăng hạng thứ 4 trên holdout v3, nên cần thay holdout trước lần thăng hạng kế tiếp ([quy trình](../../context/solution_process.md)).
- Kết quả thô: [results/](results/); cơ chế: [mechanism.py](mechanism.py).

## Kết quả

`planner` so với champion `greedy_sf`:

| Phần | W / L / T | p |
|---|---|---|
| **dev A + B** | **41 / 7 / 0** | < 0,0001 |
| — A nhiên liệu 160–282 / 283–406 / 407–530 | 10/2 · 12/0 · 11/1 | |
| — B nhiên liệu 60–149 / 150–240 | 4/2 · 4/2 | |
| dev S | 9 / 1 / 2 | 0,02 |
| practice | **8 / 0** | 0,008 |
| mock | **8 / 0** | 0,008 |
| **holdout A + B** | **23 / 1 / 0** | < 0,0001 |
| holdout S | 7 / 0 / 5 | 0,016 |

Hợp lệ 100%. Thời gian một ngày tối đa 0,85% `daySeconds`. Không ngày nào phải quay về kế hoạch của champion.

**Xác nhận trên server** (bước 6): `submit -q Q10 -s planner` cho `15 / 150 / 621`, đúng bằng kết quả offline. Champion cũ đạt `15 / 150 / 493` trên đề này.

## Khoảng cách tổng quát hoá

Số phần / trần chặt (loại theo ngày / trần chặt):

| Bộ | n | Champion | Ứng viên | Mức tăng số phần |
|---|---|---|---|---|
| dev A | 36 | 0.515 (0.990) | 0.601 (0.996) | +0.086 |
| dev B | 12 | 0.497 (0.940) | 0.628 (0.969) | +0.131 |
| holdout A | 18 | 0.514 (0.973) | 0.627 (0.987) | +0.112 |
| holdout B | 6 | 0.665 (0.999) | 0.758 (1.000) | +0.093 |
| fresh A | 18 | 0.505 (0.977) | 0.595 (0.996) | +0.090 (thắng 17/18) |
| fresh B | 6 | 0.554 (0.975) | 0.696 (0.994) | +0.142 (thắng 6/6) |
| practice | 8 | 0.443 (0.964) | 0.567 (0.995) | +0.124 |
| mock | 8 | 0.450 (0.942) | 0.576 (0.975) | +0.125 |

Mức tăng có mặt ở mọi nhóm, và **lớn nhất trên đề chính thức** (practice, mock). Không có dấu hiệu khớp quá mức với dev.

## Cơ chế

| Tầng | Số phần mỗi xe-ngày | Chờ với bình rỗng | Ô đường không thông thoáng |
|---|---|---|---|
| A 160–282 | 10.9 → **13.5** | 0.186 → **0.008** | 0.089 → 0.094 |
| A 283–406 | 13.5 → **15.7** | 0.034 → 0.003 | 0.130 → 0.130 |
| A 407–530 | 14.4 → **16.1** | 0 → 0 | 0.125 → 0.123 |
| B 60–149 | 7.2 → **9.3** | 0.235 → **0.035** | 0.103 → 0.095 |
| B 150–240 | 10.2 → **12.7** | 0.061 → 0.009 | 0.100 → 0.102 |

Số phần / trần chặt trên dev, theo tầng: A 0.420 → 0.518, 0.537 → 0.626, 0.589 → 0.661; B 0.409 → 0.532, 0.584 → 0.724.

## So với dự đoán

| # | Dự đoán | Kết quả |
|---|---|---|
| 1 | Dev A số phần / trần chặt ≥ 0,58 ở cả ba tầng | **Sai một phần:** trung bình 0,601; tầng vừa 0,626 và tầng cao 0,661 đạt, nhưng tầng thấp chỉ 0,518 (tăng từ 0,420) |
| 2 | Loại theo ngày không giảm ở ≥ 80% đề A + B | Đúng: 43/48 |
| 3 | Thời gian ≤ 5% `daySeconds` | Đúng: tối đa 0,85% |
| 4 | Không ngày nào phải quay về kế hoạch champion | Đúng: 0 |

## Phân tích

1. **Xếp lộ trình cho cả đội là đòn bẩy lớn nhất từ trước tới giờ.** Mỗi xe thu thêm 1,7–2,6 spot mỗi ngày, vì các spot được xếp theo thứ tự tốt và được chia giữa các xe thay vì mỗi xe tự đuổi theo spot gần nhất.
2. **Lập kế hoạch vừa khít nhiên liệu xoá gần hết thời gian chờ với bình rỗng.** Champion chạy tới khi cạn bình giữa đường; planner chỉ nhận những spot mà nhiên liệu hiện có đủ để tới.
3. **Rủi ro 2 đã xảy ra nhưng nhỏ.** 5/48 đề thua 1–2 điểm loại theo ngày: chèn rẻ nhất đôi khi bỏ lỡ một chuỗi chỉ vừa ngân sách theo một thứ tự khác. 2 đề khác thua do `servings`. Đây là việc của tìm kiếm cục bộ (E003d).
4. **Tầng nhiên liệu thấp vẫn yếu nhất** (A 0,518, B 0,532). Ở đó giới hạn là khâu tiếp nhiên liệu (một xe tiếp nhiên liệu, mỗi ngày chỉ tới một xe tuần tra), không phải thứ tự ghé. Đây là việc của E005.
5. **Ngân sách thời gian còn hơn 99% chưa dùng.**

## Quyết định

- **Thăng hạng `planner`.** `greedy` (mọi cấu hình) vẫn được giữ: làm phương án dự phòng trong planner, và để tái lập các kết quả cũ.
- **Trước lần thăng hạng kế tiếp phải thay holdout** (đã 4 lần thăng hạng trên holdout v3).
- Thứ tự tiếp theo: E003d (tìm kiếm cục bộ, dùng ngân sách thời gian, sửa các lần bỏ lỡ chuỗi), E002 (đậu xe cuối ngày bằng Hungarian), E005 (điều phối tiếp nhiên liệu ở tầng thấp).
