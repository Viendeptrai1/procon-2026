# E001: Chọn xe tiếp nhiên liệu theo nhu cầu nhiên liệu cả trận, báo cáo

- **Trạng thái: accepted.** `greedy` với `refuel_policy=need` trở thành champion.
- **Commit đo:** dev, practice và mock trên `4be75b8`; holdout trên `88da50d`. Giữa hai commit chỉ sửa một lỗi của `compare`, không đổi solver hay simulator. Cả hai commit đều sạch.
- **Fingerprint bộ đề:** practice `a8ca2020c80d9330`, mock `687e21d900f38b56`, dev `2d82b50941c62751`, holdout `447779938e8baec4`.
- Kết quả thô: [results/](results/). Holdout mở 1 lần cho mỗi cấu hình, ghi trong [HOLDOUT_LOG](../HOLDOUT_LOG.md).

## Kết quả

Loại theo ngày so với trần (số phần so với trần):

| Bộ | Champion `greedy` | Ứng viên `greedy_need` | So cặp (ứng viên so với champion) |
|---|---|---|---|
| dev A (36) | 0.505 (0.169) | **0.983** (0.301) | xem dòng dưới |
| — theo nhiên liệu 160–282 / 283–406 / 407–530 | 0.693 / 0.348 / 0.475 | 0.966 / 0.988 / 0.995 | |
| dev B (12) | 0.922 (0.293) | 0.922 (0.293) | |
| **dev A + B** | | | **29 W / 0 L / 19 T, p < 0,0001**, tất cả thắng nhờ `cumulative` |
| dev S (12) | 0.834 | — | 4 W / 2 L / 6 T, p = 0,69 |
| practice (8) | 0.669 | **0.950** | 4 W / 0 L / 4 T |
| mock (8) | 0.683 | **0.908** | 3 W / 0 L / 5 T |
| holdout A (18) | 0.561 (0.185) | **0.968** (0.315) | |
| holdout B (6) | 0.996 | 0.996 | |
| **holdout A + B** | | | **12 W / 0 L / 12 T, p = 0,0005** |
| holdout S (12) | 0.950 | — | 5 W / 3 L / 4 T, p = 0,73 |

Hợp lệ 100% trên mọi bộ. Thời gian một ngày tối đa 0,02 giây (≤ 0,1% `daySeconds`).

**Xác nhận trên server** (bước 6): `submit -q Q07 -s greedy --param refuel_policy='"need"'` trên server luyện tập cho `15 / 150 / 607`, đúng bằng kết quả offline.

## So với dự đoán

| # | Dự đoán | Kết quả |
|---|---|---|
| 1 | Đề có cùng quyết định thì hoà | Đúng: 19/19 đề dev A + B có cùng quyết định cho kết quả giống hệt |
| 2 | Thắng đa số đề có quyết định khác, nhờ `cumulative`, không giảm `distinct` | Đúng: 29/29 thắng nhờ `cumulative`; `distinct` không đổi ở đề nào |
| 3 | Dev A tăng từ 0,505 lên ≥ 0,80 | Đúng: 0,983 |
| 4 | Dev B không đổi | Đúng |
| 5 | 5 ngày cuối ≥ 0,8 trên đề có quyết định khác | Đúng: trên 30 đề 10 ngày, champion đạt 0,047, ứng viên 0,988; không đề nào dưới 0,5 |

## Phân tích

1. **Cơ chế được xác nhận.** Điểm tăng đến đúng từ chỗ dự đoán: các xe tuần tra không còn cạn nhiên liệu ở nửa sau trận. Tiếp nhiên liệu không phải tuỳ chọn mà là điều kiện cần trên mọi đề chính thức, vì bình chứa chỉ đủ cho khoảng 1/5 đến 1/3 trận.
2. **Mất một xe tuần tra không làm giảm số phần.** Số phần còn tăng mạnh (0,169 lên 0,301 trên dev A), vì 3–5 xe chạy đủ 10 ngày gom được nhiều hơn 4–6 xe chỉ chạy 3 ngày.
3. **Những trận thua trên stress (2 ở dev, 3 ở holdout)** đều do `servings`, khi số loại theo ngày đã chạm trần ở cả hai phía: DEV_S04 (16×11, 7 chuỗi, 3 xe), DEV_S07 (27×10, 7 spot, 7 xe), HO_S05 (1 chuỗi), HO_S09 (6 chuỗi), HO_S11 (10 chuỗi). Trên các bản đồ nhỏ và ít spot này, xe tuần tra gom xong sớm rồi đứng chờ, nên nhu cầu thật thấp hơn nhiều so với ước tính "chạy suốt trận". Bỏ một xe tuần tra chỉ làm mất vài phần. Không có đề nào như vậy trong các mức chính thức đã thấy.
4. **Trần mới của mức A gần như đã chạm.** Loại theo ngày đạt 0,97–0,99, nên phần còn lại để cải thiện chủ yếu nằm ở **số phần** (khoảng 30% trần). Đúng như dự báo của E000: đối thủ mạnh sẽ được phân định ở tiêu chí 3.
5. **Mức B nhiên liệu thấp vẫn yếu.** Mock Q18 (nhiên liệu 68) chỉ đạt 77/112 = 0,69, và dev B ở khoảng nhiên liệu 60–149 đạt 0,86. Một xe tiếp nhiên liệu, mỗi ngày chỉ tới được một xe tuần tra, không đủ khi bình chỉ chứa 68.

## Quyết định

- Thăng hạng: champion mới là `greedy` với `--param refuel_policy='"need"'` (label `greedy_need`). Mặc định của solver vẫn là `threshold`, để các kết quả cũ có `params: {}` giữ nguyên ý nghĩa.
- Ý tưởng mới đưa vào nhật ký:
  - E005: 2 xe tiếp nhiên liệu khi nhiên liệu rất thấp (mock Q18).
  - E006: ước tính nhu cầu nhiên liệu từ độ dài lộ trình thật, thay cho giả định "chạy suốt trận", để không bỏ xe tuần tra trên bản đồ nhỏ.
