# E005: Trạm tiếp nhiên liệu giữa ngày

Viết và commit file này **trước khi** chạy trên dev. Sau đó không sửa các mục 1–5; mọi thay đổi ghi ở mục "Sửa đổi".

## 1. Giả thuyết

So với champion (`planner`, `iterations=200`), chỉ đổi **cách dùng xe tiếp nhiên liệu** (`depot=true`):

- Mỗi ngày, xe tiếp nhiên liệu chạy tới một **trạm** rồi đứng đó tới hết ngày.
- Lộ trình xe tuần tra được ghé trạm để đổ đầy bình, nếu tới sớm thì chờ.
- Cuối ngày, mỗi xe tuần tra phải còn đủ nhiên liệu để quay về trạm (**dự trữ**). Ngày cuối không cần dự trữ.

Mục tiêu theo ngày, λ, cách chọn loại xe và các phép phá của champion giữ nguyên.

## 2. Cơ chế

- **Champion:** xe tiếp nhiên liệu chỉ chạy tới nơi kết thúc của xe ít nhiên liệu nhất, nên mỗi ngày nạp tối đa một bình. Tổng nhiên liệu không thấp, nhưng phân bổ lệch: xe ít nhất thường còn 2–11 nhiên liệu và gần như đứng yên cả ngày sau. Ở Q06 seed 0, nhiên liệu nhỏ nhất cuối ngày là 135, 28, 158, 11, 37, 99, 8, 2, 2, 3; số phần ngày 8–10 là 34, 41, 38.
- **Đội dẫn đầu practice (Phenikaa 1, 2;** [bằng chứng](../../docs/evidence/2026-10-31_competitor_practice.md)**):**
  - xe tiếp nhiên liệu đứng ở vài ô trung tâm (Q09: ô 281 và 469; Q03: 562 và 537);
  - nhiều xe tuần tra được nạp đầy trong cùng một ngày;
  - xe ít nhiên liệu nhất hiếm khi dưới 30, trừ ngày cuối.
- Nạp giữa ngày ở trạm cấp được nhiều bình mỗi ngày. Ràng buộc dự trữ chặn việc xe bị bỏ kẹt xa trạm. Mức tăng dự kiến ở `servings` và ở `cumulative`, vì một xe bị kẹt cũng mất cả các chuỗi nó đáng lẽ phủ.
- **Chọn trạm:** ứng viên là ô xe tiếp nhiên liệu đang đứng, cùng 4 ô đồng bằng (không phải spot) có tổng số bước từ mọi spot nhỏ nhất, mà xe tiếp nhiên liệu tới được trong nửa ngày. Với mỗi ứng viên: dựng lộ trình bằng chèn rẻ nhất, thử thêm điểm ghé trạm cho từng xe, rồi giữ ứng viên có mục tiêu ngày tốt nhất.
- **Tìm kiếm:** 2/5 số vòng phá rồi dựng lại thêm hoặc bỏ một điểm ghé trạm của một xe; 3/5 dùng các phép phá của champion. Sau khi phá, lộ trình nào không còn khả thi thì bị cắt bớt từ cuối.
- **Kiểm tra:** kế hoạch cả ngày, gồm cả xe tiếp nhiên liệu, được chạy qua simulator. Nếu không hợp lệ thì ngày đó dùng kế hoạch của champion (`depot_fallback_days`).
- **Rủi ro:**
  1. Trạm đứng yên cả ngày, nên xe ở xa không dùng được nó.
  2. λ của champion (cần khi nạp đắt) có thể quá cao khi nạp rẻ. Đó là việc của E011; ở đây không đổi.
  3. Dự trữ có thể làm mất phần ở ngày dư nhiên liệu.
  4. Ở tầng nhiên liệu cao (407–530), tác động có thể nhỏ hoặc âm.

**Đã chạy thử trước khi viết file này (để gỡ lỗi, seed 0):** practice Q06 567 → 694, Q09 528 → 666, Q03 469 → 616 (loại theo ngày 192 → 199). Vì vậy practice **không còn là phép thử sạch**: quyết định dựa trên dev và mock; practice chỉ được báo cáo. Ngoài ra đã chạy 3 test trên DEV_A05, DEV_B01, DEV_S02 với 20 vòng, chỉ để kiểm tính hợp lệ, không xem điểm.

