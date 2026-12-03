# E045: Xác nhận cuối trước ngày thi trên bộ `final` niêm phong (seed 9001)

Viết và commit file này **trước khi** mở bộ `final` (fingerprint `d001955ba50d99c0`). Sau đó không sửa các mục 1–5; mọi thay đổi ghi ở mục "Sửa đổi".

**Loại: kiểm chứng niêm phong cuối (one-shot final verification).** Không chỉnh sửa thuật toán hay tham số theo kết quả của bộ này.

## 1. Giả thuyết

Champion hiện tại **`cpp_planner` v5.0** (`CHAMPION = ("cpp_planner", {})`, thăng hạng ở `E040`, kèm vá nhận diện `multi_team` ở `select_agent_types`/rejoin) tổng quát hóa sạch sang **72 bản đồ hoàn toàn chưa từng mở** của bộ `final` (`FN_A01–36`, `FN_B01–24`, `FN_S01–12`), vượt trội tuyệt đối cả:
1. Champion Python trước đó (`planner_e019_mstart`, `E019`), và
2. Solver dự phòng (`greedy_sf`, `SAFE` trong `LiveMatch`),

với `100%` hợp lệ, `fallback_days = 0`, `capped_days = 0`, không tụt `C1`/`C2` so với `dev` và `holdout`.

## 2. Cơ chế

Bộ `final` sinh từ cùng generator v3 bằng seed `9001` hoàn toàn tách biệt với `dev` và `holdout` (`5001`), chưa từng bị bất kỳ quyết định thiết kế nào nhìn thấy. Nếu `cpp_planner` v5.0 không bị overfit vào `dev`/`holdout`, khoảng cách thắng (`W/L`, `C1`, `C2/ceiling`, `C3/tight_bound`) trên `final` phải tương đương với `holdout` (`E037`/`E040`).

## 3. Dự đoán

- **Hợp lệ & an toàn:** `72/72` hợp lệ, `fallback_days = 0`, `capped_days = 0`.
- **`C1` (distinct/brands):** `1.000` trên cả `FN_A`, `FN_B`, `FN_S`.
- **`C2` (cumulative/ceiling):** `1.000` trên `FN_A` và `FN_B`, `≥ 0.990` trên `FN_S` (tương đương `holdout` `0.996`).
- **So với `planner_e019_mstart`:** thắng áp đảo trên `FN_A + FN_B` (`p < 1e-10`, kỳ vọng ≥ `58W/2L` tương đương `E037` `60W/0L` trên `HO_A+HO_B`) và thắng hoặc hòa trên `FN_S`.
- **So với `greedy_sf`:** thắng tuyệt đối `72W/0L`.

## 4. Tiêu chí xác nhận

- **Đạt (khóa champion cho ngày thi):**
  - Hợp lệ `72/72` (`100%`), `fallback_days = 0`, `capped_days = 0`.
  - `cpp_v50` thắng `planner_e019_mstart` với sign test `p ≤ 0.01` trên `FN_A + FN_B`, không thua tầng nhiên liệu nào, và không sụp `C1`/`C2` trên `FN_S`.
  - Không xuất hiện bất thường mới về tính hợp lệ hoặc độ lệch tổng quát hóa lớn so với `holdout`.
- **Cờ đỏ (cần điều tra trước ngày thi):** bất kỳ ngày nào không hợp lệ, `fallback_days > 0`, `capped_days > 0`, hoặc mất `C1` trên `FN_A`/`FN_B`.

## 5. Thiết lập

- Bộ đề: `final` (`72` đề: `36 FN_A`, `24 FN_B`, `12 FN_S`, fingerprint `d001955ba50d99c0`), chạy nguyên bộ không lọc `-q`, trên commit sạch (`dirty = false`).
- Chạy trên Modal (`MODAL_PROFILE=hzkhalid02`, `--modal`, mỗi đề 1 container; `cpp_planner` container 4 nhân / 8 luồng như `E044`) cho `cpp_v50` và `planner_e019_mstart`, và chạy local cho `greedy_sf`.
  - *Lưu ý:* Thời gian chạy trên Modal là CPU x86 của Modal (không thay cổng thời gian trên laptop thi; cổng thời gian trên laptop đã được đo trực tiếp ở `E040` `max_day = 5.10s / 17.0%`).
- Lệnh chạy:

```bash
E=experiments/E045_final_verification/results
python3 scripts/run_lab.py bench --set final -s greedy --label greedy_sf \
  --param 'refuel_policy="need"' --param 'path_metric="steps_fuel"' \
  --out $E --reason "E045: kiem chung cuoi truoc ngay thi (SAFE baseline)"

MODAL_PROFILE=hzkhalid02 python3 scripts/run_lab.py bench --set final --modal \
  -s planner --label planner_e019_mstart --seeds 0 \
  --param iterations=200 --param depot=true --param rescue=true --param guard=true \
  --param depot_lam=true --param beam=200 --param 'starts="0:0,0.5:0,0:1,0:0m"' \
  --param rollout=40 --param admit=1.25 --param mobile_gate=1.3 --param complete=8 \
  --out $E --reason "E045: kiem chung cuoi truoc ngay thi (champion Python E019)"

MODAL_PROFILE=hzkhalid02 python3 scripts/run_lab.py bench --set final --modal \
  -s cpp_planner --label cpp_v50 --seeds 0 \
  --out $E --reason "E045: kiem chung cuoi truoc ngay thi (champion cpp_planner v5.0)"

python3 scripts/run_lab.py compare $E/final__planner_e019_mstart.json $E/final__cpp_v50.json --prefix FN_A --prefix FN_B --by fuel_bin
python3 scripts/run_lab.py compare $E/final__planner_e019_mstart.json $E/final__cpp_v50.json --prefix FN_S
python3 scripts/run_lab.py compare $E/final__greedy_sf.json $E/final__cpp_v50.json
```

## Sửa đổi
