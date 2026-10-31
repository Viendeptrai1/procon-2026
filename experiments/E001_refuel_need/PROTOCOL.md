# E001: Chọn xe tiếp nhiên liệu theo nhu cầu nhiên liệu cả trận

Viết và commit file này **trước khi** chạy trên dev. Sau đó không sửa các mục 1–5; mọi thay đổi ghi ở mục "Sửa đổi".

## 1. Giả thuyết

So với champion (`greedy`, mặc định `refuel_policy=threshold`), chỉ đổi một quyết định: số xe tiếp nhiên liệu.
- **Champion:** có đúng một xe tiếp nhiên liệu khi và chỉ khi có ≥ 4 xe và `fuelLimits < 250`.
- **Ứng viên** (`refuel_policy=need`): có đúng một xe tiếp nhiên liệu khi và chỉ khi nhiên liệu ước tính cho cả trận vượt `fuelLimits`. Ước tính bằng `sum(daySteps)` × số nhiên liệu trung bình mỗi bước, tính theo tỉ lệ địa hình đi được của bản đồ, coi đường là thông thoáng ([`GreedyBfsSolver.match_fuel_need`](../../src/solvers/greedy_bfs.py)).

Mọi thứ khác giữ nguyên: xe nào làm xe tiếp nhiên liệu (xe cuối danh sách), cách xe đó di chuyển, và cách xe tuần tra chọn spot.

**Ghi chú trung thực:** trên mọi đề của practice, mock, dev và holdout, nhu cầu ước tính lớn hơn `fuelLimits` từ 1,36 tới hơn 5 lần. Vì vậy trên các bộ đề hiện có, ứng viên tương đương với **"luôn có một xe tiếp nhiên liệu"**. Công thức nhu cầu chỉ khác quy tắc đó trên những đề nhiên liệu cực lớn mà mình chưa thấy.

## 2. Cơ chế

- Trên đề mức A, một xe tuần tra đang di chuyển tốn khoảng 0,95 nhiên liệu mỗi bước, và cả trận có khoảng 1.500 bước, trong khi bình chứa chỉ 160–530. Không có xe tiếp nhiên liệu, các xe tuần tra cạn bình sau khoảng 2–4 ngày và đứng yên những ngày còn lại. Luật: một xe tuần tra chỉ được nạp khi đứng chung ô với xe tiếp nhiên liệu ([rules.md §4](../../context/rules.md)).
- Bằng chứng: ở E000, đề có xe tiếp nhiên liệu đạt khoảng 0,95 trần loại theo ngày, còn đề không có chỉ đạt 0,33–0,48. Biểu đồ theo ngày trong [bằng chứng 31/10](../../docs/evidence/2026-10-31_instance_realism.md) cho thấy số loại mỗi ngày tụt về gần 0 từ ngày 4–5.
- Cái giá: mất một xe tuần tra, nên mỗi ngày gom được ít phần hơn. Trên đề 4 xe, chỉ còn 3 xe tuần tra.

## 3. Dự đoán

1. Đề có quyết định giống champion (đã có xe tiếp nhiên liệu) cho **kết quả giống hệt**, tức hoà, vì solver tất định.
2. Trên các đề có quyết định khác champion:
   - **Thắng ở đa số đề**, quyết định bởi `cumulative`;
   - `distinct` không giảm ở đề nào.
3. `cumulative/ceiling` của mức A trên dev tăng từ 0,505 lên **≥ 0,80**. Cụ thể, các tầng nhiên liệu 283–406 và 407–530 tăng từ 0,35 / 0,48 lên ≥ 0,80.
4. Mức B trên dev không đổi, vì greedy đã có xe tiếp nhiên liệu ở mọi đề mức B.
5. Kiểm tra cơ chế: trên các đề có quyết định thay đổi, tỉ lệ số loại thu được mỗi ngày trong 5 ngày cuối của đề 10 ngày đạt ≥ 0,8 (champion: gần 0).

## 4. Tiêu chí

- **Chấp nhận:**
  - hợp lệ 100% trên mọi bộ;
  - `DEV_A` + `DEV_B`: W > L, sign test p ≤ 0,05;
  - không có tầng (mức × khoảng nhiên liệu) nào thua nhiều hơn thắng;
  - practice và mock: W ≥ L;
  - thời gian một ngày ≤ 50% `daySeconds`.
- **Bác bỏ:**
  - `DEV_A` + `DEV_B`: W ≤ L hoặc p > 0,05; hoặc
  - có đề nào không hợp lệ; hoặc
  - dự đoán 5 sai: 5 ngày cuối vẫn dưới 0,5. Khi đó cơ chế không như mô tả, dù điểm có tăng.
- **Stress** (`DEV_S`): chỉ yêu cầu hợp lệ 100%. Số trận thua được báo cáo, kèm giải thích; dự kiến có thể thua trên đề 3 xe, vì khi đó chỉ còn 2 xe tuần tra.

## 5. Thiết lập

- Champion: `greedy` (`refuel_policy=threshold`), label `greedy`.
- Ứng viên: `greedy --param refuel_policy='"need"'`, label `greedy_need`. Solver tất định nên không cần seed.
- Ngân sách thời gian: không áp dụng, greedy chạy ≤ 0,01 giây mỗi ngày.
- Lưới tinh chỉnh: không có.
- Lệnh chạy:

```bash
E=experiments/E001_refuel_need/results
for S in practice mock dev; do
  python scripts/run_lab.py bench --set $S -s greedy --out $E
  python scripts/run_lab.py bench --set $S -s greedy --param refuel_policy='"need"' --label greedy_need --out $E
done
python scripts/run_lab.py compare $E/dev__greedy.json $E/dev__greedy_need.json --prefix DEV_A --prefix DEV_B --by fuel_bin
python scripts/run_lab.py compare $E/dev__greedy.json $E/dev__greedy_need.json --prefix DEV_S
python scripts/run_lab.py compare $E/practice__greedy.json $E/practice__greedy_need.json
python scripts/run_lab.py compare $E/mock__greedy.json $E/mock__greedy_need.json
python experiments/E001_refuel_need/mechanism.py      # dự đoán 5
# chỉ khi qua cổng dev:
python scripts/run_lab.py bench --set holdout -s greedy --out $E --reason "E001: thăng hạng"
python scripts/run_lab.py bench --set holdout -s greedy --param refuel_policy='"need"' --label greedy_need --out $E --reason "E001: thăng hạng"
```

## Sửa đổi

—
