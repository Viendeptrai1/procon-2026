# E004: Trần chặt cho số phần và số loại theo ngày, báo cáo

- **Trạng thái: done** (phân tích; không thăng hạng, không mở holdout).
- **Commit đo:** `3cd7dd7` (sạch). Fingerprint: practice `a8ca2020c80d9330`, mock `687e21d900f38b56`, dev `2d82b50941c62751`.
- **Công cụ:** [src/lab/bounds.py](../../src/lab/bounds.py). Từ nay mỗi bản ghi của `bench` có `servings_bound` và `cumulative_bound`.
- **Script:** [validity.py](validity.py), [analysis.py](analysis.py), [orienteering.py](orienteering.py), [time_use.py](time_use.py).

## Tính đúng của trần

- **Unit test tính tay** ([tests/test_bounds.py](../../tests/test_bounds.py)): trên bản đồ một hàng, trần **chặt đúng bằng** điểm simulator đạt được.
- **Kiểm tra vi phạm:** 200 lượt chạy (greedy cũ và champion; practice, mock, dev và 24 đề fresh), **0 lần vượt trần**.

## Kết quả

Champion `greedy_need`:

| Bộ / phần | n | Số phần / trần chặt (min–max) | Loại theo ngày / trần chặt | Trần chặt / trần lỏng |
|---|---|---|---|---|
| practice | 8 | 0.403 (0.24–0.60) | 0.950 | 0.647 |
| mock | 8 | 0.395 (0.23–0.56) | 0.908 | 0.649 |
| **dev A** | 36 | **0.460** (0.24–0.62) | 0.983 | 0.655 |
| — nhiên liệu 160–282 | 12 | 0.356 | 0.966 | |
| — nhiên liệu 283–406 | 12 | 0.495 | 0.988 | |
| — nhiên liệu 407–530 | 12 | 0.529 | 0.995 | |
| **dev B** | 12 | **0.446** (0.24–0.62) | 0.922 | 0.656 |
| — nhiên liệu 60–149 / 150–240 | 6 / 6 | 0.362 / 0.530 | 0.863 / 0.981 | |
| dev S | 12 | 0.661 | 0.960 | 0.955 |
| fresh A / fresh B | 18 / 6 | 0.461 / 0.515 | 0.980 / 0.973 | 0.670 / 0.678 |

Khoảng cách tổng quát hoá nhỏ: dev A 0,460, fresh A 0,461, practice 0,403, mock 0,395. Đề chính thức thấp hơn một chút, một phần vì có những đề nhiên liệu thấp như Q03 và mock Q18.

## Độ lỏng của trần

Ở cấp một xe tuần tra, một ngày, bỏ qua nhiên liệu, đậu sẵn trên spot: lộ trình tìm bằng chèn rẻ nhất (cheapest insertion, xuất phát từ mọi spot) đạt **86% trần ở mức A** (21,6 so với 24,6 spot mỗi ngày; 133 cặp bản đồ × ngày) và **94% ở mức B** (16,4 so với 17,3). Tối ưu thật nằm giữa hai con số, nên trần chỉ lỏng tối đa khoảng 14% ở cấp này.

Ở cấp cả đội, trần còn bỏ qua việc một xe tiếp nhiên liệu phải đi gặp từng xe tuần tra. Vì vậy ở tầng nhiên liệu thấp, trần lỏng hơn.

## Chẩn đoán: champion mất điểm ở đâu

Trên dev A, mỗi xe tuần tra của champion thu trung bình **11,5 spot mỗi ngày**, trong khi một lộ trình tốt cho một xe đạt **21,6** (bỏ qua nhiên liệu). Thời gian của các xe tuần tra:

| Tầng nhiên liệu (dev A) | Di chuyển | Chờ khi đã cạn nhiên liệu | Chờ vì lý do khác |
|---|---|---|---|
| 160–282 | 0.61 | **0.22** | 0.16 |
| 283–406 | 0.93 | 0.02 | 0.05 |
| 407–530 | **0.99** | 0.00 | 0.01 |

Hai nguyên nhân tách biệt:
1. **Chọn đường kém hiệu quả** (mọi tầng, rõ nhất ở nhiên liệu cao). Xe chạy gần như suốt ngày mà chỉ thu khoảng nửa số spot một lộ trình tốt thu được, vì:
   - Greedy tìm đường bằng BFS theo số ô, không theo số bước thật (đồng bằng 2, đường 1, núi 3).
   - Nó luôn đi tới mục tiêu ưu tiên gần nhất theo từng bước (chuỗi chưa gặp trong trận, rồi chuỗi chưa gặp trong ngày, rồi spot bất kỳ), thay vì xếp cả lộ trình.
2. **Khâu tiếp nhiên liệu** (tầng nhiên liệu thấp): 22% thời gian xe tuần tra đứng chờ với bình rỗng, vì mỗi ngày xe tiếp nhiên liệu chỉ tới được một xe.

## Quyết định (theo quy tắc khoá trước)

R trên dev A là 0,460 và trên dev B là 0,446, đều < 0,6, nên **ưu tiên E003: tìm kiếm và chọn đường**. Độ lỏng của trần (≤ 14% ở cấp một xe) không đổi kết luận này: kể cả so với lộ trình heuristic, champion mới đạt khoảng 53% số spot mỗi ngày.

Nhật ký được cập nhật như sau. E003 được tách thành các bước nhỏ, mỗi bước một ý:
- **E003a:** tìm đường theo số bước thật (Dijkstra) thay vì số ô (BFS). Rẻ, một thay đổi.
- **E003b:** xếp lộ trình mỗi ngày cho từng xe bằng chèn rẻ nhất, dùng ngân sách thời gian.
- **E005** được làm rõ: điều phối tiếp nhiên liệu ở tầng nhiên liệu thấp (thêm xe tiếp nhiên liệu, hoặc cho nó gặp nhiều xe tuần tra mỗi ngày).
