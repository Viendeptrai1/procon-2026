# E005b: Trạm tiếp nhiên liệu, code nhanh hơn

Viết và commit file này **trước khi** chạy trên dev. Sau đó không sửa các mục 1–5; mọi thay đổi ghi ở mục "Sửa đổi".

## 1. Giả thuyết

Thuật toán **giống hệt** [E005](../E005_refuel_depot/PROTOCOL.md) (`planner`, `iterations=200`, `depot=true`). Chỉ khác ở `DepotRoutes.best_insertion`: mỗi bảng khoảng cách được tra một lần cho mỗi điểm, thay vì gọi `leg()` cho mỗi vị trí chèn, còn các phép tính giữ nguyên thứ tự. E005 bị bác bỏ **chỉ** vì chạm chốt thời gian ở DEV_S01. Bản này phải ra kết quả giống hệt mà không chạm chốt.

## 2. Cơ chế

- Profile E005 trên DEV_S01: `best_insertion` chiếm 85% thời gian, với 42 triệu lần gọi `leg()`.
- Đã kiểm trước khi viết file này:
  - 10 lần chạy (practice Q03, Q06, Q09 và mock Q11, Q18; seed 0 và 1) cho đúng điểm của E005;
  - DEV_S01 seed 0 chạy tuần tự còn 7,5 giây mỗi ngày (E005 mất 12,03 giây), `capped_days` = 0.
- Kết quả của E005 đã được xem, nên E005b **không phải** phép thử mù cho thuật toán. Phép thử độc lập là **holdout**, chưa mở cho thí nghiệm này, sẽ mở một lần nếu E005b qua cổng.

## 3. Dự đoán

1. Mọi cặp (đề, seed) mà E005 không chạm chốt cho đúng (distinct, cumulative, servings) như E005.
2. DEV_S01 đổi nhẹ, vì E005 bị cắt giữa chừng ở đó.
3. `capped_days` = 0 trên mọi bộ.
4. Vì vậy các cổng điểm cho cùng kết luận như E005: dev A + B khoảng 41 W / 7 L.

## 4. Tiêu chí

- **Chấp nhận:**
  - (a) mọi cặp (đề, seed) không chạm chốt ở E005 cho kết quả giống hệt;
  - (b) `capped_days = 0` trên dev, practice, mock;
  - (c) mọi cổng của E005: hợp lệ 100%; `depot_fallback_days` ≤ 1%; dev A + B W > L với p ≤ 0,05; không tầng nào thua nhiều hơn thắng; mock W ≥ L; thời gian tuần tự trên practice + mock ≤ 50% `daySeconds`.
- **Bác bỏ:** vi phạm bất kỳ điều kiện nào. Nếu (a) trượt nghĩa là code nhanh đã đổi hành vi: tìm lỗi rồi làm lại, không thăng hạng.
- **Nếu qua:** mở holdout một lần (`--reason "E005b promotion"`). Holdout phải có W > L với p ≤ 0,05 trên `HO_A` + `HO_B`, và không tầng nào thua nhiều hơn thắng. Sau đó kiểm trên server practice (cần người dùng đồng ý), rồi thăng hạng.

## 5. Thiết lập

- Champion: `planner_rr200` (chép từ E005, gốc E010).
- Ứng viên: `planner --param iterations=200 --param depot=true --seeds 0,1,2`, label `planner_rr200_depot`, chạy song song 6 tiến trình như E005.
- Không lưới tinh chỉnh.

```bash
E=experiments/E005b_refuel_depot_fast/results
mkdir -p $E && cp experiments/E005_refuel_depot/results/*__planner_rr200.json $E/
for S in dev practice mock; do
  python scripts/run_lab.py bench --set $S -s planner --param iterations=200 --param depot=true --seeds 0,1,2 --label planner_rr200_depot --out $E --jobs 6
done
# (a) identical to E005 where E005 was not capped: compare record by record
python scripts/run_lab.py compare $E/dev__planner_rr200.json $E/dev__planner_rr200_depot.json --prefix DEV_A --prefix DEV_B --by fuel_bin
python scripts/run_lab.py compare $E/mock__planner_rr200.json $E/mock__planner_rr200_depot.json
for S in practice mock; do
  python scripts/run_lab.py bench --set $S -s planner --param iterations=200 --param depot=true --seeds 0 --label depot_serial --out $E/timing --jobs 1
done
# if accepted (champion holdout from E003d: same fingerprint 9c15f0df70839fee, seeds 0-2; planner behaviour unchanged since 9cd912b):
cp experiments/E003d_ruin_recreate/results/holdout__planner_rr200.json $E/
python scripts/run_lab.py bench --set holdout -s planner --param iterations=200 --param depot=true --seeds 0,1,2 --label planner_rr200_depot --out $E --jobs 6 --reason "E005b promotion"
python scripts/run_lab.py compare $E/holdout__planner_rr200.json $E/holdout__planner_rr200_depot.json --prefix HO_A --prefix HO_B --by fuel_bin
```

## Sửa đổi
