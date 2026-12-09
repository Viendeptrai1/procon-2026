# Sổ tay đọc sách cho HEXUDON

Ghi chú này ánh xạ từng bài toán con của HEXUDON sang mục cụ thể trong sách. Ký hiệu:
- `AIMA x.y` là mục trong `aima_4e/`.
- `PM x.y` là mục trong `poole_mackworth_1e/`.
- `Luke: <mục>` là mục trong `luke_essentials_metaheuristics/`.
- `CA x.y` là mục trong `brownlee_clever_algorithms/`.
- `OPS x.y` là mục trong `shen_orienteering_survey_2025/`.
- `VRP x.y` là mục trong `vrp_variants_guide_2019/`.

Mở nhanh bằng `python3 scripts/kb/kb.py search "<tên mục>" --corpus books`.

## Bài toán nhìn từ góc độ thuật toán

Về bản chất, đây là **Team Orienteering Problem** nhiều ngày: nhiều xe, mỗi ngày có ngân sách số bước cố định, đi gom phần thưởng ở các spot. Khác với dạng chuẩn ở mấy điểm:
- **Ràng buộc nhiên liệu**, có xe tiếp nhiên liệu đi gặp xe tuần tra.
- **Chi phí cạnh phụ thuộc ô xuất phát**, và trên đường bộ còn phụ thuộc giao thông. Giao thông lại do chính lộ trình hôm trước (cả của đối thủ) tạo ra.
- **Mục tiêu xếp hạng lần lượt từng tiêu chí**: loại udon của cả trận, rồi loại udon theo từng ngày, rồi số phần.

## Bài toán gần nhất trong tài liệu

HEXUDON là tổ hợp của các biến thể sau. Mỗi mục trong survey có phần benchmark và các thuật toán tốt nhất hiện có.

| Biến thể | Đọc | Phần tương ứng trong HEXUDON |
|---|---|---|
| Team Orienteering Problem (TOP) | OPS 3.2 | Nhiều xe, mỗi ngày có ngân sách số bước cố định |
| **Set Orienteering Problem** | OPS 5.4.1 | Ghé một spot bất kỳ của một chuỗi là được điểm cho cả chuỗi. Đây là `distinct_types` và `cumulative_daily_types`: lợi ích theo nhóm, không theo từng điểm |
| Multi-Period OP | OPS 5.1.1 | 10 ngày; vị trí và nhiên liệu cuối ngày là trạng thái đầu ngày sau |
| Time-Dependent OP | OPS 4.2 | Chi phí đi trên đường đổi theo ngày, do giao thông |
| Capacitated / Clustered OP | OPS 4.4, 4.5 | Kho của spot có hạn; các spot cùng chuỗi nằm thành cụm |
| VRP có tiếp nhiên liệu hoặc ràng buộc về xe | VRP 4.2 Specificities of Drivers and Vehicles | Giới hạn nhiên liệu, xe tiếp nhiên liệu |
| Mục tiêu nhiều tầng | VRP 2 Emerging Objectives | Xếp hạng lần lượt theo loại → loại theo ngày → số phần |

## Góc nhìn đối kháng: trận nhiều đội là một trò chơi tắc nghẽn (ghi 2026-12-09)

Kho sách hiện có chỉ nhìn HEXUDON như bài toán tối ưu một đội. Trong trận thật, nó là một **trò chơi nhiều người, đi đồng thời, lặp lại theo ngày**:
- Mỗi đội giải bài toán định tuyến của riêng mình. Kho udon tính riêng từng đội, nên đối thủ không lấy mất phần của ta ([evidence](../../evidence/2026-10-31_live_match_flow.md)).
- Các đội chỉ tương tác qua **giao thông**: tổng số bước dừng của mọi đội trên ô đường trong hai ngày trước, chia cho số đội ([rules.md](../../../context/rules.md)). Đây là một **trò chơi tắc nghẽn (congestion game) có độ trễ một ngày**.
- Giao thông hôm nay được tính từ các ngày trước, nên **đã biết chắc** lúc lập kế hoạch. Phần không chắc chỉ nằm ở các ngày sau, tức trong rollout. E048–E061 cho thấy đây chính là chỗ nghẽn: chọn ứng viên theo một dự đoán giao thông duy nhất thì khớp quá sát dự đoán đó.
- Mỗi sáng server cho biết vị trí và nhiên liệu cuối ngày của xe mọi đội (`others`, [KOSEN A39](../../evidence/2026-12-08_kosen_source_rules.md)). Mọi đội xuất phát cùng ô, cùng bản đồ, nên các đội mạnh sẽ đi gần giống nhau.

Lý thuyết và kinh nghiệm thi đấu liên quan:

