# E062: Stress maps, to find where v5.2.1 is weak

Ngày viết: 2026-12-09, trước khi chạy. Máy: M5 (máy thi). Đây là thí nghiệm **chẩn đoán**: không đổi solver, không đổi champion, không có cổng promotion.

## Vì sao

Mọi bộ arena hiện có (E060, E061) lấy map "trung bình" theo phân phối chính thức. Trên đó v5.2.1 luôn chạm trần C2, và chỉ hơn thua C3 vài suất, nên ta không biết nó yếu ở đâu.

Thể thức đã biết ([contest_2026_config.md](../../context/contest_2026_config.md)):
- Vòng 1: 4 lượt, N4, nhiều khả năng là 4 profile V1–V2.
- Vòng vớt: N6. Vòng 2: N8. Chung kết V3: N10.

Đề thi thật có thể rơi vào góc của phân phối, ví dụ fuel sát đáy, ngày rất ngắn, hay map nhiều điểm nghẽn. Ta cần biết trước góc nào làm v5.2.1 tụt hạng hoặc tụt xa trần.

## Thiết kế

Script: [scripts/stress_arena.py](../../scripts/stress_arena.py). Mỗi kịch bản đẩy **một** yếu tố về cực. Map, số bước, fuel, ngưỡng kẹt và brand dùng RNG riêng, nên kịch bản chỉ đổi tham số sẽ chơi trên đúng địa hình, spot và điểm xuất phát của `base`. Seed là chuỗi `e062:<profile>:<rep>:…`, không trùng với map nào của E060/E061.

| Kịch bản | Thay đổi so với `base` |
|---|---|
| `base` | Phân phối chính thức (như final_arena) |
| `fuel_low` | fuel = U[1.0, 1.3] × số bước ngày 1 |
| `steps_short` | Mọi ngày U[w+h, 1.4(w+h)] |
| `steps_long` | Mọi ngày U[3(w+h), 4(w+h)] |
| `steps_swing` | Ngày ngắn và ngày dài xen kẽ |
| `jam` | busy = 1, jammed = 2 |
| `road_poor` | Đường 18%, núi 32% |
| `blobs` | Cùng số ô, nhưng hồ và núi thành khối, đường thành tuyến: điểm nghẽn |
| `spots_cluster` | Mọi spot quanh một tâm |
| `spots_far` | Xuất phát ở một góc, spot ở nửa xa |
| `start_close` | Xe xuất phát sát nhau (cách 2) |
| `brands_unique` | brand = số spot, stock 2 |
| `brands_few` | brand = max(4, spot/4) |

- **P1 (vòng 1):** V1_easy, V1_med, V1_hard, V1_vhard × 13 kịch bản × rep 1–3, N4, `--field strong` (3 đối thủ đều là v5.0 `edd5b72`, ngân sách moderate). Tổng 156 trận.
- **P2 (chung kết):** V3_med, V3_hard × 13 kịch bản × rep 1–2, N10, `--field default` (4 v5.0, 2 E019, 3 greedy). Tổng 52 trận. N10 cũng kiểm tra nhánh chi phí đường của refuel trong `cpp_planner.py`, nhánh này tự tắt khi số đội > 8.
- Ghế 0 chạy `--champion`, tức `CHAMPION` trong run_lab.py, với threads = 8.

Đo mỗi trận: hạng, tiêu chí phân thắng thua, C1/C2/C3 của ta và đối thủ mạnh nhất, `cumulative_bound` và `servings_bound` (solo, đường thông thoáng, [bounds.py](../../src/lab/bounds.py)), valid, fallback, thời gian ngày dài nhất.

## Định nghĩa "điểm yếu" (chốt trước)

Gộp theo kịch bản trong mỗi pha: P1 có 12 trận mỗi kịch bản, P2 có 4. Kịch bản bị **gắn cờ** nếu có ít nhất một dấu hiệu:

