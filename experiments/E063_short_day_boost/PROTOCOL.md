# E063: tìm sâu hơn chỉ ở ngày ngắn và ngày ngay trước nó (`short_boost`)

Ngày viết: 2026-12-09, trước khi chạy cổng. Máy: M5. Người dùng duyệt hướng này ("hướng 1") sau E062.

## Giả thuyết

Ở E062 P1 (N4, 3 đối thủ v5.0), v5.2.1 không mất C1, nhưng thua C2 ở 8 trên 156 trận, thường đúng 1 type. Các type bị hụt rơi vào ngày ngắn (55–66 bước) hoặc map fuel thấp.

Engine đã nhận diện được ngày ngắn (`tight_c2_regime`, thêm các phương án dàn xe), nhưng vẫn tìm với ngân sách thường: pha 1 4000 vòng, rollout 320 vòng. Mỗi ngày ta chỉ dùng khoảng 4 s trên 30–45 s cho phép.

**Giả thuyết:** dùng mức tìm kiếm `adaptive_depth` (E061), nhưng **chỉ** ở ngày có số bước ≤ 1,5 × (w + h) và ngày ngay trước nó, sẽ giảm số lần hụt type mà không làm hại các ngày khác.

**Điều đi ngược giả thuyết (đã biết trước khi chạy):** ở E062, `steps_short` (mọi ngày ngắn) và `steps_swing` không thua C2 trận nào. Các trận thua C2 tập trung trên vài map, có thể chỉ là phương sai giữa 3 đối thủ ngang sức. Phần lợi kỳ vọng vì vậy nhỏ.

Chẩn đoán [probe.py](probe.py) chạy lại 6 map thua C2 với seed 1 và 2 của champion và với `short_boost`. Đây chỉ là chẩn đoán, không quyết định gì, và không có map nào của nó nằm trong cổng.

## Ứng viên

`CHAMPION` cộng `short_boost=1.5` (commit `5d685e0`; test `test_short_boost_deepens_only_short_days_and_the_day_before`). Khi `short_boost=0`, mọi cấu hình cũ không đổi. Phần chọn loại xe không đổi.

## Cổng (chốt trước, map mới: rep ≥ 101, chưa từng chạy)

Script: [scripts/stress_arena.py](../../scripts/stress_arena.py). Mỗi khối chạy champion và ứng viên trên cùng map. Một **cặp** so (C1, C2, C3) của ta giữa hai lần chạy theo thứ tự từ điển.

| Khối | Map | Đội, đối thủ | Cặp |
|---|---|---|---|
| G1 (mục tiêu) | `base` + `steps_swing`, rep 101–108, V1_easy/med/hard/vhard | N4, strong (3 × v5.0) | 64 |
| G2 (không gây hại, đối thủ yếu) | `base` + `steps_swing`, rep 201–208, V1_easy + V1_vhard | N4, weak (E019 + greedy) | 32 |
| G3 (chung kết) | `base`, rep 101–104, V3_med + V3_hard | profile (N10), default | 8 |

**Chấp nhận** chỉ khi **mọi** điều sau đúng:
- **G1-a:** tổng ΔC1 ≥ 0 **và** tổng ΔC2 ≥ 0.
- **G1-b:** số cặp thắng > thua, kiểm định dấu một phía p ≤ 0,10.
- **G1-c:** số trận #1 của ứng viên ≥ của champion.
- **G2:** tổng ΔC1 ≥ 0, tổng ΔC2 ≥ 0, và thắng ≥ thua.
- **G3:** tổng ΔC1 ≥ 0 và tổng ΔC2 ≥ 0.
- **An toàn (mọi khối):** 100% hợp lệ, không có ngày fallback, ngày dài nhất ≤ 0,5 × giây/ngày.

**Nếu trượt bất kỳ điều nào:** giữ v5.2.1, không chạy thêm map để gỡ, không chỉnh ngưỡng 1,5 rồi đo lại trên cùng các map.

**Nếu đạt:** báo người dùng. `CHAMPION` chỉ đổi khi người dùng đồng ý.

## Lệnh

[run_gate.sh](run_gate.sh) chạy 6 lần (3 khối × 2 nhánh), sau đó [gate.py](gate.py) in VERDICT.

## Rút lại trước khi chạy cổng (2026-12-09, khoảng 11:05)

Chưa nhánh nào của cổng chạy. Lý do (từ [probe/probe.json](probe/probe.json), 6 map E062 bị thua C2 × 3 nhánh):
| Nhánh | Map có C2 tăng so với seed 0 (P1) | ΔC2 trung bình mỗi map |
|---|---|---|
| champion seed 1 | 3/6 | +0,67 |
| champion seed 2 | 3/6 | +0,50 |
| `short_boost` | 3/6 | +0,50 |

`short_boost` chỉ tốt bằng việc đổi seed: không có dấu hiệu nào vượt nhiễu. (Bản đầu của mục này ghi "seed gỡ 2/6, `short_boost` 0/6"; con số đó sai và đã được sửa ở đây.) Để dành thời gian máy cho E065 theo yêu cầu người dùng ("làm việc thông minh lên"). Nhánh champion của cổng (g1, g3) vẫn chạy, vì E064 và E065 dùng chung, và được lưu ở `results/`. Không có kết luận nào về `short_boost` ngoài "không chạy".
