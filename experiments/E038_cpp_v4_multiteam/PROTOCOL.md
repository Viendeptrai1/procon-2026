# E038: `cpp_planner` v4 + Multi-Team Traffic Mode (`traffic_mode="auto"`)

Viết và commit file này **trước khi** chạy đánh giá thăng hạng trên `dev` và `holdout`.

## 1. Giả thuyết

Nâng cấp champion `E037` (`cpp_planner` v3.1) bằng 4 cải tiến tổng quát trong [hex_engine.cpp](../../src/solvers/cpp_core/hex_engine.cpp) và [cpp_planner.py](../../src/solvers/cpp_planner.py):
1. **`detour_polish` cấp ô hex (C++):** xây bảng Dijkstra thuận+ngược theo bước từ mọi spot (`~2ms/ngày`) để chèn đường vòng ngắn hoặc tận dụng thời gian chờ cuối ngày hút thêm spot mà không phá lịch tiếp xăng, sau đó đưa ứng viên đã mài vào rollout 3 ngày thẩm định.
2. **Phạt đường theo tải tích lũy `prev_road_stays` (`kappa_load`):** ở chế độ 1 đội (`!multi_team`), tránh đẩy các ô đường gần ngưỡng `busy_th`/`jam_th` sang ùn tắc ở ngày hôm sau.
3. **Định vị spot cô lập cuối ngày (`end_targets`):** tự động tính 2 spot cô lập nhất từ hình học bản đồ khi ngày kế tiếp ngắn/gắt, thêm 2 nhánh song song để rollout 3 ngày tự chọn giữ nếu cải thiện `(C1, C2, disc_C3)`.
4. **Chế độ giao thông nhiều đội (`traffic_mode="auto"`):** khi thi thật (`not is_practice and players > 1`), rollout dùng mô hình giao thông ngoại sinh (`next_traffic = ds.traffic`) thay vì tự giả lập tắc 1 đội, và dồn luồng vào các cấu hình tối đa hóa sản lượng thay cho tránh tự tắc.

## 2. Cơ chế

- `detour_polish` + danh mục `(kappa, lam_scale)` đa dạng hơn khai thác phần bước dư ở mức ô hex mà đồ thị spot-to-spot cố định `lam` bỏ sót → tăng `servings` trên mọi tầng `A/B/C/S`.
- `kappa_load` + `end_targets` bảo vệ `cumulative` (`C2`) trên bản đồ ngày ngắn, ngưỡng tắc thấp (`practice_m28`, `tight_dev`, `tight_ho`).
- `traffic_mode="multi"` loại bỏ sai lệch mô hình tự tắc ở trận nhiều đội (`dev_tr`, Mock Contest, Chung kết 08–11/12): trên 24 trận thăm dò `dev_tr` (`46` đội), `multi` thắng `self` **`19 W / 3 L / 2 T`** (`p = 0.00086`, `+56 C3`, nhanh hơn `4.18s → 3.21s`).

## 3. Dự đoán

- **Hợp lệ:** 100% trên mọi bộ đề (`dev`, `practice`, `mock`, `practice_m28`, `tight_dev`, `dev_tr`, `holdout`, `lowho`, `tight_ho`), `fallback_days = 0`.
- **Điểm số so với `E037` (`cpp_v31`):**
  - `dev` (`DEV_A + DEV_B`, 48 đề): `W > L` (`p ≤ 0.05`), không thua đa số ở tầng nào, `C1/C2` giữ `1.000 / 1.000`.
  - `practice` + `mock` + `practice_m28` (21 đề chính thức): `W > L` (`15W/4L/2T`, `+1 C2, +45 C3` ở seed 0).
  - `dev_tr` (nhiều đội): `multi` thắng áp đảo `self` (`p < 0.01`).
- **Thời gian trên máy sạch (không tải nền):** max ngày ≤ 30% `daySeconds` (thấp xa cổng `50%`).

## 4. Tiêu chí

- **Chấp nhận:** hợp lệ 100%; trên `dev` (`DEV_A + DEV_B`) và `holdout` (`HO_A + HO_B`) đều `W > L` so với `cpp_v31` (hoặc thắng mạnh ở `dev_tr` + `tight_ho` mà không tụt trên `holdout` A/B); `maxd ≤ 50% daySeconds`; diễn tập `LiveMatch + FakeServer` qua 100%.
- **Bác bỏ:** bất kỳ đề nào không hợp lệ; hoặc thua ở `distinct`/`cumulative` trên `holdout` A+B; hoặc vượt 50% `daySeconds`.

## 5. Thiết lập

- Ứng viên: `cpp_planner` v4 (`traffic_mode="auto"`, mặc định v4).
- Đối chứng: `E037` (`experiments/E037_cpp_planner/results/*__cpp_v31.json`).
- Lệnh chạy:

