# E011b: Kiểm lại E011 trên holdout lớn hơn

Viết và commit file này **trước khi** mở holdout mới. Sau đó không sửa các mục 1–5; mọi thay đổi ghi ở mục "Sửa đổi".

## 1. Giả thuyết

Ứng viên **giống hệt** [E011](../E011_depot_lambda/PROTOCOL.md): `planner`, `iterations=200, depot, rescue, guard, depot_lam`. Không đổi một dòng code nào của solver. E011 tốt hơn champion E005c trên một holdout chưa từng thấy, có đủ đề ở mọi tầng.

## 2. Cơ chế và lý do kiểm lại

- E011 qua mọi cổng trên dev (44 W / 4 L, mọi tầng thắng) và holdout A + B (22 W / 2 L, p < 0,0001). Nó chỉ trượt điều kiện theo tầng: HO_B 150–240 thắng 1, thua 2.
- Tầng đó chỉ có 3 đề. Hai trận thua là do 1 trong 3 seed mất 1 lượt loại theo ngày; tính trung bình, loại theo ngày trên holdout B vẫn tăng.
- Với 3 đề mỗi tầng, cổng theo tầng quá nhiễu. Đây là thay đổi phương pháp, ghi lại trước khi nhìn dữ liệu mới:
  - holdout được sinh lại với seed 4001 và **6 đề cho mỗi khoảng nhiên liệu của tầng B** (12 HO_B; tầng A giữ 6 đề mỗi khoảng);
  - fingerprint `f41c1a5b3716d4c2`; `check_instances.py` không báo lệch hay cần theo dõi ở tầng A và B.
- **Kiểm định nhiều lần.** Đây là lần thử holdout thứ hai cho cùng một ứng viên. Để không "thử tới khi qua", ngưỡng p được chia đôi theo Bonferroni: **p ≤ 0,025**. Đây là lần thử cuối: nếu trượt, E011 bị bác bỏ hẳn, và chỉ được mở lại với một thay đổi thật sự trong code.
- Không chạy lại dev, practice, mock, vì ứng viên giống hệt E011 (commit `abda27e`, code solver không đổi tới nay). Các cổng đó đã qua ở E011.

## 3. Dự đoán

1. HO_A + HO_B: W > L với p ≤ 0,025.
2. Số phần / trần chặt trên holdout A và B tăng khoảng +0,02 như E011.
3. Loại theo ngày / trần không giảm quá 0,001 trên HO_A và HO_B.

## 4. Tiêu chí

- **Chấp nhận:**
  - hợp lệ 100% và `capped_days = 0` trên holdout cho cả champion lẫn ứng viên;
  - `HO_A` + `HO_B` (trung bình 3 seed mỗi đề): W > L, sign test **p ≤ 0,025**;
  - không tầng nào (mức × khoảng nhiên liệu, mỗi tầng 6 đề) thua nhiều hơn thắng.
- **Bác bỏ:** vi phạm bất kỳ điều kiện nào. E011 khi đó bị bác bỏ hẳn.
- **Nếu qua:** kiểm trên server practice (cần người dùng đồng ý), rồi thăng hạng.

## 5. Thiết lập

- Champion: E005c (`planner_rr200_depot_guard`), chạy trên holdout mới.
- Ứng viên: E011 (`planner_rr200_depot_guard_lam`), chạy trên holdout mới.
- Cả hai: 3 seed, `--jobs 6`, chạy bằng `bash`. Mỗi lần mở đều được ghi vào HOLDOUT_LOG.

```bash
E=experiments/E011b_depot_lambda_retest/results
B="-s planner --param iterations=200 --param depot=true --param rescue=true --param guard=true"
python scripts/run_lab.py bench --set holdout $B --seeds 0,1,2 --label planner_rr200_depot_guard --out $E --jobs 6 --reason "E011b: thăng hạng (champion E005c, holdout seed 4001)"
python scripts/run_lab.py bench --set holdout $B --param depot_lam=true --seeds 0,1,2 --label planner_rr200_depot_guard_lam --out $E --jobs 6 --reason "E011b: thăng hạng (E011, lần thử thứ hai)"
python scripts/run_lab.py compare $E/holdout__planner_rr200_depot_guard.json $E/holdout__planner_rr200_depot_guard_lam.json --prefix HO_A --prefix HO_B --by fuel_bin
```

## Sửa đổi
