# Các thuật toán điều khiển xe — HEXUDON

Thư mục này mô tả **mỗi thuật toán điều khiển từng xe như thế nào**: xe tuần tra chọn điểm đi ra sao, xe tiếp nhiên liệu làm gì, và kế hoạch của cả đội được ghép lại thế nào. Mọi mô tả đều bám sát code trong repo, kèm ví dụ thật lấy từ trận Q03 của giải `results/giai_dau_v1`.

| File | Nội dung |
| --- | --- |
| [00_nen_tang_chung.md](00_nen_tang_chung.md) | Những gì mọi thuật toán dùng chung: thuật toán nhận gì, trả gì; cách tính đường; chọn xe nào làm xe tiếp nhiên liệu; bộ giải mã lộ trình và cơ chế gọi xe tiếp nhiên liệu (dùng cho Dijkstra và luyện kim) |
| [01_greedy_bfs.md](01_greedy_bfs.md) | `greedy_bfs`: solver có sẵn của repo |
| [02_dijkstra.md](02_dijkstra.md) | `dijkstra`: tham lam theo thời gian thật |
| [03_luyen_kim.md](03_luyen_kim.md) | `anneal`: Dijkstra tham lam + luyện kim, đang là chiến lược tốt nhất |
| [04_lookahead.md](04_lookahead.md) | `lookahead`: luyện kim + chọn xe tiếp NL bằng chạy thử + phạt mất loại ngày mai |

## Hai quyết định mà mọi thuật toán phải đưa ra

1. **Trước trận, một lần:** xe nào là xe tuần tra (0), xe nào là xe tiếp nhiên liệu (1). Gửi qua `POST /api/game/agent-types`.
2. **Mỗi ngày:** chuỗi lệnh cho từng xe, gồm hướng đi `0..5` hoặc lệnh chờ `-k`. Tổng số step của mỗi xe phải đúng bằng `daySteps[ngày]`. Gửi qua `POST /api/game/actions`.

Cả hai đều cài bằng giao diện `BaseSolver` của repo (`select_agent_types` + `solve_day`), nên cùng một code chạy được trong đấu trường lẫn khi thi thật.

## So sánh nhanh: mỗi thuật toán điều khiển từng loại xe ra sao

| | greedy_bfs | dijkstra | anneal (luyện kim) |
| --- | --- | --- | --- |
| **Chọn loại xe** | Luật cứng: 1 xe tiếp NL nếu xăng < 250 và có ≥ 4 xe, ngược lại 0 (hoặc ép bằng `k`) | Số xe tiếp NL cố định `k`; xe "ở giữa nhất" làm xe tiếp NL | Chạy thử cả trận với 0/1/2 xe tiếp NL, chọn phương án tốt nhất (thực tế luôn chọn 1) |
| **Xe tuần tra chọn điểm** | Điểm gần nhất **theo số ô** (BFS), ưu tiên loại mới | Điểm tới **nhanh nhất theo thời gian thật** (Dijkstra, tính cả đường tắc), ưu tiên loại mới; 2 xe không cùng đuổi 1 loại mới | Lộ trình ban đầu như Dijkstra, sau đó **luyện kim sắp xếp lại lộ trình của cả đội** |
| **Lên kế hoạch từng xe** | Lần lượt từng xe, độc lập với nhau | Cả đội cùng lúc, xe nào đang ở thời điểm sớm nhất thì được đi tiếp trước | Như Dijkstra, nhưng thử hàng nghìn phương án và chấm từng phương án bằng simulator |
| **Hết xăng** | Xe tuần tra dừng tại chỗ tới hết ngày | Gọi xe tiếp nhiên liệu tới gặp, xe tuần tra đứng chờ rồi đi tiếp | Như Dijkstra |
| **Xe tiếp nhiên liệu** | Sau khi mọi xe tuần tra đã lên kế hoạch xong: đi tới chỗ cuối ngày của xe ít xăng nhất | Theo yêu cầu: chạy tới khi có xe sắp hết xăng; cuối ngày tới đứng cạnh xe ít xăng nhất | Như Dijkstra |
| **Thời gian lập kế hoạch** | ~0,01 giây/ngày | ~0,03 giây/ngày | Dùng 85% thời gian được cho |
| **Kết quả trong `giai_dau_v1`** (1 xe tiếp NL) | Hạng TB 7,4; 409 phần/trận | Hạng TB 4,6; 599 phần/trận | Hạng TB 2,1–2,7; ~630 phần/trận |

Xem phân tích đầy đủ trong `results/giai_dau_v1/PHAN_TICH.md`.

## Đọc các ví dụ

Ví dụ trong từng file lấy từ trận **Q03** (bản đồ 30×32, 5 xe, xăng tối đa 161, ngày 1 có 117 step, ngày 3 có 181 step). Cả ba đội đều chọn 4 xe tuần tra (xe 0–3) và 1 xe tiếp nhiên liệu (xe 4). Ô được ghi bằng chỉ số `pos = hàng × chiều rộng + cột`. "Loại theo thứ tự" là mã loại udon (brand) mỗi lần xe lấy được.

Muốn tự xem lại từng step: mở giao diện web, chọn "Xem lại trận đấu trường", lần chạy `giai_dau_v1`, trận `Q03 • lượt 0`.