```bash
E=experiments/E038_cpp_v4_multiteam/results
python3 scripts/run_lab.py bench --set dev -s cpp_planner --label cpp_v4 --seeds 0 --out $E
python3 scripts/run_lab.py compare experiments/E037_cpp_planner/results/dev__cpp_v31.json $E/dev__cpp_v4.json --prefix DEV_A --prefix DEV_B --by fuel_bin
python3 scripts/run_lab.py compare experiments/E037_cpp_planner/results/dev__cpp_v31.json $E/dev__cpp_v4.json --prefix DEV_S
```

## Sửa đổi

- **2026-11-21 (trước khi mở `holdout`, sửa 2 lỗi kỹ thuật phát hiện trên `mock` offline & `dev_tr` + bổ sung 2 cải tiến trong `v4.1`):**
  1. Đổi `traffic_mode="auto"` sang **tự hiệu chuẩn từ quan sát thực tế** (`day_state.others` ở Ngày 0 và so sánh `obs != pred_self` từ Ngày 1) để tránh lệch vật lý trên `mock` offline (`teams=1`) đồng thời tự kích hoạt `multi=True` trên cả `dev_tr` lẫn trận thi thật.
  2. Thêm **định vị trước xe tiếp xăng cuối ngày thuần ô không phải đường** trong `build_proactive_refuel` (0 nhiên liệu, 0 tải đường), thêm `MEET(0.0, 0.0)` vào `rollout_future` (nâng `rollout_iters/beam = 320/120`), và mở rộng `detour_polish` (`max_passes=5`, `K<=96`, `pad>=1`, `d1<=18`).
  - Thăm dò nhanh (`diag_v41.py`): `DEV-12` thắng `v4.0` **`9W/2L/1T (+20)`** (`maxd=2.93s`), `mock` seed 0 thắng `v31` **`5W/2L/1T (+27)`** (`det_multi=False` 8/8), `dev_tr` 8 trận thắng `self` **`7W/1L/0T (+13)`** (`det_multi=True` 8/8).
- **2026-11-21 (ablation 2×2 trên 15 đề trước khi mở `holdout` → chốt bản sạch `v4.2`):**
  - Ablation tách riêng `PREPOS` và `MEET(0,0)` trong rollout cho thấy cả hai đều làm giảm tổng `C3` (`9481` vs `9503`) do `lam=0` gây tham lam trong rollout và `PREPOS` ép dịch xe tiếp xăng không qua rollout thẩm định.
  - Gọt bỏ cả 2 phần gây nhiễu, giữ nguyên các cải tiến đã chứng minh hiệu quả (`detour_polish` 5 pass, `kappa_load`, `end_targets`, `rollout 320/120`, và `traffic_mode="auto"` tự hiệu chuẩn); kiểm tra tăng sâu `8k/500` cũng đã bão hòa (`8W/7L`, `-15 C3`) nên giữ `4000/400` làm bản sạch **`cpp_v42`** cho `E038`.
- **2026-11-26 (phát hiện điểm mù bảo toàn `C2` trên map gắt → bổ sung `spread_mode` thành **`cpp_v4.3`** trước khi mở `holdout`):**
  - Mổ xẻ bản đồ gắt (`Q1`, `tight_dev`) phát hiện mọi nhánh Phase 1 trước đây đều nhồi `phase 2` (`C3` dư) ngay cả trước ngày cực ngắn (`S=64..66`, `busy_th=1`), kéo xe về giữa bản đồ và làm rớt `C2` ngày sau.
  - Bổ sung 4 nhánh **`spread_mode` (dừng sau khi đủ thương hiệu + phân tán Voronoi / K-center + `optimize_endpoints`)** chỉ kích hoạt ở vùng gắt `C2` (`n_brands/n_spots >= 0.75` trước ngày ngắn `<= 105`, hoặc `next_S <= 72`) và chỉ bổ sung tối đa 2 slot phụ vào Phase 2b rollout 3 ngày khi `C2` ngày mai thực sự bị hụt (không đẩy ứng viên thường ra khỏi top-8).
  - Kiểm định nhanh: `Q1` nhảy từ `314` lên **`316 / 315 / 315`** (trung bình `313.3 → 315.3`, `+2.0 C2`), `Q4` tăng `318 → 319`, `Q2/Q3/Q5` giữ nguyên `530/492/445` (tổng 1 lượt chạy live seed 0 trên Match #28 đạt **`160/1595/2254`**), và trên 20 đề chưa thấy `tight_dev` tăng **`+5 C2`** (`10W/6L/4T`).
- **2026-11-26 (bổ sung 1 nhánh `spread_mode=3` giữ cao `C3` + phân tán Voronoi cuối ngày → chốt **`cpp_v4.4`** trước chạy bộ chính thức `E038`):**
  - Thử nghiệm A/B `spread_v2` trên 31 đề (`practice_m28` 5 + `tight_dev` 20 + `DEV_A` 6) thắng `v4.2` **`12 W / 3 L / 16 T` (`p = 0.035`)**, tổng **`+8 C2` (0 trận tụt `C2` ở mọi bộ)**, cụ thể `tight_dev` **`8W/2L/10T (+7 C2)`** và `DEV_A` **`3W/0L/3T (+10 C3)`**. Chốt bản sạch **`cpp_v4.4`** cho toàn bộ đánh giá `E038` + `holdout`.