| Chủ đề | Ý chính áp dụng | Nguồn |
|---|---|---|
| Congestion game, Rosenthal 1973 | Là potential game: luôn có cân bằng Nash thuần, và chuỗi best response luôn dừng. "Giả định đối thủ đi như ta rồi tối ưu đáp trả" là cách xấp xỉ có cơ sở | [Wikipedia](https://en.wikipedia.org/wiki/Congestion_game), [UPC AGT4](https://www.cs.upc.edu/~mjserna/docencia/agt-miri/26/AGT4-Potential-Games.pdf) |
| Orienteering cạnh tranh | Có mô hình hoá dạng trò chơi (PCMOP, SPCOG), nhưng ở đó phần thưởng bị chia giữa các đội; HEXUDON không chia phần thưởng, chỉ chia đường | [arXiv 2510.24515](https://arxiv.org/abs/2510.24515v1) |
| Tối ưu bền vững theo kịch bản | Chọn lời giải tốt trung bình hoặc ít hối tiếc nhất trên vài kịch bản, thay vì tốt nhất trên một kịch bản | [arXiv 1611.09754](https://arxiv.org/pdf/1611.09754) |
| Bot thi đấu (CodinGame) | Bot top thường dùng beam search và mô phỏng đối thủ bằng chính AI của mình. Giá trị của việc đoán đối thủ thay đổi theo game: lớn khi tương tác mạnh, nhỏ khi tương tác yếu | [Bomberman, arXiv 2203.09608](https://arxiv.org/pdf/2203.09608), [CodinGame blog](https://www.codingame.com/blog/?p=855) |
| Kaggle Halite / Lux AI | Đội thắng dùng cả luật tay lẫn RL hoặc imitation learning, nhưng cần hàng nghìn ván và GPU | [Lux microRTS, arXiv 2402.08112](https://arxiv.org/abs/2402.08112) |

Hệ quả: trước khi xây mô hình đối thủ, nên đo **giá trị của thông tin hoàn hảo**: nếu biết chính xác giao thông ngày mai thì ta hơn được bao nhiêu? Lợi ích nhỏ thì dừng; lợi ích lớn thì đáng làm mô hình "đối thủ đi như ta".

## Ánh xạ

| Bài toán con | Đọc | Ghi chú áp dụng |
|---|---|---|
| Đường đi ngắn nhất theo **số bước thật** giữa các spot (thay cho BFS đếm số ô hiện có) | AIMA 3.4.2 Dijkstra / uniform-cost; AIMA 3.5.2 A\*; PM 3.5.3 Lowest-Cost-First; PM 3.6.1 A\* | Mỗi ngày giao thông lại khác, nên đầu ngày chạy Dijkstra một lần từ mỗi spot và vị trí xe (khoảng 40 nguồn × 1024 ô). Có thể dùng `hex_distance × 1` làm heuristic chấp nhận được cho A\*, vì một bước đi tốn ít nhất 1 bước thời gian |
| Bảng khoảng cách dùng lại nhiều lần | PM 3.7.6 Dynamic Programming; PM 3.7.2 Multiple-Path Pruning | Tính trước ma trận spot × spot rồi tối ưu trên đồ thị nhỏ này, thay vì trên lưới |
| Chọn và sắp thứ tự spot cho từng xe trong một ngày | AIMA 4.1.1 hill-climbing; **AIMA 4.1.2 simulated annealing**; PM 4.8 Local Search (4.8.2, mục Simulated Annealing); **Luke: Single-State Methods** (Hill-Climbing, The Meaning of Tweak, Simulated Annealing, Tabu Search, Iterated Local Search); CA 4.2 Simulated Annealing (có mã giả và mục Heuristics về chọn tham số) | Lời giải là danh sách spot của mỗi xe. Các phép biến đổi lân cận: chèn, xoá, đổi chỗ giữa hai xe, 2-opt. Hàm mục tiêu kiểm tra số bước và nhiên liệu bằng simulator hoặc bằng một bản đánh giá nhanh tương đương |
| Dựng lộ trình theo thời gian, giữ k phương án tốt nhất | AIMA 4.1.3 local beam search; AIMA 3.5.5 memory-bounded search (beam); AIMA 3.5.4 weighted A\* | Beam search theo bước thời gian hoặc theo số spot đã ghé. Hợp với giới hạn 30–45 giây mỗi ngày |
| So sánh thuật toán ngẫu nhiên một cách công bằng | **PM 4.8.3 Evaluating Randomized Algorithms** | Chạy nhiều seed, nhìn phân phối kết quả theo thời gian chạy, không chỉ nhìn một lần chạy tốt nhất |
| Quần thể, lai ghép | AIMA 4.1.4 evolutionary algorithms; PM 4.9 Population-Based Methods; Luke: Population Methods | Để sau, khi SA hoặc beam đã chạy ổn |
| Dựng lời giải ngẫu nhiên có hướng rồi cải thiện cục bộ | Luke: Combinatorial Optimization > Greedy Randomized Adaptive Search Procedures (GRASP), Guided Local Search | Hợp với cách GreedyBFS hiện có: thêm yếu tố ngẫu nhiên vào bước chọn tham lam, chạy nhiều lần trong 30 giây, giữ lời giải tốt nhất |
| Ràng buộc cứng: đúng số bước, nhiên liệu, không vắt qua cuối ngày | AIMA 5.1.2 job-shop scheduling; AIMA 11.6 Time, Schedules, and Resources; PM 4.10 Optimization; PM 8.4 Planning as a CSP; Luke: Combinatorial Optimization > General-Purpose Optimization and Hard Constraints | Coi nhiên liệu là tài nguyên và lần gặp xe tiếp nhiên liệu là điểm nạp lại tài nguyên |
| Sửa nhanh một lời giải gần đúng | AIMA 5.4 Local Search for CSPs (min-conflicts) | Ví dụ khi kế hoạch thiếu nhiên liệu: sửa đúng chỗ vi phạm thay vì dựng lại từ đầu |
| Phối hợp xe tuần tra và xe tiếp nhiên liệu | AIMA 17.1.3–17.1.4 multiagent planning, cooperation and coordination | Tất cả xe thuộc cùng một đội nên lập kế hoạch tập trung. Điểm gặp nhau là biến quyết định chung giữa hai xe |
| Nhiều ngày, giao thông tương lai không biết trước | AIMA 4.5 Online Search Agents; AIMA 11.5.3 Online planning | Lập lại kế hoạch mỗi ngày. Dự tính hôm sau sẽ tắc ở đâu, rồi tránh tự làm tắc những tuyến mình sẽ cần. Mỗi xe đứng trên đường 1 bước là +1 lưu lượng ([rules.md §6](../../../context/rules.md)) |
| Dùng heuristic thay cho tìm kiếm đầy đủ | AIMA 3.6.2 relaxed problems | Ví dụ: cận trên của số loại udon còn có thể gom được, tính khi bỏ qua ràng buộc nhiên liệu |

## KACTL: cấu trúc đồ thị đáng dùng

KACTL là template C++; trong Python, dùng thư viện có sẵn trong môi trường thay vì chép code.

| Mục KACTL | Bài toán con của HEXUDON | Trong Python |
|---|---|---|
| `WeightedMatching.h` (Hungarian, ghép cặp trọng số trên đồ thị hai phía) | **Gán xe cho mục tiêu**: cuối ngày cho mỗi xe tuần tra đậu trên một spot thuộc chuỗi khác nhau với tổng số bước nhỏ nhất (E002); chia vùng hoặc chuỗi cho từng xe trước khi xếp lộ trình (E003b); chọn xe tuần tra nào gặp xe tiếp nhiên liệu (E005) | `scipy.optimize.linear_sum_assignment` |
| `MinCostMaxFlow.h` | Gán có sức chứa: mỗi spot có kho = số xe, mỗi xe có ngân sách số bước; phân bổ lượt thu giữa các xe; lên lịch gặp xe tiếp nhiên liệu nhiều ngày | `networkx.min_cost_flow` (networkx 3.6 có sẵn, chưa có trong `requirements.txt`) |
| `DirectedMST.h` (cây khung có hướng, Chu–Liu/Edmonds) | Khoảng cách giữa các spot không đối xứng (thời gian tính theo ô xuất phát). E004 đối xứng hoá bằng `min(d(a,b), d(b,a))`. Arborescence không phải matroid, nên không dùng được lập luận Gale trực tiếp; chỉ là hướng tìm trần chặt hơn nếu cần | `networkx.minimum_spanning_arborescence` |
| `FloydWarshall.h` | Khoảng cách mọi cặp. Với khoảng 30 spot trên 900 ô, chạy Dijkstra từ từng spot nhanh hơn | — |
| `10_Various`: `TernarySearch.h`, `KnuthDP.h`, `DivideAndConquerDP.h` | Ít liên quan. Chỉ có ích nếu phần chia ngân sách thời gian giữa các ngày được viết thành DP | — |
| `01_Contest`: danh sách gỡ lỗi (troubleshoot) | Danh sách kiểm tra khi solver hỏng trong lúc thi thật | — |

KACTL không có metaheuristic (SA, beam). Phần đó xem Luke và Brownlee ở trên.

## Sách chưa đủ ở đâu

Các nguồn sau vẫn chưa có trong kho:
- Lời giải top của AtCoder Heuristic Contest: kỹ thuật SA và beam search thực chiến, có giới hạn thời gian. Chúng là trang web (phần lớn tiếng Nhật), không phải PDF.
- Các bài open access nhưng bị chặn tải tự động: Gunawan et al. 2016, SAILS, và bài review định tuyến xe điện. Danh sách và link nằm trong [README](../README.md).
- Các bài trả phí, không có bản miễn phí hợp pháp: Vansteenwegen et al. 2011 (TOP survey), Erdoğan & Miller-Hooks 2012 (*A Green Vehicle Routing Problem*).
