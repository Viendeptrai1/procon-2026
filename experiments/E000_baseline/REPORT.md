# E000: Hiệu chuẩn baseline, báo cáo

- **Trạng thái:** done (hiệu chuẩn). `greedy` là champion ban đầu.
- **Commit đo:** `18b996b` (sạch), trên bộ đề v2.
- **Fingerprint bộ đề:** practice `a8ca2020c80d9330` (8 đề, đã bỏ Q02 vì trùng Q01), dev `4e32e6d7022444ab`, holdout `67cda72bc07d1a27`.
- **Lịch sử:** lần đo đầu tiên (30/10, commit `01873ed`) dùng bộ đề v1. Bộ v1 đã bị thay ngày 31/10 vì lệch đề thật ([bằng chứng](../../docs/evidence/2026-10-31_instance_realism.md)); kết quả cũ chỉ còn trong lịch sử git. Holdout v2 được mở lần đầu ở lần đo này.

## Kết quả

| Bộ | Solver | Hợp lệ | distinct/brands | cumulative/ceiling | Thời gian ngày tối đa / daySeconds |
|---|---|---|---|---|---|
| practice | wait | 8/8 | 0.000 | 0.000 | 0.000 |
| practice | greedy | 8/8 | **1.000** | 0.669 | 0.001 |
| dev | wait | 48/48 | 0.000 | 0.000 | 0.000 |
| dev | greedy | 48/48 | **1.000** | 0.630 | 0.001 |
| holdout | wait | 30/30 | 0.000 | 0.000 | 0.000 |
| holdout | greedy | 30/30 | **1.000** | 0.688 | 0.001 |

`compare` greedy vs wait: 36 thắng / 0 thua trên `DEV_O`, 12 / 0 trên `DEV_S`. Tất cả đều do `distinct` quyết định. Chuỗi công cụ hoạt động đúng.

Tách theo phần bộ đề và theo tầng nhiên liệu (greedy):

| Bộ | Phần | n | cumulative/ceiling: trung bình (min) | Theo khoảng nhiên liệu 160–249 / 250–359 / 360–470 | servings/ceiling |
|---|---|---|---|---|---|
| practice | Q | 8 | 0.669 (0.35) | — | 0.177 |
| dev | O | 36 | **0.557** (0.20) | **0.955** / 0.298 / 0.419 | 0.183 |
| dev | S | 12 | 0.849 (0.55) | — | 0.622 |
| holdout | O | 18 | **0.581** (0.21) | **0.974** / 0.352 / 0.416 | 0.180 |
| holdout | S | 12 | 0.848 (0.58) | — | 0.599 |

## So với dự đoán

Đúng: cả hai solver hợp lệ 100%, và thời gian chạy không đáng kể (≤ 0,1% `daySeconds`).

## Phân tích

1. **Tiêu chí 1 đã bão hoà.** Greedy gom đủ mọi loại udon trên mọi đề.
2. **Điểm tiêu chí 2 do quyết định chọn xe chi phối, không do độ khó bản đồ.**
   - Greedy chỉ dùng xe tiếp nhiên liệu khi `fuelLimits < 250`.
   - Ở khoảng nhiên liệu thấp, nó có xe tiếp nhiên liệu và đạt 0,96–0,97 trần.
   - Ở hai khoảng cao hơn, nó không có xe tiếp nhiên liệu, các xe tuần tra cạn nhiên liệu sau 2–3 ngày, nên chỉ đạt 0,30–0,42.
   - Nghịch lý: **nhiều nhiên liệu hơn lại ra điểm thấp hơn**, vì ngưỡng 250 tắt mất xe tiếp nhiên liệu. Đây là mục tiêu của E001.
3. **Dev và holdout nhất quán.** Ở từng tầng nhiên liệu, hai bộ cho kết quả gần nhau (0,955 so với 0,974; 0,298 so với 0,352; 0,419 so với 0,416). Bộ đề đang đo đúng thứ cần đo, chứ không phải nhiễu của từng đề.
4. **Số phần còn rất xa trần** (khoảng 18% trên đề giống thật). Khi tiêu chí 2 bão hoà, đây sẽ là nơi các đội mạnh được phân định.
5. **Thời gian gần như chưa dùng tới.** Khoảng 0,01 giây mỗi ngày trên ngân sách 30–45 giây.

## Quyết định

`greedy` (mặc định) là champion ban đầu. Ý tưởng tiếp theo: E001 (chọn loại xe theo nhu cầu nhiên liệu), rồi E002–E004 trong nhật ký.
