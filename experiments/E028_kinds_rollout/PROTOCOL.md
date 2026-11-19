# E028: chọn loại xe bằng cách chơi thử cả trận

**Trạng thái:** bản nháp, chờ phản biện (`PLAN_REVIEW`). Chưa chạy gì.
**Champion so sánh:** `planner_e019_mstart` (E019), với đúng tham số trong `CHAMPION` của `scripts/run_lab.py`.
**Lý do mở lại E014:** E014 chọn xe tiếp nhiên liệu theo kết quả ngày 1 và bị bác. Sổ REJECTED ghi: "Chỉ mở lại
với tiêu chí nhiều ngày". E028 dùng đúng tiêu chí nhiều ngày đó (chơi tới hết trận). Lý do mới thứ hai là kết quả
đối chiếu với Sendai gốc ([comparison_jp_sendai_seed0](../../data/results/comparison_jp_sendai_seed0/REPORT.md)):
Sendai chọn 0 xe tiếp nhiên liệu ở 13/400 instance và thắng E019 cả 13.

## Giả thuyết

Chọn loại xe (0 xe tiếp nhiên liệu, hoặc 1 xe ở từng vị trí) bằng cách chơi thử cả trận với planner nhanh, rồi so
bộ ba (C1, C2, C3) của cả trận, sẽ tăng C2 hoặc C3 trên những map mà quy tắc `need` chọn sai đội hình. Trên các
map còn lại, kết quả không đổi.

## Cơ chế

- **Quy tắc `need` (E001)** luôn chọn đúng 1 xe tiếp nhiên liệu khi một xe chạy suốt trận cần nhiều hơn một bình.
  Nhưng trên map ít ngày, ít xe hoặc thừa nhiên liệu, có thêm một xe tuần tra thì đáng giá hơn một xe tiếp nhiên
  liệu.
  - Ví dụ K055 và K069 (khoảng 2,75–3 bình cho cả trận, 4 xe, 7 ngày): 4 xe tuần tra đạt trần C2 (147/147,
    112/112), trong khi E019 được 142–146 và 100–106.
  - Ở các map cần 1,1–1,8 bình, Sendai được thêm 14–23% số phần.
- **Vị trí xe tiếp nhiên liệu** ảnh hưởng tới cả trận chứ không chỉ ngày 1. Chính vì thế E014 (chỉ nhìn ngày 1)
  ra kết quả ngang champion.
- **Diễn thử phải cùng số ngày** cho mọi đội hình. Bản `sendai` viết lại (E027 v0) so các diễn thử dài ngắn khác
  nhau và sụp ở 7 trận. Nếu thời gian không đủ cho cả trận, mọi đội hình được so trên cùng số ngày đầu.

## Thiết kế

1. **Danh sách đội hình:** đội hình của quy tắc hiện tại (`need`, xe tiếp nhiên liệu là xe cuối), 1 xe tiếp nhiên
   liệu ở từng vị trí khác, và 0 xe tiếp nhiên liệu. Tổng cộng tối đa n + 1 đội hình với n ≤ 8 xe.
2. **Lọc nhanh:** chơi thử mọi đội hình trên cùng các ngày đầu, bằng planner rẻ (`iterations=20`, có trạm, không
   beam, không rollout). Simulator dùng giao thông một đội, không đưa `ExtTraffic` vào solver.
3. **Xét kỹ:** 2 đội hình đứng đầu (luôn gồm đội hình hiện tại nếu nó nằm trong top 3) được chơi thử tới hết trận
   bằng planner nhanh của rollout E015c (`iterations=40`, có trạm).
4. **Chọn:** lấy đội hình có bộ ba (C1, C2, C3) cả trận lớn nhất. Khi hoà, giữ đội hình của quy tắc hiện tại. Như
   vậy champion chỉ đổi đội hình khi diễn thử cho thấy đội hình khác tốt hơn hẳn.
5. **Ngân sách:** tổng thời gian chọn loại xe ≤ 50% `agent_selection_time_limit` (30 s khi giới hạn là 60 s). Hết
   thời gian thì dừng ở số ngày chung lớn nhất đã chơi xong cho mọi đội hình còn lại. Nếu chưa xong được ngày nào
   thì giữ quy tắc hiện tại.
6. **Từ ngày 1 trở đi:** giữ nguyên E019. Chỉ đội hình thay đổi. Khi có 0 xe tiếp nhiên liệu, các nhánh có trạm
   (depot, rescue, mobile) tự tắt vì không có xe tiếp nhiên liệu. Cần kiểm tra code xử lý đúng trường hợp này.
7. **Ghi vào hồ sơ kết quả:** đội hình đã chọn, đội hình của quy tắc `need`, bộ ba dự đoán của từng đội hình, thời
   gian chọn.

