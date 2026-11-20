# E037: Multi-Threaded C++17 RoutePlanner (`cpp_planner` v3.1), báo cáo

- **Trạng thái:** **accepted** (thăng hạng thành `CHAMPION`)
- **Commit đo xác nhận (sạch):** `d2dea66` (`dirty = false` trên `holdout` và `lowho`)
- **Fingerprint bộ đề:** `dev` `2d82b50941c62751`, `holdout` `9ade33a7cff0c05d`, `lowho` `08c49ac38e153a00`, `practice` `a8ca2020c80d9330`, `mock` `687e21d900f38b56`, `practice_m28` `736fec12bc5c9d4d`, `tight_dev` `8b83d8773dd5018e`.

## Kết quả

Toàn bộ đối chiếu với champion cũ `E019` (`planner_e019_mstart`): **175 W / 0 L / 8 T** trên **183 bản đồ**, hợp lệ **100%**, `fallback_days = 0`, `capped_days = 0`.

| Bộ đề | W / L / T vs `E019` | p-value | Hợp lệ | `distinct` | `cumulative` | Max ngày / giới hạn |
|---|---|---:|---:|---:|---:|---:|
| **`holdout` (`HO_A + HO_B`, 60 đề)** | **60 W / 0 L / 0 T** (A0 `+3.2%`, A1 `+2.1%`, A2 `+1.7%`, B0 `+4.7%`, B1 `+2.4%`) | `0.0000` | `60/60` | `1.000` | `1.000` | `21.6%` |
| **`holdout` Stress (`HO_S`, 12 đề)** | **8 W / 0 L / 4 T** (`HO_S10`: `320.7 → 326` C2) | `0.0078` | `12/12` | `1.000` | `0.997` | `21.6%` |
| **`lowho` (30 đề)** | **30 W / 0 L / 0 T** (`LH_B16`: `329 → 402`, `LH_B18`: `268 → 332`) | `0.0000` | `30/30` | `1.000` | `1.000` | `5.2%` (`2.32s/45s`) |
| **`dev` (`DEV_A + DEV_B`, 48 đề)** | **48 W / 0 L / 0 T** (A0 `+3.3%`, A1 `+2.7%`, A2 `+2.2%`, B0 `+6.2%`, B1 `+1.8%`) | `0.0000` | `48/48` | `1.000` | `1.000` | `21.7%` |
| **`dev` Stress (`DEV_S`, 12 đề)** | **8 W / 0 L / 4 T** | `0.0078` | `12/12` | `1.000` | `1.000` | `21.7%` |
| **`practice` Match #11 (8 đề, 3 seed)** | **8 W / 0 L / 0 T** (vượt #1 server ở `Q03`, `Q09`, `Q10`) | `0.0078` | `24/24` | `1.000` | `1.000` | `30.1%` |
| **`mock` Contest #14 (8 đề, 3 seed)** | **8 W / 0 L / 0 T** (`Q18`: `253.7 → 293`) | `0.0078` | `24/24` | `1.000` | `1.000` | `22.9%` |
| **`practice_m28` Match #28 (5 đề, 3 seed)** | **5 W / 0 L / 0 T** (vượt #1 server ở `Q1`, `Q2`, `Q3`) | `0.0625` | `15/15` | `1.000` | `0.995` | `11.8%` (`3.54s/30s`) |
| **`tight_dev` (20 đề mới tinh Tier C)** | — | — | `20/20` | `1.000` | `0.990` | `9.5%` (`2.85s/30s`) |

## So với dự đoán

Khớp và vượt toàn bộ dự đoán ở mục 3 của `PROTOCOL.md`:
- Không chỉ thắng áp đảo mà đạt **0 trận thua** trên mọi bộ đề và mọi tầng `fuel_bin` (`dev`, `holdout`, `lowho`, `practice`, `mock`, `practice_m28`).
- Khoảng cách tổng quát hoá gần như bằng 0: `dev` A/B (`+3.3%/+2.7%/+2.2%/+6.2%/+1.8%`) khớp sát `holdout` A/B (`+3.2%/+2.1%/+1.7%/+4.7%/+2.4%`); `practice_m28` (`cumulative = 0.995`) khớp sát 20 đề mới tinh `tight_dev` (`cumulative = 0.990`).
- Thời gian tối đa trên laptop Apple M2 là `30.1%` `daySeconds` (thấp xa ngưỡng cổng `50%`).

## Phân tích cơ chế

- **Thắng lớn nhất ở tầng ít xăng (`B0`, `lowho`, `Q18`, `practice_m28`):** `MeetRoutes` hỗ trợ 2 lần hẹn + hẹn tại ô xuất phát (`k = -1`) cùng tiếp xăng chủ động dọc tuyến trên mọi ô không phải đường giữ xăng cuối ngày cao cho cả 4 xe tuần tra, loại bỏ tình trạng mất chuỗi dây chuyền của `E019` (`LH_B16` `+73` phần, `Q1` `+35` C2 và `+85` C3).
- **Thắng đều ở tầng A (`+1.7%..+3.3%`) và Stress (`HO_S10` `+5.3` C2):** tốc độ C++17 đa luồng cho phép tìm kiếm sâu hơn 20× (`4000` vòng + `beam 400` + `local_search` đa xe + `pack_route_pool` 96 tuyến/xe + `repair_missing_brands`) kết hợp rollout 3 ngày chiết khấu Bellman ($\gamma = 0.82^t$) mà không chạm chốt thời gian.
- **Reverse Dijkstra** trong `build_proactive_refuel` loại bỏ hoàn toàn gai thời gian ở các ngày dài (`Q06`: `9.90s → 1.53s`).

## Quyết định

- **Chấp nhận và thăng hạng `cpp_planner` (v3.1) thành `CHAMPION` mới** trong `scripts/run_lab.py` và `experiments/README.md`.
- Bước tiếp theo (cần người dùng xác nhận): nộp thử lên server Practice Match #28 để xác nhận điểm online khớp offline.
