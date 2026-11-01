# E011: Giá nhiên liệu theo trạm (λ của kế hoạch có trạm)

Viết và commit file này **trước khi** chạy trên dev. Sau đó không sửa các mục 1–5; mọi thay đổi ghi ở mục "Sửa đổi".

## 1. Giả thuyết

So với champion E005c (`planner`, `iterations=200, depot, rescue, guard`), chỉ đổi λ, tức giá nhiên liệu khi tìm đường và khi tính chi phí lộ trình, **trong kế hoạch có trạm** (`depot_lam=true`):

- Cũ: λ = `daySteps[d]` × số xe tuần tra / `fuelLimits`, tức một bình đắt ngang cả một ngày đi của cả đội. Giả định này hợp lý khi mỗi ngày chỉ nạp được tối đa một bình.
- Mới: λ' = 2 × (số bước trung bình từ mỗi spot tới ô đồng bằng trung tâm nhất) / `fuelLimits`, tức chi phí của một lần vòng về trạm, chia cho lượng nhiên liệu nó mang lại. Tính từ bản đồ và tình trạng đường của ngày; không có tham số tự do.
- Kế hoạch không trạm của chốt chặn **giữ λ cũ**. Chốt chặn vẫn chọn kế hoạch tốt hơn theo thứ tự xếp hạng.

## 2. Cơ chế

- Từ E004, E010 và lần chạy thử ngày 1 (31/10): ở ngày 1, khi nhiên liệu chưa ràng buộc, bỏ λ thì số phần tăng (Q06 53 → 56, Q09 50 → 53–55). Đội dẫn đầu practice đạt 57 ở cả hai câu.
- Khi đã có trạm, một bình chỉ tốn khoảng 40–50 bước vòng đường, không phải cả ngày. λ cũ phạt nhiên liệu nặng gấp khoảng 8–12 lần, nên ép xe đi đường chậm (đồng bằng 2 bước) thay cho đường bộ (1 bước, 2 nhiên liệu).
- Giá trị trên practice: Q06 λ 1,95 → 0,25; Q09 1,97 → 0,23; Q03 2,91 → 0,26.
- **Đã chạy thử trước khi viết file này** (seed 0, các đề đã dùng để gỡ lỗi): Q06 708 → 733 (ngày 1: 53 → 55), Q09 666 → 681.
- **Rủi ro:**
  1. Đi đường bộ nhiều hơn làm tăng tắc đường do chính đội mình gây ra. Bench dùng mẫu số 1, tức trường hợp xấu nhất.
  2. Tiêu nhiều nhiên liệu hơn, nên phải ghé trạm nhiều hơn.
  3. Ở tầng nhiên liệu thấp, kho thiếu hụt có thể lộ ra muộn (bài học E010).

## 3. Dự đoán

1. Dev A: số phần / trần chặt từ 0,720 lên **≥ 0,735**. Dev B: từ 0,804 lên **≥ 0,81**.
2. Loại theo ngày / trần không giảm quá 0,001 trên dev A và dev B.
3. Thắng phần lớn nhờ `servings`; thắng ở cả ba khoảng nhiên liệu của tầng A.

## 4. Tiêu chí

- **Chấp nhận (cổng mặc định, như E005c):**
  - hợp lệ 100%; `capped_days = 0`; `depot_fallback_days` ≤ 1%;
  - `DEV_A` + `DEV_B` (trung bình 3 seed): W > L với p ≤ 0,05; không tầng nào thua nhiều hơn thắng;
  - mock W ≥ L. Practice chỉ báo cáo (đã dùng để gỡ lỗi);
  - thời gian tuần tự trên practice + mock ≤ 50% `daySeconds`;
  - holdout (seed 3001; mới phục vụ 1 lần thăng hạng, E005c) mở một lần cho ứng viên: `HO_A` + `HO_B` W > L với p ≤ 0,05, và không tầng nào thua nhiều hơn thắng.
- **Bác bỏ:** vi phạm bất kỳ điều kiện nào.
- **Nếu qua:** kiểm trên server practice (cần người dùng đồng ý), rồi thăng hạng.

## 5. Thiết lập

- Champion: kết quả `planner_rr200_depot_guard` của E005c (dev, practice, mock, holdout). Trong file dev, 6 bản ghi DEV_A17 và DEV_A18 bị máy khựng được thay bằng kết quả chạy lại (`capped_days` = 0), xem mục Sửa đổi của E005c.
- Ứng viên: champion cộng `--param depot_lam=true`, label `planner_rr200_depot_guard_lam`, 3 seed, `--jobs 6`. Chạy bằng `bash`.
- Không lưới tinh chỉnh.

```bash
E=experiments/E011_depot_lambda/results
P="-s planner --param iterations=200 --param depot=true --param rescue=true --param guard=true --param depot_lam=true"
for S in dev practice mock; do
  python scripts/run_lab.py bench --set $S $P --seeds 0,1,2 --label planner_rr200_depot_guard_lam --out $E --jobs 6
done
python scripts/run_lab.py compare $E/dev__planner_rr200_depot_guard.json $E/dev__planner_rr200_depot_guard_lam.json --prefix DEV_A --prefix DEV_B --by fuel_bin
python scripts/run_lab.py compare $E/mock__planner_rr200_depot_guard.json $E/mock__planner_rr200_depot_guard_lam.json
for S in practice mock; do
  python scripts/run_lab.py bench --set $S $P --seeds 0 --label lam_serial --out $E/timing --jobs 1
done
# only if every gate above passes:
python scripts/run_lab.py bench --set holdout $P --seeds 0,1,2 --label planner_rr200_depot_guard_lam --out $E --jobs 6 --reason "E011: thăng hạng"
python scripts/run_lab.py compare $E/holdout__planner_rr200_depot_guard.json $E/holdout__planner_rr200_depot_guard_lam.json --prefix HO_A --prefix HO_B --by fuel_bin
```

## Sửa đổi
