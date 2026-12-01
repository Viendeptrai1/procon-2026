# E043: Adaptive Compute Scaling, Final-Day Deep Boost & Multi-Team Live Fixes

Viết và commit trước khi triển khai và chạy bất kỳ benchmark nào cho `E043`.

## 1. Giả thuyết & Động lực

`cpp_planner` v5.0 (`E040`) hiện chỉ dùng **`~6–8%` quỹ thời gian cho phép** (`avg_max_day = 1.86s` trên `HO_A+B`, `1.98s` trên `dev_tr` 46 đội, `1.08s` trên `lowho`, `2.22s` trên `practice_m28` so với giới hạn `30–45s/ngày`), đặc biệt ngày cuối (`last_day`) không có rollout nên chỉ tốn `~0.4s`.

Ngoài ra, trên trận thi thật nhiều đội (`multi_team = true`, `37–48` đội):
- `select_agent_types` trong `cpp_planner.py` vẫn truyền `is_multi = False` khi `traffic_mode = "auto"`.
- `build_proactive_refuel` vẫn khóa ô đường (`cells[c] == 1`) kể cả khi `multi_team = true` (dù 1 đội không gây tắc đường trên trận 46 đội).

## 2. Cơ chế đề xuất (`E043`)

1. **Mở rộng chiều sâu tìm kiếm & độ sắc nét rollout (`src/solvers/cpp_planner.py`):**
   - Nâng mặc định: `iterations: 4000 → 7000`, `beam_width: 400 → 550`, `rollout_iters: 320 → 450`, `rollout_beam: 120 → 160` (tự động giữ an toàn trên cửa sổ thời gian ngắn `< 6s` bằng hard deadline sẵn có).
2. **Final-Day Deep Boost & Phase 2b sắc nét hơn (`src/solvers/cpp_core/hex_engine.cpp`):**
   - Ngày cuối (`last_day == true`, không tốn thời gian rollout): tự động nhân `2×` số vòng R&R (`iterations * 2`) và mở `beam_width` lên `min(800, beam_width * 1.4)` + thêm 4 seed `MEET` đa dạng.
   - Phase 2b rollout đa ngày: nâng `top_k` từ `8 → 10`, chạy seed rollout thứ 2 cho top `6` ứng viên (thay vì `4`) khi `elapsed < 0.65 * time_limit`.
   - Dọn đoạn lặp thừa dòng `4199–4210` trong `solve_day_mt`.
3. **Sửa lỗi chế độ nhiều đội (`multi_team = true`):**
   - `select_agent_types` truyền `is_multi = (traffic_mode == "multi") or (traffic_mode == "auto" and not board.is_practice and board.players > 1)`.
   - `build_proactive_refuel` mở `allowed[c] = true` cho ô đường (`B.cells[c] == 1`) khi `multi_team == true`.

## 3. Dự đoán & Tiêu chí chấp nhận

- **Dự đoán:**
  - Tăng đều `C3` (và giữ/tăng `C2`) trên cả trận 1-đội (`practice_m28`, `tight_dev`, `dev`, `holdout`, `lowho`) lẫn trận nhiều đội (`dev_tr` 46 đội).
  - Thời gian mỗi ngày vẫn gọn và an toàn tuyệt đối (`worst day ≤ 30% daySeconds`, `capped_days = 0`, `fallback = 0`).
- **Tiêu chí mở `holdout` & `lowho`:**
  - `21/21 pytest` pass, hợp lệ `100%`, `fallback = 0`, `capped_days = 0`.
  - Thắng `cpp_v5.0` rõ rệt trên `dev` (60 đề), `tight_dev` (20 đề), `practice_m28` (5×3) với `dC2 >= 0` và `dC3 > 0`.
- **Tiêu chí thăng hạng (`cpp_v5.5`):** Xác nhận thắng `cpp_v5.0` trên `holdout` (72 đề) và không tụt trên `lowho` (30 đề). Nếu hòa/nhiễu hoặc chạm chốt thời gian thì bác bỏ sạch.
