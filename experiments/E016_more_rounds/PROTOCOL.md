# E016: 600 vòng phá rồi dựng lại trên nền E015c

Viết và commit file này **trước khi** chạy trên dev. Sau đó không sửa các mục 1–5; mọi thay đổi ghi ở mục "Sửa đổi".

## 1. Giả thuyết

So với champion E015c, ứng viên chỉ đổi `iterations` từ 200 lên **600**. Mỗi kế hoạch trong 3 kế hoạch mỗi ngày tìm kiếm lâu gấp 3 lần, trong cùng ngân sách thời gian và cùng quy tắc `admit`. Ứng viên tăng số phần mà không làm cạn nhiên liệu ở các ngày sau, vì rollout chấm mỗi kế hoạch theo cả ngày mai.

## 2. Cơ chế

- **Chẩn đoán (2/11).** So từng ngày với Phenikaa ở Q06 và Q09, mình thua 3 phần ngay **ngày 1**, khi đường chưa tắc, bình đầy và cùng điểm xuất phát. Vậy chất lượng xếp lộ trình trong một ngày vẫn kém họ.
- Phenikaa tắc đường gần như y hệt mình (số ô đông hoặc tắc mỗi ngày: Q03 66–70 so với 74, Q06 24–27 so với 23, Q09 58–62 so với 59). Né tắc không phải lợi thế của họ.
- E010 (2000 vòng) bị bác vì mục tiêu chỉ nhìn hôm nay, nên tìm mạnh hơn làm cạn bình. Ở E015c, rollout chấm mỗi kế hoạch theo cả ngày mai, và champion chỉ dùng 27% `daySeconds` trên laptop.
- **Đã chạy thử trước khi viết file này** (practice + mock, 3 seed, Modal, so với E015c; các đề này đã được dùng nhiều để gỡ lỗi):

| Biến thể | Practice | Mock |
|---|---|---|
| `iterations=600` | 6 W / 2 L, +29 phần | 5 W / 3 L, +33 |
| `beam=1000` | 2 / 6, +2 | 4 / 4, +16 |
| Cả hai | 6 / 2, +31 | 5 / 3, +23 (3 ngày chạm chốt) |
| Thêm kế hoạch phạt đường bộ chỉ ở ô thông thoáng | 3 / 5, +6 | 3 / 4, +13 |
| Thêm kế hoạch κ = 1 | 5 / 3, +15 | 6 / 2, +18 |
| Rollout nhìn 2 ngày | 2 / 6, −6 | 2 / 6, −1 |

  Chỉ `iterations=600` là có tín hiệu rõ và giữ được thời gian.
- **Rủi ro:**
  1. Lặp lại thất bại của E010 ở tầng nhiên liệu thấp.
  2. Thời gian tăng: trên Modal, ngày lâu nhất lên 0,72 `daySeconds` (E015c 0,70). `admit` sẽ bỏ bớt kế hoạch ở đề nặng.
  3. Tín hiệu thăm dò chỉ khoảng +3 phần mỗi đề, gần mức nhiễu.

## 3. Dự đoán

1. Dev A + B: W > L. Số phần / trần chặt tăng khoảng +0,003 tới +0,006 (E015c: A 0,763, B 0,846).
2. Không tầng nhiên liệu thấp nào thua nhiều hơn thắng.
3. Loại theo ngày / trần không giảm quá 0,001.

## 4. Tiêu chí

- **Chấp nhận:**
  - hợp lệ 100%; `capped_days = 0` trên dev, practice, mock, holdout; `depot_fallback_days` ≤ 1%;
  - `skipped_starts = 0` trên `DEV_A`, `DEV_B`, practice và mock;
  - `DEV_A` + `DEV_B` (trung bình 3 seed): W > L với p ≤ 0,05; không tầng nào thua nhiều hơn thắng;
  - mock W ≥ L. Practice chỉ báo cáo;
  - thời gian tuần tự trên laptop, practice + mock (`--jobs 1`, máy rảnh, chỉ chạy khi người dùng cho phép): ngày lâu nhất ≤ 50% `daySeconds`, và `skipped_starts = 0`;
  - **holdout mới** (seed 5001, 72 đề, chưa mở lần nào), mở một lần cho cả champion lẫn ứng viên: `HO_A` + `HO_B` W > L với p ≤ 0,05; không tầng nào thua nhiều hơn thắng.
- **Bác bỏ:** vi phạm bất kỳ điều kiện nào.
- **Nếu qua:** kiểm trên server practice (cần người dùng đồng ý), rồi thăng hạng.

## 5. Thiết lập

- Champion: `planner_e015c_roll3_admit`. Kết quả dev, practice, mock lấy từ E015c. Holdout mới chạy lại cho champion.
- Ứng viên: label `planner_e016_it600`, 3 seed, `bench --modal`.

```bash
E=experiments/E016_more_rounds/results
mkdir -p $E && cp experiments/E015c_rollout_admit/results/{dev,practice,mock}__planner_e015c_roll3_admit.json $E/
C="-s planner --param depot=true --param rescue=true --param guard=true --param depot_lam=true --param beam=200 --param starts='\"0:0,0.5:0,0:1\"' --param rollout=40 --param admit=1.25"
for S in dev practice mock; do
  eval python scripts/run_lab.py bench --set $S $C --param iterations=600 --seeds 0,1,2 --label planner_e016_it600 --out $E --modal
done
CH=planner_e015c_roll3_admit; N=planner_e016_it600
python scripts/run_lab.py compare $E/dev__$CH.json $E/dev__$N.json --prefix DEV_A --prefix DEV_B --by fuel_bin
python scripts/run_lab.py compare $E/mock__$CH.json $E/mock__$N.json
# only if every gate above passes (laptop timing may come later, when the user allows it):
eval python scripts/run_lab.py bench --set holdout $C --param iterations=200 --seeds 0,1,2 --label $CH --out $E --modal --reason "'E016: champion trên holdout 5001'"
eval python scripts/run_lab.py bench --set holdout $C --param iterations=600 --seeds 0,1,2 --label $N --out $E --modal --reason "'E016: thăng hạng'"
python scripts/run_lab.py compare $E/holdout__$CH.json $E/holdout__$N.json --prefix HO_A --prefix HO_B --by fuel_bin
for S in practice mock; do
  eval python scripts/run_lab.py bench --set $S $C --param iterations=600 --seeds 0 --label e016_serial --out $E/timing --jobs 1
done
```

## Sửa đổi
