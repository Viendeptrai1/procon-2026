# E003b: Xếp lộ trình cả ngày bằng chèn rẻ nhất

Viết và commit file này **trước khi** chạy trên dev. Sau đó không sửa các mục 1–5; mọi thay đổi ghi ở mục "Sửa đổi".

## 1. Giả thuyết

So với champion (`greedy`, `refuel_policy=need`, `path_metric=steps_fuel`), chỉ đổi **cách xe tuần tra chọn spot**:
- **Champion:** mỗi xe tự chọn "mục tiêu gần nhất kế tiếp" theo từng bước, các xe được xử lý lần lượt.
- **Ứng viên** ([`planner`](../../src/solvers/route_planner.py)): xếp lộ trình cả ngày cho **cả đội cùng lúc** bằng chèn rẻ nhất. Thứ tự ưu tiên theo luật xếp hạng: chuỗi chưa gặp trong trận, rồi chuỗi chưa có trong ngày, rồi thêm spot để tăng số phần. Mỗi lộ trình phải vừa số bước của ngày và nhiên liệu hiện có của xe; mỗi xe ghé mỗi spot tối đa một lần; tổng lượt ghé mỗi spot không vượt kho.

Giữ nguyên từ champion:
- chọn loại xe (`need`);
- chi phí chặng `bước + λ·nhiên liệu` với λ = S_d × số xe tuần tra / bình chứa;
- cách xe tiếp nhiên liệu di chuyển (hàm `_plan_refuel` dùng chung, đã kiểm tra champion cho kết quả giống hệt trên 60 đề dev sau khi tách hàm).

Kế hoạch được tự kiểm tra từng nước đi trước khi nộp; nếu sai thì quay về kế hoạch của champion cho ngày đó. Số lần quay về được đếm.

## 2. Cơ chế

- E004: một lộ trình chèn rẻ nhất cho một xe đạt khoảng 21,6 spot mỗi ngày, trong khi champion E003c đạt 10,9–14,4. Chọn từng mục tiêu gần nhất không xếp được thứ tự tốt, và xe sau không biết xe trước đã định đi đâu, nên các xe chạy trùng vùng.
- Chèn rẻ nhất trên cả đội vừa xếp thứ tự, vừa chia spot giữa các xe.
- **Rủi ro:**
  1. Lộ trình dùng hết nhiên liệu trong ngày (ràng buộc nhiên liệu ≤ bình hiện có). Ngày sau có thể bắt đầu với bình rỗng nếu xe tiếp nhiên liệu không tới kịp; champion cũng chịu rủi ro này, nhưng chạy ít hơn nên ít bị hơn.
  2. Chèn rẻ nhất có thể bỏ lỡ một chuỗi trong ngày nếu spot của chuỗi đó chỉ vừa ngân sách theo một thứ tự khác. Ở thử nghiệm nhanh trước khi viết PROTOCOL, DEV_B01 thua 1 điểm loại theo ngày.

## 3. Dự đoán

1. Số phần / trần chặt trên dev A tăng từ 0,515 lên **≥ 0,58**, ở cả ba tầng nhiên liệu.
2. Loại theo ngày không giảm ở đa số đề (thắng hoặc hoà về `cumulative` ở ≥ 80% số đề A + B).
3. Thời gian một ngày tối đa ≤ 5% `daySeconds`.
4. Không ngày nào phải quay về kế hoạch của champion (`fallback_days = 0`).

## 4. Tiêu chí

- **Chấp nhận (cổng mặc định):**
  - hợp lệ 100% trên mọi bộ;
  - `DEV_A` + `DEV_B`: W > L với sign test p ≤ 0,05;
  - không tầng nào (mức × khoảng nhiên liệu) thua nhiều hơn thắng;
  - practice và mock: W ≥ L;
  - thời gian một ngày ≤ 50% `daySeconds`.
- **Bác bỏ:** vi phạm bất kỳ điều kiện nào ở trên. Nếu dự đoán 4 sai (có ngày phải quay về), phải giải thích nguyên nhân trước khi thăng hạng.

## 5. Thiết lập

- Champion: `greedy --param refuel_policy='"need"' --param path_metric='"steps_fuel"'`, label `greedy_sf`.
- Ứng viên: `planner`, không tham số, tất định (không seed).
- Không lưới tinh chỉnh.

```bash
E=experiments/E003b_route_insertion/results
for S in practice mock dev; do
  python scripts/run_lab.py bench --set $S -s greedy --param refuel_policy='"need"' --param path_metric='"steps_fuel"' --label greedy_sf --out $E
  python scripts/run_lab.py bench --set $S -s planner --out $E
done
python scripts/run_lab.py compare $E/dev__greedy_sf.json $E/dev__planner.json --prefix DEV_A --prefix DEV_B --by fuel_bin
python scripts/run_lab.py compare $E/dev__greedy_sf.json $E/dev__planner.json --prefix DEV_S
python scripts/run_lab.py compare $E/practice__greedy_sf.json $E/practice__planner.json
python scripts/run_lab.py compare $E/mock__greedy_sf.json $E/mock__planner.json
python experiments/E003b_route_insertion/mechanism.py
# chỉ khi qua cổng dev:
python scripts/run_lab.py bench --set holdout -s greedy --param refuel_policy='"need"' --param path_metric='"steps_fuel"' --label greedy_sf --out $E --reason "E003b: thăng hạng"
python scripts/run_lab.py bench --set holdout -s planner --out $E --reason "E003b: thăng hạng"
```

## Sửa đổi

—
