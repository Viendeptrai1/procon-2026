# Procon Việt Nam 2026 — HEXUDON Solution Lab & Benchmark Platform

Nền tảng kiểm thử, mô phỏng ngoại tuyến (Offline Simulator), chấm điểm và phát triển thuật toán tối ưu hóa lộ trình cho kỳ thi **Procon Việt Nam 2026: Tối ưu hoá lộ trình HEXUDON** (kết nối cuộc thi quốc tế NAPROCK PROCON lần thứ 18).

---

## 📌 Mục lục tài liệu

| Tài liệu | Mô tả |
| :--- | :--- |
| 🗺️ **[Bản đồ tài liệu](context/README.md)** | Điểm bắt đầu: ba tầng tài liệu (luật / gốc / bằng chứng), chọn module theo việc, cách tra cứu. |
| 📖 **[Đề bài chi tiết (Tiếng Việt)](docs/official/2026_Procon_Problem%20VI.md)** | Quy tắc đề bài, bản đồ lưới lục giác, các loại địa hình, xe tuần tra, trạm tiếp nhiên liệu, udon, và tiêu chí tính điểm. |
| 📑 **[Đề bài bản PDF gốc](docs/official/2026_Procon_Problem%20VI.pdf)** | Bản PDF chính thức từ Ban tổ chức OLP. |
| 🔌 **[Tài liệu & Đặc tả API](docs/official/API_DOCS.md)** | Chi tiết endpoints server chấm thi, schema JSON, mã hóa 6 hướng di chuyển. |
| ⚖️ **[Luật trò chơi](context/rules.md)** | Luật mà simulator dựa vào, mỗi luật ghi rõ nguồn (đề / API / simulator / server). |
| ❓ **[Điểm chưa thống nhất](context/OPEN_QUESTIONS.md)** | Chỗ đề không rõ hoặc simulator hiểu khác đề, kèm cách kiểm chứng trên server. |
| 🏗️ **[Kiến trúc Hệ thống (Architecture)](context/architecture.md)** | Thiết kế Clean Architecture (Domain, Infra, Solvers, Lab, Presentation) và sequence diagrams. |
| 💡 **[Hướng dẫn Phát triển Solver](context/solver_development.md)** | Hướng dẫn tạo chiến thuật mới kế thừa `BaseSolver`, các API helper tìm đường, và mẹo tối ưu điểm. |
| 🧪 **[Quy trình phát triển solution](context/solution_process.md)** | Giả thuyết → dev → holdout → server → báo cáo; champion và nhật ký ở [experiments/](experiments/README.md). |
| 📚 **[Sách tham khảo](docs/books/README.md)** | AIMA 4e, Poole & Mackworth, Essentials of Metaheuristics, Clever Algorithms, survey Orienteering Problem, VRP variants; tra cứu bằng `python3 scripts/kb/kb.py search "…"`. |

---

## 🏗️ Kiến trúc Dự án (Clean Architecture)

```
procon/
├── src/
│   ├── core/                  # Core Domain & Simulator độc lập
│   │   ├── models.py          # Data models dạng dataclass (Board, Day, Agent, Score, Result)
│   │   ├── hex_grid.py        # Toán học lưới lục giác "odd-r" offset coordinates & BFS
│   │   ├── simulator.py       # Game Engine mô phỏng từng bước chính xác với server
│   │   └── scorer.py          # Bộ tính 4 tiêu chí điểm số xếp hạng theo đề thi
│   ├── solvers/               # Thuật toán giải quyết bài toán
│   │   ├── base.py            # Abstract BaseSolver interface
│   │   ├── baseline_wait.py   # Baseline solver (chỉ đứng yên)
│   │   └── greedy_bfs.py      # Solver BFS tham lam tìm Udon & trạm sạc gần nhất
│   ├── infra/                 # Tương tác ngoại vi (API, Filesystem)
│   │   ├── client.py          # HTTP Client giao tiếp server BTC (hỗ trợ Practice & Official)
│   │   └── storage.py         # Quản lý lưu trữ/cache đề bài, kết quả offline
│   └── lab/                   # Module thực thi thí nghiệm
│       ├── runner.py          # Engine chạy 1 trận đấu offline
│       ├── benchmark.py       # Chạy solver trên một bộ đề, ghi kết quả JSON kèm git sha
│       ├── compare.py         # So cặp hai kết quả theo thứ tự xếp hạng của BTC
│       ├── instances.py       # Các bộ đề: practice / dev / holdout
│       └── generator.py       # Sinh đề hợp lệ theo luật cho dev/holdout
├── scripts/
│   ├── run_lab.py             # CLI runner chính (test-conn, fetch, list-maps, bench, submit)
│   ├── fetch_questions.py     # Tự động tải và cache 9 đề thi chính thức (Q01 -> Q10)
│   └── web_server.py          # Web backend API phục vụ visualizer
├── web/                       # Giao diện trực quan hóa trận đấu (HTML5/Vanilla CSS/Canvas)
│   ├── index.html             # UI chọn đề thi, chọn solver, step-by-step playback
│   ├── styles.css             # Dark-mode UI hiện đại
│   └── app.js                 # Vẽ lưới lục giác, xe, udon, trạm xăng, đường đi
├── data/questions/            # Cache dữ liệu 9 câu hỏi chính thức (Q01 -> Q10)
├── context/                   # Luật hiện hành, điểm chưa thống nhất, hướng dẫn solver (bắt đầu từ README.md)
├── docs/
│   ├── official/              # Đề bài (md, pdf, hình) và API_DOCS — chỉ đọc
│   ├── evidence/              # Bằng chứng kiểm chứng trên server, có ngày
│   └── books/                 # Sách tham khảo dạng Markdown (toàn văn gitignored) + notes/
├── scripts/kb/                # kb.py (tìm kiếm SQLite FTS5) và pdf_to_md.py (chuyển sách PDF)
└── tests/                     # Bộ unit tests tự động cho HexGrid và Simulator
```

