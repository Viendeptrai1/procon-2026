# E015c: E015b với ngân sách thời gian an toàn

Viết và commit file này **trước khi** chạy trên dev. Sau đó không sửa các mục 1–5; mọi thay đổi ghi ở mục "Sửa đổi".

## 1. Giả thuyết

Ứng viên là E015b (`starts="0:0,0.5:0,0:1"`, `rollout=40`), cộng thêm `admit=1.25`. Kế hoạch thứ 2 hoặc thứ 3 chỉ được bắt đầu khi thời gian còn lại của ngày ≥ 1,25 lần thời gian mà kế hoạch đầu tiên đã dùng, tính cả bước chạy thử ngày mai. Nếu không đủ, ngày đó dừng sau các kế hoạch đã có và được đếm là `skipped_starts`, không phải `capped_days`.

Ứng viên giữ được lợi thế của E015b trên các đề kiểu chính thức, và không còn ngày nào chạm chốt thời gian.

## 2. Cơ chế

- [E015](../E015_multi_start_rollout/REPORT.md) cho thấy E015b thắng champion 43 W / 4 L trên dev, ở mọi tầng. Nó chỉ trượt vì 36 ngày chạm chốt thời gian trên DEV_S01, S05, S12. Ở các đề đó, một kế hoạch đã tốn khoảng 65% thời gian của ngày, nên kế hoạch thứ 2 và 3 bị cắt giữa chừng.
- Với `admit`, ở những đề như vậy chỉ kế hoạch đầu tiên chạy, và kế hoạch đó chính là kế hoạch của champion. Trên các đề còn lại, thuật toán không đổi so với E015b.
- **Phụ thuộc vào máy:** số kế hoạch được chạy phụ thuộc tốc độ máy. Trên máy nhanh, ở đề nặng có thể chạy được nhiều kế hoạch hơn. Đó là hành vi mong muốn khi thi, nhưng làm kết quả trên Modal và trên máy cá nhân có thể khác nhau ở các đề nặng. Ngưỡng 1,25 có biên an toàn vì thời gian các kế hoạch gần bằng nhau (cùng số vòng).
- Đây là lần thử thứ hai của cùng ý tưởng trên cùng dev, nên ngưỡng p ở dev là 0,025 (Bonferroni). Holdout chưa được mở cho ý tưởng này.

## 3. Dự đoán

1. Dev A + B: tương đương E015b (khoảng 43 W / 4 L). Số phần / trần chặt A khoảng 0,763, B khoảng 0,846.
2. `capped_days = 0`. `skipped_starts` chỉ xuất hiện ở các đề DEV_S nặng.
3. Thời gian: ngày lâu nhất ≤ 0,8 × `daySeconds` trên mọi đề.

## 4. Tiêu chí

- **Chấp nhận:**
  - hợp lệ 100%; `capped_days = 0` trên dev, practice, mock, holdout; `depot_fallback_days` ≤ 1%;
  - `skipped_starts = 0` trên `DEV_A`, `DEV_B`, practice và mock, tức thuật toán đầy đủ chạy trên mọi đề kiểu chính thức;
  - `DEV_A` + `DEV_B` (trung bình 3 seed): W > L với **p ≤ 0,025**; không tầng nào thua nhiều hơn thắng;
  - mock W ≥ L. Practice chỉ báo cáo;
  - thời gian tuần tự trên máy cá nhân, practice + mock (`--jobs 1`, không chạy ứng dụng nặng): ngày lâu nhất ≤ 50% `daySeconds`, và `skipped_starts = 0`;
  - holdout (seed 4001), mở một lần: `HO_A` + `HO_B` W > L với p ≤ 0,05; không tầng nào thua nhiều hơn thắng.
- **Bác bỏ:** vi phạm bất kỳ điều kiện nào.
- **Nếu qua:** kiểm trên server practice (cần người dùng đồng ý), rồi thăng hạng.

## 5. Thiết lập

- Champion: `planner_rr200_depot_guard_lam_beam`, kết quả lấy từ E013 (đã khớp 180/180 khi chạy lại trên Modal).
- Ứng viên: label `planner_e015c_roll3_admit`, 3 seed, chạy bằng `bench --modal` (mỗi cặp đề, seed chạy trong một container 1 CPU).
- Đo thời gian: tuần tự trên máy cá nhân.

```bash
E=experiments/E015c_rollout_admit/results
mkdir -p $E && cp experiments/E013_beam_starts/results/{dev,practice,mock,holdout}__planner_rr200_depot_guard_lam_beam.json $E/
P="-s planner --param iterations=200 --param depot=true --param rescue=true --param guard=true --param depot_lam=true --param beam=200 --param starts='\"0:0,0.5:0,0:1\"' --param rollout=40 --param admit=1.25"
for S in dev practice mock; do
  eval python scripts/run_lab.py bench --set $S $P --seeds 0,1,2 --label planner_e015c_roll3_admit --out $E --modal
done
C=planner_rr200_depot_guard_lam_beam; N=planner_e015c_roll3_admit
python scripts/run_lab.py compare $E/dev__$C.json $E/dev__$N.json --prefix DEV_A --prefix DEV_B --by fuel_bin
python scripts/run_lab.py compare $E/mock__$C.json $E/mock__$N.json
for S in practice mock; do
  eval python scripts/run_lab.py bench --set $S $P --seeds 0 --label e015c_serial --out $E/timing --jobs 1
done
# only if every gate above passes:
eval python scripts/run_lab.py bench --set holdout $P --seeds 0,1,2 --label $N --out $E --modal --reason "'E015c: thăng hạng'"
python scripts/run_lab.py compare $E/holdout__$C.json $E/holdout__$N.json --prefix HO_A --prefix HO_B --by fuel_bin
```

## Sửa đổi

**2026-11-02, sau lần chạy dev đầu tiên.**

- DEV_A31, seed 1 có 1 ngày `skipped_starts`. Ngày lâu nhất của lượt đó là 22,9 giây, trong khi cùng đề và seed ở E015b (làm nhiều việc hơn) mất 10,4 giây, và seed 0, 2 của A31 mất 10,4–10,7 giây. Nguyên nhân: container Modal bị khựng, không phải thuật toán.
- Theo tiền lệ E005c (máy khựng, chạy lại đúng đề bị ảnh hưởng), DEV_A31 được chạy lại cả 3 seed trên Modal ở cùng commit `8de7d61`: 11,1 / 11,0 / 10,0 giây, không bỏ kế hoạch nào. Số phần 541 / 534 / 539 (lần đầu 541 / 535 / 539).
- File dev dùng để so sánh thay 3 bản ghi DEV_A31 bằng lần chạy lại. Bản gốc giữ ở `results/dev__planner_e015c_roll3_admit__first_run.json`. Kết luận dev không đổi (43 W / 4 L / 1 T, A31 vẫn thắng).

**2026-11-02, cổng thời gian hoãn lại.**

- Lần đo tuần tự đầu trên máy cá nhân bị nhiễm: League of Legends đang chạy (tải trung bình 15 trên 8 nhân); Q03 17,7 giây so với 6,4 giây khi máy rảnh. File được giữ ở `results/timing/practice__e015c_serial__loaded_lol.json` và không dùng để kết luận.
- Người dùng yêu cầu không chạy gì trên máy cá nhân cho tới khi họ báo. Vì vậy holdout được mở **trước** cổng thời gian. Thứ tự này không ảnh hưởng tới điểm holdout, vì cổng thời gian không dùng điểm số.
- **Thăng hạng vẫn cần cổng thời gian qua**, đo lại khi máy rảnh, theo đúng mục 4.
