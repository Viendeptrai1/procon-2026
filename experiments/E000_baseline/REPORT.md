# E000: Hiệu chuẩn baseline, báo cáo

- **Trạng thái:** done (hiệu chuẩn). `greedy` là champion ban đầu.
- **Commit đo:** `47e10e7` (sạch), trên bộ đề v3 và bộ `mock`.
- **Fingerprint bộ đề:** practice `a8ca2020c80d9330` (8 đề, đã bỏ Q02 vì trùng Q01), mock `687e21d900f38b56` (8 đề), dev `2d82b50941c62751`, holdout `447779938e8baec4`.
- **Lịch sử:** đo lần đầu ngày 30/10 trên bộ đề v1, đo lại ngày 31/10 trên v2, rồi trên v3. Mỗi lần thay bộ đề đều có lý do ghi ở mục "Thay đổi bộ đề" trong [nhật ký](../README.md) và trong [bằng chứng](../../docs/evidence/2026-10-31_instance_realism.md). Kết quả cũ chỉ còn trong lịch sử git. Holdout v3 được mở lần đầu ở lần đo này.

## Kết quả

| Bộ | Solver | Hợp lệ | distinct/brands | cumulative/ceiling | Thời gian ngày tối đa / daySeconds |
|---|---|---|---|---|---|
| practice | wait | 8/8 | 0.000 | 0.000 | 0.000 |
| practice | greedy | 8/8 | **1.000** | 0.669 | < 0.001 |
| mock | wait | 8/8 | 0.000 | 0.000 | 0.000 |
| mock | greedy | 8/8 | **1.000** | 0.683 | < 0.001 |
| dev | wait | 60/60 | 0.000 | 0.000 | 0.000 |
| dev | greedy | 60/60 | **1.000** | 0.654 | 0.001 |
| holdout | wait | 36/36 | 0.000 | 0.000 | 0.000 |
| holdout | greedy | 36/36 | **1.000** | 0.763 | 0.001 |

Tách theo mức và tầng nhiên liệu (greedy):

| Bộ | Phần | n | cumulative/ceiling: trung bình (min) | Theo khoảng nhiên liệu | servings/ceiling |
|---|---|---|---|---|---|
| practice | — | 8 | 0.669 (0.35) | — | 0.177 |
| mock | — | 8 | 0.683 (0.30) | — | 0.190 |
| dev | A | 36 | **0.505** (0.20) | 160–282 / 283–406 / 407–530: 0.693 / **0.348** / 0.475 | 0.169 |
| dev | B | 12 | 0.922 (0.68) | 60–149 / 150–240: 0.863 / 0.981 | 0.293 |
| dev | S | 12 | 0.834 (0.40) | — | 0.556 |
| holdout | A | 18 | **0.561** (0.30) | 0.912 / **0.345** / 0.428 | 0.185 |
| holdout | B | 6 | 0.996 (0.97) | 0.991 / 1.000 | 0.429 |
| holdout | S | 12 | 0.950 (0.76) | — | 0.764 |

## So với dự đoán

Đúng: cả hai solver hợp lệ 100% trên mọi bộ, và thời gian chạy không đáng kể (≤ 0,1% `daySeconds`).

## Phân tích

1. **Tiêu chí 1 đã bão hoà.** Greedy gom đủ mọi loại udon trên mọi đề, kể cả mức B.
2. **Điểm tiêu chí 2 do quyết định chọn xe chi phối.**
   - Greedy chỉ dùng xe tiếp nhiên liệu khi `fuelLimits < 250`. Ở mức A, các đề có nhiên liệu từ 250 trở lên chỉ đạt 0,33–0,48 trần, vì các xe tuần tra cạn nhiên liệu sau 2–3 ngày.
   - Mức B có nhiên liệu ≤ 240, nên greedy luôn có xe tiếp nhiên liệu và đạt 0,86–1,00. Riêng đề nhiên liệu thấp nhất (mock Q18, 68) chỉ đạt 0,69.
3. **Dev và holdout nhất quán khi so đúng chỗ.**
   - Ở tầng nhiên liệu thấp của mức A, dev 0,693 khác holdout 0,912, vì tầng 160–282 bao trùm ngưỡng 250 của greedy. Tách theo ngưỡng thì khớp: các đề dưới 250 đạt 0,948 (dev, 7 đề) và 0,912 (holdout, 6 đề); 5 đề dev từ 250 trở lên đạt 0,335, còn holdout không có đề nào trong khoảng này.
   - Các tầng khác gần nhau: 0,348 so với 0,345; 0,475 so với 0,428.
   - Bài học cho các experiment sau: khi một solver có ngưỡng cứng, cần đọc kết quả theo đúng ngưỡng đó chứ không chỉ theo tầng của bộ đề.
4. **Bộ đề thật khớp bộ sinh.** Practice (0,669) và mock (0,683) nằm giữa mức A và mức B của bộ sinh, đúng như hỗn hợp đề của chúng.
5. **Số phần còn rất xa trần** (khoảng 17–19% trên mức A). Khi tiêu chí 2 bão hoà, đây sẽ là nơi các đội mạnh được phân định.
6. **Thời gian gần như chưa dùng tới.** Khoảng 0,01 giây mỗi ngày trên ngân sách 30–45 giây.

## Quyết định

`greedy` (mặc định) là champion ban đầu. Ý tưởng tiếp theo: E001 (chọn loại xe theo nhu cầu nhiên liệu), rồi E002–E004 trong nhật ký.