---

## 🚀 Cài đặt & Chuẩn bị Môi trường

Dự án yêu cầu **Python >= 3.10**.

### 1. Cài đặt thư viện phụ thuộc
```bash
python3 -m pip install -r requirements.txt
```
*(Các thư viện chính: `requests`, `python-dotenv`, `tabulate`, `pytest`; `pypdf` và `pdftotext` (`brew install poppler`) chỉ cần khi chuyển sách PDF)*

### 2. Cấu hình biến môi trường
Tạo file `.env` tại thư mục gốc theo mẫu `.env.example` (đã được cấu hình tài khoản thi đấu):
```ini
PROCON_BASE_URL="https://hexudon.hairbui76.id.vn"
PROCON_ACCOUNT="hcmute_2"
PROCON_PASSWORD="procon_2026"
```

---

## 🧪 Hướng dẫn Chạy Kiểm thử & Nghiệm thu (Testing)

### Bước 1: Chạy toàn bộ Unit Tests
Kiểm tra tính chính xác của toán học lưới lục giác và engine mô phỏng:
```bash
pytest -v
```
*Kết quả kỳ vọng: 11/11 tests `PASSED`.*

### Bước 2: Chạy Benchmark Offline trên Đề thi Thực tế
Chạy thuật toán `GreedyBfsSolver` trên đề thi mẫu `Q01`:
```bash
python scripts/run_lab.py bench -q Q01 -s greedy -v
```

Chạy so sánh Benchmark tất cả Solvers trên một hoặc nhiều đề thi:
```bash
python scripts/run_lab.py bench -q Q01
```

*Ví dụ bảng kết quả hiển thị:*
```
| Question   | Solver       | Valid   |   Distinct Brands |   Cumulative Brands |   Total Servings |   Runtime (s) | Notes   |
|------------|--------------|---------|-------------------|---------------------|------------------|---------------|---------|
| Q01        | WaitBaseline | YES     |                 0 |                   0 |                0 |        0      | -       |
| Q01        | GreedyBFS    | YES     |                20 |                  85 |              211 |        0.0302 | -       |
```

### Bước 3: Khởi chạy Web Visualizer Trực quan
Chạy web server cục bộ:
```bash
python scripts/web_server.py 8000
```

Để chạy trên server luyện tập, mở `http://127.0.0.1:8000/practice/`. Chọn **Tải đề từ server**, chọn trận luyện tập, đề và thuật toán, rồi bấm **Đặt lại và chạy**. Nút này đưa bàn tập đã chọn về ngày 1, tự nộp từng ngày và lấy điểm từ server. Thông tin đăng nhập lấy từ `.env` ở máy chạy web.

Nếu `.env` nằm ở bản checkout cũ, có thể dùng lại file đó trực tiếp:

```powershell
python scripts/web_server.py 8000 --env-file 'D:\duong-dan-checkout-cu\.env'
```
Mở trình duyệt tại: **`http://127.0.0.1:8000`**
- Chọn đề thi trong danh sách (`Q01` đến `Q10`).
- Chọn Solver (`GreedyBFS` hoặc `WaitBaseline`).
- Bấm **"Run Simulation"** để xem đường đi chuyển động của từng xe trên lưới lục giác, mức tiêu hao nhiên liệu và điểm số Udon theo từng step.
- Hỗ trợ Play/Pause, tua step, xem chi tiết thuộc tính từng ô bản đồ khi click.

### Bước 4: Nộp thử nghiệm lên Máy chủ Thi đấu (Practice Mode)
Nộp câu trả lời trực tiếp lên server BTC ở chế độ Practice Match:
```bash
python scripts/run_lab.py submit -q Q01 -s greedy
```
*Lệnh này reset bàn tập của đề trên server (thêm `--no-reset` để bỏ qua). Hệ thống sẽ tự động xác thực token, chạy solver sinh chuỗi hành động và nộp payload về endpoint `/api/game/practice/actions`.*

---

## 🌐 Hệ thống Máy chủ & Liên hệ Ban tổ chức

- **Web UI Máy chủ chơi thử:** [https://hexudon.hairbui76.id.vn/](https://hexudon.hairbui76.id.vn/)
- **Swagger API Docs:** [https://hexudon.hairbui76.id.vn/docs](https://hexudon.hairbui76.id.vn/docs)
- **OpenAPI JSON Spec:** [https://hexudon.hairbui76.id.vn/openapi.json](https://hexudon.hairbui76.id.vn/openapi.json)
- **Đăng ký tài khoản luyện tập:** Liên hệ Ban tổ chức qua Facebook:
  - [Bùi Hải](https://www.facebook.com/groups/424482840622647/user/100008203630373/)
  - [Nguyễn Minh Kiên](https://www.facebook.com/groups/424482840622647/user/100000277511324/)
- **Thông tin OLP & Thể lệ thi đấu:** [https://www.olp.vn/procon-pmmn/procon](https://www.olp.vn/procon-pmmn/procon)

---

## 📅 Các mốc thời gian quan trọng

- **Hạn đăng ký đội thi:** **10/11/2026** (theo website chính thức OLP.vn)
- **Thời gian diễn ra thi đấu:** **08 - 11/12/2026**
- **Địa điểm thi đấu:** Trường Đại học Công nghệ Thông tin và Truyền thông Việt - Hàn (VKU), Đại học Đà Nẵng
- **Quy mô đội thi:** Mỗi trường tối đa 02 đội tuyển (mỗi đội tối đa 02 thành viên và 01 huấn luyện viên).
