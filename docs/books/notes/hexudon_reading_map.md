# Sổ tay đọc sách cho HEXUDON

Ghi chú này ánh xạ từng bài toán con của HEXUDON sang mục cụ thể trong sách. Ký hiệu:
- `AIMA x.y` là mục trong `aima_4e/`.
- `PM x.y` là mục trong `poole_mackworth_1e/`.

Mở nhanh bằng `python3 scripts/kb/kb.py search "<tên mục>" --corpus books`.

## Bài toán nhìn từ góc độ thuật toán

Về bản chất, đây là **Team Orienteering Problem** nhiều ngày: nhiều xe, mỗi ngày có ngân sách số bước cố định, đi gom phần thưởng ở các spot. Khác với dạng chuẩn ở mấy điểm:
- **Ràng buộc nhiên liệu**, có xe tiếp nhiên liệu đi gặp xe tuần tra.
- **Chi phí cạnh phụ thuộc ô xuất phát**, và trên đường bộ còn phụ thuộc giao thông. Giao thông lại do chính lộ trình hôm trước (cả của đối thủ) tạo ra.
- **Mục tiêu xếp hạng lần lượt từng tiêu chí**: loại udon của cả trận, rồi loại udon theo từng ngày, rồi số phần.

## Ánh xạ

| Bài toán con | Đọc | Ghi chú áp dụng |
|---|---|---|
| Đường đi ngắn nhất theo **số bước thật** giữa các spot (thay cho BFS đếm số ô hiện có) | AIMA 3.4.2 Dijkstra / uniform-cost; AIMA 3.5.2 A\*; PM 3.5.3 Lowest-Cost-First; PM 3.6.1 A\* | Mỗi ngày giao thông lại khác, nên đầu ngày chạy Dijkstra một lần từ mỗi spot và vị trí xe (khoảng 40 nguồn × 1024 ô). Có thể dùng `hex_distance × 1` làm heuristic chấp nhận được cho A\*, vì một bước đi tốn ít nhất 1 bước thời gian |
| Bảng khoảng cách dùng lại nhiều lần | PM 3.7.6 Dynamic Programming; PM 3.7.2 Multiple-Path Pruning | Tính trước ma trận spot × spot rồi tối ưu trên đồ thị nhỏ này, thay vì trên lưới |
| Chọn và sắp thứ tự spot cho từng xe trong một ngày | AIMA 4.1.1 hill-climbing; **AIMA 4.1.2 simulated annealing**; PM 4.8 Local Search (4.8.2, mục Simulated Annealing) | Lời giải là danh sách spot của mỗi xe. Các phép biến đổi lân cận: chèn, xoá, đổi chỗ giữa hai xe, 2-opt. Hàm mục tiêu kiểm tra số bước và nhiên liệu bằng simulator hoặc bằng một bản đánh giá nhanh tương đương |
| Dựng lộ trình theo thời gian, giữ k phương án tốt nhất | AIMA 4.1.3 local beam search; AIMA 3.5.5 memory-bounded search (beam); AIMA 3.5.4 weighted A\* | Beam search theo bước thời gian hoặc theo số spot đã ghé. Hợp với giới hạn 30–45 giây mỗi ngày |
| So sánh thuật toán ngẫu nhiên một cách công bằng | **PM 4.8.3 Evaluating Randomized Algorithms** | Chạy nhiều seed, nhìn phân phối kết quả theo thời gian chạy, không chỉ nhìn một lần chạy tốt nhất |
| Quần thể, lai ghép | AIMA 4.1.4 evolutionary algorithms; PM 4.9 Population-Based Methods | Để sau, khi SA hoặc beam đã chạy ổn |
| Ràng buộc cứng: đúng số bước, nhiên liệu, không vắt qua cuối ngày | AIMA 5.1.2 job-shop scheduling; AIMA 11.6 Time, Schedules, and Resources; PM 4.10 Optimization; PM 8.4 Planning as a CSP | Coi nhiên liệu là tài nguyên và lần gặp xe tiếp nhiên liệu là điểm nạp lại tài nguyên |
| Sửa nhanh một lời giải gần đúng | AIMA 5.4 Local Search for CSPs (min-conflicts) | Ví dụ khi kế hoạch thiếu nhiên liệu: sửa đúng chỗ vi phạm thay vì dựng lại từ đầu |
| Phối hợp xe tuần tra và xe tiếp nhiên liệu | AIMA 17.1.3–17.1.4 multiagent planning, cooperation and coordination | Tất cả xe thuộc cùng một đội nên lập kế hoạch tập trung. Điểm gặp nhau là biến quyết định chung giữa hai xe |
| Nhiều ngày, giao thông tương lai không biết trước | AIMA 4.5 Online Search Agents; AIMA 11.5.3 Online planning | Lập lại kế hoạch mỗi ngày. Dự tính hôm sau sẽ tắc ở đâu, rồi tránh tự làm tắc những tuyến mình sẽ cần. Mỗi xe đứng trên đường 1 bước là +1 lưu lượng ([rules.md §6](../../../context/rules.md)) |
| Dùng heuristic thay cho tìm kiếm đầy đủ | AIMA 3.6.2 relaxed problems | Ví dụ: cận trên của số loại udon còn có thể gom được, tính khi bỏ qua ràng buộc nhiên liệu |

## Sách chưa đủ ở đâu

Sách giáo khoa AI chỉ cho nền tảng. Các nguồn sau sát với dạng bài hơn và đáng thêm vào kho:
- Lời giải top của AtCoder Heuristic Contest: kỹ thuật SA và beam search thực chiến, có giới hạn thời gian.
- Các bài tổng quan về Orienteering Problem và Team Orienteering Problem (Vansteenwegen et al. 2011; Gunawan et al. 2016).
- VRP có tiếp nhiên liệu (Erdoğan & Miller-Hooks 2012, *A Green Vehicle Routing Problem*).
