# E003a: Tìm đường theo số bước thật, báo cáo

- **Trạng thái: rejected** theo cổng đã khoá trước. Không mở holdout, không chạy trên server.
- **Commit đo:** `9a538af` (sạch). Fingerprint: practice `a8ca2020c80d9330`, mock `687e21d900f38b56`, dev `2d82b50941c62751`.
- Kết quả thô: [results/](results/); phép đo cơ chế: [mechanism.py](mechanism.py).

## Kết quả

`greedy_steps` (`path_metric=steps`) so với champion `greedy_need`:

| Phần | W / L / T | p |
|---|---|---|
| **dev A + B** | **26 / 22 / 0** | 0,67 |
| — A nhiên liệu 160–282 | **3 / 9** | 0,15 |
| — A nhiên liệu 283–406 | 8 / 4 | 0,39 |
| — A nhiên liệu 407–530 | **11 / 1** | 0,006 |
| — B nhiên liệu 60–149 | 2 / 4 | 0,69 |
| — B nhiên liệu 150–240 | 2 / 4 | 0,69 |
| dev S | 7 / 5 | 0,77 |
| practice | 5 / 3 | 0,73 |
| mock | 7 / 1 | 0,07 |

Hợp lệ 100%. Thời gian một ngày tối đa ≤ 0,6% `daySeconds`.

Số phần / trần chặt (loại theo ngày / trần chặt), champion → ứng viên:

| | A 160–282 | A 283–406 | A 407–530 | B 60–149 | B 150–240 |
|---|---|---|---|---|---|
| Số phần | 0.356 → 0.347 | 0.495 → 0.505 | **0.529 → 0.595** | 0.362 → **0.316** | 0.530 → 0.574 |
| Loại theo ngày | 0.966 → 0.955 | 0.988 → 0.991 | 0.995 → 0.997 | 0.863 → **0.823** | 0.981 → 0.976 |

## Cơ chế ([mechanism.py](mechanism.py))

| Tầng | Số phần mỗi xe-ngày | Thời gian chờ với bình rỗng | Ô đường không thông thoáng (từ ngày 2) |
|---|---|---|---|
| A 160–282 | 9.2 → 9.0 | **0.207 → 0.304** | 0.075 → 0.117 |
| A 283–406 | 12.4 → 12.7 | 0.021 → 0.080 | 0.115 → 0.182 |
| A 407–530 | 13.0 → **14.6** | 0.000 → 0.000 | 0.104 → 0.182 |
| B 60–149 | 6.3 → 5.5 | **0.314 → 0.395** | 0.112 → 0.149 |
| B 150–240 | 9.3 → 10.0 | 0.072 → 0.074 | 0.109 → 0.176 |

## So với dự đoán

| # | Dự đoán | Kết quả |
|---|---|---|
| 1 | Số phần tăng ≥ 0,05 ở A 407–530 và A 283–406 | Đúng một nửa: +0,066 ở tầng cao, chỉ +0,010 ở tầng vừa |
| 2 | Loại theo ngày không giảm đáng kể | Đúng ở mức A; mức B 60–149 giảm 0,04 |
| 3 | Tầng nhiên liệu thấp có thể thua, kèm thời gian chờ bình rỗng tăng | **Đúng**: A thấp thua 3/9, thời gian chờ tăng từ 0,21 lên 0,30; B thấp tăng từ 0,31 lên 0,40 |
| 4 | Tắc đường tăng | **Đúng**: tỉ lệ ô đường không thông thoáng tăng khoảng 1,5–1,8 lần ở mọi tầng |

## Phân tích

1. **Rủi ro đã ghi trước xảy ra đúng như mô tả.** Đường ngắn nhất theo số bước đi nhiều trên đường bộ, nơi 1 bước tốn 2 nhiên liệu (so với 0,5 trên đồng bằng). Ở tầng nhiên liệu thấp, xe cạn bình sớm hơn và mất nhiều thời gian đứng chờ hơn mức thời gian tiết kiệm được.
2. **Khi nhiên liệu dư, đường đi theo số bước thật có ích**: tầng cao thắng 11/1, mỗi xe thu thêm 1,6 spot mỗi ngày (+12%).
3. **Mức tăng nhỏ so với khoảng trống.** Kể cả ở tầng thuận lợi nhất, 14,6 spot mỗi ngày vẫn xa 21,6 của một lộ trình tốt (E004). Thước đo đường đi chỉ giải thích một phần nhỏ; phần lớn nằm ở **thứ tự ghé spot** (greedy chọn mục tiêu gần nhất theo từng bước).
4. **Tắc đường do chính mình gây ra là có thật.** Mọi chính sách dồn xe lên đường bộ sẽ tự làm chậm các ngày sau, và trong trận thật còn cộng thêm lưu lượng của đối thủ ([Q4](../../context/OPEN_QUESTIONS.md#q4)).

## Quyết định

- **Rejected.** Champion giữ nguyên (`greedy_need`). Ghi vào danh sách REJECTED: tìm đường chỉ theo số bước.
- Ý tưởng mới (không vá trong E003a, theo PROTOCOL):
  - **E003c:** chi phí đường đi kết hợp số bước và nhiên liệu, với trọng số nhiên liệu tính từ độ khan hiếm nhiên liệu của chính bản đồ (nhu cầu / `fuelLimits`), không dùng hằng số.
- Bài học cho **E003b** (xếp lộ trình): chi phí phải tính cả nhiên liệu lẫn tắc đường ngay từ đầu, không chỉ số bước.