- **W1 (an toàn):** có ngày invalid, có ngày fallback, hoặc có ngày giải quá 0.5 × giây/ngày.
- **W2 (hạng):** số trận #1 thấp hơn `base` ít nhất 1/3 số trận (P1: ≥ 4), hoặc hạng trung bình tệ hơn `base` ≥ 0.5.
- **W3 (C1/C2):** thua đối thủ ở C1 hoặc C2 trong ≥ 1/4 số trận.
- **W4 (C3 so với đối thủ):** trung bình ours / đối thủ tốt nhất (servings) thấp hơn `base` ≥ 2 điểm phần trăm.
- **W5 (C3 so với trần):** ours / servings_bound giảm so với `base` nhiều hơn mức giảm của đối thủ tốt nhất ≥ 2 điểm phần trăm (ta tụt nhanh hơn đối thủ).

Với 3 map mỗi ô (profile × kịch bản), ô chỉ để mô tả, không gắn cờ.

## Cách dùng kết quả

- Kết quả chỉ để chọn hướng. Mỗi bản sửa cho một kịch bản bị gắn cờ cần PROTOCOL riêng và đo trên **rep ≥ 101** của chính kịch bản đó (map mới), cộng cổng không gây hại như E061 và cổng `base`. Không sửa rồi đo lại trên rep 1–3, vì đó là overfit (bài học E048–E061).
- Nếu không kịch bản nào bị gắn cờ, v5.2.1 vững trong các góc này, và nên dồn sức vào vận hành ngày thi.

## Lệnh

```bash
python3 scripts/stress_arena.py --profile V1_easy --profile V1_med --profile V1_hard --profile V1_vhard \
  --scenario all --reps 3 --teams 4 --field strong --champion --param threads=8 --jobs 3 \
  --label p1_v521 --out experiments/E062_stress_maps/results
python3 scripts/stress_arena.py --profile V3_med --profile V3_hard --scenario all --reps 2 --field default \
  --champion --param threads=8 --jobs 3 --label p2_v521 --out experiments/E062_stress_maps/results
python3 experiments/E062_stress_maps/analyze.py experiments/E062_stress_maps/results/p1_v521.json
python3 experiments/E062_stress_maps/analyze.py experiments/E062_stress_maps/results/p2_v521.json
```

## Bổ sung 2026-12-09 09:15: P3, leo thang tới điểm gãy (viết trước khi chạy P3)

Mục tiêu do người dùng đặt: benchmark tới khi chạm giới hạn của thuật toán. P3 thêm 5 kịch bản (`--scenario escalate`, luôn kèm `base`):

| Kịch bản | Thay đổi |
|---|---|
| `fuel_vlow` | fuel = U[0.6, 1.0] × số bước ngày 1 (**dưới** khoảng chính thức) |
| `steps_min` | Mọi ngày đúng w+h bước (mức tối thiểu chính thức) |
| `jam_cluster` | `jam` + `spots_cluster` |
| `lean` | `fuel_low` + `steps_short` + `jam` |
| `worst` | `fuel_low` + `steps_short` + `jam` + `blobs` + `brands_unique` |

- **P3:** V1_easy, V1_med, V1_hard, V1_vhard × 6 kịch bản × rep 1–3, N4, `--field strong` (72 trận). Cờ W1–W5 như trên.
- **"Chạm giới hạn"** của một kịch bản: có cờ W1 (không an toàn), **hoặc** có cờ W2 hoặc W3 (tụt hạng, thua C1/C2). Điểm gãy là kịch bản nhẹ nhất có dấu hiệu đó.
- Nếu cả P3 vẫn không chạm giới hạn, ta tăng số đội đối thủ mạnh (N8 toàn v5.0) trên các kịch bản nặng nhất. Đó là bổ sung kế tiếp, cũng phải ghi ở đây trước khi chạy.

```bash
python3 scripts/stress_arena.py --profile V1_easy --profile V1_med --profile V1_hard --profile V1_vhard \
  --scenario escalate --reps 3 --teams 4 --field strong --champion --param threads=8 --jobs 3 \
  --label p3_v521 --out experiments/E062_stress_maps/results
```
