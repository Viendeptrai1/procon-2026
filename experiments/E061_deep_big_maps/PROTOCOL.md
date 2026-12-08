# E061: chỉ bật `adaptive_depth` trên bản đồ 32×32

Viết và commit file này **trước khi** chạy trên bản đồ mới (2026-12-08, trên MacBook Pro M5, máy thi). Sau đó không sửa các mục 1–5; mọi thay đổi ghi ở mục "Sửa đổi". Người dùng cho phép bỏ qua bước Codex duyệt (`PLAN_REVIEW`) vì sát ngày thi (2026-12-10).

## 1. Giả thuyết

Champion `cpp_planner` v5.2.1 (`CHAMPION` trong `scripts/run_lab.py`) cộng `adaptive_depth=true` **chỉ khi `width × height ≥ 1024`**, tức bản đồ 32×32, thì xếp hạng tốt hơn v5.2.1 trong trận nhiều đội. Bản đồ nhỏ hơn giữ nguyên v5.2.1.

## 2. Cơ chế

- `adaptive_depth` ([cpp_planner.py:284](../../src/solvers/cpp_planner.py#L284), [:331-341](../../src/solvers/cpp_planner.py#L331)) làm ba việc:
  - tăng Phase 1 (4000 → 5600 vòng, beam 400 → 480 ở ngày 60 giây);
  - tăng Phase 2 rollout (320 → 720 vòng, beam 120 → 200);
  - kéo dài thời gian chọn loại xe (8 → tối đa 24 giây).
- Bản đồ 32×32 với 5–7 xe có không gian lộ trình lớn hơn nhiều. Ngân sách 4000/400 có thể chưa hội tụ ở đó, trong khi ở 24×24 thì đã hội tụ, và tìm thêm chỉ khớp sâu hơn vào dự báo traffic (bài học E052).
- Tác động dự kiến: chỉ lên **C3** (số phần). E060 cho thấy C1 và C2 chạm trần ở mọi trận V3.
- **Nguồn giả thuyết (E060, bản đồ seed 60000, rep 1–12; chỉ dùng để khám phá, không tính vào cổng):**
  - V3_med 24×24: `deep` −9 phần so với v5.2.1 (thắng 3 / thua 6 / hòa 3).
  - V3_hard 32×32, 6 trận đầu: +17 phần (−2, +7, +2, −2, +3, +9).
  - Ranh giới "32×32" được chọn **sau khi** xem các số này, nên phải kiểm lại trên bản đồ chưa ai xem.

## 3. Dự đoán

- Trên bản đồ 32×32 mới: ứng viên hơn v5.2.1 trung bình khoảng +1,5 phần mỗi trận; C1 và C2 không đổi.
- Số trận #1 của ứng viên lớn hơn hoặc bằng v5.2.1.
- Ngày lâu nhất khoảng 4–8 giây, tức dưới 20% `daySeconds`.

## 4. Tiêu chí

Đơn vị so sánh: một cặp trận, gồm ứng viên và v5.2.1 trên cùng bản đồ, cùng đội đối thủ. Kết quả cặp xếp theo thứ tự (C1, C2, C3) của đội mình.

- **Chấp nhận** khi đạt **tất cả** các điều sau:
  1. Hợp lệ 100%; `fallback_days = 0` và `capped_days = 0` ở mọi trận.
  2. Không cặp nào có C1 thấp hơn; tổng ΔC2 ≥ 0.
  3. Theo cặp: thắng > thua, sign test một phía **p ≤ 0,05** (bỏ cặp hòa).
  4. Số trận #1 của ứng viên ≥ của v5.2.1.
  5. `max_day_sec` lớn nhất ≤ 50% `daySeconds` của profile đó (15 giây ở profile 30 giây).
- **Bác bỏ** khi trượt bất kỳ điều nào ở trên. Khi đó giữ v5.2.1, không thử biến thể ranh giới khác trước ngày thi.
- Phụ (báo cáo, không quyết định): tách kết quả theo profile; hạng trung bình; tổng ΔC3.

## 5. Thiết lập

- **Champion:** `cpp_planner` với `val_mode=4 val_alpha=1.5 val_root=0.15 last_day_turbo=true` (nhãn `v521`).
- **Ứng viên:** như champion, thêm `adaptive_depth=true` (nhãn `deep`). Mọi profile dưới đây đều là 32×32, nên chạy `deep` trên chúng tương đương với ứng viên có ranh giới. Pha đo không cần sửa code.
- **Bản đồ (mới, chưa ai xem):** `scripts/final_arena.py`, seed 60000:
  - `V3_hard` rep 13–36 (24 trận; 32×32, 7 xe, 8 ngày, 60 giây, 10 đội);
  - `V1_easy` rep 1–16 (16 trận; 32×32, 7 xe, 6 ngày, 30 giây, 4 đội; profile của vòng 1);
  - `V1_vhard` rep 1–16 (16 trận; 32×32, 5 xe, 10 ngày, 45 giây, 8 đội).
  - Tổng cộng **56 cặp**. Đối thủ: `--rival-budget moderate`, gồm v5.0 (`edd5b72`), E019 và greedy_sf theo `rival_field`.
- **Máy:** Apple M5 10 nhân, cắm sạc, `nice -n 10`. Chạy 4 tiến trình song song: mỗi nhãn × {V3_hard, V1_easy + V1_vhard}.
  - Engine dừng theo số vòng (E060: ngày lâu nhất 1–6 giây trên 30–60 giây cho phép), nên tranh CPU không đổi kết quả.
  - Điều kiện 1 (`capped_days = 0`) kiểm điều này.
- **Lệnh chạy:**

```bash
E=experiments/E061_deep_big_maps/results; mkdir -p $E
CH="--param val_mode=4 --param val_alpha=1.5 --param val_root=0.15 --param last_day_turbo=true"
python3 scripts/final_arena.py --profile V3_hard --rep-start 13 --reps 24 --label v521_v3h  --out $E $CH
python3 scripts/final_arena.py --profile V3_hard --rep-start 13 --reps 24 --label deep_v3h  --out $E $CH --param adaptive_depth=true
python3 scripts/final_arena.py --profile V1_easy --profile V1_vhard --reps 16 --label v521_v1 --out $E $CH
python3 scripts/final_arena.py --profile V1_easy --profile V1_vhard --reps 16 --label deep_v1 --out $E $CH --param adaptive_depth=true
python3 experiments/E061_deep_big_maps/analyze.py $E
```

- **Nếu được chấp nhận:**
  1. Thêm ranh giới vào code (`adaptive_depth` bật khi `width × height ≥ 1024`), kèm test: bản đồ nhỏ phải cho kế hoạch trùng khít v5.2.1.
  2. Đổi `CHAMPION`, chạy đủ `pytest`, và diễn tập `play --fake` trên V1_easy và V3_hard.
  3. Commit với working tree sạch, rồi viết `REPORT.md`.

## Sửa đổi

### 2026-12-09 00:30: thêm cổng "không gây hại" (viết trước khi có kết quả cổng chính)

Lúc viết mục này, cả bốn lượt chạy chưa xong và chưa ghi file JSON nào; cổng chính ở mục 4 chưa được tính. Người viết đã xem một phần dòng log từng trận (V1_easy và vài trận V3_hard), nhưng không xem gì của hai khối dưới đây, vì chúng chưa chạy.

**Lý do.** Trong mục 5, mọi đối thủ đều là bản cũ của chính champion (v5.0, E019, greedy_sf), và bình xăng rộng (1–3 lần số bước ngày 1), nên C1 và C2 luôn chạm trần. Có hai rủi ro mà cổng chính không thấy:
1. đối thủ khác kiểu hơn mình;
2. bản đồ thiếu xăng, nơi C2 không còn chạm trần.

**Cổng thêm.** Chỉ áp dụng khi cổng chính **chấp nhận**. Cổng này chỉ có thể chặn việc thăng hạng, không thể tự thăng hạng.

| Khối | Bản đồ (mới, chưa ai xem) | Đối thủ | Số cặp |
|---|---|---|---|
| `nhweak` | `V1_easy` rep 101–112, `V3_hard` rep 101–112 | `--field weak`: E019 khoảng 25%, còn lại greedy_sf, không có v5.0 | 24 |
| `nhfuel` | `V1_easy` rep 201–212, `V3_hard` rep 201–212, `--fuel-range 1.0 1.3` | mặc định (v5.0 + E019 + greedy) | 24 |

`deep` qua cổng khi **mỗi khối** đạt đủ ba điều:
- **NH-1:** hợp lệ 100%; `fallback_days = 0`; `capped_days = 0`.
- **NH-2:** tổng ΔC1 ≥ 0 và tổng ΔC2 ≥ 0, với Δ = `deep` − `v521`.
- **NH-3:** theo cặp (C1, C2, C3): số thắng ≥ số thua.

Trượt bất kỳ điều nào ở bất kỳ khối nào thì giữ v5.2.1. Không chạy thêm map để "gỡ".

```bash
N=experiments/E061_deep_big_maps/noharm; mkdir -p $N
CH="--param val_mode=4 --param val_alpha=1.5 --param val_root=0.15 --param last_day_turbo=true"
for L in v521 deep; do X=""; [ $L = deep ] && X="--param adaptive_depth=true"
  python3 scripts/final_arena.py --profile V1_easy --profile V3_hard --rep-start 101 --reps 12 --field weak --label ${L}_nhweak --out $N $CH $X
  python3 scripts/final_arena.py --profile V1_easy --profile V3_hard --rep-start 201 --reps 12 --fuel-range 1.0 1.3 --label ${L}_nhfuel --out $N $CH $X
done
python3 experiments/E061_deep_big_maps/noharm_check.py $N
```

`scripts/final_arena.py` có thêm `--field` và `--fuel-range`. Với giá trị mặc định, bản đồ và đội đối thủ trùng khít như trước (đã kiểm map `FA_V3_hard_13`).
