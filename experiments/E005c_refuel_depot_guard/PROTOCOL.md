# E005c: Trạm tiếp nhiên liệu, có chốt chặn và nạp qua đêm

Viết và commit file này **trước khi** chạy trên dev. Sau đó không sửa các mục 1–5; mọi thay đổi ghi ở mục "Sửa đổi".

## 1. Giả thuyết

So với champion (`planner`, `iterations=200`): dùng trạm như [E005b](../E005b_refuel_depot_fast/REPORT.md) (`depot=true`), cộng hai sửa đổi cho hai nguyên nhân làm E005b mất loại theo ngày:

1. **Chốt chặn** (`guard=true`).
   - Mỗi ngày giải kế hoạch không trạm (đúng như champion) trước. Kế hoạch có trạm dùng phần thời gian còn lại của cùng ngân sách.
   - Cả hai kế hoạch chạy qua simulator từ trạng thái của ngày. Nộp kế hoạch có trạm, trừ khi kế hoạch không trạm hơn nó theo thứ tự xếp hạng (chuỗi mới, loại hôm nay, số phần).
2. **Nạp qua đêm** (`rescue=true`). Sau lần dùng trạm cuối cùng trong ngày, xe tiếp nhiên liệu rời trạm tới nơi kết thúc của xe tuần tra còn ít nhiên liệu nhất, như champion vẫn làm, nếu tới kịp trước hết ngày. Nếu không kịp, nó đứng lại ở trạm.

Hai sửa đổi được gộp vào một thí nghiệm vì cùng nhắm một lỗi đã chẩn đoán (mất loại theo ngày), và vì thời gian trước kỳ thi có hạn. Phần đóng góp riêng của từng sửa đổi được đo trên dev nhưng không dùng để quyết định (mục 5).

## 2. Cơ chế

- **Chẩn đoán trên dev** ([E005b REPORT](../E005b_refuel_depot_fast/REPORT.md)):
  - DEV_B10 ngày 3 (60 bước): chế độ trạm với 200 vòng ra 15 loại, không trạm ra 16. Chốt chặn bảo đảm rằng, từ cùng một trạng thái, ngày đó không kém kế hoạch không trạm.
  - DEV_A26: nhiên liệu nhỏ nhất cuối ngày còn 8–13 suốt 5 ngày, rồi ngày 6 (98 bước) mất 2 loại. Thêm nạp qua đêm thì nhiên liệu nhỏ nhất lên khoảng 200, và đủ 20 loại mọi ngày.
- **Đã chạy thử trước khi viết file này** (seed 0, gỡ lỗi):
  - chỉ nạp qua đêm: DEV_A26 sửa được; DEV_B10 vẫn mất loại ở ngày 3 và ngày 6;
  - nạp qua đêm cùng chốt chặn: cả 4 đề có đủ loại theo ngày mọi ngày, số phần lần lượt B10 280, A26 593, B12 291, A30 914 (champion: 280, 584, 282, 916).

  Dev vì vậy không còn hoàn toàn sạch cho bốn đề này. Phép thử độc lập là **holdout sinh mới** (seed 3001, fingerprint `6678592f2861d629`, chưa ai nhìn).
- **Chi phí:** mỗi ngày giải hai lần. Ngân sách thời gian được chia, nên trong trận thật tổng thời gian không vượt `time_limit` mà `LiveMatch` đặt.
- **Rủi ro:**
  1. Chốt chặn chọn kế hoạch không trạm ở những ngày nó hơn chút ít về số phần, dù kế hoạch có trạm để lại nhiều nhiên liệu hơn cho ngày sau. Hệ quả là mất một phần lợi ích về số phần.
  2. Nạp qua đêm làm xe tiếp nhiên liệu kết thúc ngày xa trạm, nên trạm ngày sau mở muộn hơn.

## 3. Dự đoán

1. Dev A + B: thắng nhiều hơn E005b so với champion, tức ≥ 41 W, và thua ở `cumulative` ≤ 2 đề (E005b: 4 đề).
2. Số phần / trần chặt: dev A ≥ 0,71, dev B ≥ 0,77; tức là giữ gần hết mức tăng của E005b (0,716 / 0,788).
3. Loại theo ngày / trần trên dev A và B không thấp hơn E005b (0,9997 / 0,9970).
4. Holdout mới A + B: W > L, p ≤ 0,05.

## 4. Tiêu chí

