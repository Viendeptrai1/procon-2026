# E041: Nâng lõi VRP đơn ngày & nhiều đội (`2-opt*`, `Or-opt`, `Regret-2` / Spatial Ruin, `is_multi` chọn loại xe)

Viết và commit trước khi triển khai và chạy bất kỳ benchmark nào cho `E041`.

## 1. Giả thuyết & Động lực

Sau `E040` (`cpp_planner` v5.0), lõi tìm tuyến đơn ngày (`RoutePlan`) vẫn chỉ dùng:
- `fill_core()`: chèn tham lam `best_insertion` (dễ bỏ sót spot cô lập ở vùng biên khi 1 xe lấn sang vùng của xe khác).
- `local_search()`: mới có `2-opt` nội tuyến + `relocate` 1 spot + `swap` 1-1. Khi 2 xe tuần tra giao chéo tuyến hoặc cần dời cả cụm `2–3` spot liên tiếp sang xe khác để mở khóa thêm spot mới, tìm kiếm 1-điểm bị kẹt ở cực tiểu địa phương.
- `select_agent_types()` trong `src/solvers/cpp_planner.py`: hiện truyền `is_multi = (self.traffic_mode == "multi")`, khiến chế độ mặc định `traffic_mode="auto"` trên trận live nhiều đội (`not board.is_practice and board.players > 1`) vẫn mô phỏng giao thông 1-đội khi chọn xe đầu trận.

Quan trọng hơn: tất cả các nâng cấp lõi VRP này hoạt động **cả khi `multi_team = true` (trận thi thật 37–48 đội)** lẫn 1-đội, và tận dụng một phần nhỏ quỹ thời gian đang dư lớn (`v5.0` chỉ dùng `~1.8s` / `30–45s`).

## 2. Cơ chế đề xuất (`E041`)

1. **Sửa `is_multi` khi chọn loại xe (`src/solvers/cpp_planner.py`):**
   - Với `traffic_mode="auto"`, truyền `is_multi = (not board.is_practice and board.players > 1)` vào `select_types_c`.
2. **Nâng cấp `RoutePlan::local_search()` (`src/solvers/cpp_core/hex_engine.cpp`):**
   - **`Or-opt` (nội tuyến & liên xe):** dời chuỗi liên tiếp `L = 2` hoặc `L = 3` spot (không chứa depot) sang vị trí chèn rẻ hơn trong cùng xe hoặc sang xe tuần tra khác khi giảm tổng chi phí `cost_p` và giữ hợp lệ.
   - **`2-opt*` (inter-patrol tail exchange):** với mọi cặp xe `(p, q)` và điểm cắt `(i, j)`, thử hoán đổi phần đuôi `route[p][i..]` ↔ `route[q][j..]` (khi không trùng spot và giữ hợp lệ) để gỡ tức thì các tuyến đan chéo giữa 2 xe.
3. **Bổ sung `Regret-2` Insertion + Spatial Cluster Ruin trong Ruin-and-Recreate:**
   - Trong `fill_core()`, bổ sung tùy chọn `regret2` (chọn spot có hiệu chênh lệch `best2_dc - best1_dc` lớn nhất giữa các xe/vị trí trong pha chèn phục vụ `C3`, ưu tiên xếp trước những spot chỉ có 1 xe tới thuận tiện!).
   - Trong vòng R&R (`run_single_plan`), luân phiên `fill(false)` tham lam và `fill_regret2()` (~30% vòng lặp) kèm toán tử **Spatial Cluster Ruin** (gỡ `k` spot gần nhất quanh 1 spot hạt giống trên toàn bộ các xe cùng lúc để tái phân vùng đa xe).

## 3. Dự đoán & Tiêu chí chấp nhận

- **Dự đoán:**
  - Cải thiện đồng thời `C3` trên trận nhiều đội (`dev_tr` 46 đội) lẫn 1-đội (`dev`, `tight_dev`, `practice_m28`, `practice`, `mock`) mà không làm tụt `C2`.
  - Thời gian mỗi ngày vẫn gọn (`worst day ≤ 25%` `daySeconds`, `capped_days = 0`, `fallback = 0`).
- **Tiêu chí mở `holdout` / `lowho`:**
  - Hợp lệ `100%`, `fallback = 0`, `capped_days = 0`.
  - Thắng `cpp_v5.0` rõ rệt trên `dev_tr` (mẫu 48 trận 46 đội) và trên `dev` + `tight_dev` + `practice_m28` (`W > L`, `dC2 >= 0`, `dC3 > 0`).
- **Tiêu chí thăng hạng (`cpp_v5.5`):** Xác nhận thắng `cpp_v5.0` trên `holdout` (72 đề) và không tụt trên `lowho` (30 đề). Nếu hòa/nhiễu thì bác bỏ sạch, không giữ code phức tạp.
