# E003c: Chi phí đường đi kết hợp số bước và nhiên liệu, báo cáo

- **Trạng thái: accepted.** Champion mới: `greedy` với `refuel_policy=need`, `path_metric=steps_fuel` (label `greedy_sf`).
- **Commit đo:** `89eb046` (sạch) cho mọi bộ, kể cả holdout. Fingerprint: practice `a8ca2020c80d9330`, mock `687e21d900f38b56`, dev `2d82b50941c62751`, holdout `447779938e8baec4`.
- Holdout mở 1 lần cho mỗi cấu hình, ghi trong [HOLDOUT_LOG](../HOLDOUT_LOG.md). Kết quả thô: [results/](results/).

## Kết quả

`greedy_sf` so với champion `greedy_need`:

| Phần | W / L / T | p |
|---|---|---|
| **dev A + B** | **41 / 7 / 0** | < 0,0001 |
| — A nhiên liệu 160–282 / 283–406 / 407–530 | 9/3 · 11/1 · 12/0 | |
| — B nhiên liệu 60–149 / 150–240 | 4/2 · 5/1 | |
| dev S | 11 / 1 | 0,006 |
| practice | 6 / 2 | 0,29 |
| mock | 7 / 1 | 0,07 |
| **holdout A + B** | **20 / 4 / 0** | 0,0015 |
| — A 160–282 / 283–406 / 407–530 | 4/2 · 5/1 · 6/0 | |
| — B 60–149 / 150–240 | 3/0 · 2/1 | |
| holdout S | 6 / 2 / 4 | 0,29 |

Hợp lệ 100%. Thời gian một ngày tối đa ≤ 0,5% `daySeconds`.

**Xác nhận trên server** (bước 6): `submit -q Q03` (nhiên liệu 161, thấp nhất trong bộ luyện tập) cho `20 / 177 / 277`, đúng bằng kết quả offline. Champion cũ đạt `20 / 164 / 228` trên đề này.

## Khoảng cách tổng quát hoá

Số phần / trần chặt (loại theo ngày / trần chặt), champion → ứng viên:

| Bộ | n | Champion | Ứng viên | Mức tăng số phần |
|---|---|---|---|---|
| dev A | 36 | 0.460 (0.983) | 0.515 (0.990) | +0.055 |
| dev B | 12 | 0.446 (0.922) | 0.497 (0.940) | +0.051 |
| holdout A | 18 | 0.483 (0.968) | 0.514 (0.973) | +0.031 |
| holdout B | 6 | 0.609 (0.996) | 0.665 (0.999) | +0.056 |
| fresh A (seed 5000+) | 18 | 0.461 (0.980) | 0.505 (0.977) | +0.044 |
| fresh B | 6 | 0.515 (0.973) | 0.554 (0.975) | +0.039 |
| practice | 8 | 0.403 (0.950) | 0.443 (0.964) | +0.040 |
| mock | 8 | 0.395 (0.908) | 0.450 (0.942) | +0.055 |

Mức tăng nhất quán trên mọi nhóm, kể cả đề chính thức và đề chưa ai thấy. Không có dấu hiệu khớp quá mức với dev.

## Cơ chế ([mechanism.py](mechanism.py))

| Tầng | Số phần mỗi xe-ngày: champion → E003a → **E003c** | Chờ với bình rỗng | Ô đường không thông thoáng |
|---|---|---|---|
| A 160–282 | 9.2 → 9.0 → **10.9** | 0.207 → 0.304 → **0.186** | 0.075 → 0.117 → 0.089 |
| A 283–406 | 12.4 → 12.7 → **13.5** | 0.021 → 0.080 → 0.034 | 0.115 → 0.182 → 0.130 |
| A 407–530 | 13.0 → 14.6 → **14.4** | 0 → 0 → 0 | 0.104 → 0.182 → 0.125 |
| B 60–149 | 6.3 → 5.5 → **7.2** | 0.314 → 0.395 → **0.235** | 0.112 → 0.149 → 0.103 |
| B 150–240 | 9.3 → 10.0 → **10.2** | 0.072 → 0.074 → 0.061 | 0.109 → 0.176 → 0.100 |

## So với dự đoán

| # | Dự đoán | Kết quả |
|---|---|---|
| 1 | Tầng nhiên liệu thấp: W ≥ L, thời gian chờ với bình rỗng không tăng quá 0,02 | **Đúng, và tốt hơn dự đoán:** A thấp 9/3, B thấp 4/2; thời gian chờ **giảm** (0,207 xuống 0,186; 0,314 xuống 0,235) |
| 2 | Tầng nhiên liệu cao: W > L, có thể tăng ít hơn E003a | Đúng: 12/0; 14,4 so với 14,6 spot mỗi xe-ngày của E003a |
| 3 | Tắc đường tăng ít hơn E003a | Đúng ở mọi tầng; ở mức B còn thấp hơn champion |

## Phân tích

1. **Một trọng số suy ra từ dữ liệu bản đồ thay thế được hai hành vi trái ngược.** Với λ = số bước của ngày × số xe tuần tra / bình chứa, solver gần như tìm đường theo số bước khi nhiên liệu dư, và ưu tiên đồng bằng khi nhiên liệu khan hiếm. Không có tham số nào được tinh chỉnh trên dev, đúng quy tắc chống overfit ("ra quyết định từ dữ liệu bản đồ").
2. **Tránh đường bộ khi nhiên liệu khan hiếm còn giảm cả tắc đường**, nên các ngày sau cũng nhanh hơn. Đây là lợi ích phụ mà E003a đã làm lộ ra theo hướng ngược lại.
3. **Khoảng trống chính vẫn còn.** Số phần mới đạt khoảng 0,51 trần chặt. Mỗi xe thu 10,9–14,4 spot mỗi ngày, so với khoảng 21,6 của một lộ trình tốt (E004). Phần còn lại nằm ở thứ tự ghé spot (E003b), và E003b nên dùng chi phí `bước + λ·nhiên liệu` này làm nền.
4. **Thua trên stress** (dev 1, holdout 2): đều do `servings`, trên bản đồ stress. Không thấy dấu hiệu sụp đổ.

## Quyết định

- **Thăng hạng `greedy_sf`.** Mặc định của solver giữ nguyên (`threshold`, `hops`), để các kết quả cũ giữ nguyên ý nghĩa.
- E003b (xếp lộ trình cả ngày) dùng chi phí `bước + λ·nhiên liệu` làm nền.
