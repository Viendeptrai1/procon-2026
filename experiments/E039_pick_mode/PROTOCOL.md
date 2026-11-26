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
