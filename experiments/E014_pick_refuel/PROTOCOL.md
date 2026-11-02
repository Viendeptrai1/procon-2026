# E014: Chọn xe nào làm xe tiếp nhiên liệu

Viết và commit file này **trước khi** chạy trên dev. Sau đó không sửa các mục 1–5; mọi thay đổi ghi ở mục "Sửa đổi".

## 1. Giả thuyết

So với champion E013 (`planner`, `iterations=200, depot, rescue, guard, depot_lam, beam=200`), chỉ thêm `pick_refuel=true`.

- Champion dùng quy tắc `need` để quyết định có xe tiếp nhiên liệu hay không; quy tắc này không đổi.
- Nếu có, champion luôn chọn **xe cuối**. Ứng viên thử lần lượt từng xe làm xe tiếp nhiên liệu, lập kế hoạch ngày 1 bằng một planner rẻ hơn (50 vòng, beam 100), rồi chọn phương án có (loại hôm nay, số phần) cao nhất. Hòa thì giữ xe đứng sau, tức ưu tiên lựa chọn cũ.

## 2. Cơ chế

- Xe nào làm xe tiếp nhiên liệu quyết định bộ ô xuất phát của các xe tuần tra.
- Đội dẫn đầu practice không luôn chọn xe cuối: ở Q09 họ chọn xe 0, ở Q06 xe 4 ([bằng chứng](../../docs/evidence/2026-10-31_competitor_practice.md)).
- Lần chạy thử ngày 1 (31/10) cho thấy chọn khác xe làm ngày 1 chênh ±2–3 phần.
- **Đã chạy thử trước khi viết file này** (seed 0, các đề đã dùng để gỡ lỗi):
  - ngày 1: Q06 54 → 57, Q09 52 → 55, Q03 68 → 68 (Phenikaa: 57, 55, 69);
  - cả trận: Q06 743 → 744, Q09 711 → 693, Q03 657 → 657.
  - Seed của champion trên Q09 dao động 691–711, nên một seed không đủ kết luận.
- Thời gian: chọn xe chạy một lần trước trận, trong cửa sổ chọn xe (≥ 30 giây). Mỗi phương án tốn khoảng 0,3–1 giây; với 3–8 xe, tổng cộng dưới 10 giây.
- **Rủi ro:**
  1. Chỉ nhìn ngày 1 là thiển cận. Vị trí xe tiếp nhiên liệu ảnh hưởng cả trận, vì trạm ngày 1 bắt đầu từ đó.
  2. Planner rẻ có thể xếp hạng các phương án khác với planner thật.

## 3. Dự đoán

1. Dev A + B: W ≥ L. Số phần / trần chặt thay đổi trong khoảng ±0,005.
2. Loại theo ngày không đổi.

Đây là thí nghiệm có khả năng không thắng rõ: mức chênh ở ngày 1 nhỏ so với nhiễu của cả trận.

## 4. Tiêu chí

- **Chấp nhận (cổng mặc định):**
  - hợp lệ 100%; `capped_days = 0`; `depot_fallback_days` ≤ 1%;
  - `DEV_A` + `DEV_B` (trung bình 3 seed): W > L với p ≤ 0,05; không tầng nào thua nhiều hơn thắng;
  - mock W ≥ L. Practice chỉ báo cáo;
  - thời gian chọn xe khi chạy tuần tự (`select_agent_types`) trên practice + mock < 50% `agent_selection_time_limit`;
  - holdout (seed 4001) mở một lần cho ứng viên: `HO_A` + `HO_B` W > L với p ≤ 0,05; không tầng nào thua nhiều hơn thắng.
- **Bác bỏ:** vi phạm bất kỳ điều kiện nào.

## 5. Thiết lập

- Champion: `planner_rr200_depot_guard_lam_beam`, kết quả từ E013 (dev, practice, mock, holdout).
- Ứng viên: champion cộng `--param pick_refuel=true`, label `planner_rr200_depot_guard_lam_beam_pick`, 3 seed, `--jobs 6`, chạy bằng `bash`.
- Thời gian chọn xe: đo bằng script `experiments/E014_pick_refuel/time_select.py` trên practice + mock.

```bash
E=experiments/E014_pick_refuel/results
mkdir -p $E && cp experiments/E013_beam_starts/results/{dev,practice,mock,holdout}__planner_rr200_depot_guard_lam_beam.json $E/
P="-s planner --param iterations=200 --param depot=true --param rescue=true --param guard=true --param depot_lam=true --param beam=200 --param pick_refuel=true"
for S in dev practice mock; do
  python scripts/run_lab.py bench --set $S $P --seeds 0,1,2 --label planner_rr200_depot_guard_lam_beam_pick --out $E --jobs 6
done
C=planner_rr200_depot_guard_lam_beam; N=planner_rr200_depot_guard_lam_beam_pick
python scripts/run_lab.py compare $E/dev__$C.json $E/dev__$N.json --prefix DEV_A --prefix DEV_B --by fuel_bin
python scripts/run_lab.py compare $E/mock__$C.json $E/mock__$N.json
python experiments/E014_pick_refuel/time_select.py
# only if every gate above passes:
python scripts/run_lab.py bench --set holdout $P --seeds 0,1,2 --label $N --out $E --jobs 6 --reason "E014: thăng hạng"
python scripts/run_lab.py compare $E/holdout__$C.json $E/holdout__$N.json --prefix HO_A --prefix HO_B --by fuel_bin
```

## Sửa đổi
