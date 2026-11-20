# E037: Multi-Threaded C++17 RoutePlanner (`cpp_planner` v3.1)

Viết và commit file này **trước khi** chạy xác nhận trên holdout/lowho.

## 1. Giả thuyết

Thay thế vòng tìm kiếm Python đơn luồng của champion `E019` (`planner`, 200 vòng, 1 trạm/2 trạm cố định) bằng động cơ **C++17 đa luồng (`cpp_planner` v3.1)** chạy song song trên toàn bộ lõi CPU (8 luồng trên Apple M2), kết hợp:
- `MeetRoutes` hỗ trợ tối đa 2 lần hẹn tiếp nhiên liệu/xe/ngày và hẹn ngay tại ô xuất phát (`k = -1`);
- Tiếp nhiên liệu chủ động theo phân đoạn trên mọi ô không phải đường (dùng Reverse Dijkstra để tránh gai thời gian);
- `best_insertion` và `beam_build` nhận biết pass-through spots, đa thứ tự xe tuần tra;
- Tìm kiếm cục bộ đa xe (`2-opt` + inter-patrol `relocate` + `1-1 swap`) và đóng gói tập tuyến (`pack_route_pool`, 96 tuyến/xe, beam 600);
- Toán tử chuỗi đẩy `repair_missing_brands()` khi thiếu chuỗi;
- Đánh giá rollout 3 ngày chiết khấu Bellman (`C1/C2` cộng nguyên, `C3` chiết khấu $\gamma = 0.82^t$);
- Chọn xe tiếp nhiên liệu trung tâm nhất (`pick_mode="central"`).

## 2. Cơ chế

- **Tốc độ native (~500× so với Python):** cho phép mở rộng danh mục khởi đầu (16–22 start gồm `Meet`/`Depot`/`Mobile`/`Plain`, `lam_scale ∈ [0.0, 1.8]`, `kappa ∈ [0.0, 3.0]`), 4000 vòng R&R + beam 400 + đóng gói tập tuyến + rollout 3 ngày mà thời gian mỗi ngày vẫn thấp hơn `E019` (`≤ 30%` `daySeconds`).
- **Tác động lên C2 (loại theo ngày):** trên đề ngày ngắn, bình xăng nhỏ, 32 chuỗi = 32 spot (`practice_m28`, `tight_dev`, `tight_ho`) và tầng `B` ít xăng (`lowho`), tiếp nhiên liệu chủ động dọc tuyến + hẹn tại ô xuất phát + chuỗi đẩy `repair_missing_brands` loại bỏ tình trạng xe cạn xăng hàng loạt.
- **Tác động lên C3 (số phần):** nhận biết pass-through spots, `local_search` đa xe, `pack_route_pool` và `lam_scale = 0.0` tăng mật độ thu thập trên mọi tầng `A`, `B`, `C`, và `S`.

## 3. Dự đoán

- **Hợp lệ:** 100% trên mọi bộ đề (`dev`, `practice`, `mock`, `practice_m28`, `holdout`, `lowho`, `tight_dev`, `tight_ho`), `fallback_days = 0`, `capped_days = 0`.
- **Điểm số:**
  - `dev` (`DEV_A + DEV_B`, 48 đề): thắng áp đảo (`p < 0.001`), thắng ở mọi tầng `fuel_bin`, `cumulative/ceiling = 1.000`, `servings` tăng ≥ +2% ở A và ≥ +4% ở B0.
  - `holdout` (`HO_A + HO_B`, 60 đề) và `lowho` (30 đề): thắng áp đảo (`W > L`, `p < 0.001`), không thua tầng nào, `HO_S` không sụp.
  - `practice` (8 đề), `mock` (8 đề), `practice_m28` (5 đề): thắng 100% trước `E019`.
- **Thời gian:** ngày lâu nhất trên laptop ≤ 50% `daySeconds` (dự kiến ≤ 35%).

## 4. Tiêu chí

- **Chấp nhận:** hợp lệ 100% trên mọi bộ đề; `holdout` (`HO_A + HO_B`) và `lowho` thắng với `W > L` (`p ≤ 0.05`); không thua ở `distinct` trên bất kỳ đề nào; thời gian max/ngày ≤ 50% `daySeconds`.
- **Bác bỏ:** bất kỳ đề nào không hợp lệ; hoặc `W ≤ L` trên `holdout` / `lowho`; hoặc vượt ngưỡng thời gian 50% `daySeconds`.

## 5. Thiết lập

- Ứng viên: `cpp_planner` (mặc định v3.1: `iterations=4000, beam_width=400, rollout_iters=250, rollout_beam=100, rollout_days=3, budget=0.35, pick_mode="central"`).
- Đối chứng: `E019` (`experiments/E019_mobile_start/results/*__planner_e019_mstart.json`).
- Ngân sách thời gian: `budget=0.35` (`10.5s` cho ngày 30s, `15.75s` cho ngày 45s), chạy tuần tự 1 trận/lần (`threads=8`).
- Lệnh chạy xác nhận:

```bash
E=experiments/E037_cpp_planner/results
python3 scripts/run_lab.py bench --set holdout -s cpp_planner --label cpp_v31 --seeds 0 --out $E --reason "E037: xác nhận thăng hạng cpp_planner v3.1"
python3 scripts/run_lab.py compare experiments/E019_mobile_start/results/holdout__planner_e019_mstart.json $E/holdout__cpp_v31.json --prefix HO_A --prefix HO_B --by fuel_bin
python3 scripts/run_lab.py compare experiments/E019_mobile_start/results/holdout__planner_e019_mstart.json $E/holdout__cpp_v31.json --prefix HO_S
python3 scripts/run_lab.py bench --set lowho -s cpp_planner --label cpp_v31 --seeds 0 --out $E --reason "E037: xác nhận thăng hạng cpp_planner v3.1"
python3 scripts/run_lab.py compare experiments/E019_mobile_start/results/lowho__planner_e019_mstart.json $E/lowho__cpp_v31.json
```

## Sửa đổi

- (Chưa có)
