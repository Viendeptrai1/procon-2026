# Kiến trúc Hệ thống Solution Lab (Clean Architecture Design)

Dự án được xây dựng theo nguyên lý **Clean Architecture** (Onion / Hexagonal Architecture), tách biệt hoàn toàn giữa các tầng: **Domain**, **Application**, **Infrastructure**, và **Presentation / Solvers**.

---

## 1. Sơ đồ Kiến trúc Phân tầng

```mermaid
graph TD
    subgraph Presentation & UI Layer
        CLI["CLI (scripts/run_lab.py)"]
        WEB["Web UI (web/ & scripts/web_server.py)"]
        FETCH["Fetcher (scripts/fetch_questions.py)"]
    end

    subgraph Solvers Layer [Pluggable Ports]
        BASE["BaseSolver Interface (src/solvers/base.py)"]
        WAIT["WaitSolver (baseline_wait.py)"]
        GREEDY["GreedyBfsSolver (greedy_bfs.py)"]
        CUSTOM["Custom Solvers (MIP / GA / SA)..."]
    end

    subgraph Application & Lab Layer
        RUNNER["LabRunner (src/lab/runner.py)"]
        BENCH["run_benchmark + compare (src/lab/benchmark.py, compare.py)"]
    end

    subgraph Infrastructure Layer
        CLIENT["ProconClient (src/infra/client.py)"]
        STORAGE["QuestionStorage (src/infra/storage.py)"]
        SERVER[("Remote BTC Server")]
    end

    subgraph Core Domain Layer
        GRID["HexGrid (src/core/hex_grid.py)"]
        MODELS["Models & Value Objects (src/core/models.py)"]
        SCORER["HexudonScorer (src/core/scorer.py)"]
        SIM["HexudonSimulator (src/core/simulator.py)"]
    end

    CLI --> BENCH
    CLI --> RUNNER
    WEB --> SIM
    WEB --> RUNNER
    FETCH --> STORAGE
    FETCH --> CLIENT

    BENCH --> RUNNER
    RUNNER --> SIM
    RUNNER --> CLIENT
    RUNNER --> BASE

    BASE --> WAIT
    BASE --> GREEDY
    BASE --> CUSTOM

    CLIENT <--> SERVER
    STORAGE <--> data/questions/

    SIM --> GRID
    SIM --> MODELS
    SIM --> SCORER
```

---

## 2. Trách nhiệm của Từng Tầng

### 2.1. Core Domain Layer (`src/core/`)
Là trái tim của hệ thống, độc lập hoàn toàn với framework và thư viện bên ngoài:
- **`models.py`:**
  - Định nghĩa các Enum: `TerrainType`, `TrafficStatus`, `AgentKind`, `Direction`.
  - Định nghĩa các Entity & Dataclass: `Spot`, `BoardConfig`, `TeamConfig`, `AgentState`, `DayState`, `GameScore`, `SimulationDayResult`, `SimulationMatchResult`.
- **`hex_grid.py`:**
  - Thuần toán học lưới lục giác: chuyển đổi toạ độ phẳng $\leftrightarrow$ `(row, col)`, tính hàng chẵn/lẻ theo bảng delta BTC, tính khoảng cách Manhattan/Axial, thuật toán tìm đường ngắn nhất BFS tránh ao nước (`Pond`).
- **`scorer.py`:**
  - Tính điểm và so sánh theo đúng 4 tiêu chí ưu tiên của BTC (`distinct_types` $\to$ `cumulative_daily_types` $\to$ `total_servings` $\to$ `cumulative_response_time`).
- **`simulator.py`:**
  - Bộ mô phỏng trò chơi Offline hoàn chỉnh. Mô phỏng timeline theo từng bước $t \in [0 .. S]$, kiểm tra dung lượng nhiên liệu tại thời điểm phát lệnh, trừ Udon stock tại $t \ge 1$, kích hoạt sự kiện tiếp nhiên liệu khi hai xe ở cùng ô, và tính tải tắc đường cho ngày tiếp theo.

### 2.2. Infrastructure Layer (`src/infra/`)
Chịu trách nhiệm giao tiếp với thế giới bên ngoài (mạng, đĩa cứng):
- **`client.py`:** Đóng gói toàn bộ HTTP REST API của máy chủ BTC: tự động đăng nhập lấy Bearer Token từ `/manager/api/team/signin`, lấy danh sách bài thi, nộp kế hoạch qua `/api/game/practice/actions`, reset bàn tập và đọc điểm số.
- **`storage.py`:** Đọc và ghi các file JSON câu hỏi mẫu cục bộ trong thư mục `data/questions/`.

