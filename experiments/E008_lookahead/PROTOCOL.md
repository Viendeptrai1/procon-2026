# E008: Lộ trình có nhìn trước ngày mai (phủ chuỗi)

Viết và commit file này **trước khi** chạy trên dev. Sau đó không sửa các mục 1–5; mọi thay đổi ghi ở mục "Sửa đổi".

## 1. Giả thuyết

So với champion (`planner`, `iterations=200`), chỉ đổi **cách so sánh hai lời giải trong vòng phá rồi dựng lại** (`lookahead=True`):
- **Champion:** (chuỗi mới trong trận, số loại hôm nay, số phần hôm nay, −chi phí).
- **Ứng viên:** (chuỗi mới hôm nay + **ngày mai**, số loại hôm nay + **ngày mai**, số phần hôm nay, −chi phí).
- **Ước lượng ngày mai:** chèn rẻ nhất (không tìm kiếm) với:
  - `daySteps` thật của ngày mai (biết từ đầu trận);
  - mỗi xe bắt đầu ở nơi kết thúc hôm nay, với nhiên liệu còn lại; xe ít nhiên liệu nhất coi như được nạp đầy (xe tiếp nhiên liệu luôn nhắm tới nó);
  - khoảng cách giữ nguyên như hôm nay;
  - xe kết thúc trên spot thì được thu miễn phí ở bước 1 ngày mai, nên ý tưởng đậu xe (E002) được tính tự nhiên.
- Ngày cuối trận: không có ngày mai, chấm như champion.

**Lịch sử thiết kế, trước khi viết PROTOCOL** (thăm dò trên Q03, Q04, DEV_A30, DEV_B05, seed 0):
- Phương án 1, cộng cả số phần ngày mai: Q03 tăng loại 192 lên 195 nhưng số phần giảm 469 xuống 373; DEV_A30 giảm 916 xuống 826. **Bỏ**, vì ước lượng ngày mai không có tìm kiếm nên thấp hơn thực tế, và đổi số phần chắc chắn hôm nay lấy số phần ước lượng ngày mai là thiệt.
- Phương án 2 (chọn): chỉ nhìn trước số chuỗi. Q03 192/469 lên 197/417; Q04 199/496 lên 200/418; DEV_A30 200/916 thành 200/909; DEV_B05 không đổi.

## 2. Cơ chế

- E003d: 86% số ngày bị mất loại nằm trong 30% ngày ngắn nhất của trận. Q03 mất loại đúng vào hai ngày ngắn nhất (72 và 88 bước), vì hôm trước các xe kết thúc ở nơi không phủ được đủ chuỗi trong ngày ngắn.
- Số loại theo ngày là tổng qua các ngày trong xếp hạng của BTC, nên cộng hôm nay với ngày mai là đúng thước đo, không cần trọng số tự chọn.
- **Rủi ro:**
  1. Ước lượng ngày mai bị nhiễu. Tìm kiếm có thể chấp nhận lời giải có ước lượng loại ngày mai cao hơn nhưng số phần hôm nay thấp hơn nhiều; thăm dò cho thấy số phần giảm 11–16% trên Q03 và Q04.
  2. Ở đề mà số loại đã bão hoà, ứng viên có thể **thua do số phần**, đủ để không qua cổng.
  3. Thời gian tăng khoảng 2–3,5 lần (mỗi vòng có thêm một lần chèn rẻ nhất cho ngày mai).

## 3. Dự đoán

1. Trên 12 bản đồ chính thức khác nhau (practice + 4 bản đồ mock mới), loại theo ngày không giảm ở bản đồ nào, và tăng ở ít nhất 2 trong 3 bản đồ E003d đã thua về loại (Q03, Q04, Q06).
2. Dev A + B: phần lớn trận thắng quyết định bởi `cumulative`, phần lớn trận thua quyết định bởi `servings`.
3. Số phần / trần chặt trên dev A giảm không quá 0,03 so với champion (0,664).
4. Thời gian một ngày tối đa ≤ 25% `daySeconds` khi chạy song song 8 tiến trình.

## 4. Tiêu chí

- **Chấp nhận (cổng mặc định):**
  - hợp lệ 100% trên mọi bộ và mọi seed;
  - `DEV_A` + `DEV_B` (trung bình 3 seed mỗi đề): W > L với sign test p ≤ 0,05;
  - không tầng nào (mức × khoảng nhiên liệu) thua nhiều hơn thắng;
  - practice và mock: W ≥ L;
  - thời gian một ngày ≤ 50% `daySeconds`.
- **Bác bỏ:** vi phạm bất kỳ điều kiện nào ở trên. Nếu bác bỏ vì rủi ro 2, ghi ý tưởng mới (chỉ dùng nhìn trước khi phủ chuỗi ngày mai thật sự có nguy cơ), không vá trong E008.

## 5. Thiết lập

- Champion: `planner --param iterations=200 --seeds 0,1,2`, label `planner_rr200`.
- Ứng viên: `planner --param iterations=200 --param lookahead=true --seeds 0,1,2`, label `planner_la`.
- Không lưới tinh chỉnh.

```bash
E=experiments/E008_lookahead/results
for S in practice mock dev; do
  python scripts/run_lab.py bench --set $S -s planner --param iterations=200 --seeds 0,1,2 --label planner_rr200 --out $E --jobs 8
  python scripts/run_lab.py bench --set $S -s planner --param iterations=200 --param lookahead=true --seeds 0,1,2 --label planner_la --out $E --jobs 8
done
python scripts/run_lab.py compare $E/dev__planner_rr200.json $E/dev__planner_la.json --prefix DEV_A --prefix DEV_B --by fuel_bin
python scripts/run_lab.py compare $E/dev__planner_rr200.json $E/dev__planner_la.json --prefix DEV_S
python scripts/run_lab.py compare $E/practice__planner_rr200.json $E/practice__planner_la.json
python scripts/run_lab.py compare $E/mock__planner_rr200.json $E/mock__planner_la.json
# chỉ khi qua cổng dev:
python scripts/run_lab.py bench --set holdout -s planner --param iterations=200 --seeds 0,1,2 --label planner_rr200 --out $E --jobs 8 --reason "E008: thăng hạng"
python scripts/run_lab.py bench --set holdout -s planner --param iterations=200 --param lookahead=true --seeds 0,1,2 --label planner_la --out $E --jobs 8 --reason "E008: thăng hạng"
```

## Sửa đổi

—