- **Chấp nhận (cổng mặc định):**
  - hợp lệ 100% trên mọi bộ và mọi seed; `capped_days = 0`; `depot_fallback_days` ≤ 1% số ngày;
  - `DEV_A` + `DEV_B` (trung bình 3 seed): W > L, sign test p ≤ 0,05; không tầng nào (mức × khoảng nhiên liệu) thua nhiều hơn thắng;
  - mock: W ≥ L. Practice: chỉ báo cáo (đã dùng để gỡ lỗi ở E005);
  - thời gian một ngày khi chạy tuần tự trên practice + mock ≤ 50% `daySeconds`;
  - **holdout mới** (mở một lần cho cả champion và ứng viên, nếu các điều kiện trên đều qua): `HO_A` + `HO_B` W > L với p ≤ 0,05, và không tầng nào thua nhiều hơn thắng.
- **Bác bỏ:** vi phạm bất kỳ điều kiện nào.
- **Nếu qua:** kiểm trên server practice (cần người dùng đồng ý), rồi thăng hạng. `CHAMPION` của `play` đổi thành `planner` với `iterations=200, depot=True, rescue=True, guard=True`.

## 5. Thiết lập

- Champion: `planner_rr200` (dev / practice / mock chép từ E005b). Trên holdout mới thì chạy lại, vì đây là bộ đề mới.
- Ứng viên: `planner --param iterations=200 --param depot=true --param rescue=true --param guard=true --seeds 0,1,2`, label `planner_rr200_depot_guard`.
- Ablation trên dev, chỉ báo cáo, không quyết định: `depot=true guard=true` (không nạp qua đêm), label `planner_rr200_depot_guardonly`.
- Không lưới tinh chỉnh.

```bash
E=experiments/E005c_refuel_depot_guard/results
mkdir -p $E && cp experiments/E005b_refuel_depot_fast/results/{dev,practice,mock}__planner_rr200*.json $E/
P="-s planner --param iterations=200 --param depot=true --param guard=true"
for S in dev practice mock; do
  python scripts/run_lab.py bench --set $S $P --param rescue=true --seeds 0,1,2 --label planner_rr200_depot_guard --out $E --jobs 6
done
python scripts/run_lab.py bench --set dev $P --seeds 0,1,2 --label planner_rr200_depot_guardonly --out $E --jobs 6
python scripts/run_lab.py compare $E/dev__planner_rr200.json $E/dev__planner_rr200_depot_guard.json --prefix DEV_A --prefix DEV_B --by fuel_bin
python scripts/run_lab.py compare $E/mock__planner_rr200.json $E/mock__planner_rr200_depot_guard.json
for S in practice mock; do
  python scripts/run_lab.py bench --set $S $P --param rescue=true --seeds 0 --label guard_serial --out $E/timing --jobs 1
done
# only if every gate above passes:
python scripts/run_lab.py bench --set holdout -s planner --param iterations=200 --seeds 0,1,2 --label planner_rr200 --out $E --jobs 6 --reason "E005c: thăng hạng (champion, holdout mới)"
python scripts/run_lab.py bench --set holdout $P --param rescue=true --seeds 0,1,2 --label planner_rr200_depot_guard --out $E --jobs 6 --reason "E005c: thăng hạng"
python scripts/run_lab.py compare $E/holdout__planner_rr200.json $E/holdout__planner_rr200_depot_guard.json --prefix HO_A --prefix HO_B --by fuel_bin
```

## Sửa đổi
- **2026-11-01, đo lại 6 lần chạy bị khựng (trước khi mở holdout).**
  - Lần bench dev đầu tiên của ứng viên có `capped_days` = 6: DEV_A17 và DEV_A18, mỗi đề 3 seed, mỗi lần chạy có một ngày mất 37–38 giây. Đó đúng là 6 tiến trình chạy cùng lúc trong nhóm 6 tiến trình, khoảng 02:00 sáng.
  - Chạy lại riêng DEV_A17 thì không ngày nào quá 1,6 giây. Chạy lại cả 6 lần (cùng tham số, `--jobs 6`, lưu ở `results/rerun/`) thì mất 1,6–3,0 giây mỗi ngày, `capped_days` = 0, điểm gần như giống hệt: A17 819/817/817 → 816/813/817, A18 893/897/874 → 893/892/874.
  - Kết luận: cả máy bị khựng khoảng 36 giây, không phải lỗi code. Cổng `capped_days = 0` được xét trên 6 lần chạy lại. Kết quả thắng thua không đổi: A17 và A18 vẫn thắng champion (805,3 và 868).
  - Lần đầu ghi lệnh chạy bằng zsh, không tách được `$P`, nên không chạy gì. Đã chạy lại bằng `bash -c` đúng như mục 5.
