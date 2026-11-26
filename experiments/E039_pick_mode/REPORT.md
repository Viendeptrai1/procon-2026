# E039: Tối ưu chọn loại xe đầu trận (`pick_mode="rollout"` v3)

- **Ngày:** 2026-11-27
- **Trạng thái:** **accepted** (thăng hạng thành `CHAMPION` — `cpp_planner` v4.5)
- **Commit xác nhận `holdout` / `lowho`:** `848ac70` (sạch, `dirty = false`)
- **Đối chứng:** `E038` (`cpp_planner` v4.4, `pick_mode="central"`)

## 1. Động lực & Thiết kế `rollout_v3`

Cửa sổ chọn loại xe đầu trận (`selecting_agents`, thường 30–60 giây) tách biệt hoàn toàn với thời gian giải từng ngày (`daySeconds`), nhưng `E038` chỉ dùng `pick_mode="central"` (`<5ms`), bỏ qua địa hình, vị trí cụm spot gắt xăng và trường hợp dư xăng mà chọn **0 xe tiếp nhiên liệu** (= thêm 1 xe tuần tra) tạo bước nhảy lớn về `C3`.

Qua hai lượt đo kiểm trên toàn bộ 101 bản đồ trước `holdout` (`dev`, `tight_dev`, `practice_m28`, `practice`, `mock`):

1. **`dijkstra_central` (bác bỏ):** `7 W / 9 L / 85 T` (`p = 0.8036`, `dC2 = 0.00`, `dC3 = -6.00`, `max_sel = 0.013s`). Trọng số địa hình đơn thuần không dự đoán được vị trí tiếp xăng tối ưu cả trận.
2. **`rollout` v1 (2 seed × 150 vòng, không ngưỡng giữ `central`):** `41 W / 29 L / 31 T` (`p = 0.1882`, `dC2 = +4.33`, `dC3 = +47.67`). Phát hiện tốt `0` xe tiếp xăng (`DEV_S04 +36`, `DEV_S07 +7`), nhưng đổi vị trí quá dễ dàng (`78/101` đề) nên nhiễu ở các map sít sao.
3. **`rollout` v2 (4 seed × 350 vòng × beam 120 + ngưỡng giữ `central` `0.8%` cho 1-refuel / `1.0%` cho 0-refuel):** cắt nhiễu triệt để trên `dev` (`7W/1L/52T, +65 C3`), `practice` (`2W/1L/5T, +1.33 C3`), `mock` (`3W/0L/5T, +3.33 C3`), nhưng còn tụt nhẹ `C2` trên map Tier-C rất gắt (`tight_dev`: `6W/11L/3T, -3 C2`; `practice_m28`: `-0.67 C2`) vì rollout nhanh không đủ ngân sách đạt trần `C2`.
4. **`rollout_v3` (chính thức trong `src/solvers/cpp_core/hex_engine.cpp` và `src/solvers/cpp_planner.py`):**
   - Chạy song song đa luồng **4 seed × 350 vòng × beam 120** đánh giá cả trận cho ứng viên `0` xe tiếp xăng và từng vị trí `1` xe tiếp xăng.
   - **Ngưỡng giữ `central` (hysteresis):** chỉ đổi sang vị trí 1-refuel khác nếu thắng `central` về `C1/C2` hoặc vượt `≥ 0.8%` `C3` (`≥ 1.0%` cho phương án `0` xe tiếp xăng).
   - **Chốt chặn `noisy_c2`:** nếu rollout nhanh của `central` chỉ đạt `< 99%` trần `C2` của bản đồ (đặc trưng map Tier-C cực gắt), giữ nguyên `central` để loại bỏ hoàn toàn sai số `C2` của rollout ngắn.
   - **Bảo vệ cửa sổ live:** `eff_kind_time = min(kind_time, max(1.0, 0.35 * agent_selection_time_limit))`, tự rút về `central` tức thì (`<5ms`) nếu cửa sổ còn lại `< 2.5s` (kể cả khi `LiveMatch._select_types` nối lại muộn qua `selection_deadline_in`).

## 2. Kết quả đối chứng toàn diện (`rollout_v3` vs `central`)

