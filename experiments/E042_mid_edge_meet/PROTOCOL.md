# E042: Mid-Edge Meet (hẹn tiếp xăng trên ô trung gian dọc tuyến) & tối ưu tiếp xăng trận nhiều đội

Viết và commit trước khi triển khai và chạy bất kỳ benchmark nào cho `E042`.

## 1. Giả thuyết & Động lực

Trong `cpp_planner` v5.0 (`E040`), chế độ chủ lực `PlanMode::MEET` (`RoutePlan::compile_meet()` trong `src/solvers/cpp_core/hex_engine.cpp`) hiện chỉ cho phép xe tiếp nhiên liệu hẹn gặp xe tuần tra tại:
- `k = -1` (ô xuất phát đầu ngày), hoặc
- `k = 0..L-1` (đúng các ô spot `route[p][k]`).

Ràng buộc "chỉ hẹn tại spot" gây ra 4 điểm nghẽn đồng thời trên cả trận **nhiều đội ngày thi thật (`multi_team = true`)** lẫn **1-đội (`dev`, `holdout`, `lowho`, `practice_m28`)**:
1. **Cắt cụt tuyến (route chopping):** Khi tổng nhiên liệu `fs.back() <= fuel0[p] + tank` nhưng khoảng trống giữa spot `k0 - 1` (`fs[k0-1] <= fuel0[p]`) và spot `k0` (`fs[k0] > fuel0[p]`) nhảy qua ngưỡng `fs.back() - tank`, tập điểm hẹn spot `ks1` bị rỗng → `compile_meet()` buộc phải cắt đuôi `route[p].pop_back()` hoặc ép thêm lần nạp thứ 2. Với Mid-Edge Meet, các ô trung gian dọc đường ngắn nhất `k0 - 1 → k0` bước nhiên liệu chỉ `1–2`, gần như luôn lấp kín cửa sổ nạp 1 lần.
2. **Xe tiếp xăng phải đuổi tận góc bản đồ → tăng bước chờ `w` và mất spot cuối ngày:** Thay vì đi `10–12` bước tới spot ở góc, xe tiếp xăng có thể cắt mặt xe tuần tra ngay tại ô hành lang trung gian dọc đúng đường đi ngắn nhất của xe tuần tra (`0` bước đi vòng cho xe tuần tra, giảm mạnh bước chờ `w`).
3. **Hao hụt nhiên liệu cuối ngày (`ef`) cho ngày mai:** Phải nạp sớm ở spot `k0 - 1` (khi bình còn dư `15–20` xăng) khiến xe kết thúc ngày với ít xăng hơn `10–20` đơn vị so với nạp sát mức `f ≈ fuel0[p]` trên ô trung gian hướng tới `k0`.
4. **Trận nhiều đội (`multi_team = true`):** `build_proactive_refuel` hiện vẫn cấm gặp trên ô đường (`cells[c] == 1`) kể cả khi `multi_team = true` (dù 1 đội không gây tắc đường trên trận 46 đội), và `select_agent_types` trong `cpp_planner.py` truyền `is_multi = False` khi `traffic_mode = "auto"`.

## 2. Cơ chế đề xuất (`E042`)

1. **Mid-Edge Meet trong `RoutePlan::compile_meet()` & `build_actions()` (`hex_engine.cpp`):**
   - Nâng cấp `meet_info` sang cấu trúc `MeetStop { k, step_in_leg, cell, cum_s, cum_f, wait }`, lưu chính xác ô hẹn, vị trí bước trên chặng `k`, thời điểm và nhiên liệu tích lũy (100% đồng nhất với `G->trees[ia]` và kiểm chứng toàn bộ bằng `simulate_day`).
   - Dọc mỗi chặng đường ngắn nhất `ia → ib` trong tầm nhiên liệu của xe tuần tra cần nạp, liệt kê thêm các ô trung gian làm ứng viên điểm hẹn:
     - Khi `multi_team == true`: cho phép mọi ô đi qua được (đồng bằng, núi, đường, spot).
     - Khi `!multi_team`: cho phép tự do mọi ô không phải đường (`plain`, `mountain`, `spot`) để tránh xe tiếp xăng đứng chờ gây tắc đường ngày mai; chỉ dùng ô đường trung gian làm phương án cứu tuyến nếu tập ô không-đường bị rỗng.
   - Giới hạn tốc độ an toàn cho `RefuelLegsCache`: sự kiện hẹn cuối cùng không bao giờ gọi `rlegs->get(bck)` sau đó nên dùng toàn bộ ô trung gian miễn phí `O(1)`; các sự kiện trước đó cho phép ô trung gian mới khi `rlegs->cache.size() < mid_cache_cap` (`140` ở tìm kiếm chính `iterations >= 1000`, `0` ở rollout nhanh) để giữ nguyên tốc độ rollout.
2. **Tối ưu tiếp xăng & chọn loại xe cho trận nhiều đội:**
   - Trong `build_proactive_refuel`: khi `multi_team == true`, mở `allowed[c] = true` cho cả ô đường (`B.cells[c] == 1`).
   - Trong `src/solvers/cpp_planner.py` (`select_agent_types`): truyền `is_multi = (self.traffic_mode == "multi") or (self.traffic_mode == "auto" and not board.is_practice and board.players > 1)`.
3. **Dọn trùng lặp nhẹ:** Xóa đoạn lặp thừa dòng `4199–4210` trong `solve_day_mt`.

## 3. Dự đoán & Tiêu chí chấp nhận

- **Dự đoán:**
  - Tăng mạnh `C3` (và/hoặc `C2` ở đề thiếu xăng) trên `lowtune`, `dev_tr` (46 đội), `dev`, `tight_dev`, `practice_m28`.
  - Thời gian mỗi ngày gần như không đổi (`worst day ≤ 22% daySeconds`, `capped_days = 0`, `fallback = 0`).
- **Tiêu chí mở `holdout` & `lowho`:**
  - `pytest` pass `100%`, hợp lệ `100%`, `fallback = 0`, `capped_days = 0`.
  - Thắng `cpp_v5.0` rõ rệt trên các bộ phát triển (`lowtune`, `dev`, `tight_dev`, `practice_m28`, và đối chứng trực tiếp `v5.0` vs `E042` trên `dev_tr` 46 đội) với `dC2 >= 0` và `dC3 > 0`.
- **Tiêu chí thăng hạng (`cpp_v5.5`):** Xác nhận thắng `cpp_v5.0` trên `holdout` (72 đề) và `lowho` (30 đề). Nếu hòa/nhiễu thì bác bỏ sạch, không giữ code phức tạp.