**Tính chất kiểm tra được:** khi đội hình không đổi, cả trận phải trùng E019 từng bit, vì cùng seed và cùng code
từ ngày 1. Vì vậy mọi khác biệt chỉ đến từ các map bị đổi đội hình, và phép so sánh tập trung vào các map đó.

## Dự đoán

- Đội hình đổi ở ≤ 15% đề `dev` và ở ≤ 25% đề `lowtune`.
- Trên các đề bị đổi đội hình: số thắng nhiều hơn số thua. Phần lớn chênh lệch ở C2 với map 4 xe, 7 ngày, và ở
  C3 với map thừa nhiên liệu.
- Không có đề nào giảm C1.

## Tiêu chí

**Chấp nhận** khi đạt cả 5 điều sau:
1. Hợp lệ 100% trên `dev` (A + B + S), `lowtune`, `lowho`, `holdout`, mọi seed.
2. Không đề nào giảm C1. Tổng C2 không giảm ở tầng nào (A, B, S, `lowho`).
3. Trên các đề bị đổi đội hình ở `dev` + `lowtune`: số thắng > số thua theo thứ tự từ điển, sign test một phía
   p ≤ 0,05. Nếu có ít hơn 8 đề bị đổi đội hình thì kết luận `inconclusive`, không thăng hạng.
4. Xác nhận trên `lowho` và `holdout`, mở đúng một lần, có `--reason`: số thắng ≥ số thua trên các đề bị đổi đội
   hình, không đề nào giảm C1 hoặc C2.
5. Thời gian chọn loại xe ≤ 30 s ở đề chậm nhất, đo trên laptop với `--jobs 1`. Thời gian mỗi ngày giữ nguyên như
   E019.

**Bác bỏ** khi gặp một trong các điều sau:
- Có đề không hợp lệ.
- Có đề giảm C1.
- Tổng C2 giảm ở một tầng.
- Trên các đề bị đổi đội hình, số thua ≥ số thắng.
- Thời gian chọn loại xe vượt 30 s.

## Bộ đề và số seed

- **Thăm dò:** `tune`. Không quyết định.
- **Quyết định:** `dev`, 3 seed; `lowtune`, 3 seed.
- **Xác nhận:** `lowho`, `holdout`.
- **Chẩn đoán, không dùng để quyết định:** 13 instance của `case_batch_v3_seed0` mà Sendai chọn 0 xe tiếp nhiên
  liệu (K055, K069, K087, K095, K096, K116, K119; xem `FAIL_E019_loses_to_sendai.csv`), cùng 24 instance Sendai
  thắng nhờ C2. Bộ case_batch đã bị xem nhiều lần nên không được dùng làm căn cứ thăng hạng.
- **Đo nhiễu:** chạy lại E019 trên các đề bị đổi đội hình để biết chênh lệch giữa hai lần chạy của cùng một solver.

## File sẽ sửa

- `src/solvers/route_planner.py`: thêm tham số `kinds_rollout` (mặc định tắt, để kết quả cũ giữ nguyên) và
  `kinds_budget` (giây). Viết hàm chọn đội hình theo thiết kế trên.
- `scripts/run_lab.py`: chỉ thêm nhãn `planner_e028_kinds`. `CHAMPION` chỉ đổi nếu E028 được chấp nhận.
- `tests/test_kinds_rollout.py`:
  - Mọi đội hình được so trên cùng số ngày.
  - Khi đội hình không đổi, kết quả trùng E019.
  - Đội hình 0 xe tiếp nhiên liệu chạy hợp lệ, không gọi các nhánh có trạm.
  - Thời gian chọn không vượt `kinds_budget` quá 5%.
- `src/lab/benchmark.py`: ghi `kinds` và `kinds_rule` vào hồ sơ, nếu solver cung cấp.

## Rủi ro

- **Planner rẻ đánh giá sai đội hình 0 xe tiếp nhiên liệu** trên map có tầng nhiên liệu ràng buộc. Biện pháp:
  tiêu chí 2 và việc xác nhận trên `lowho`. Nếu thua ở đây, thử thêm điều kiện chỉ xét 0 xe tiếp nhiên liệu khi
  lượng nhiên liệu ước lượng từ tuyến thật còn dư ít nhất 20% (E006). Đó sẽ là experiment khác, không vá vào E028.
- **Diễn thử dùng giao thông một đội**, khác trận thật (46 đội). Đội hình là quyết định một lần cho cả trận, nên rủi
  ro chính là chọn sai khi tắc đường nặng. Biện pháp: kiểm tra thêm trên `dev_tr` (mức `heavy`), chỉ để chẩn đoán.
- **Thời gian:** n + 1 đội hình × 10 ngày × planner rẻ. Phải đo trên `tune` trước. Nếu vượt, giảm tầm nhìn ở bước
  lọc nhanh, không giảm số đội hình.
