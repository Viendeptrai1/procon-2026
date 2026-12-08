# E061: chỉ bật `adaptive_depth` trên bản đồ 32×32: **bác bỏ** (trượt cổng "không gây hại")

Chạy trên MacBook Pro M5 (máy thi) đêm 08–09/12/2026. PROTOCOL commit `6da2df6`; cổng "không gây hại" commit `5a001e5` trước khi có kết quả cổng chính.

## Kết luận

**Giữ champion `cpp_planner` v5.2.1.** Ứng viên qua cổng chính (56 cặp, p = 0,046) nhưng trượt điều kiện NH-3 của khối `nhweak`: trước đội đối thủ yếu, trên V1_easy nó thua 9 trận, chỉ thắng 1. Theo PROTOCOL, trượt bất kỳ điều nào thì giữ v5.2.1 và không chạy thêm map để gỡ.

Code `adaptive_depth_min_cells` (commit `456322c`) được giữ lại, mặc định 0, không ảnh hưởng cấu hình nào. `CHAMPION` không đổi.

## Cổng chính (mục 4): ACCEPT

Bản đồ mới, đối thủ mặc định (4 v5.0, 2 E019, 3 greedy_sf; ở bảng 4 đội có 1 mỗi loại). Chi tiết: [results/GATE.txt](results/GATE.txt).

| Profile | Cặp | Thắng / Thua / Hòa | ΔC3 | #1: v521 → deep | Hạng TB |
|---|---|---|---|---|---|
| V1_easy (32×32, 7 xe, 4 đội) | 16 | 8 / 5 / 3 | +5 | 11 → 15 | 1,31 → 1,06 |
| V1_vhard (32×32, 5 xe, 8 đội) | 16 | 10 / 5 / 1 | +36 | 7 → 9 | 2,06 → 1,88 |
| V3_hard (32×32, 7 xe, 10 đội) | 24 | 14 / 9 / 1 | +4 | 12 → 16 | 1,79 → 1,79 |
| **Tổng** | 56 | **32 / 19 / 5**, p = 0,046 | +45 | 30 → 40 | |

- Không mất C1. Tổng ΔC2 = +1.
- Ngày lâu nhất bằng 28% `daySeconds`.
- 100% hợp lệ, không có ngày dự phòng hay hết giờ.

## Cổng "không gây hại": FAIL

Chi tiết: [noharm/GATE.txt](noharm/GATE.txt).

| Khối | Profile | Thắng / Thua | ΔC3 | #1: v521 → deep |
|---|---|---|---|---|
| `nhweak` (E019 + greedy) | V1_easy | **1 / 9** | −19 | 12 → 12 |
| `nhweak` | V3_hard | 7 / 3 | 0 | 12 → 12 |
| `nhfuel` (bình 1,0–1,3 lần số bước ngày 1) | V1_easy | 6 / 5 | −7 | 10 → 10 |
| `nhfuel` | V3_hard | 5 / 5 | +10 | 6 → 5 |

- `nhweak` tổng: 8 thắng / 12 thua → **NH-3 trượt**.
- `nhfuel` tổng: 11 thắng / 10 thua → đạt.
- Không khối nào mất C1 hay C2.

## Diễn giải

- Lợi ích của `deep` **phụ thuộc vào đội đối thủ**. Trước đối thủ mạnh (v5.0), trên V1_easy nó hơn 8–5; trước đối thủ yếu, trên cùng profile, nó thua 1–9. Điều này khớp bài học E052: tìm sâu hơn khớp sâu hơn vào dự báo traffic của rollout. Khi traffic thật khác dự báo, ở đây là ít đối thủ mạnh hơn, phần lợi đảo chiều.
- Trước đối thủ yếu, cả hai cấu hình đều xếp #1 ở mọi trận, nên thua C3 không đổi hạng. Tuy vậy, cổng đã khoá trước, và kết quả cho thấy phần lợi ở cổng chính không bền khi đổi đối thủ.
- **Ngay cả khi bình xăng chỉ bằng 1,0–1,3 lần số bước ngày 1, v5.2.1 vẫn chạm trần C2 ở 24/24 map.** Vùng thiếu xăng trong khoảng luật không đe doạ C2.

## Đo thêm: champion trên hai profile vòng 1 không phải 32×32

`v1rest/`, 12 map mỗi profile, đối thủ mặc định. Đây chỉ là đo, không có cổng.

| Profile | Đội | Hợp lệ | #1 | Top 2 | Hạng TB | Chạm trần C2 | Ngày lâu nhất |
|---|---|---|---|---|---|---|---|
| V1_med (20×20, 4 xe) | 4 | 12/12 | 9 | **12** | 1,25 | 12/12 | 0,6 giây |
| V1_hard (26×26, 5 xe) | 8 | 12/12 | 2 | 8 | 2,17 | 11/12 | 1,3 giây |

Bảng vòng 1 có 4 đội, và đi tiếp là top 2. Trên V1_med và V1_easy, champion vào top 2 ở mọi trận đo được.

## Tài nguyên

- `results/`: cổng chính (4 file JSON, log, `GATE.txt`).
- `noharm/`: hai khối "không gây hại".
- `v1rest/`: đo V1_med và V1_hard.
- `overnight.sh`, `overnight.out`: hàng đợi qua đêm.
