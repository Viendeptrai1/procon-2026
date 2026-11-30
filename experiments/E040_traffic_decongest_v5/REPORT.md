# E040: Khử tắc đường nội ngày + Tiếp xăng nhận biết tải đường (`cpp_planner` v5.0)

- **Ngày:** 2026-12-01
- **Trạng thái:** **accepted** (thăng hạng thành `CHAMPION` — `cpp_planner` v5.0)
- **Commit xác nhận `holdout` / `lowho`:** `c1d2278` (sạch trên code, ghi nhận trong [HOLDOUT_LOG.md](../HOLDOUT_LOG.md))
- **Đối chứng:** `E039` (`cpp_planner` v4.5, `pick_mode="rollout"`) trên `holdout`/`lowho`; `E038` (`cpp_v4.4`) trên `dev`/`tight_dev`/`practice_m28`/`practice`/`mock`

## 1. Động lực & Bằng chứng chẩn đoán

Phân tích chỉ đọc replay `practice/peer` trên Match #28 (`Q1–Q5`) của **HUIT 1** (`160/1595/2277`), **IUH 4** (`160/1593/2347`), và **Test_HMI** (`Q1: 317`, `Q4: 320`) chỉ ra:
- Khi thả `cpp_v4.5` vào đúng trạng thái đầu ngày của đối thủ (`14` ngày then chốt), giải đơn ngày của mình **hòa hoặc thắng ngược** ngay lập tức (`Q2 D09: 60 vs 59`, `Q3 D04: 55 vs 54`, `Q4 D04: 46 vs 45`, `Q5 D07: 45 vs 43`; `Q1 D07: 31/31`, `Q4 D05: 32/36`).
- Thí nghiệm tách biến 4 chiều chứng minh **75–100% khoảng cách đến từ tắc đường tự tạo** (xe tiếp xăng chạy 35–61 bước/ngày đè lên trục đường của xe tuần tra, `kappa_load` tắt ở `busy_th >= 4`, và các xe tuần tra dùng chung `GraphTables` tĩnh nên dồn cùng đường trong ngày).

## 2. Cơ chế chính (`src/solvers/cpp_core/hex_engine.cpp`)

1. **Xe tiếp xăng nhận biết tải đường (`build_proactive_refuel` + `RefuelLegsCache`):**
   - Ngày cuối trận: bỏ tiếp xăng chủ động sau điểm hẹn bắt buộc.
   - Trận `!multi_team` trên kế hoạch chính (`max_expansions > 1000`, không làm chậm rollout): xây `live_load = prev_road_stays + today_patrol_stays`, định tuyến xe tiếp xăng tránh đường nóng (ưu tiên ô đồng bằng vì xe tiếp xăng không tốn xăng), có chốt fallback về đường nhanh cho xe dưới `65%` bình để không bao giờ lỡ pha nạp xăng quan trọng.
2. **Khử tắc đường nội ngày không mất điểm & không hao xăng (`decongest_candidate`):**
   - Chạy song song sau `detour_polish` trên tối đa `8` ứng viên hàng đầu + `2` ứng viên `spread_mode` (ở `!multi_team && !last_day`).
   - Duyệt tuần tự từng xe (tuần tra + tiếp xăng), định tuyến lại các đoạn đè lên ô đường chạm `busy_th`/`jam_th` bằng Dijkstra có chặn bước dư (`extra_steps`) và **khóa `extra_fuel = 0`** (đẩy đường → đồng bằng vừa xóa kẹt đường vừa tiết kiệm xăng!), kiểm chứng mọi bước bằng `simulate_day` chuẩn.
   - Giữ **cả bản gốc lẫn bản khử tắc** trong `uniq` và đảm bảo tối đa `2` ứng viên khử tắc vào vòng rollout 3 ngày (Phase 2b).
3. **Mở rộng & làm mượt `kappa_load` + `spread_mode=4`:**
   - Mở rộng `kappa` cho `busy_th <= 4` và `kappa_load` mượt theo `ps >= 1` cho `busy_th <= 5` (`!multi_team && !last_day`).
   - Giữ `spread_mode=1` dùng khoảng cách hình học `hex_dist` (bất biến trước tắc đường nhất thời), dùng bước thực `G->s` cho nhánh `spread_mode=3/4` giữ cao `C3`.

## 3. Kết quả đối chứng toàn diện (203 bản đồ, 245 lượt chạy)

