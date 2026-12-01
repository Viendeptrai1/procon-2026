# E041: Nâng lõi VRP đơn ngày (`Regret-2`, `Worst-Cost Removal`, `Or-opt`, `2-opt*`), báo cáo

- **Trạng thái:** **rejected** (không mở `holdout`, code đã gỡ sạch về `cpp_v5.0` `E040`)
- **Commit gốc:** `c6ba749` (giao thức trước thực nghiệm)

## Kết quả

### Nhánh `E041a`: `Regret-2` + `Worst-Cost Removal` + `Or-opt` + `2-opt*` (cả rollout)
- Trên `practice_m28` (5 đề × 3 seed vs `cpp_v5.0`): thua **`0 W / 5 L`** (dừng sớm ở giữa lượt chạy vì cả tốc độ chậm gấp ~2× lẫn điểm tụt mạnh).
- Nguyên nhân: Pha 2 (tối đa `C3` `servings`) là bài toán Orienteering/Prize-Collecting, không phải CVRP bắt buộc ghé hết đỉnh — `Regret-2` kéo xe đi sớm vào các spot cô lập rìa bản đồ, phá cụm dày (trùng nguyên nhân bác bỏ `E031`); `Worst-Cost Removal` làm rớt thương hiệu xa trên Tier C; và tăng thêm 1 initial start ăn bớt `rounds_per` của các start tốt.

### Nhánh `E041b`: Gỡ `Regret-2` & `Worst-Cost Removal`, chỉ giữ `Or-opt` (2–3 spot) + `2-opt*` (chỉ chạy ở pha chính `iterations >= 1000`) + fix `is_multi`
- `pytest`: `21/21` pass, compile 0 warning.
- `practice_m28` (5 đề × 3 seed vs `E040` `cpp_v52`): **`2 W / 3 L / 0 T`** (`p = 1.0000`) — `C3` tăng `+16.3` (`Q5: 445→451.7`, `Q1: 397.7→404.7`), nhưng `C2` giảm `-0.333` ở `Q1` và `Q4`, `max_day` tăng `2.22s → 3.45s`.
- `dev` (60 đề vs `E040` `cpp_v52`): **`23 W / 24 L / 13 T`** (`p = 1.0000`, `dC2 = 0`, `dC3 = +36`, `+0.6 C3/map`):
  - `DEV_A` (36 đề): `18 W / 14 L / 4 T` (`+32 C3`), `avg_max_day: 2.61s → 3.75s` (`+44%`).
  - `DEV_B` (12 đề): `3 W / 6 L / 3 T` (`-3 C3`), `avg_max_day: 1.09s → 1.52s` (`+39%`).
  - `DEV_S` (12 đề): `2 W / 4 L / 6 T` (`+7 C3`), `avg_max_day: 2.07s → 3.59s` (`+73%`, worst `8.72s`).

## Chẩn đoán & Kết luận

- Lõi đơn ngày hiện tại (`R&R` + `pack_route_pool` + `2-opt` + `relocate` + `1-1 swap` + `detour_polish`) đã gần bão hòa trên một cấu trúc tiếp xăng cố định; thêm `Or-opt` và `2-opt*` tốn `+40–73%` thời gian nhưng chỉ đổi thứ tự ứng viên ngang nhiễu (`23W/24L`, `p = 1.0`).
- **Quyết định:** **Bác bỏ toàn bộ phần VRP `E041`**, không mở `holdout`, giữ nguyên champion `E040` (`cpp_v5.0`) sạch. Riêng sửa lỗi một dòng `is_multi` trong `select_agent_types` sẽ được đưa vào thử nghiệm đa đội kế tiếp (`E042`/`E043`) để đo độc lập trên `dev_tr`.
- **Hướng ưu tiên tiếp theo:** Chuyển sang các đòn bẩy **cấp hệ thống** còn biên độ thực: **Chặng 2 (`E042`: tiếp xăng linh hoạt — Mid-Edge Meet & tiếp xăng 2 xe / điểm hẹn ngoài spot)** và **Chặng 3 (`E043`: mở rộng ngân sách tính toán + độ bền giao thông nhiều đội)**.
