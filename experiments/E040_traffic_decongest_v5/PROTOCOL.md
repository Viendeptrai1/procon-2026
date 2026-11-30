# E040: Khử tắc đường nội ngày + Tiếp xăng nhận biết tải đường + Phân tán theo bước thực (`cpp_planner` v5.0)

Viết trước khi chạy bất kỳ thử nghiệm nào cho `E040`.

## 1. Bằng chứng chẩn đoán (2026-12-01)

Phân tích chỉ đọc replay `practice/peer` trên Match #28 (`Q1–Q5`) của **IUH 4** (`160/1593/2347`), **HUIT 1** (`160/1595/2277`), và **Test_HMI** (`Q1: 32/317/374`, `Q4: 32/320/411`) so với champion `E039` (`cpp_v4.5`: `160/1594/2252`):

1. **Thí nghiệm thả `cpp_v4.5` vào đúng trạng thái đầu ngày của đối thủ (`14` ngày then chốt):**
   - Từ trạng thái của IUH 4, `cpp_v4.5` **hòa hoặc thắng** ngay trong 1 ngày (`Q2 D09: 60 vs 59`, `Q3 D04: 55 vs 54`, `Q3 D05: 54 vs 54`, `Q4 D04: 46 vs 45`, `Q5 D06: 45 vs 45`, `Q5 D07: 45 vs 43`).
   - Từ trạng thái của Test_HMI, `cpp_v4.5` **đạt ngay** `Q1 D07: 31/31`, `Q1 D08: 30/32`, `Q4 D05: 32/36`.
2. **Thí nghiệm tách biến 4 chiều (tráo từng thành phần: `traffic` / `patrol_pos` / `fuel` / `refueler_pos`):**
   - Chỉ tráo `traffic` đã xóa `75–100%` khoảng cách ở `Q2 D05` (`55 → 58`, bằng `58` của IUH 4; `17` ô kẹt vs `4`), `Q3 D04` (`51 → 54`), `Q5 D06` (`43 → 44`), và **lật ngay `Q4 D05` từ `31/32` lên tròn `32/34`** (`19` ô kẹt vs `7`).
   - Trên `Q1 D07`, khoảng cách Voronoi tệ nhất (`vor_max`) của `cpp_v4.5` là `25` ô (vs `15` ô của Test_HMI), do `spread_mode` đo theo khoảng cách hex thuần (bỏ qua đường tắc/núi/ao).
3. **Lỗ hổng trong `src/solvers/cpp_core/hex_engine.cpp`:**
   - `build_proactive_refuel` và `RefuelLegsCache` không biết tải đường `prev_road_stays + today_patrol_stays`, vẫn chạy `35–61` bước/ngày trên đường bộ (kể cả ngày cuối!) và tự gây kẹt hàng chục ô đường.
   - `kappa_load` và `kappa >= 1.0` bị tắt ở `busy_th >= 4` (`Q2`, `Q3`, và nhiều map `dev`/`holdout`), đồng thời mọi xe tuần tra dùng chung một `GraphTables` tĩnh nên dồn cùng một trục đường trong ngày.
   - `spread_mode` dùng `hex_dist` thuần thay vì bước di chuyển thực tế `G->s`, và thiếu cấu hình cân bằng giữa `C3` cao với `vor_max` thấp.

## 2. Cơ chế đề xuất (`cpp_v5`, 100% tổng quát)

1. **Xe tiếp xăng nhận biết tải đường (`build_proactive_refuel`):**
   - Ngày cuối trận: bỏ tiếp xăng chủ động sau điểm hẹn bắt buộc.
   - Ở trận `!multi_team`: truyền `live_road_load = prev_road_stays + today_patrol_stays`, định tuyến xe tiếp xăng tránh mạnh các ô đường sắp chạm `busy_th` / `jam_th` (ưu tiên ô đồng bằng vì xe tiếp xăng không tốn xăng!), và trừ chi phí kẹt đường trong hàm mục tiêu DFS tiếp xăng.
2. **Khử tắc đường nội ngày không mất điểm (`decongest_candidate`) + mở rộng `kappa_load`:**
   - Mở rộng `kappa_load` và `kappa` cho toàn bộ bản đồ `!multi_team` có `busy_th <= 5` (kể cả Ngày 1).
   - Sau `detour_polish`, tạo bản sao khử tắc cho tối đa 10 ứng viên đứng đầu (ở `!multi_team && !last_day`): duyệt tuần tự từng xe tuần tra, tách các đoạn giữa các mốc (spot thu gom / điểm hẹn tiếp xăng), định tuyến lại đoạn đang đè lên ô đường sắp kẹt bằng Dijkstra có giới hạn bước/xăng (tận dụng bước chờ dư cuối ngày, giữ nguyên tuyệt đối `C1, C2, C3` và thời điểm hẹn tiếp xăng!), sau đó định tuyến lại xe tiếp xăng tránh tải đường mới. Giữ **cả bản gốc lẫn bản khử tắc** để rollout 3 ngày chọn phương án tối ưu.
3. **Phân tán cuối ngày theo bước thực (`G->s`) trong `spread_mode`:**
   - Thay `hex_dist` bằng khoảng cách bước thực `G->s(at, sp)` trong `objective()` và `optimize_endpoints()` (có tính núi/ao/đường kẹt), và bổ sung nhánh `spread_mode=3` ưu tiên `vor_max` thực tế mà không cắt sớm `stop_after_brands`.

## 3. Dự đoán & Tiêu chí chấp nhận

- **Dự đoán:** Giảm mạnh số ô đường kẹt (`jammed_next`) trên mọi bộ đề 1-đội, tăng đồng thời `C3` trên `dev`, `practice`, `mock`, `practice_m28` và cải thiện hoặc giữ vững `C2` trên `tight_dev` / `practice_m28`, không ảnh hưởng trận nhiều đội `dev_tr` (`multi_team=true`), thời gian giải tối đa vẫn `≤ 35%` `daySeconds` (`capped_days = 0`).
- **Tiêu chí mở `holdout`/`lowho`:**
  - Hợp lệ `100%`, `fallback = 0`, `capped_days = 0`.
  - Thắng `cpp_v4.5` rõ rệt trên `dev` + `practice` + `mock` + `practice_m28` (`p < 0.05` hoặc thắng áp đảo `W >> L` kèm `dC2 >= 0`, `dC3 >> 0`), không tụt `C2` trên `tight_dev` và không tụt trên `dev_tr`.
- **Tiêu chí thăng hạng (`cpp_v5.0`):** Xác nhận thắng `cpp_v4.5` trên `holdout` (72 đề) và không tụt trên `lowho` (30 đề), hợp lệ `100%`, `fallback = 0`.
