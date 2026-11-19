# E020: Nhiễu giao thông cố định trong benchmark (công cụ đo)

- **Loại: công cụ đo và đo lường**, không phải ứng viên thăng hạng. Không có "chấp nhận / bác bỏ" một solver.
- Viết ngày 2026-11-14, trước khi sinh bộ `dev_tr`. Các hằng số ở mục 3 đã khoá; mọi thay đổi ghi ở mục "Sửa đổi" và phải tăng `TRAFFIC_VERSION`.
- Phương án đầy đủ và phản hồi review: `TASK.md` (bản 2), `REVIEW.md` vòng 0.

## 1. Câu hỏi

Mọi bench hiện có tính tắc đường chỉ từ xe của mình, chia cho 1 đội. Trận thật chia cho số đội trong trận (46 ở Mock #14, [Q4](../../context/OPEN_QUESTIONS.md#q4)), nên xe mình gần như không gây tắc và tình trạng đường do bên ngoài quyết định. Thứ hạng giữa các solver có đổi không khi giao thông không do mình gây ra?

## 2. Mô hình

Đề có thể mang khối `data.traffic`: số đội `teams` (N) và bảng `ext[ngày][ô đường]`, tải nhiễu cùng đơn vị với tải đem so ngưỡng. Đầu ngày t (chỉ số từ 0), trên ô đường c:

```
load(t, c) = (own[t−1][c] + own[t−2][c]) / N + ext[t−1][c] + ext[t−2][c]
```

Ngày không tồn tại bằng 0: ngày 0 luôn thoáng, ngày 1 chỉ dùng ngày 0. `load < busy`: thông thoáng; `busy ≤ load < jammed`: đông đúc; còn lại: ùn tắc. Đề không có khối `traffic`: N = 1, không nhiễu, như cũ. N không lấy từ `players`.

Solver không nhận bảng `ext`; chỉ thấy tình trạng đường từng ngày trong `DayState`.

## 3. Sinh nhiễu (`src/lab/traffic.py`, `TRAFFIC_VERSION = 1`)

Seed: `random.Random("{base_map}:trf:v1")`, không chứa tên kịch bản. Thứ tự rút: `r`, số điểm nóng, các lần đặt điểm nóng, `U` theo ô tăng dần, rồi `osc` theo ngày và ô tăng dần.

```
shape[d][c] = daySteps[d] / mean(daySteps) × w[d][c] × osc[d][c]
w[d][c]     = (1 − r) × S[c] + r × ((1 − h) × U[c] + h × H[d][c])
ext[d][c]   = round(mức × shape[d][c], 3)
```

| Thành phần | Định nghĩa | Hằng số |
|---|---|---|
| `S` cấu trúc | Số đường ngắn nhất đi qua ô: ô xuất phát → mọi spot, mỗi spot → 3 spot gần nhất. Dijkstra theo số bước khi đường thoáng (đồng bằng 2, đường 1, núi 3, tính theo ô rời đi); hoà giữ đường tìm thấy trước. Chuẩn hoá trung bình 1 trên các ô đường | `nearest_spots = 3` |
| `U` nhiễu đều | lognormal(0, σ) mỗi ô đường, cố định cả trận, chuẩn hoá trung bình 1 | `σ = 0,75` |
| `H` điểm nóng | k điểm nóng mỗi map, k rút đều từ {0, 1, 2, 3}. Mỗi lần đặt: tâm là ô đường ngẫu nhiên, bán kính 2 hoặc 3, tồn tại 2–4 ngày rồi rút lại. `H[d][c]` = số điểm nóng phủ c ngày d, chuẩn hoá trung bình 1 trên (ngày, ô đường) | `h = 0,5`; `h = 0` nếu k = 0 |
| `osc` dao động ngày | lognormal(0, σ) mỗi (ngày, ô) | `σ = 0,35` |
| `r` tỉ lệ ngẫu nhiên | đều trên [0,3; 0,7], mỗi map một giá trị | — |
| `teams` | N | 46 |

## 4. Mức nhiễu

- `R`: nửa trên các ô đường theo trung bình ngày của `w`; hoà thì ô chỉ số nhỏ đứng trước.
- **Tỉ lệ đông** của một map: tỉ lệ cặp (t = 1 … D−1, c ∈ R) có `ext[t−1][c] + ext[t−2][c] ≥ busyThreshold`, tính trên bảng đã lưu, gồm cả ùn tắc, không dùng tải của solver.
- `mức` tìm bằng chia đôi cho từng map: nhỏ nhất đạt tỉ lệ đông mục tiêu. Sai số cho phép ±2 điểm phần trăm trên từng map.

| Kịch bản | N | Tỉ lệ đông mục tiêu |
|---|---|---|
| `quiet` | 46 | không có nhiễu ngoài |
| `light` | 46 | 10% |
| `mid` | 46 | 30% |
| `heavy` | 46 | 60% |

Ba mức của một map dùng chung `shape`, chỉ khác `mức`. Metadata mỗi đề ghi tỉ lệ đông và ùn tắc trên R và trên toàn bộ ô đường, `r`, số điểm nóng, `mức`.

## 5. Bộ đề

`dev_tr`: 48 map `DEV_A*`, `DEV_B*` × 4 kịch bản = 192 đề (`DEVTR_A01_quiet` …). Bộ `dev` và mọi bộ khác không đổi. Kịch bản "tự tắc" (N = 1) là bộ `dev`.

## 6. Tiêu chí nghiệm thu công cụ

1. `pytest -v` qua hết.
2. `greedy_sf` trên `dev` trùng `valid / distinct / cumulative / servings` với kết quả đã lưu (E003c), không so thời gian.
3. Fingerprint `dev` không đổi (`2d82b50941c62751`).
4. Sinh lại `dev_tr` cho file trùng byte.
5. Mọi map đạt tỉ lệ đông mục tiêu trong ±2 điểm phần trăm.
6. `greedy_sf` hợp lệ 100% trên `dev_tr`.

Solver thua, chậm hoặc rơi về kế hoạch dự phòng dưới nhiễu là số liệu cần báo cáo. Không chỉnh nhiễu để solver nào thắng.

## 7. Phép đo

```bash
E=experiments/E020_ext_traffic/results
python scripts/gen_instances.py                       # sinh dev_tr nếu chưa có
python scripts/run_lab.py bench --set dev_tr -s greedy --param refuel_policy='"need"' --param path_metric='"steps_fuel"' --label greedy_sf --out $E
python scripts/run_lab.py bench --set dev_tr -s planner <tham số E013> --seeds 0,1,2 --label planner_rr200_depot_guard_lam_beam --out $E
python scripts/run_lab.py bench --set dev_tr -s planner <tham số E019> --seeds 0,1,2 --label planner_e019_mstart --out $E
python scripts/run_lab.py compare $E/dev_tr__planner_rr200_depot_guard_lam_beam.json $E/dev_tr__planner_e019_mstart.json --by scenario
```

- Báo W/L/T, tiêu chí quyết định, chênh số phần trung bình, số ngày dự phòng, thời gian: riêng từng kịch bản và từng mức A, B. Không gộp 192 đề thành một sign test: chúng là 48 map, không phải 192 mẫu độc lập.
- Ba seed là ba lần chạy solver trên cùng một bảng nhiễu.
- E019 so với E013 là hai gói thuật toán; không quy khác biệt cho riêng rollout hay phụ phí đường.
- Chạy thử trước (pilot): [pilot.py](pilot.py), 12 map × 4 kịch bản, seed 0.

## Sửa đổi

- 2026-11-14: bảng `ext` lưu dạng dày đặc (`cells` + một hàng giá trị mỗi ngày) thay cho từ điển mỗi ngày như TASK.md mục 1, để file nhỏ hơn (192 đề, 3,3 MB). Nội dung không đổi.
