# E064: chấm ngày áp chót bằng một lần giải mạnh cho ngày cuối (`penult_iters`)

Ngày viết: 2026-12-09, trước khi chạy cổng. Máy: M5. Người dùng duyệt ("làm E064 luôn đi").

## Giả thuyết

Ở E062 P1, trận thua nặng nhất về C2 là `ST_V1_vhard_fuel_low_02`: C2 314 so với 317. Ngày 9 dài 254 bước, ngày cuối chỉ 64 bước.
- Ta lấy 28 type ở ngày cuối.
- Bản v5.0 thắng chỉ lấy 32 suất ở ngày 9 (ta lấy 85), để dàn xe, và được 31 type ở ngày cuối.
- Ba seed của champion đều ra 314, nên đây không phải may rủi.

Code: ở ngày áp chót, rollout chỉ còn 1 ngày, nên pha 2b bị bỏ qua (`eff_horizon >= 2` sai). Ứng viên được chấm bằng pha 2a: một lần giải ngày cuối với 320 vòng, beam 120. Trong khi đó, chính ngày cuối được giải bằng 4000 vòng cộng turbo. Ở ngày áp chót, phần còn lại của trận chỉ là ngày cuối, nên chấm bằng một lần giải mạnh hơn sẽ gần với giá trị thật hơn, mà không gặp vấn đề "rollout đoán sai các ngày xa" như E049–E061.

**Giả thuyết:** `penult_iters=2000, penult_beam=300` (chỉ ở ngày áp chót) tăng C2 ở ngày cuối, không mất C1, và không hại C3.

## Ứng viên

`CHAMPION` cộng `penult_iters=2000, penult_beam=300` (commit `e288a38`; test `test_penult_iters_only_changes_the_second_to_last_day_rollout`). Khi `penult_iters=0`, mọi cấu hình cũ không đổi.

Chẩn đoán [probe.py](probe.py) chạy 5 map V1_vhard rep 2 × seed 0–2. Đây chỉ để biết hiệu ứng và thời gian, không quyết định gì. Các map của nó không nằm trong cổng.

## Cổng

**Cùng map, cùng nhánh champion với cổng E063**, chốt ở đây trước khi có bất kỳ kết quả cổng nào: champion được đọc từ `../E063_short_day_boost/results/g{1,2,3}_champ.json`.

- G1: `base` + `steps_swing`, rep 101–108, 4 profile V1, N4, strong.
- G2: `base` + `steps_swing`, rep 201–208, V1_easy + V1_vhard, N4, weak.
- G3: `base`, rep 101–104, V3_med + V3_hard, N10, default.

Điều kiện y hệt E063:
- **G1:** tổng ΔC1 ≥ 0, tổng ΔC2 ≥ 0; thắng > thua với p ≤ 0,10 (dấu, một phía); số #1 không giảm.
- **G2:** tổng ΔC1 ≥ 0, tổng ΔC2 ≥ 0, thắng ≥ thua.
- **G3:** tổng ΔC1 ≥ 0 và tổng ΔC2 ≥ 0.
- **An toàn (mọi khối):** 100% hợp lệ, không fallback, ngày dài nhất ≤ 0,5 × giây/ngày.

**Nếu trượt:** giữ v5.2.1, không đo lại trên các map này với tham số khác.
**Nếu đạt:** báo người dùng. `CHAMPION` chỉ đổi khi người dùng đồng ý.

Nếu cả E063 và E064 đều đạt, không gộp hai tham số mà không có cổng mới.

## Lệnh

[run_gate.sh](run_gate.sh): chờ cổng E063 xong, chạy 3 nhánh `penult`, rồi `gate.py` in VERDICT.

## Hoãn (2026-12-09, khoảng 11:05)

Chạy **sau** E065, nếu còn thời gian máy. Chẩn đoán (5 map × 3 seed) cho C2 trung bình +0,2 type mỗi trận so với champion, nằm trong dao động do seed. Khi chạy, cổng giữ nguyên như trên, và nhánh champion của G2 (weak) sẽ chạy cùng lúc.
