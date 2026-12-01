# E043: Adaptive Compute Scaling (`7000/550/450/160`), Final-Day Deep Boost & Multi-Team Fixes, báo cáo

- **Trạng thái:** **rejected** (trượt cả cổng `capped_days = 0` lẫn tiêu chí thắng `W > L`; không mở `holdout`, code đã gỡ sạch về `cpp_v5.0` `E040`)
- **Commit gốc:** `cd3d69f` (giao thức trước thực nghiệm)

## Kết quả

- `pytest`: **`21/21` pass (`37.27s`)**, compile 0 warning.
- `practice_m28` (5 đề × 3 seed vs `E040` `cpp_v52`): **`2 W / 3 L / 0 T`** (`p = 1.0000`, `dC2 = +2`, `dC3 = +14`, **`capped_days = 1`**, `max_day = 10.56s`):
  - `Q1` tăng `+1.0 C2` (`314.33→315.33`), `Q5` tăng `+5.7 C3` (`445→450.7`), nhưng `Q2 (-1.7 C3)`, `Q3 (-5.7 C3)`, `Q4 (-0.33 C2)` thua.
- `tight_dev` (20 đề Tier C vs `E040` `cpp_v52`): **`9 W / 10 L / 1 T`** (`p = 1.0000`, **`dC2 = -4`, `dC3 = -2`, `capped_days = 3`**, `max_day = 10.62s`, `35.4% daySeconds`).

## Chẩn đoán & Kết luận

- Tăng gần gấp đôi chiều sâu tìm kiếm (`4000→7000`, `beam 400→550`, `rollout 320/120→450/160`, `top_k 8→10`, `top2 4→6`) không tạo cải thiện thống kê nào trên `tight_dev` (`9W/10L/1T`, `dC2 = -4`) lẫn `practice_m28` (`2W/3L`), trong khi thời gian tăng ~2.5× và bắt đầu chạm chốt `capped_days > 0` (`3` ngày trên `tight_dev`, `1` ngày trên `practice_m28`).
- Kết hợp với kết quả bác bỏ sạch của `E041` (`23W/24L`) và `E042` (`5W/3L/52T`), ta có bằng chứng thực nghiệm rõ ràng rằng **`cpp_planner` v5.0 (`E040`, `4000/400/320/120`) đã đạt điểm cân bằng tối ưu trên lõi định tuyến đơn ngày, tiếp xăng và chiều sâu tìm kiếm**.
- **Quyết định:** **Bác bỏ sạch `E043`**, giữ nguyên champion **`E040` (`cpp_v5.0`)** nhanh (`~1.8–2.2s/ngày`), `capped_days = 0`, `fallback = 0`.
