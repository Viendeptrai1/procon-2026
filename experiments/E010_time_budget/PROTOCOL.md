# E010: Dùng thời gian của mỗi ngày (nhiều vòng phá rồi dựng lại hơn)

Viết và commit file này **trước khi** chạy trên dev. Sau đó không sửa các mục 1–5; mọi thay đổi ghi ở mục "Sửa đổi".

## 1. Giả thuyết

So với champion (`planner`, `iterations=200`), chỉ tăng số vòng phá rồi dựng lại mỗi ngày từ **200 lên 2000**. Mọi thứ khác giữ nguyên: seed, phép phá, quy tắc chấp nhận "không tệ hơn", agent types, tiếp nhiên liệu.

## 2. Cơ chế

- Trong trận thật, champion chỉ dùng khoảng 1 giây trong cửa sổ 30–45 giây mỗi ngày. Kế hoạch an toàn đã nộp ở giây ~0,4 ([tập dượt Q18](../../docs/evidence/2026-10-31_live_rehearsal_q18.md)), nên thời gian còn lại là miễn phí. Nó chỉ làm tăng tiêu chí 4 (thời gian phản hồi), tiêu chí chỉ được xét khi ba tiêu chí đầu hòa.
- Đường cong ngân sách của E003d: số phần / trần chặt ở tầng A là 0,648 (50 vòng), 0,666 (200), 0,676 (800). Mức tăng còn dương nhưng giảm dần. Tầng B không tăng đều (0,666 / 0,647 / 0,660).
- **Vì sao chọn 2000:** khoảng 10 lần champion. Thời gian đo tuần tự trên bản đồ 32×32, 32 spot (mock Q01) là 5,7 giây trung bình và 7,6 giây tối đa mỗi ngày, tức 25% của ngày 30 giây. Vẫn còn chỗ khi hai câu chạy chồng nhau trên cùng một máy.
- **Rủi ro:**
  1. Ở tầng B nhiên liệu thấp, tìm kiếm lâu hơn có thể đẩy lộ trình tới chỗ tiêu nhiều nhiên liệu hơn (E003d: nhiên liệu cuối ngày giảm từ 0,590 xuống 0,537). Thiệt hại sẽ lộ ra ở các ngày sau.
  2. Số loại theo ngày có thể lệch ngẫu nhiên vì lộ trình kết thúc ở nơi khác (điểm yếu thiển cận của E003d).
  3. Trong trận thật, tìm kiếm bị giới hạn theo thời gian chứ không theo số vòng. Máy chậm hoặc nhiều câu chạy chồng thì được ít vòng hơn. Bench dùng số vòng cố định để kết quả tái lập được.

## 3. Dự đoán

1. Dev A: số phần / trần chặt tăng từ 0,664 lên **≥ 0,675**.
2. Dev B: thay đổi trong khoảng ±0,015; có thể không tăng.
3. Dev A + B: phần lớn thắng thua được quyết định bởi `servings`. Thắng nhiều hơn rõ rệt ở tầng A; tầng B gần hòa.
4. Loại theo ngày không giảm ở ≥ 90% đề A + B.
5. Thời gian một ngày khi chạy tuần tự (practice + mock, seed 0): tối đa ≤ 30% `daySeconds`.

## 4. Tiêu chí

- **Chấp nhận (cổng mặc định):**
  - hợp lệ 100% trên mọi bộ và mọi seed; không ngày nào quay về dự phòng hay chạm chốt thời gian (`capped_days = 0`);
  - `DEV_A` + `DEV_B` (trung bình 3 seed mỗi đề): W > L với sign test p ≤ 0,05;
  - không tầng nào (mức × khoảng nhiên liệu) thua nhiều hơn thắng;
  - practice và mock: W ≥ L;
  - thời gian một ngày khi chạy tuần tự trên practice + mock ≤ 50% `daySeconds`.
- **Bác bỏ:** vi phạm bất kỳ điều kiện nào ở trên.
- **Nếu chỉ tầng B làm hỏng cổng:** bác bỏ E010 như đã định nghĩa. Ghi lại ý tưởng ngân sách theo tầng, nhưng chỉ được đặt quyết định dựa trên dữ liệu bản đồ (ví dụ `fuelLimits` so với nhu cầu), không dựa trên hằng số của tầng, và phải là một thí nghiệm mới.

## 5. Thiết lập

- Champion: dùng lại kết quả `planner_rr200` (3 seed) của E008, chạy ở commit `60662b4`. Từ commit đó tới nay, `route_planner.py` và simulator không đổi về hành vi (`git log -- src/solvers/route_planner.py`; thay đổi simulator sau đó chỉ thêm `from_day_state`). Các lần chạy đó có `capped_days = 0` và `fallback_days = 0` trên dev, practice và mock.
- Ứng viên: `planner --param iterations=2000 --param time_fraction=1.0 --seeds 0,1,2`, label `planner_rr2000`.
  - `time_fraction=1.0` chỉ để chốt thời gian không bị chạm khi chạy song song trên máy đang tải (4 nhân hiệu năng cao). Khi không chạm chốt, kết quả giống hệt `time_fraction` mặc định.
  - Trong trận thật, `LiveMatch` vẫn giới hạn theo hạn nộp trừ đi `margin`.
- Thời gian: đo riêng bằng một lần chạy tuần tự (`--jobs 1`, seed 0) trên practice + mock.
- Không lưới tinh chỉnh.

```bash
E=experiments/E010_time_budget/results
mkdir -p $E && cp experiments/E008_lookahead/results/*__planner_rr200.json $E/
for S in dev practice mock; do
  python scripts/run_lab.py bench --set $S -s planner --param iterations=2000 --param time_fraction=1.0 --seeds 0,1,2 --label planner_rr2000 --out $E --jobs 6
done
python scripts/run_lab.py compare $E/dev__planner_rr200.json $E/dev__planner_rr2000.json --prefix DEV_A --prefix DEV_B --by fuel_bin
python scripts/run_lab.py compare $E/dev__planner_rr200.json $E/dev__planner_rr2000.json --prefix DEV_S
python scripts/run_lab.py compare $E/practice__planner_rr200.json $E/practice__planner_rr2000.json
python scripts/run_lab.py compare $E/mock__planner_rr200.json $E/mock__planner_rr2000.json
# timing, serial
for S in practice mock; do
  python scripts/run_lab.py bench --set $S -s planner --param iterations=2000 --seeds 0 --label rr2000_serial --out $E/timing --jobs 1
done
```

## Sửa đổi