| Bộ đề | Số map | W / L / T | `dC1` | `dC2` | `dC3` | Hợp lệ | `fallback` / `cap` | Max ngày (`s` / tỉ lệ) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `dev` (`A+B+S`) | 60 | **7 / 1 / 52** | 0 | 0.00 | **+65.00** | 60/60 | 0 / 0 | — |
| `tight_dev` | 20 | 0 / 0 / 20 | 0 | 0.00 | 0.00 | 20/20 | 0 / 0 | — |
| `practice_m28` (×3 seed) | 5 | 0 / 0 / 5 | 0 | 0.00 | 0.00 | 15/15 | 0 / 0 | — |
| `practice` (×3 seed) | 8 | **2 / 1 / 5** | 0 | 0.00 | **+1.33** | 24/24 | 0 / 0 | — |
| `mock` (×3 seed) | 8 | **3 / 0 / 5** | 0 | 0.00 | **+3.33** | 24/24 | 0 / 0 | — |
| **Tổng pre-holdout** | **101** | **12 / 2 / 87** (`p = 0.0129`) | **0** | **0.00** | **+69.67** | **100%** | **0 / 0** | `max_sel = 5.58s` |
| `holdout` (`HO_A+HO_B`, mới) | 60 | 2 / 3 / 55 | 0 | 0.00 | +1.00 | 60/60 | 0 / 0 | `2.866s` (`9.6%`) |
| `holdout` (`HO_S`, mới) | 12 | **5 / 2 / 5** | 0 | 0.00 | **+138.00** | 12/12 | 0 / 0 | `4.050s` (`13.5%`) |
| **`holdout` tổng (mới)** | **72** | **7 / 5 / 60** | **0** | **0.00** | **+139.00** | **72/72** | **0 / 0** | **`4.050s` (`13.5%`)** |
| **`lowho` (mới)** | **30** | **0 / 0 / 30** | **0** | **0.00** | **0.00** | **30/30** | **0 / 0** | **`1.242s` (`2.8%`)** |
| **TỔNG 203 BẢN ĐỒ** | **203** | **19 W / 7 L / 177 T** (`p = 0.0290`) | **0** | **0.00** | **+208.67** | **100%** | **0 / 0** | **0ms cộng vào ngày thi** |

### Các điểm sáng lớn nhất (`holdout` & `dev`)
- **`HO_S08` (holdout chưa thấy):** `558 → 675` (**`+117 C3`**, `+21.0%`!)
- **`DEV_S04`:** `207 → 243` (**`+36 C3`**, chọn `[0, 0, 0]` thay vì `[1, 0, 0]`)
- **`HO_S01` (holdout):** `151 → 162` (**`+11 C3`**)
- **`DEV_S07`:** `168 → 175` (**`+7 C3`**, chọn `[0, 0, 0, 0, 0, 0, 0]`)
- **`DEV_A35` (`+7`), `DEV_A23` (`+6`), `DEV_A27` (`+6`), `HO_S06` (`+6`), `HO_A17` (`+5`), `HO_S12` (`+5`), `DEV_A22` (`+5`)**
- Các trận thua trên `holdout` đều rất nhỏ (`HO_A18 -4`, `HO_S02 -3`, `HO_A08 -2`, `HO_B21 -1`, `HO_S03 -1`), **không có bất kỳ tổn thất `C1` hoặc `C2` nào trên toàn bộ 203 bản đồ**.

## 3. Kết luận & Thăng hạng

`rollout_v3` đạt đúng mục tiêu "ăn lớn ở nơi chọn loại xe có ý nghĩa, tuyệt đối an toàn ở nơi nhạy cảm":
- Tổng hợp 203 bản đồ: **`19 W / 7 L / 177 T` (`p = 0.0290`)**, **`dC1 = 0`, `dC2 = 0.00`, `dC3 = +208.67`** (`+139 C3` riêng trên `holdout` chưa thấy).
- Không tốn thêm 1ms nào trong `daySeconds`; cửa sổ chọn xe tốn tối đa `~5.6s` trên máy sạch và tự hạ ngân sách / rút về `central` tức thì nếu thời gian chọn xe còn lại ngắn.
- **Thăng hạng:** đổi mặc định `CppRoutePlannerSolver` thành `pick_mode="rollout", kind_time=8.0` (`cpp_planner` v4.5), cập nhật `CHAMPION` trong `scripts/run_lab.py` và `experiments/README.md`.

## 4. Tệp kết quả lưu trữ
- `experiments/E039_pick_mode/results/pick_modes_summary.json` (`dijkstra_central` & `rollout` v1 trên 101 đề)
- `experiments/E039_pick_mode/results/rollout_v2_summary.json` (`rollout` v2 trên 101 đề)
- `experiments/E039_pick_mode/results/holdout__cpp_v44_rollout.json` (`rollout_v3` trên 72 đề `holdout`, commit `848ac70`)
- `experiments/E039_pick_mode/results/lowho__cpp_v44_rollout.json` (`rollout_v3` trên 30 đề `lowho`, commit `848ac70`)
