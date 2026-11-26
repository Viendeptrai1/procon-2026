# E039: Tối ưu chọn loại xe đầu trận (`pick_mode`: `central` vs `dijkstra_central` vs `rollout`)

Viết trước khi chạy đánh giá `pick_mode` trên `dev`, `tight_dev`, `practice_m28`, `practice`, `mock`.

## 1. Giả thuyết

Ngày thi thật có cửa sổ chọn loại xe riêng (`30–60s`, không trừ vào thời gian giải từng ngày). Hiện champion `E038` (`cpp_v4.4`) dùng `pick_mode="central"` (chọn xe có tổng khoảng cách hex thuần nhỏ nhất tới mọi spot, bỏ qua địa hình đường/núi/ao và không đánh giá phương án `0` xe tiếp xăng). So sánh 2 phương án tổng quát:
1. **`pick_mode="dijkstra_central"`**: chọn xe có tổng thời gian di chuyển thực tế (Dijkstra theo chi phí bước của từng loại ô) nhỏ nhất tới mọi spot (`<5ms`).
2. **`pick_mode="rollout"` (`kind_time=6.0s`)**: dùng C++ đa luồng mô phỏng song song cả trận (2 seed) cho mọi lựa chọn `0` hoặc `1` xe tiếp xăng và chọn loại xe có tổng `(C1, C2, C3)` lớn nhất.

## 2. Cơ chế

- `dijkstra_central` phản ánh đúng chi phí di chuyển thực tế (đường = 1 bước, đồng = 2, núi = 3, vòng quanh ao), tránh chọn nhầm xe bị kẹt sau núi/ao làm xe tiếp xăng.
- `rollout` tính đến tương tác toàn trận (kể cả bản đồ dư xăng mà `0` xe tiếp xăng = thêm 1 xe tuần tra thắng lớn, hoặc chọn đúng xe tiếp xăng nằm gần cụm spot gắt xăng nhất).

## 3. Dự đoán

- `dijkstra_central` hoặc `rollout` cải thiện rõ ràng điểm số trên các bản đồ mà nó chọn khác `central` ở `dev`, `tight_dev`, `practice_m28`, `practice`, `mock` mà không tăng thời gian giải mỗi ngày (`max_day` giữ nguyên).

## 4. Tiêu chí

- **Chấp nhận (tiếp tục mở `holdout`/`lowho`):** hợp lệ 100%, `fallback = 0`, thắng rõ rệt `central` (`W > L`, cải thiện ròng `C2` hoặc `C3` có ý nghĩa thống kê hoặc thắng áp đảo trên các bản đồ khác lựa chọn mà không tụt `C2`), thời gian chọn xe `≤ 8s` (an toàn cho cửa sổ 30–60s).
- **Bác bỏ:** hòa/nhiễu (`W ≈ L`) hoặc làm tụt `C2` trên `dev`/`tight_dev` → giữ nguyên `pick_mode="central"` làm mặc định.

## Sửa đổi trước khi mở `holdout` (2026-11-27)

- Lượt 1 trên 101 đề (`dev`, `tight_dev`, `practice_m28`, `practice`, `mock`):
  - `dijkstra_central`: `7W/9L/85T` (`dC3 = -6`) → **loại**.
  - `rollout` bản cũ (2 seed × 150 vòng, không có ngưỡng giữ `central`): `41W/29L/31T` (`+4.33 C2, +47.67 C3`), nổi bật trên `dev` (`24W/14L, +86 C3`, tự phát hiện `0` xe tiếp xăng trên `DEV_S04 +36`, `DEV_S07 +7`).
- Nâng cấp `select_types_mt` thành **`rollout_v3`** (`4 seed × 350 vòng × beam 120`, ngưỡng giữ `central` `0.8%` cho 1-refuel / `1.0%` cho 0-refuel, và chỉ ghi đè `central` khi rollout nhanh đạt chuẩn `≥ 99%` trần `C2` để loại hoàn toàn nhiễu `C2` trên map Tier-C gắt, kèm giới hạn thời gian `min(kind_time, 0.35 * agent_selection_time_limit)`):
  - Trên toàn bộ 101 đề (`dev` + `tight_dev` + `practice_m28` + `practice` + `mock`): **`12 W / 2 L / 87 T` (`p = 0.0129`)**, **`dC2 = 0.00`**, **`dC3 = +69.67`**, `max_sel = 5.58s` (`dev: 7W/1L/52T +65 C3`, `practice: 2W/1L/5T +1.33`, `mock: 3W/0L/5T +3.33`, `tight_dev & practice_m28: 0 tụt C2`).
- Chuyển sang xác nhận một lượt trên `holdout` (72 đề) và `lowho` (30 đề) với `--param pick_mode='"rollout"' --param kind_time=8.0`.
