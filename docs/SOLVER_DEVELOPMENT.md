# Hướng Dẫn Phát Triển Thuật Toán Mới (Solver Development Guide)

Tài liệu này hướng dẫn chi tiết cách lập trình, thử nghiệm và tối ưu một thuật toán chiến thuật mới trong **Procon 2026 HEXUDON Solution Lab**.

---

## 1. Cấu trúc Căn bản của Một Solver

Mọi thuật toán đều là một lớp kế thừa từ [`BaseSolver`](file:///Users/kotori/Documents/procon/src/solvers/base.py) và cài đặt 2 phương thức bắt buộc:

```python
from src.solvers.base import BaseSolver
from src.core.models import BoardConfig, DayState, TeamConfig

class MyCustomSolver(BaseSolver):
    def __init__(self, name: str = "MyCustomSolver"):
        super().__init__(name=name)

    def select_agent_types(self, board: BoardConfig, initial_agents: list[int]) -> list[int]:
        """Chọn phân bổ xe tuần tra (0) và xe tiếp nhiên liệu (1).
        
        - 0: Xe tuần tra (Patrol) - thu thập Udon, tốn xăng.
        - 1: Xe tiếp nhiên liệu (Refuel) - xăng vô hạn, không ăn Udon, tiếp đầy bình cho xe tuần tra.
        """
        # Ví dụ: 3 xe tuần tra, 1 xe tiếp nhiên liệu
        return [0, 0, 0, 1]

    def solve_day(
        self,
        day: int,
        day_state: DayState,
        board: BoardConfig,
        team_config: TeamConfig,
    ) -> list[list[int]]:
        """Lập kế hoạch di chuyển cho tất cả các xe trong ngày `day` (0-indexed).
        
        Trả về: list[list[int]] có độ dài bằng số xe.
        Mỗi phần tử là chuỗi hành động:
          - Số nguyên 0..5: di chuyển theo 6 hướng lục giác.
          - Số nguyên âm <= -1: đứng chờ tại chỗ (ví dụ: -10 là chờ 10 bước).
        """
        # Bắt buộc: Tổng thời gian bước đi của MỖI XE phải bằng đúng board.day_steps[day]!
        steps_needed = board.day_steps[day]
        return [[-steps_needed] for _ in range(len(day_state.agents))]
```

---

## 2. Các Ràng buộc Bắt buộc phải Tuân thủ

Khi lập kế hoạch cho mỗi xe trong ngày, bạn phải đảm bảo:

1. **Tổng số bước đi khớp 100%:**
   - Với mỗi xe $i$: $\sum \text{duration}(\text{action}) == \text{board.day\_steps}[day]$.
   - Nếu đường đi kết thúc trước khi hết giờ, hãy chèn thêm lệnh chờ âm:
     ```python
     if steps_used < steps_needed:
         agent_plan.append(-(steps_needed - steps_used))
     ```
2. **Không bao giờ đi vào ô Ao (`POND` = 3):**
   - Lệnh di chuyển vào ô Ao sẽ khiến lượt nộp bị loại ngay lập tức.
3. **Kiểm tra đủ nhiên liệu trước khi xuất phát bước đi:**
   - Tại ô xuất phát, xe tuần tra phải có `curr_fuel >= fuel_cost`.
   - Chi phí nhiên liệu:
     - Đồng bằng (`Plain` = 0): 1 fuel
     - Đường bộ (`Road` = 1): 2 fuel
     - Núi (`Mountain` = 2): 2 fuel
4. **Thời gian bước đi thay đổi theo địa hình:**
   - Đồng bằng (`Plain`): 2 steps
   - Đường bộ (`Road`):
     - Thông thoáng (`SMOOTH` = 0): 1 step
     - Đông đúc (`CONGESTED` = 1): 2 steps
     - Ùn tắc (`JAMMED` = 2): 4 steps
   - Núi (`Mountain`): 3 steps
   - Chờ âm $-k$: $k$ steps (0 fuel)

---

## 3. Các Công cụ Hỗ trợ Sẵn có trong `HexGrid`

Module [`HexGrid`](file:///Users/kotori/Documents/procon/src/core/hex_grid.py) cung cấp đầy đủ các hàm hình học để bạn không phải tự tính toạ độ:

```python
from src.core.hex_grid import HexGrid

grid = HexGrid(board.width, board.height, board.cells)

# 1. Chuyển đổi toạ độ
r, c = grid.pos_to_coord(pos)   # Từ chỉ số phẳng sang (row, col)
pos = grid.coord_to_pos(r, c)   # Từ (row, col) sang chỉ số phẳng

# 2. Lấy ô kề theo hướng d in [0..5]
next_pos = grid.get_neighbor_pos(curr_pos, direction)

# 3. Lấy tất cả các ô lân cận hợp lệ (tự động loại bỏ Ao nếu cần)
neighbors = grid.get_all_neighbors(curr_pos, check_passable=True)
# Trả về danh sách: [(dir_0, pos_0), (dir_1, pos_1), ...]

# 4. Tính khoảng cách lục giác (Manhattan/Axial distance)
dist = grid.hex_distance(pos_a, pos_b)

# 5. Tìm đường đi ngắn nhất giữa 2 ô (BFS tránh Ao)
path = grid.find_shortest_path(start_pos, target_pos, avoid_ponds=True)
# Trả về chuỗi hướng đi [2, 3, 1, 0] hoặc None nếu không có đường

# 6. Tìm đường đi ngắn nhất đến BẤT KỲ ô nào trong tập hợp đích
target_found, path = grid.find_path_to_any(start_pos, target_set, avoid_ponds=True)
```

---

## 4. Các Chiến lược & Mẹo Tối ưu Điểm số

Theo 4 tiêu chí xếp hạng của BTC:

### Mẹo 1: Tối đa hóa Tiêu chí 1 (`distinct_types`) trong 1-2 ngày đầu
- Tiêu chí 1 có trọng số tuyệt đối: dù đội bạn ăn được 1000 tô Udon nhưng chỉ có 10 loại, bạn vẫn **thua** đội có 11 loại Udon.
- Hãy lưu vết tập `collected_brands_all_match: set[int]`. Trong các ngày đầu tiên, luôn ưu tiên di chuyển đến các quán ăn có `brand not in collected_brands_all_match`.

### Mẹo 2: Tối đa hóa Tiêu chí 2 (`cumulative_daily_types`)
- Trong mỗi ngày, hãy cố gắng cho các xe tuần tra chia nhau đến càng nhiều loại quán ăn khác nhau càng tốt.
- Đầu mỗi ngày, kho dự trữ `stocks` của tất cả các quán được hồi phục đầy.

### Mẹo 3: Phối hợp Xe Tiếp Xăng (`Refuel`)
- Với các bản đồ lớn và giới hạn nhiên liệu thấp (ví dụ `Q03`, `Q09`, `fuelLimits < 200`), xe tuần tra sẽ hết xăng chỉ sau 50–100 bước.
- Thuật toán nên:
  - Cho xe `Refuel` bám theo xe tuần tra có nhiên liệu thấp nhất.
  - Hoặc hẹn gặp nhau (Rendezvous) tại một ô Đồng bằng ở giữa bản đồ vào khoảng giữa ngày.

---

## 5. Quy trình Kiểm thử Thuật toán Mới

1. Lưu solver của bạn vào: `src/solvers/my_solver.py`.
2. Đăng ký solver trong `src/solvers/__init__.py`:
   ```python
   from .my_solver import MyCustomSolver
   ```
3. Chạy kiểm tra offline trên 1 đề thi:
   ```bash
   python scripts/run_lab.py bench -q Q01 -s MyCustomSolver -v
   ```
4. So sánh hiệu năng với toàn bộ các solver khác trên cả 9 bài thi:
   ```bash
   python scripts/run_lab.py bench
   ```
5. Mở Web Dashboard để xem xe di chuyển trực quan:
   ```bash
   python scripts/web_server.py 8000
   ```
6. Khi thuật toán đạt điểm cao ổn định, nộp thử lên server BTC:
   ```bash
   python scripts/run_lab.py submit -q Q01 -s MyCustomSolver
   ```