| Bộ đề | Đối chứng | Số map | W / L / T | Sign-test `p` | `dC1` | `dC2` | `dC3` | Hợp lệ | `fb` / `cap` | Max ngày (`s` / %) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `dev` (`A+B+S`) | `v4.4` | 60 | **43 / 8 / 9** | `0.000001` | 0 | 0.00 | **+239.00** | 60/60 | 0 / 0 | `4.83s` (`16.1%`) |
| `tight_dev` | `v4.4/4.5` | 20 | **15 / 3 / 2** | `0.007538` | 0 | **+8.00** | **+97.00** | 20/20 | 0 / 0 | `2.79s` (`9.3%`) |
| `practice_m28` (×3) | `v4.4/4.5` | 5 | **5 / 0 / 0** | `0.062500` | 0 | **+1.00** | **+12.67** | 15/15 | 0 / 0 | `2.22s` (`7.4%`) |
| `practice` (×3) | `v4.4` | 8 | **7 / 1 / 0** | `0.070312` | 0 | 0.00 | **+39.00** | 24/24 | 0 / 0 | `3.48s` (`11.6%`) |
| `mock` (×3) | `v4.4` | 8 | **8 / 0 / 0** | `0.007812` | 0 | 0.00 | **+39.67** | 24/24 | 0 / 0 | `3.58s` (`11.9%`) |
| `holdout` `HO_A` *(mới)* | **`v4.5`** | 36 | **31 / 3 / 2** | `0.000001` | 0 | 0.00 | **+180.00** | 36/36 | 0 / 0 | `3.22s` (`10.7%`) |
| `holdout` `HO_B` *(mới)* | **`v4.5`** | 24 | **17 / 4 / 3** | `0.007197` | 0 | 0.00 | **+47.00** | 24/24 | 0 / 0 | `1.56s` (`3.5%`) |
| `holdout` `HO_S` *(mới)* | **`v4.5`** | 12 | 2 / 5 / 5 | `0.453125` | 0 | 0.00 | -14.00 | 12/12 | 0 / 0 | `5.10s` (`17.0%`) |
| **`holdout` tổng *(mới)*** | **`v4.5`** | **72** | **50 / 12 / 10** | **`0.000001`** | **0** | **0.00** | **+213.00** | **72/72** | **0 / 0** | **`5.10s` (`17.0%`)** |
| **`lowho` *(mới)*** | **`v4.5`** | **30** | **23 / 1 / 6** | **`0.000003`** | **0** | **0.00** | **+22.00** | **30/30** | **0 / 0** | **`1.33s` (`3.0%`)** |
| **TỔNG 102 ĐỀ MỚI** | **`v4.5`** | **102** | **73 W / 13 L / 16 T** | **`2.7 × 10⁻¹¹`** | **0** | **0.00** | **+235.00** | **102/102** | **0 / 0** | **`5.10s` (`17.0%`)** |
| **TỔNG 203 BẢN ĐỒ** | **`v4.4/4.5`** | **203** | **151 W / 25 L / 27 T** | **`3.7 × 10⁻²³`** | **0** | **+9.00** | **+662.33** | **245/245** | **0 / 0** | **`5.10s` (`17.0%`)** |

### Điểm Practice Match #28 (`Q1–Q5`)
- **1 lần chạy `seed 0`:** **`160 / 1596 / 2269`** (`Q1: 316/391 | Q2: 320/535 | Q3: 320/492 | Q4: 320/400 | Q5: 320/451`) — vượt #1 server HUIT 1 (`160/1595/2277`) **`+1 C2`** và vượt #2 IUH 4 (`160/1593/2347`) **`+3 C2`**, riêng `Q4` đạt trọn **`320/320`** ở 2/3 seed.
- **`best-3` (3 seed):** **`160 / 1596 / 2284`** (`Q1: 316/391 | Q2: 320/535 | Q3: 320/496 | Q4: 320/407 | Q5: 320/455`) — vượt HUIT 1 cả `+1 C2` lẫn `+7 C3`.

### Kiểm thử & Tính an toàn trận nhiều đội
- `pytest tests/test_cpp_planner.py tests/test_live.py tests/test_live_faults.py -q`: **21/21 passed**.
- Chế độ nhiều đội (`dev_tr` 46 đội): toàn bộ nhánh khử tắc & `load_rlegs` tự tắt khi `multi_team = true`; kiểm tra 24 đề mẫu hợp lệ `24/24`, `fallback = 0`, `dC2 = 0` (`C1 = C2 = 1.0000`).

## 4. Kết luận & Thăng hạng

`cpp_planner` v5.0 thắng `cpp_v4.5` với ý nghĩa thống kê áp đảo **`73 W / 13 L / 16 T` (`p = 2.7 × 10⁻¹¹`, `+235 C3`)** trên 102 bản đồ hoàn toàn chưa thấy (`holdout` + `lowho`), và **`151 W / 25 L / 27 T` (`p = 3.7 × 10⁻²³`, `+9 C2`, `+662.33 C3`)** trên tổng 203 bản đồ, hợp lệ `100%`, `fallback = 0`, `capped_days = 0`, ngày chậm nhất `5.10s` (`17.0%`). **Thăng hạng chính thức làm `CHAMPION` mới (`cpp_planner` v5.0).**

## 5. Tệp kết quả lưu trữ
- `experiments/E040_traffic_decongest_v5/results/dev__cpp_v52.json`
- `experiments/E040_traffic_decongest_v5/results/tight_dev__cpp_v52.json`
- `experiments/E040_traffic_decongest_v5/results/practice_m28__cpp_v52.json`
- `experiments/E040_traffic_decongest_v5/results/practice__cpp_v52.json`
- `experiments/E040_traffic_decongest_v5/results/mock__cpp_v52.json`
- `experiments/E040_traffic_decongest_v5/results/holdout__cpp_v50.json`
- `experiments/E040_traffic_decongest_v5/results/lowho__cpp_v50.json`
