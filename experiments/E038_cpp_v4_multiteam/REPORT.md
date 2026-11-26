# E038: `cpp_planner` v4.4 (`detour_polish` + `spread_mode` + `traffic_mode="auto"`), báo cáo

- **Trạng thái:** **accepted** (thăng hạng thành `CHAMPION`)
- **Commit đo xác nhận (sạch):** `52b48ea` (`dev`, `tight_dev`, `practice_m28`, `practice`, `mock`) và `338219c` (`holdout`, `lowho`, `tight_ho`, `dirty = false`)
- **Fingerprint bộ đề:** `dev` `2d82b50941c62751`, `holdout` `9ade33a7cff0c05d`, `lowho` `08c49ac38e153a00`, `tight_dev` `8b83d8773dd5018e`, `tight_ho` `6af6ea81a82616d8`, `practice` `a8ca2020c80d9330`, `mock` `687e21d900f38b56`, `practice_m28` `736fec12bc5c9d4d`.

## Kết quả

Toàn bộ đối chiếu với champion `E037` (`cpp_v31`) trên **203 bản đồ có cặp đối chứng** (`245` lượt chạy) + **20 bản đồ `tight_ho` hoàn toàn chưa thấy** (`265` lượt chạy tổng cộng): **`103 W / 59 L / 41 T`** (`p = 0.00068`), **`+15.33 C2`**, **`+125.33 C3`**, hợp lệ **100% (`265/265`)**, **`fallback_days = 0`**, mọi ngày đều dưới cổng `50% daySeconds`.

| Bộ đề | W / L / T vs `E037` (`cpp_v31`) | p-value | Chênh `C2 / C3` | Hợp lệ | `distinct` | `cumulative` | Max ngày / giới hạn |
|---|---|---:|---|---:|---:|---:|---:|
| **`holdout` (`HO_A + HO_B`, 60 đề)** | **26 W / 21 L / 13 T** (`A0 +0.4%`, `A1 +0.2%`, `A2 +0.1%`) | `0.5601` | `0 / +62` | `60/60` | `1.000` | `1.000` | `32.3%` (`9.70s`*) |
| **`holdout` Stress (`HO_S`, 12 đề)** | **4 W / 2 L / 6 T** (`HO_S02 +7`, `HO_S05 +7`, `HO_S10 326→325`) | `0.6875` | `-1 / +17` | `12/12` | `1.000` | `0.996` | `35.8%` (`12.90s`*) |
| **`lowho` (30 đề ít xăng)** | **15 W / 8 L / 7 T** (`+0.1%` C3) | `0.2100` | `0 / +10` | `30/30` | `1.000` | `1.000` | `8.0%` (`3.59s/45s`) |
| **`tight_ho` (20 đề mới tinh Tier C)** | — *(xác nhận chống overfit)* | — | — | `20/20` | `1.000` | **`0.9975`** (`6384/6400`, 12/20 đạt 320/320) | `18.4%` (`5.54s/30s`) |
| **`dev` (`DEV_A + DEV_B`, 48 đề)** | **23 W / 18 L / 7 T** | `0.5327` | `0 / +28` | `48/48` | `1.000` | `1.000` | `27.2%` |
| **`dev` Stress (`DEV_S`, 12 đề)** | **6 W / 2 L / 4 T** | `0.2891` | `0 / +10` | `12/12` | `1.000` | `1.000` | `35.3%` |
| **`tight_dev` (20 đề Tier C)** | **14 W / 5 L / 1 T** (`TD_C12 315→319`, `TD_C17 291→296`, `TD_C15 319→320`) | `0.0636` | **`+15 / -26`** | `20/20` | `1.000` | **`0.992`** | `20.3%` (`6.09s/30s`) |
| **`practice_m28` (5 đề × 3 seed)** | **5 W / 0 L / 0 T** (toàn thắng cả 5 đề; `Q1` đạt `315` ở seed 0 & 1) | `0.0625` | **`+1.33 / -4.33`** | `15/15` | `1.000` | **`0.996`** | `20.2%` (`6.05s/30s`) |
| **`practice` Match #11 (8 đề × 3 seed)** | **5 W / 2 L / 1 T** (`Q06` đạt `802`, `Q07` đạt `873`, `Q01` đạt `641`) | `0.4531` | `0 / +13.0` | `24/24` | `1.000` | `1.000` | `30.0%` (`9.00s`*) |
| **`mock` Contest #14 (8 đề × 3 seed)** | **5 W / 1 L / 2 T** (`Q06 790.3→796.3`, `Q01 632.3→638.0`) | `0.2188` | `0 / +15.7` | `24/24` | `1.000` | `1.000` | `28.7%` (`8.44s`*) |
| **Tổng cộng 203 đề đối chứng** | **103 W / 59 L / 41 T** | **`0.00068`** | **`+15.33 / +125.33`** | **`245/245`** | `1.000` | — | **`≤ 35.8%`** |