### 2.3. Solvers Layer (`src/solvers/`)
Áp dụng nguyên lý **Open-Closed Principle** (Mở để mở rộng, Đóng để sửa đổi):
- **`base.py`:** Cung cấp lớp trừu tượng `BaseSolver` với 2 phương thức:
  - `select_agent_types(board, initial_agents) -> list[int]`: Chọn xe tuần tra / xe tiếp xăng.
  - `solve_day(day, day_state, board, team_config) -> list[list[int]]`: Trả về kế hoạch hành động từng ngày.
- Mọi thuật toán mới chỉ cần kế thừa `BaseSolver` mà không cần sửa đổi bất kỳ dòng code nào trong Core hay Lab.

### 2.4. Application & Lab Layer (`src/lab/`)
- **`runner.py`:** Chạy một solver ở chế độ Offline (qua `HexudonSimulator`) hoặc Online (qua `ProconClient`).
- **`benchmark.py`:** Chạy một solver trên một bộ đề (`practice` / `dev` / `holdout`, nạp bởi `instances.py`). Mỗi trận dùng một solver mới; kết quả ghi kèm git sha và fingerprint của bộ đề.
- **`compare.py`:** So cặp hai kết quả trên từng đề theo thứ tự xếp hạng của BTC, kèm sign test.
- **`generator.py`:** Sinh đề hợp lệ theo luật cho bộ `dev` và `holdout`. Quy trình sử dụng: [solution_process.md](solution_process.md).

### 2.5. Presentation Layer (`scripts/` & `web/`)
- **`src/lab/live.py`, `src/lab/fake_server.py`:** `LiveMatch` chơi trận thật theo đồng hồ (đọc `/config` trong cửa sổ chọn xe; mỗi ngày nộp kế hoạch an toàn trước, rồi nộp đè kế hoạch của solver chính nếu hợp lệ và không tệ hơn). `FakeServer` mô phỏng đồng hồ và endpoint của server để kiểm thử và tập dượt.
- **`scripts/run_lab.py`:** CLI: `test-conn`, `fetch`, `list-maps`, `bench`, `compare`, `submit` (practice), `play` (trận thật, hoặc tập dượt với `--fake`).
- **`scripts/web_server.py` & `web/`:** Web Dashboard tương tác trực quan qua trình duyệt, hiển thị lưới lục giác Canvas, timeline tua bước đi, tình trạng xe và bảng điểm số trực tiếp.

---

## 3. Sequence Diagram: Luồng Thi Đấu Trọn Vẹn 1 Trận Đấu

```mermaid
sequenceDiagram
    autonumber
    actor User as Thí sinh / Lab CLI
    participant Runner as LabRunner
    participant Solver as BaseSolver (GreedyBFS)
    participant Sim as Simulator / API Client
    participant Board as Trận đấu (Game Engine)

    User->>Runner: Yêu cầu chạy trận đấu (Map, Solver)
    Runner->>Sim: Khởi tạo bàn cờ & reset trận đấu
    Sim-->>Runner: BoardConfig & TeamConfig
    
    Runner->>Solver: select_agent_types(board, start_positions)
    Solver-->>Runner: [0, 0, 0, 1] (Loại xe)
    Runner->>Sim: Đăng ký loại xe (agent-types)

    loop Cho từng ngày d = 0 .. N-1
        Runner->>Sim: get_day(d)
        Sim-->>Runner: DayState (vị trí xe, xăng, tắc đường)
        Runner->>Solver: solve_day(d, day_state, board)
        Solver-->>Runner: actions [ [2, 3, -10], ... ] (Tổng steps == daySteps[d])
        Runner->>Sim: nộp kế hoạch (submit actions)
        Sim-->>Runner: Kết quả ngày d (Udon ăn được, vi phạm nếu có)
    end

    Runner->>Sim: Đọc kết quả trận đấu (get score / result)
    Sim-->>Runner: GameScore (Brands, Cumulative, Servings, Time)
    Runner-->>User: Báo cáo kết quả & Hiển thị trên Visualizer
```
