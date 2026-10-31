# Đấu trường HEXUDON (src/arena)

Simulator nhiều đội theo đề Procon Việt Nam 2026, dùng để so sánh thuật toán và chiến lược.
Không gọi server BTC. Code cũ (`src/core`, `src/solvers`, `web/`) giữ nguyên.

## Luật được mô phỏng

| Luật | Cách làm | Cờ trong `src/arena/rules.py` |
| --- | --- | --- |
| Lưới | even-r, hướng 0–5 = ↖ ↗ → ↘ ↙ ← | — |
| Thời gian, xăng | Theo ô xuất phát: đồng bằng 2/1, núi 3/2, đường 1-2-4/2 | — |
| Xăng | Phải đủ lúc bắt đầu bước đi; trừ khi tới nơi | — |
| Tổng step | Mỗi xe đúng `daySteps[ngày]` | — |
| Kế hoạch sai | Cả đội đứng yên cả ngày (vẫn lấy udon nếu đang đứng ở điểm, vẫn tính lưu lượng) | — |
| Tiếp xăng | Cùng ô với xe tiếp nhiên liệu ≥ 1 step → đầy bình (đi song song cùng nhịp cũng được) | — |
| Lấy udon | Step 1..S, mỗi xe mỗi điểm 1 phần/ngày, kho riêng từng đội; cùng step thì xe số nhỏ trước | `collect_on_start_cell` (đứng sẵn ở điểm lấy ở step 1) |
| Lưu lượng | Mỗi step xe có mặt ở ô đường → +1, gồm cả step chờ và step đang rời ô | `traffic_count` = `per_agent` (mặc định) / `per_cell` |
| | Cả xe tiếp nhiên liệu | `traffic_include_refuel` |
| | (hôm qua + hôm kia) / số đội; ngày 1 thông thoáng; ngày 2 chỉ dùng ngày 1 | `traffic_divisor` = `players` (mặc định) / `teams` |
| Xếp hạng | Số loại → tổng loại theo ngày → số phần → tổng giây lập kế hoạch | — |

`src/arena/sim.py` khớp 100% với `src/core/simulator.py` cũ khi đếm theo ô
(đã so trên 1206 ngày ngẫu nhiên, có cả tiếp xăng và kế hoạch sai).

## Các đội (chiến lược)

Viết theo giao diện `BaseSolver` (`select_agent_types` + `solve_day`) nên dùng lại được khi thi thật.

| Chuỗi | Thuật toán |
| --- | --- |
| `wait` | Đứng yên (mốc thấp nhất) |
| `greedy_bfs:k=auto\|0\|1\|2` | Solver có sẵn của repo; `k` = số xe tiếp nhiên liệu |
| `dijkstra:k=..,prio=types\|servings,noise=..` | Tham lam theo thời gian thật (tính cả tắc đường). `types`: loại chưa có → loại chưa lấy hôm nay → còn lại; `servings`: điểm gần nhất |
| `anneal:k=auto\|0\|1\|2,prio=..` | Dijkstra tham lam làm lời giải đầu, rồi luyện kim trên danh sách điểm của từng xe, chấm bằng simulator thật. `k=auto`: chạy thử cả trận với 0/1/2 xe tiếp nhiên liệu rồi chọn |
| `lookahead:k=auto\|0\|1\|2,w=..` | Như `anneal`, thêm: chọn xe tiếp nhiên liệu bằng chạy thử mọi tổ hợp (2 kịch bản đường), trừ `w` điểm (mặc định 50.000) cho mỗi loại cả đội không phủ được ngày mai từ chỗ dừng hôm nay. Xem `solutions/04_lookahead.md` |

Xe tiếp nhiên liệu (trong `dijkstra` và `anneal`): khi xe tuần tra sắp hết xăng thì gọi xe tiếp
nhiên liệu tới gặp; cuối ngày xe rảnh tới đứng cạnh xe ít xăng nhất.

Thêm thuật toán mới: viết lớp kế thừa `ArenaTeam` (`src/arena/teams/base.py`), cài `plan_day`,
rồi đăng ký trong `src/arena/teams/__init__.py`.

