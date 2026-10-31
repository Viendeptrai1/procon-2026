# E003c: Chi phí đường đi kết hợp số bước và nhiên liệu

Viết và commit file này **trước khi** chạy trên dev. Sau đó không sửa các mục 1–5; mọi thay đổi ghi ở mục "Sửa đổi".

## 1. Giả thuyết

So với champion (`greedy`, `refuel_policy=need`, tìm đường BFS theo số ô), chỉ đổi **chi phí khi tìm đường của xe tuần tra** (`path_metric=steps_fuel`):
- Chi phí rời ô u = `bước(u) + λ_d · nhiên liệu(u)`, trong đó `bước(u)` tính theo giao thông của ngày, `nhiên liệu(u)` là 1 với đồng bằng và 2 với đường hoặc núi.
- **λ_d = S_d · P / fuelLimits**, với S_d là số bước của ngày d và P là số xe tuần tra. λ không có tham số tự do.
- Xe tiếp nhiên liệu không tốn nhiên liệu nên tìm đường theo số bước (λ = 0).

Mọi thứ khác giữ nguyên.

## 2. Cơ chế

- **Lý do chọn λ.** Mỗi xe tuần tra có hai nguồn lực mỗi ngày: S_d bước, và khoảng F/P nhiên liệu (một xe tiếp nhiên liệu nạp được cho khoảng một xe mỗi ngày). Đo mỗi chi phí theo tỉ lệ ngân sách của nguồn lực đó cho `bước/S_d + nhiên liệu/(F/P)`, tỉ lệ thuận với `bước + λ_d · nhiên liệu`. Đây là cách xử lý chuẩn cho bài toán nhiều ràng buộc tài nguyên (surrogate relaxation).
- **Nhiên liệu dư** (λ nhỏ, ví dụ 0,4): đường bộ là lựa chọn rẻ nhất, gần giống E003a. Giữ được phần thắng của E003a ở tầng nhiên liệu cao.
- **Nhiên liệu khan hiếm** (λ lớn, ví dụ 5): đồng bằng (7) rẻ hơn đường (11) và núi (13). Xe tránh đường bộ, nên tránh được cả lỗi cạn bình lẫn tắc đường mà E003a gặp.
- Trên các bộ đề hiện có, λ theo ngày trải từ 0,37 tới 10,2 (trung vị khoảng 1,9).

## 3. Dự đoán

1. **Tầng nhiên liệu thấp (A 160–282, B 60–149):** ứng viên không thua champion (W ≥ L), và thời gian chờ với bình rỗng không tăng quá 0,02 so với champion (khác với E003a, nơi nó tăng 0,08–0,10).
2. **Tầng nhiên liệu cao (A 407–530):** W > L. Mức tăng số phần có thể nhỏ hơn E003a (+0,066), vì λ ở tầng này vẫn khoảng 1, chưa thuần số bước.
3. Tắc đường tăng ít hơn E003a ở tầng nhiên liệu thấp.

## 4. Tiêu chí

- **Chấp nhận (cổng mặc định):**
  - hợp lệ 100% trên mọi bộ;
  - `DEV_A` + `DEV_B`: W > L với sign test p ≤ 0,05;
  - không tầng nào (mức × khoảng nhiên liệu) thua nhiều hơn thắng;
  - practice và mock: W ≥ L;
  - thời gian một ngày ≤ 50% `daySeconds`.
- **Bác bỏ:** vi phạm bất kỳ điều kiện nào ở trên; hoặc dự đoán 1 sai về cơ chế (thời gian chờ với bình rỗng ở tầng thấp tăng > 0,02), kể cả khi điểm qua cổng.

## 5. Thiết lập

- Champion: `greedy --param refuel_policy='"need"'`, label `greedy_need`.
- Ứng viên: thêm `--param path_metric='"steps_fuel"'`, label `greedy_sf`.
- Tham chiếu (không dùng để quyết định): E003a `greedy_steps`, chạy lại trên cùng commit để so cơ chế.
- Không seed, không lưới tinh chỉnh, không ngân sách thời gian riêng.

```bash
E=experiments/E003c_fuel_aware_paths/results
for S in practice mock dev; do
  python scripts/run_lab.py bench --set $S -s greedy --param refuel_policy='"need"' --label greedy_need --out $E
  python scripts/run_lab.py bench --set $S -s greedy --param refuel_policy='"need"' --param path_metric='"steps_fuel"' --label greedy_sf --out $E
done
python scripts/run_lab.py compare $E/dev__greedy_need.json $E/dev__greedy_sf.json --prefix DEV_A --prefix DEV_B --by fuel_bin
python scripts/run_lab.py compare $E/dev__greedy_need.json $E/dev__greedy_sf.json --prefix DEV_S
python scripts/run_lab.py compare $E/practice__greedy_need.json $E/practice__greedy_sf.json
python scripts/run_lab.py compare $E/mock__greedy_need.json $E/mock__greedy_sf.json
python experiments/E003c_fuel_aware_paths/mechanism.py
# chỉ khi qua cổng dev:
python scripts/run_lab.py bench --set holdout -s greedy --param refuel_policy='"need"' --label greedy_need --out $E --reason "E003c: thăng hạng"
python scripts/run_lab.py bench --set holdout -s greedy --param refuel_policy='"need"' --param path_metric='"steps_fuel"' --label greedy_sf --out $E --reason "E003c: thăng hạng"
```

## Sửa đổi

—