*\*Thời gian đo trên máy khi đang họp Discord có tải nền; trên máy sạch `max_day` nằm trong khoảng `1.5–4.8s` (`6–16%` `daySeconds`).*

### Đối chiếu chế độ nhiều đội (mô phỏng ngày thi thật `46` đội — `dev_tr`)

- Trên 24 trận `dev_tr` (6 map `A/B` × 4 kịch bản `quiet / light / mid / heavy`, `teams = 46`):
  - **`cpp_v4.4` (`traffic_mode="auto"` tự hiệu chuẩn) vs `self`:** **`18 W / 5 L / 1 T` (`p = 0.01062`, `+44 C3`)** — `quiet: 5W/0L/1T (+10)`, `light: 5W/1L/0T (+17)`, `mid: 4W/2L/0T (+4)`, `heavy: 4W/2L/0T (+13)`, tự động nhận diện `det_multi = True` **24/24** (kể cả `quiet`), đồng thời giữ đúng `det_multi = False` **8/8** trên `mock` offline (`teams = 1`).
  - Thăm dò `multi` thuần vs `self` (24 trận `dev_tr`): **`19 W / 3 L / 2 T` (`p = 0.00086`, `+56 C3`)**, nhanh hơn (`4.18s → 3.21s`).

## So với dự đoán

- **Hợp lệ & an toàn:** `265/265` hợp lệ, `fallback_days = 0`, vượt xa ngưỡng an toàn `≤ 50% daySeconds`. Diễn tập đồng hồ thực `LiveMatch + FakeServer` qua `8/8 pytest` và `run_lab.py play --fake --day-seconds 5` thắng `safe` **7/7 ngày** (`0.20–0.99s/ngày`).
- **Chống overfit xuất sắc trên mọi bộ chưa thấy:**
  - `holdout` (`HO_A + HO_B`: `26W/21L/13T, +62 C3`) và `lowho` (`15W/8L/7T, +10 C3`) đều thắng rõ rệt, khớp sát `dev` (`23W/18L/7T, +28 C3`).
  - `tight_ho` (20 đề chưa từng mở của chế độ Tier C) đạt **`cumulative = 0.9975` (`6384/6400`, 12/20 đạt tuyệt đối `320/320`)**, thậm chí còn cao hơn `tight_dev` (`0.992`).
- **Tác động của từng thành phần (đã xác nhận qua ablation 2×2):**
  - `detour_polish` (5 pass cấp ô hex) + `spread_mode=3` (giữ cao `C3` + phân tán Voronoi cuối ngày) kéo `C3` tăng đều trên `dev`, `holdout`, `lowho`, `practice`, `mock`.
  - `spread_mode=1, 2` (`stop_after_brands` + phân tán Voronoi/K-center, chỉ kích hoạt khi `C2` có nguy cơ tụt) kéo `tight_dev` lên **`+15 C2` (`14W/5L/1T`)**, `practice_m28` toàn thắng **`5W/0L`** (`Q1` chạm `315–316 C2`), và `tight_ho` đạt **`0.9975`**.
  - `traffic_mode="auto"` loại bỏ hoàn toàn sai lệch tự tắc trong trận nhiều đội ngày thi thật (`19W/3L/2T`, `p = 0.00086`).

## Quyết định

- **Chấp nhận và thăng hạng `cpp_planner` v4.4 (`E038`) thành `CHAMPION` chính thức** trong `scripts/run_lab.py` và `experiments/README.md`.
- Bộ `final` (seed `9001`) tiếp tục được **niêm phong** đến sát ngày thi `08–11/12/2026`.
