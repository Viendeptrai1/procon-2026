# E003a: Tìm đường theo số bước thật thay vì số ô

Viết và commit file này **trước khi** chạy trên dev. Sau đó không sửa các mục 1–5; mọi thay đổi ghi ở mục "Sửa đổi".

## 1. Giả thuyết

So với champion (`greedy`, `refuel_policy=need`), chỉ đổi **thước đo khi tìm đường**:
- **Champion:** BFS theo số ô (`HexGrid.find_path_to_any` / `find_shortest_path`). Mọi bước di chuyển được coi là tốn như nhau.
- **Ứng viên** (`path_metric=steps`): Dijkstra theo số bước thật của ngày đó. Thời gian rời ô tính theo ô xuất phát: đồng bằng 2, núi 3, đường 1 / 2 / 4 tuỳ tình trạng giao thông trong `day_state.traffics`.

Áp dụng cho cả việc chọn spot gần nhất lẫn đường đi tới spot của xe tuần tra, và cho đường đi của xe tiếp nhiên liệu. Thứ tự ưu tiên mục tiêu, cách tiếp nhiên liệu và chọn loại xe giữ nguyên.

## 2. Cơ chế

- E004: xe tuần tra của champion chạy 93–99% thời gian ở tầng nhiên liệu cao, nhưng chỉ thu 11,5 spot mỗi ngày so với khoảng 21,6 của một lộ trình tốt. Một phần nguyên nhân là BFS coi một ô núi (3 bước) bằng một ô đường (1 bước). Đường ngắn nhất theo số ô có thể dài hơn nhiều theo số bước, và "spot gần nhất" theo số ô có thể không phải spot tới sớm nhất.
- Đổi sang số bước thật thì đến mỗi spot sớm hơn, nên thu được nhiều spot hơn mỗi ngày. Dự kiến cải thiện chủ yếu ở tiêu chí 3 (số phần), vì tiêu chí 1–2 đã gần trần.
- **Rủi ro đã biết trước** ([rules.md §2](../../context/rules.md)):
  1. Đường bộ tốn 2 nhiên liệu cho 1 bước, đồng bằng 1 nhiên liệu cho 2 bước, núi 2 nhiên liệu cho 3 bước. Đường ngắn nhất theo số bước ưu tiên đường bộ nên **tốn nhiên liệu hơn mỗi bước**, có thể làm cạn bình nhiều hơn ở tầng nhiên liệu thấp.
  2. Dồn xe lên đường bộ làm **tăng tắc đường** ở các ngày sau (lưu lượng tính theo số bước dừng trên ô đường, [rules.md §6](../../context/rules.md)).

## 3. Dự đoán

1. `servings` tăng ở tầng nhiên liệu cao: dev A khoảng 407–530 và 283–406, số phần / trần chặt tăng ít nhất 0,05 so với champion (0,529 và 0,495).
2. `cumulative` không giảm đáng kể (champion đã ở 0,98).
3. **Tầng nhiên liệu thấp (A 160–282, B 60–149) có thể không cải thiện, thậm chí thua**, vì rủi ro 1. Nếu xảy ra, tỉ lệ thời gian chờ khi cạn nhiên liệu ở tầng này phải tăng so với champion (0,22). Nếu nó không tăng thì giải thích bằng nhiên liệu là sai.
4. Tỉ lệ ô đường không thông thoáng trung bình mỗi ngày tăng so với champion (đo bằng `mechanism.py`).

## 4. Tiêu chí

- **Chấp nhận (cổng mặc định):**
  - hợp lệ 100% trên mọi bộ;
  - `DEV_A` + `DEV_B`: W > L với sign test p ≤ 0,05;
  - **không tầng nào (mức × khoảng nhiên liệu) thua nhiều hơn thắng**;
  - practice và mock: W ≥ L;
  - thời gian một ngày ≤ 50% `daySeconds`.
- **Bác bỏ:** vi phạm bất kỳ điều kiện nào ở trên. Đặc biệt: nếu tầng nhiên liệu thấp thua đa số, ứng viên **không** được thăng hạng dù tổng thể thắng. Khi đó ghi một ý tưởng mới (chi phí đường đi kết hợp số bước và nhiên liệu), không vá trong E003a.

## 5. Thiết lập

- Champion: `greedy --param refuel_policy='"need"'`, label `greedy_need`.
- Ứng viên: `greedy --param refuel_policy='"need"' --param path_metric='"steps"'`, label `greedy_steps`. Solver tất định nên không cần seed.
- Ngân sách thời gian: không áp dụng (Dijkstra trên khoảng 1.000 ô, dự kiến ≤ 1 giây mỗi ngày).
- Lưới tinh chỉnh: không có.

```bash
E=experiments/E003a_step_paths/results
N='--param refuel_policy="need"'
for S in practice mock dev; do
  python scripts/run_lab.py bench --set $S -s greedy --param refuel_policy='"need"' --label greedy_need --out $E
  python scripts/run_lab.py bench --set $S -s greedy --param refuel_policy='"need"' --param path_metric='"steps"' --label greedy_steps --out $E
done
python scripts/run_lab.py compare $E/dev__greedy_need.json $E/dev__greedy_steps.json --prefix DEV_A --prefix DEV_B --by fuel_bin
python scripts/run_lab.py compare $E/dev__greedy_need.json $E/dev__greedy_steps.json --prefix DEV_S
python scripts/run_lab.py compare $E/practice__greedy_need.json $E/practice__greedy_steps.json
python scripts/run_lab.py compare $E/mock__greedy_need.json $E/mock__greedy_steps.json
python experiments/E003a_step_paths/mechanism.py     # dự đoán 3 và 4
```

## Sửa đổi

—