## Chạy

```bash
# Test luật
python -m pytest -q tests/test_arena.py

# 1 trận: tự lấp đủ số đội = players của đề bằng bộ chiến lược mặc định
python scripts/run_arena.py match -q Q01

# 1 trận với đội tự chọn
python scripts/run_arena.py match -q Q03 -t anneal:k=auto dijkstra:k=1 greedy_bfs

# Giải đấu trên mọi đề (bỏ Q02 trùng Q01), 2 trận song song, luyện kim 1.5 giây/ngày
python scripts/run_arena.py tournament --cap 1.5 --jobs 2

# Đổi luật để xem kết quả có nhạy với luật không
python scripts/run_arena.py tournament --count per_cell --divisor teams
```

## Thư mục kết quả

Mỗi lần chạy tạo `results/<tên>/` (đặt tên bằng `--out`, mặc định `<lệnh>_<thời gian>`):

| File | Nội dung |
| --- | --- |
| `README.txt` | Giải thích từng file, từng cột |
| `flags.txt` | **Đọc trước.** Cờ đỏ tự động: hạn chế của từng chiến lược kèm số liệu |
| `summary.txt` | Bảng từng trận, bảng theo chiến lược, theo yếu tố, top 3 mỗi trận |
| `team_days.csv` | Mỗi đội × mỗi ngày: loại / phần so với mức tối đa, loại bỏ lỡ dù tới kịp, xăng cuối ngày, % step đi / tắc / chờ / đứng yên |
| `agent_days.csv` | Mỗi xe × mỗi ngày: step dùng vào việc gì, vì sao đứng yên cuối ngày (hết xăng hay rảnh), số lần tới điểm mà không lấy được |
| `anneal.csv` | Mỗi ngày của đội luyện kim: số vòng, thời điểm tìm ra lời giải tốt nhất, điểm tăng so với tham lam, thống kê từng phép biến đổi |
| `traffic.csv` | Số ô đường thông thoáng / đông / tắc theo ngày |
| `teams/<chiến lược>.txt` | Hồ sơ từng chiến lược: hạng ở mọi trận + bảng từng ngày |
| `matches/<đề>_r<lượt>.json` | Dữ liệu đầy đủ từng trận |

## Xem lại trận trên giao diện web

```bash
python scripts/web_server.py 8000      # mở http://127.0.0.1:8000
```

Chọn **Chế độ → "Xem lại trận đấu trường"**, rồi chọn lần chạy (thư mục trong `results/`), trận,
đội cần xem và đội so sánh, bấm **Xem lại trận**.

- Xe tròn: đội đang xem (xanh = tuần tra, cam = tiếp nhiên liệu), có vệt đường đi 40 step gần nhất.
- Xe hình thoi tím: đội so sánh.
- Vòng vàng: ô vừa lấy udon ở step đó. Vòng xanh lá: xe vừa được đổ xăng.
- Số `x..` dưới điểm udon là kho còn lại **của đội đang xem**; điểm hết kho bị làm mờ.
- Đường đông / tắc tô màu theo trạng thái của ngày đang xem.
- Khung **Chẩn đoán ngày**: loại / phần so với mức tối đa, loại bỏ lỡ, xăng, % step đi / tắc / đứng yên,
  số liệu luyện kim, và điểm của đội so sánh tới cùng step.
- Bảng xe: xăng từng step, và cả ngày xe đó đi / tắc / chờ / đứng cuối bao nhiêu step.

Giải đấu mặc định lưu kế hoạch của mọi đội (khoảng 1 MB mỗi trận) để xem lại được; tắt bằng `--no-plans`.
Dữ liệu từng step được dựng lại bằng `src/arena/replay.py` (đã kiểm tra khớp với simulator).

Các file CSV mở thẳng bằng Excel hoặc pandas. Ngưỡng của cờ đỏ nằm trong
`src/arena/report.py` (`compute_flags`).

`--cap` giới hạn thời gian mỗi đội mỗi ngày để giải đấu chạy nhanh. Khi thi thật đội có
`daySeconds` (30–45 giây), nên luyện kim thật sẽ mạnh hơn trong đấu trường.
