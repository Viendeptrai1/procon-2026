# E003d: Cải thiện lộ trình bằng phá rồi dựng lại (ruin & recreate)

Viết và commit file này **trước khi** chạy trên dev. Sau đó không sửa các mục 1–5; mọi thay đổi ghi ở mục "Sửa đổi".

## 1. Giả thuyết

So với champion (`planner`, `iterations=0`), chỉ thêm **vòng cải thiện sau bước chèn rẻ nhất**. Mỗi vòng:
1. **Phá:** gỡ một số lượt ghé, chọn ngẫu nhiên một trong ba cách: gỡ ngẫu nhiên 10–30% số lượt; gỡ một cụm spot gần nhau; gỡ toàn bộ lộ trình của một xe.
2. **Dựng lại:** chèn rẻ nhất như champion.
3. **Giữ** lời giải mới nếu nó không tệ hơn theo thứ tự xếp hạng của ngày đó: (chuỗi mới trong trận, chuỗi trong ngày, số phần, chi phí lộ trình thấp hơn).

Số vòng cố định (`iterations`), kèm seed, để kết quả tái lập được. Giới hạn thời gian `0,4 × daySeconds` chỉ là chốt an toàn. `iterations=0` cho kết quả giống hệt champion (đã kiểm tra trên 60 đề dev trước khi viết PROTOCOL).

## 2. Cơ chế

- Chèn rẻ nhất là tham lam: một lựa chọn sớm khoá các lựa chọn sau. Phá rồi dựng lại cho phép đổi những quyết định đó (Schrimpf et al., ruin & recreate; xem chương local search trong [sổ tay đọc sách](../../docs/books/notes/hexudon_reading_map.md)).
- Sửa được các lần bỏ lỡ chuỗi của champion: 5/48 đề E003b thua 1–2 điểm loại theo ngày.
- **Rủi ro (thấy khi thăm dò trước PROTOCOL):** mục tiêu chỉ tính **ngày hiện tại**. Tìm kiếm có thể chọn lộ trình dùng hết nhiên liệu, hoặc kết thúc ở nơi xa xe tiếp nhiên liệu, khiến các ngày sau kém hơn. Trên DEV_B05, 200 vòng cho 223 phần, ít hơn 50 vòng (254). Rủi ro này lớn nhất ở tầng nhiên liệu thấp.

## 3. Dự đoán

1. Số phần / trần chặt trên dev A tăng từ 0,601 lên **≥ 0,65**.
2. Loại theo ngày không giảm (trung bình qua seed) ở ≥ 95% đề A + B.
3. Tầng nhiên liệu thấp (A 160–282, B 60–149) tăng ít hơn các tầng khác, có thể không tăng. Nếu vậy, thời gian chờ với bình rỗng ở đó tăng so với champion.
4. Thời gian một ngày tối đa ≤ 10% `daySeconds` ở 200 vòng (đo khi chạy song song 8 tiến trình).
5. Hợp lệ 100% ở mọi seed; không ngày nào phải quay về kế hoạch dự phòng; không ngày nào chạm giới hạn thời gian.

## 4. Tiêu chí

- **Chấp nhận (cổng mặc định):**
  - hợp lệ 100% trên mọi bộ và mọi seed;
  - `DEV_A` + `DEV_B` (trung bình 3 seed mỗi đề): W > L với sign test p ≤ 0,05;
  - không tầng nào (mức × khoảng nhiên liệu) thua nhiều hơn thắng;
  - practice và mock: W ≥ L;
  - thời gian một ngày ≤ 50% `daySeconds`.
- **Bác bỏ:** vi phạm bất kỳ điều kiện nào ở trên. Nếu chỉ tầng nhiên liệu thấp thua đa số thì vẫn bác bỏ, và ghi ý tưởng mới (mục tiêu có tính tới ngày sau, ví dụ giữ nhiên liệu dự phòng hoặc kết thúc gần xe tiếp nhiên liệu). Không vá trong E003d.

## 5. Thiết lập

- Champion: `planner` (`iterations=0`), label `planner`.
- Ứng viên: `planner --param iterations=200 --seeds 0,1,2`, label `planner_rr200`.
- Đường cong ngân sách (chỉ để báo cáo, không quyết định): dev A + B, seed 0, `iterations` ∈ {0, 50, 200, 800}.
- Ngân sách thật khi thi đấu (số vòng lớn, giới hạn bởi thời gian) sẽ được chọn sau từ đường cong này, trong một thí nghiệm riêng. Holdout ở đây dùng đúng cấu hình 200 vòng.

```bash
E=experiments/E003d_ruin_recreate/results
for S in practice mock dev; do
  python scripts/run_lab.py bench --set $S -s planner --out $E --jobs 8
  python scripts/run_lab.py bench --set $S -s planner --param iterations=200 --seeds 0,1,2 --label planner_rr200 --out $E --jobs 8
done
python scripts/run_lab.py compare $E/dev__planner.json $E/dev__planner_rr200.json --prefix DEV_A --prefix DEV_B --by fuel_bin
python scripts/run_lab.py compare $E/dev__planner.json $E/dev__planner_rr200.json --prefix DEV_S
python scripts/run_lab.py compare $E/practice__planner.json $E/practice__planner_rr200.json
python scripts/run_lab.py compare $E/mock__planner.json $E/mock__planner_rr200.json
python experiments/E003d_ruin_recreate/mechanism.py
python experiments/E003d_ruin_recreate/budget_curve.py
# chỉ khi qua cổng dev:
python scripts/run_lab.py bench --set holdout -s planner --out $E --jobs 8 --reason "E003d: thăng hạng"
python scripts/run_lab.py bench --set holdout -s planner --param iterations=200 --seeds 0,1,2 --label planner_rr200 --out $E --jobs 8 --reason "E003d: thăng hạng"
```

## Sửa đổi

—