## 3. Dự đoán

1. Dev A: số phần / trần chặt tăng từ 0,664 lên **≥ 0,72**; mức tăng lớn nhất ở nhiên liệu 160–282.
2. Dev B: tăng từ 0,657 lên **≥ 0,70**.
3. Loại theo ngày / trần không giảm ở ≥ 90% đề A + B; tăng ở các đề nhiên liệu thấp.
4. Mock: thắng ≥ 6/8. Q18 (nhiên liệu 68) cải thiện loại theo ngày.
5. Thời gian một ngày không tăng quá 2 lần so với champion.

## 4. Tiêu chí

- **Chấp nhận (cổng mặc định):**
  - hợp lệ 100% trên mọi bộ và mọi seed; `capped_days = 0`; `depot_fallback_days` ≤ 1% số ngày trên mỗi bộ;
  - `DEV_A` + `DEV_B` (trung bình 3 seed mỗi đề): W > L, sign test p ≤ 0,05;
  - không tầng nào (mức × khoảng nhiên liệu) thua nhiều hơn thắng;
  - mock: W ≥ L. Practice: chỉ báo cáo (xem mục 2);
  - thời gian một ngày khi chạy tuần tự trên practice + mock ≤ 50% `daySeconds`.
- **Bác bỏ:** vi phạm bất kỳ điều kiện nào ở trên.
- **Nếu chỉ tầng nhiên liệu cao làm hỏng cổng:** bác bỏ E005 như đã định nghĩa. Ghi lại ý tưởng "bật trạm theo nhu cầu nhiên liệu của bản đồ" để làm thành một thí nghiệm mới, quyết định bằng dữ liệu bản đồ, không bằng hằng số tầng.
- Nếu được chấp nhận: mở holdout một lần để xác nhận, rồi kiểm trên server (practice, có người dùng đồng ý).

## 5. Thiết lập

- Champion: dùng lại kết quả `planner_rr200` (3 seed) của E010, gốc từ E008. Thay đổi trong `route_planner.py` không đổi hành vi của champion:
  - `fill` gọi `insert`;
  - `copy` dùng `type(self)`;
  - `visit_sets` bỏ qua điểm không phải spot;
  - bản đồ thương hiệu chỉ cập nhật sau khi kế hoạch qua kiểm tra (chỉ khác ở ngày phải quay về dự phòng; champion có 0 ngày như vậy).

  Đã kiểm lại: Q06 và Q09 seed 0 cho đúng 567 và 528 như E010.
- Ứng viên: `planner --param iterations=200 --param depot=true --seeds 0,1,2`, label `planner_rr200_depot`.
- Thời gian: một lần chạy tuần tự (`--jobs 1`, seed 0) trên practice + mock.
- Không lưới tinh chỉnh.

```bash
E=experiments/E005_refuel_depot/results
mkdir -p $E && cp experiments/E010_time_budget/results/*__planner_rr200.json $E/
for S in dev practice mock; do
  python scripts/run_lab.py bench --set $S -s planner --param iterations=200 --param depot=true --seeds 0,1,2 --label planner_rr200_depot --out $E --jobs 6
done
python scripts/run_lab.py compare $E/dev__planner_rr200.json $E/dev__planner_rr200_depot.json --prefix DEV_A --prefix DEV_B --by fuel_bin
python scripts/run_lab.py compare $E/dev__planner_rr200.json $E/dev__planner_rr200_depot.json --prefix DEV_S
python scripts/run_lab.py compare $E/mock__planner_rr200.json $E/mock__planner_rr200_depot.json
python scripts/run_lab.py compare $E/practice__planner_rr200.json $E/practice__planner_rr200_depot.json
for S in practice mock; do
  python scripts/run_lab.py bench --set $S -s planner --param iterations=200 --param depot=true --seeds 0 --label depot_serial --out $E/timing --jobs 1
done
```

## Sửa đổi
