# HEXUDON — Phân tích state, hành động và goal

Ngày tạo: 16/11/2026. Cập nhật: 17/11/2026 — chốt mô hình cơ sở theo đồng hồ chung. Phạm vi: Procon Việt Nam 2026; xây lại mô hình giải từ đầu trước khi chọn thuật toán.

## 1. Mục đích và cách đọc

**Quy ước hiện hành:** state cơ sở toàn đội X[d,t], một transition tiến đúng một step; mục 6–8 định nghĩa đầy đủ. Macro/Dijkstra chỉ là lựa chọn tăng tốc về sau, không trộn vào số nhánh 7^n của mô hình nguyên tử.

Tài liệu này trả lời bốn câu hỏi:

1. Đội mình biết gì tại thời điểm phải ra quyết định?
2. Cần ghi nhớ điều gì để đánh giá đúng một phương án?
3. Được quyết định những gì, và phương án nào hợp lệ?
4. Kết quả nào tốt hơn theo đúng cách BTC xếp hạng?

Chưa chọn cách tìm đường, dựng tuyến, phân công xe hay tìm kiếm. Không mặc định phải có một xe tiếp nhiên liệu, phải gom đủ mọi loại trong ngày đầu, hoặc phải dùng một cấu hình solver cũ.

Phân biệt nguồn của mỗi kết luận:

| Nhãn | Ý nghĩa |
|---|---|
| **Luật VN** | Có trong đề chính thức tiếng Việt |
| **API / đã kiểm** | Quy ước dữ liệu hoặc hành vi server đã được dự án kiểm tra |
| **Mô hình đề xuất** | Cách tổ chức dữ liệu và hợp đồng cho solver mới |
| **Giới hạn** | Chưa xác minh hoặc thông tin solver không biết |

Nguồn chính: [đề VN](<../official/2026_Procon_Problem VI.md>), [luật có nhãn nguồn](../../context/rules.md), [các câu hỏi còn mở](../../context/OPEN_QUESTIONS.md). Luật của tài liệu gốc có ưu tiên cao hơn một giả định thiết kế trong tài liệu này.

## 2. Goal: tối đa một bộ tiêu chí có thứ tự

**Luật VN:** BTC so theo thứ tự; chỉ xét tiêu chí tiếp theo khi tất cả tiêu chí đứng trước hòa.

1. Số loại udon khác nhau đã thu trong **cả trận**.
2. Tổng số loại udon khác nhau thu được **theo từng ngày**.
3. Tổng số phần udon đã thu trong cả trận.
4. Tổng thời gian phản hồi, càng thấp càng tốt.

Ký hiệu:

- `D`: số ngày; trong code dùng chỉ số `d = 0, ..., D - 1`.
- `B`: tập tất cả loại udon xuất hiện trên map.
- `C_d`: tập loại đội mình thực sự thu được trong ngày `d`.
- `q_d`: số phần đội mình thực sự thu được trong ngày `d`.
- `r_d`: thời gian phản hồi của ngày `d` theo phép đo BTC.

Mục tiêu cả trận:

```text
G1 = số phần tử của hợp C_0, C_1, ..., C_(D-1)
G2 = |C_0| + |C_1| + ... + |C_(D-1)|
G3 = q_0 + q_1 + ... + q_(D-1)
G4 = -(r_0 + r_1 + ... + r_(D-1))

Tối đa G = (G1, G2, G3, G4) theo thứ tự từ trái sang phải.
```

Không thay mục tiêu chính thức bằng một tổng trọng số tùy chọn như `100 × loại + số phần`. Một điểm heuristic có thể dùng bên trong thuật toán, nhưng phải được gọi rõ là heuristic và không được dùng thay luật khi kết luận ai thắng.

### 2.1. Ba tập/đại lượng dễ nhầm

| Thành phần | Phạm vi | Khi nào tăng? |
|---|---|---|
| `collected_match` | Cả trận | Thu được loại chưa có từ đầu trận |
| `collected_today` | Một ngày | Thu được loại chưa có trong ngày hiện tại |
| `servings_today` | Một ngày | Mỗi lần thu được một phần hợp lệ |

Ví dụ: hôm qua đã thu A; hôm nay thu một phần A tại một điểm bán. `collected_match` không tăng, `collected_today` có A, `servings_today` tăng 1. Sau đó thu A ở một điểm bán khác: số loại hôm nay không tăng, số phần có thể tăng thêm 1.

### 2.2. Ví dụ so kết quả

| Phương án | Loại cả trận | Tổng loại theo ngày | Tổng số phần | Kết luận |
|---|---:|---:|---:|---|
| X | 15 | 149 | 1.000 | Thua Y ở tiêu chí 2 |
| Y | 15 | 150 | 800 | Thắng X |
| Z | 14 | 150 | 2.000 | Thua cả X và Y ở tiêu chí 1 |

Thu đủ mọi loại là một đích tốt khi khả thi, không phải điều kiện hợp lệ của kế hoạch. Có map mà ngân sách ngày hoặc nhiên liệu không cho phép đạt đích đó.

### 2.3. Mục tiêu ngày và mục tiêu trận

Một quyết định tốt hôm nay có thể để xe ở vị trí hoặc mức nhiên liệu bất lợi cho ngày mai. Vì vậy:

- Kết quả một ngày chỉ là một phần của mục tiêu cả trận.
- Số loại mới của ngày hiện tại được tính so với `collected_match` **trước ngày đó**.
- Nhiên liệu còn lại, vị trí cuối ngày và traffic tương lai có giá trị chiến thuật nhưng chưa phải tiêu chí điểm độc lập của BTC.
- Tối đa điểm của mình là mục tiêu vận hành; nó không tự bảo đảm đứng nhất khi chưa biết điểm các đội khác.

### 2.4. Goal và điều kiện kết thúc không phải cùng một việc

Một ngày kết thúc tại t=S[d], mọi action hoàn tất; trận kết thúc sau ngày cuối. Thu đủ loại sớm không phải lý do dừng tìm kiếm vì còn số phần và trạng thái cho ngày sau. Mục tiêu G chỉ hoàn chỉnh khi kết thúc trận. Hết ngân sách tính toán thì xuất plan hợp lệ tốt nhất đang có, không tuyên bố đã tìm tối ưu.

### 2.5. Trần mục tiêu cả trận — mốc tham chiếu

**Ghi chú thiết kế 17/11/2026:** trước hết tối ưu một ngày với state đầu ngày và traffic đã biết; rollout nhiều ngày là phần bổ sung sau. Chưa triển khai solver hay chốt thuật toán tìm kiếm.

Đặt b=|B| là số loại trên map, D là số ngày, P là số xe tuần tra đã chọn, q_max[v] là kho tối đa tại spot v. Do vị trí/brand cố định, kho nạp lại đầu ngày và mỗi xe nhận tối đa một suất/spot/ngày:

```text
U_bound = tổng_v min(q_max[v], P)
G_ceiling = (b, D*b, D*U_bound)    # ba tiêu chí chất lượng
```

Đây là TRẦN LÝ THUYẾT theo loại/kho/đội xe, chưa xét bước, xăng và vị trí. Chưa bảo đảm tồn tại kế hoạch đạt trần. Loại khác nhau cả trận chỉ có trần b, không phải D*b. Trần suất này thay đổi nếu chọn số xe tuần tra khác; không dùng để mặc định chọn toàn xe tuần tra.

Ví dụ b=8, D=4, U_bound=50 thì trần là (8,32,200). Số suất tối ưu thực sự đạt được mỗi ngày có thể khác nhau do lịch bước, traffic, vị trí và xăng đầu ngày; không lấy điểm đạt được của một ngày nhân D rồi gọi là tối ưu cả trận.

Nếu G_so_far là ba tiêu chí chất lượng tích lũy tới state đang xét, có thể tính:

```text
gap_to_ceiling = G_ceiling - G_so_far   # trừ riêng từng thành phần
```

Đây là khoảng thiếu tới trần, không phải số bước cần đi, không phải giá trị phần thưởng còn chắc chắn thu được, và không đủ để dự đoán điểm tương lai. Hai state có cùng gap nhưng khác vị trí/xăng có thể có khả năng thu tiếp rất khác nhau. Không cộng ba thành phần gap thành một điểm đơn nếu chưa có hợp đồng heuristic riêng.

### 2.6. Điểm hôm nay — phải tính được cho từng kế hoạch

Với một kế hoạch hợp lệ P_d, gọi H là tập loại đã thu TRƯỚC hôm nay, C_d là tập loại mô phỏng thực thu hôm nay, q_d là số suất hôm nay:

```text
g_d(P_d) = ( |C_d \ H|, |C_d|, q_d )
```

Ba thành phần là số loại mới bổ sung vào thành tích cả trận, số loại hôm nay và số suất hôm nay. C_d/q_d lấy từ transition/simulator trên traffic hiện tại đã biết; không cộng điểm chỉ vì đã chọn đích hoặc kế hoạch hẹn.

Khi chỉ tối ưu một ngày, so g_d theo thứ tự từ điển, trong tập plan hợp lệ. Một kế hoạch phải có kết quả cụ thể; tuy nhiên kết quả được tính chính xác cho kế hoạch đó không chứng minh tìm kiếm đã tìm được tối ưu toàn cục của ngày. Các giới hạn tương thích simulator/server vẫn áp dụng như mục 11.

### 2.7. Rollout — ước lượng phần tương lai từ state cuối ngày

Mô phỏng P_d trả cả g_d và X_end(P_d), gồm vị trí/xăng từng xe, các loại đã thu, lịch sử liên quan. Đầu vào rollout là:

```text
future_estimate = rollout(
    X_end(P_d),
    seen = H hợp C_d,
    lịch ngày còn lại,
    mô hình / kịch bản traffic tương lai,
    ngân sách lập kế hoạch thử
)
```

Rollout dựng/mô phỏng các kế hoạch tương lai trên giả định đã công bố. Không suy phần thưởng chỉ từ G_ceiling-g_d; không dùng traffic/nhiễu benchmark các ngày sau như đầu vào thật của solver. Lịch bước đã biết khác với traffic tương lai chưa biết.

Điểm hôm nay là kết quả xác định của plan theo simulator hiện tại. Điểm tương lai là ƯỚC LƯỢNG, phụ thuộc cả mô hình traffic và chất lượng planner dùng trong rollout; có thể xếp hạng sai ứng viên. Không mặc định một mô hình một đội phù hợp mọi chế độ thi/benchmark.

### 2.8. Kết hợp hôm nay với rollout, không đếm trùng loại

Nếu chỉ dự đoán ngày mai, gọi C_hat là tập loại dự đoán thu ngày d+1, q_hat là số suất dự đoán:

```text
h_(d+1)(P_d) = (
    |C_hat \ (H hợp C_d)|,
    |C_hat|,
    q_hat
)

V(P_d) = g_d(P_d) + h_(d+1)(P_d)
       = (
           |C_d \ H| + |C_hat \ (H hợp C_d)|,
           |C_d| + |C_hat|,
           q_d + q_hat
         )
```

Cộng RIÊNG từng thành phần rồi so V theo thứ tự từ điển. Không cộng loại và suất vào cùng một đại lượng. Các điểm của ngày đã qua giống nhau giữa các ứng viên từ cùng state đầu ngày nên có thể bỏ khỏi phép so.

Ví dụ H={A}, C_d={A,B}, q_d=5; dự đoán ngày mai C_hat={B,C}, q_hat=4:

```text
g = (1,2,5)     # hôm nay thêm B
h = (1,2,4)     # ngày mai chỉ C là loại mới; B không mới lần nữa
V = (2,4,9)
```

Thành phần thứ nhất đếm B,C mỗi loại một lần; thành phần thứ hai vẫn đếm B ở cả hai ngày theo đúng luật tổng loại theo ngày.

Nếu rollout nhiều ngày, loại mới tương lai phải là số phần tử của HỢP các tập loại dự đoán, bỏ các loại đã thuộc H hợp C_d. Tương đương cập nhật seen sau mỗi ngày mô phỏng. Không cộng số loại mới từng ngày mà quên cập nhật seen. Nếu ngày cuối không còn tương lai thì h=(0,0,0).

V chỉ phản ánh chân trời đang chấm. Hôm nay + một ngày dự đoán chưa là điểm tối ưu cả trận nếu còn các ngày phía sau. Nếu áp dụng rào không hy sinh loại hôm nay, hoặc phạt rủi ro dự báo, phải ghi đó là chính sách thiết kế riêng và đo trade-off; chưa mặc định chọn quy tắc bảo vệ của solver cũ.

### 2.9. Phạm vi xây dựng và workflow đã thống nhất

```text
Giai đoạn 1: giải bài toán một ngày
  State đầu ngày + traffic đã biết
    → tìm các kế hoạch toàn đội
    → mô phỏng tính hợp lệ, g_d và X_end
    → chọn theo g_d; chưa chấm giá trị tương lai.

Giai đoạn 2: bổ sung ảnh hưởng tương lai
  Với từng ứng viên hôm nay
    → rollout từ X_end theo giả định traffic hợp lệ
    → thu h_future
    → V = g_d + h_future, cộng theo từng tiêu chí
    → chọn kế hoạch HÔM NAY.

Ngày sau nhận state thật và lập kế hoạch lại.
```

Trong giai đoạn 1, vị trí/xăng cuối ngày vẫn được ghi đúng để giữ khả năng mở rộng; chưa dùng để tuyên bố tối ưu cả trận. Trong giai đoạn 2, các kế hoạch tương lai của rollout phục vụ đánh giá, không phải cam kết thực hiện dù quan sát ngày sau khác dự báo.

## 3. Phân biệt bốn lớp dữ liệu

| Lớp | Nghĩa | Ví dụ |
|---|---|---|
| **Cấu hình `K`** | Các tham số nền đã công bố của trận | Map, điểm bán, loại udon, bình nhiên liệu, lịch bước |
| **Trạng thái thật `Z`** | Mọi thứ cần để môi trường diễn tiến chính xác | Xe, kho, lịch sử giao thông của các đội, các lần thu trong ngày |
| **Quan sát `O_d` và bộ nhớ `M_d`** | Những gì solver được nhận hoặc tự giữ tới đầu ngày `d` | Xe đội mình, traffic hiện tại, các loại đã thu, lịch sử đã biết |
| **State tìm kiếm `X`** | Một phương án giả định đang được thuật toán đánh giá | Các tuyến thử, thời gian đến điểm, nhiên liệu dự kiến, kho dự kiến |

Solver quyết định bằng `(K, O_d, M_d)`; không được đọc thẳng phần trạng thái môi trường bị ẩn. State tìm kiếm không được ghi đè state thực khi đang thử một phương án.

```mermaid
flowchart LR
    K["Cấu hình K"] --> P["Lập kế hoạch ngày d"]
    O["Quan sát O_d"] --> P
    M["Bộ nhớ M_d"] --> P
    P --> A["Hành động cả đội A_d"]
    A --> E["Server / simulator thực thi"]
    U["Hoạt động bên ngoài đội mình"] --> E
    E --> N["Quan sát và kết quả ngày tiếp"]
    N --> O
    N --> M
```

## 4. Cấu hình trận `K`

**Luật VN + API / đã kiểm:** dữ liệu này được đọc từ cấu hình trận, không gán cứng bằng những mức từng quan sát ở practice/mock.

| Trường khái niệm | Ý nghĩa | Tương ứng hiện có |
|---|---|---|
| `width`, `height` | Kích thước lưới; mỗi chiều 8–32 | `BoardConfig.width/height` |
| `terrain[cell]` | Đồng bằng, đường, núi hoặc ao | `BoardConfig.cells` |
| `neighbors[cell]` | Tối đa sáu ô lục giác kề | Tính bằng `HexGrid` |
| `spots` | Vị trí điểm bán | `BoardConfig.spots` |
| `brand[spot]` | Loại udon của điểm bán | `Spot.brand` |
| `max_stock[spot]` | Kho tối đa, từ 1 đến số xe mỗi đội | `Spot.max_stocks` |
| `D` | Số ngày, từ 4 đến 10 | `len(board.day_steps)` |
| `S[d]` | Số bước hoạt động ngày `d` | `BoardConfig.day_steps[d]` |
| `T[d]` | Cửa sổ phản hồi tính theo giây | `BoardConfig.day_seconds[d]` và hạn thực tế |
| `F` | Dung lượng nhiên liệu xe tuần tra | `BoardConfig.fuel_limits` |
| `N_agents` | Số xe mỗi đội, từ 3 đến 8 | Độ dài danh sách xe của đội |
| `initial_positions` | Vị trí đầu trận của xe đội mình | `TeamConfig.agents` |
| `busy`, `jammed` | Hai ngưỡng phân loại lưu lượng | `busy_threshold`, `jammed_threshold` |
| `N_teams` | Số đội để giải thích công thức traffic | Cần xác định theo chế độ; không tự lấy `players` cho mọi tình huống |

`TeamConfig.agents` là vị trí **đầu trận**. Khi sang ngày mới phải dùng vị trí hiện tại trong quan sát, không đặt xe về các ô ban đầu.

Các mức 30/45 giây hay các khuôn địa hình đã thấy là đặc điểm của dữ liệu hiện có, không phải giới hạn chung mà thuật toán được phép mặc định.

## 5. State ra quyết định ở đầu ngày

### 5.1. Quan sát `O_d`

**Mô hình đề xuất:** chuẩn hóa dữ liệu đầu ngày thành:

| Trường | Ý nghĩa |
|---|---|
| `day_index` | Ngày hiện tại, bắt đầu từ 0 |
| `agents[i].kind` | Vai trò xe, đã chọn từ đầu trận |
| `agents[i].pos` | Ô hiện tại |
| `agents[i].fuel` | Nhiên liệu hiện tại; chỉ là tài nguyên giới hạn đối với xe tuần tra |
| `road_status[cell]` | Trạng thái đường hiện tại, cố định trong ngày |
| `deadline` / `remaining_seconds` | Hạn trả lời thực tế và ngân sách còn lại |
| `others`, nếu có | Quan sát về các đội khác; không đồng nghĩa biết kế hoạch sắp tới của họ |

`DayState` hiện có mang phần lớn dữ liệu này. Nó không tự chứa toàn bộ lịch sử trận, bộ nhớ loại udon hoặc một mô hình đầy đủ về đối thủ.

### 5.2. Bộ nhớ `M_d`

| Trường | Vì sao cần? |
|---|---|
| `collected_match` | Biết loại nào thật sự còn mới đối với cả trận |
| `cumulative_types_completed` | Tổng số loại/ngày của những ngày đã kết thúc |
| `servings_completed` | Tổng số phần của những ngày đã kết thúc |
| `response_time_completed` | Theo dõi tiêu chí thời gian, khi có nguồn đo phù hợp |
| `own_road_history` | Số bước xe đội mình hiện diện trên từng ô đường, tối thiểu giữ hai ngày gần nhất nếu cần dự báo |
| `execution_history` | Kế hoạch đã nộp, kết quả xác nhận và sai lệch nếu có |

Không cộng lại điểm một ngày khi nhận trùng phản hồi hoặc chạy lại hàm đánh giá. Mỗi ngày đã xác nhận chỉ được cập nhật một lần.

**Nguồn sự thật:** ưu tiên kết quả thực thi/quan sát server nếu có. Nếu API chỉ trả số lượng loại, không suy ra được chính xác tập tên loại. Khi phải khôi phục `collected_match` bằng kế hoạch và simulator, phải ghi rõ đây là dữ liệu khôi phục và đối chiếu với phản hồi thực tế. Không khẳng định API luôn trả trực tiếp mọi trường bộ nhớ trên.

### 5.3. Bất biến ở đầu ngày

- Xe giữ vị trí cuối ngày trước.
- Xe tuần tra giữ nhiên liệu cuối ngày trước; chỉ ngày đầu mặc định bình đầy.
- Kho mỗi điểm bán được nạp lại mức tối đa cho đội mình.
- Tập điểm đã thu của từng xe trong ngày được reset.
- `collected_today` và `servings_today` được reset.
- `collected_match` và điểm của các ngày đã hoàn thành được giữ lại.
- Ngày đầu đường thông thoáng; các ngày sau dùng trạng thái server vừa cung cấp.

Do đó hai state có cùng vị trí xe nhưng khác nhiên liệu hoặc khác `collected_match` có thể cần quyết định khác nhau.

## 6. State cơ sở: toàn đội tại cùng một thời điểm

**Chốt thiết kế 17/11/2026:** state cơ sở là `X[d,t]`, chứa toàn đội ở ngày d và thời điểm chung t, sau khi xử lý xong mọi sự kiện của bước t, trước khi gán lệnh mới. Một lần chuyển cơ sở là `X[d,t] -> X[d,t+1]`.

- t là đồng hồ chung, không có một t độc lập cho từng xe.
- Một STEP là một đơn vị thời gian; một ACTION di chuyển có thể mất 1, 2, 3 hoặc 4 step.
- Các xe có thể hoàn thành action ở các thời điểm khác nhau nhưng luôn nằm trong cùng X[d,t].
- t=0 là đầu ngày, chưa tự thu udon hoặc tiếp xăng; sự kiện xảy ra ở frame 1..S[d].
- Lệnh mới chỉ gán cho xe rảnh; xe bận không được đổi hướng hay hủy giữa chừng.

### 6.1. Schema khái niệm

```text
X[d,t] = {
  day_index: d,
  step: t,
  agents[i]: {
    role,
    pos,                     # vị trí vật lý tại frame t
    fuel,                    # nhiên liệu thực ở frame t
    pending: null | {
      kind: MOVE | WAIT,
      destination,           # ô đích nếu MOVE
      remaining_steps,       # số step còn lại để hoàn tất
      fuel_cost_on_arrival   # chi phí sẽ trừ khi đến, không trừ hai lần
    }
  },
  remaining_stock[v],
  collected_spots_today[i],
  collected_today,
  servings_today,
  collected_match_before_day,
  cumulative_types_completed,
  servings_completed,
  road_stays_today,
  own_road_history
}
```

Cấu hình map, spot, lịch ngày, bình xăng và traffic hiện tại được tham chiếu như dữ liệu đọc chung, không sao chép vào mỗi node. Trong ngày, `collected_match_before_day` cố định; tập loại cả trận tới state hiện tại được suy ra bằng hợp của tập đó và `collected_today`, không cộng đếm hai lần.

Lệnh WAIT nhiều step cần `pending` khi tái hiện kế hoạch API đã nén; trong không gian action cơ sở chỉ cần WAIT_ONE, hoàn thành sau một bước. `remaining_steps` luôn dương nếu pending khác null. Khi về 0, xử lý hoàn thành rồi đặt pending=null.

Các trường phục vụ khôi phục đường tìm kiếm (`parent`, `joint_action`) và cache có thể lưu ngoài state vật lý. `appointments`/đích/chuỗi lệnh đã cam kết chỉ cần thêm nếu thuật toán dùng macro; không là giả định bắt buộc của mô hình cơ sở.

### 6.2. Vì sao phải lưu action đang chạy?

Nếu xe rời đồng bằng ở thời điểm 0, nó ở ô nguồn tại frame 1 và tới ô đích tại frame 2. Tại frame 1, nó chưa được chọn lệnh khác dù vị trí vẫn là ô nguồn. Xe rảnh đang cùng ô ấy có quyền chọn lệnh mới. Vì vậy chỉ trùng vị trí/xăng chưa đủ để coi hai state tương đương.

Nhiên liệu của MOVE được kiểm khi bắt đầu lệnh, trừ khi tới ô đích theo simulator hiện hành. Không trừ xăng ngay lúc tạo pending rồi lại trừ lần nữa khi đến. Các trường hợp tiếp xăng giữa lúc đang rời ô phải theo quy tắc bảo thủ đã ghi trong Q5, không tự suy ra một luật mới.

### 6.3. Kho, loại và suất

- Một loại có thể có nhiều spot; một xe có thể lấy nhiều suất cùng loại ở các spot khác nhau.
- Mỗi xe chỉ nhận tối đa một suất/spot/ngày; xe khác vẫn có thể lấy nếu còn kho.
- Bởi vậy phải giữ `collected_spots_today[i]` theo xe cùng với kho chung của đội; không dùng một visited chung cho mọi xe.
- Chỉ ghi loại/suất khi transition thực sự thu được phần. Gán đích, đi ngang spot hết kho hoặc chỉ định một cuộc hẹn chưa tạo điểm.

Kho riêng theo đội; đối thủ tác động qua giao thông, không trực tiếp lấy mất kho đội mình.

### 6.4. State thật, state giả định và lịch tuyến

X[d,t] trong tìm kiếm là một nhánh mô phỏng từ quan sát đầu ngày, không phải solver sẽ nhận state server ở mọi step. Đầu ra vẫn là cả danh sách lệnh cho ngày đó; các state giữa ngày dùng nội bộ khi lập kế hoạch.

Không được coi các prefix của xe ở những thời điểm khác nhau là một state vật lý đồng bộ. Nếu thuật toán lưu lịch tuyến chưa hoàn chỉnh theo xe, đó là biểu diễn kế hoạch riêng; phải quy về cùng timeline trước khi kiểm tra cuộc gặp, kho và điểm.

## 7. Không gian hành động

### 7.1. Hành động đầu trận: chọn vai trò

Với `n` xe, đầu ra là:

```text
agent_types = [kind_0, kind_1, ..., kind_(n-1)]
kind_i = 0: xe tuần tra
kind_i = 1: xe tiếp nhiên liệu
```

Vai trò được chọn một lần và không đổi trong trận. Xe tiếp nhiên liệu không thu udon và không có giới hạn nhiên liệu như xe tuần tra. Chưa giả định số xe tiếp nhiên liệu tối ưu là bao nhiêu.

### 7.2. Hành động mỗi ngày: một kế hoạch chung cho cả đội

```text
actions = [actions_of_agent_0, ..., actions_of_agent_(n-1)]
```

Mỗi danh sách chứa các số nguyên:

| Giá trị | Ý nghĩa |
|---|---|
| `0` | Đi lên trái |
| `1` | Đi lên phải |
| `2` | Đi sang phải |
| `3` | Đi xuống phải |
| `4` | Đi xuống trái |
| `5` | Đi sang trái |
| `-k`, với `k >= 1` | Chờ tại chỗ `k` bước |

**`0` là hướng đi, không phải đứng yên.** Cách xác định ô hàng chéo phụ thuộc hàng chẵn/lẻ; dùng `HexGrid`, không tự cộng một độ lệch cố định cho mọi hàng.

Không có lệnh riêng để “ăn udon” hoặc “bơm xăng”. Hai sự kiện này diễn ra tự động khi đủ điều kiện vị trí/thời gian và vai trò.

### 7.3. Action cơ sở tại X[d,t]

Đặt A_i(X) là tập lựa chọn của xe i:

| Trạng thái xe | Lựa chọn nội bộ |
|---|---|
| Rảnh | MOVE(direction) hợp lệ hoặc WAIT_ONE |
| Bận, pending khác null | Chỉ CONTINUE |

`CONTINUE` chỉ là ký hiệu tìm kiếm: giữ lệnh đang chạy, không phát một mã lệnh mới lên API. `WAIT_ONE` được xuất thành -1; nhiều lần chờ liên tiếp có thể gộp -k. Mã 0 vẫn là hướng đi, không phải chờ.

Một joint action là `a=(a_0,...,a_(n-1))`. Tất cả lựa chọn mới được quyết định tại cùng t, trước khi thực hiện frame t+1. Nếu tạo tổ hợp từng xe bằng code, không được cho xe sau nhìn thấy kết quả tương lai t+1 của xe trước để chọn lệnh cùng bước.

Số nhánh trước khi gộp state tương đương:

```text
b(X) = tích_i |A_i(X)|
```

Giới hạn 7^n áp dụng khi mọi xe rảnh và đều có 6 hướng + chờ một bước. Xe bận có đúng 1 lựa chọn; ao/biên/thiếu xăng/không đủ bước còn lại làm giảm số hướng hợp lệ. Nếu cho phép chọn mọi độ dài chờ k ngay trong một lần mở rộng, tập action đã khác và không còn đúng giới hạn 7 lựa chọn này.

### 7.4. Số bước và nhiên liệu

Chi phí rời một ô:

| Ô xuất phát | Step để hoàn thành MOVE | Nhiên liệu xe tuần tra |
|---|---:|---:|
| Đồng bằng | 2 | 1 |
| Núi | 3 | 2 |
| Đường thông thoáng | 1 | 2 |
| Đường đông đúc | 2 | 2 |
| Đường ùn tắc | 4 | 2 |
| WAIT_ONE | 1 | 0 |

Không đi vào ao/ra ngoài map. Xe tiếp tế chịu cùng thời gian nhưng không tốn xăng. Số phần tử danh sách lệnh không bằng số bước thời gian.

### 7.5. Mô hình nguyên tử và mô hình macro: hai lựa chọn tìm kiếm

| Lựa chọn | Action mà tìm kiếm mở rộng | Vai trò Dijkstra |
|---|---|---|
| Cơ sở, nguyên tử | Các hướng/chờ cho xe rảnh; CONTINUE cho xe bận | Không bắt buộc cho thực thi; có thể tính khoảng cách/heuristic |
| Macro, tùy chọn tăng tốc | Chọn spot đích, đường cụ thể, cuộc hẹn hoặc tái bố trí | Cung cấp đường ứng viên step–fuel giữa các điểm |

**Hiện chỉ chốt mô hình cơ sở. Chưa chốt dùng macro hay thuật toán tìm kiếm nào.** Khi tìm trực tiếp từng hướng, chuỗi action tự tạo đường; không đồng thời bắt buộc một tầng Dijkstra khác chọn đường cho cùng quyết định.

Macro nếu được chọn sau này là chuỗi lệnh có thời gian, được biên dịch và kiểm theo cùng X[d,t]. Nó không tạo đồng hồ riêng cho mỗi xe, không làm xe khác đứng im, không tự nạp đầy xăng vì đã gán đích T. Nếu nhảy tới sự kiện thay vì từng step, transition vẫn phải tính đúng mọi sự kiện thu udon/tiếp xăng/lưu lượng ở giữa.

Chọn một macro cho một xe không đương nhiên là một bước thời gian. Thuật toán phải khai báo đang mở rộng một nút kế hoạch hay đang tiến đồng hồ vật lý. Số nhánh macro phụ thuộc tập đích/đường/cuộc hẹn, không dùng 7^n để mô tả.

### 7.6. Điều kiện hợp lệ trước khi xét goal

1. Đúng số danh sách action và thứ tự xe.
2. Mã lệnh hợp lệ, không vào ao/ra ngoài map.
3. MOVE mới phải hoàn thành trước hoặc đúng S[d]; xe đang bận không nhận lệnh khác.
4. Mỗi xe có đúng S[d] bước theo hợp đồng simulator/API; xong sớm bù chờ.
5. Đủ xăng khi khởi động MOVE; tiêu hao và tiếp xăng kiểm theo timeline.
6. Điểm tính theo kho và giới hạn một phần/xe/spot/ngày; không cộng thưởng giả định.
7. Tính, kiểm và nộp kế hoạch trước hạn.

Kho hết không tự làm đường đi bất hợp lệ; xe chỉ không nhận thêm suất. Xe được đứng chung ô, không tự thêm ràng buộc tránh va chạm. Thiếu loại udon là kết quả điểm thấp hơn, không phải plan sai luật.

## 8. Chuyển trạng thái và cập nhật điểm

### 8.0. Transition cơ sở: X[d,t] -> X[d,t+1]

Với t<S[d], thực hiện một joint action:

1. Kiểm và gán MOVE/WAIT_ONE cho các xe rảnh; xe bận chỉ CONTINUE. Không tiến đồng hồ riêng từng xe.
2. Cho toàn đội tiến đúng một step, giảm thời gian còn lại của action.
3. Với MOVE vừa hoàn thành: cập nhật vị trí và trừ xăng; đặt xe về rảnh. WAIT hoàn thành cũng về rảnh.
4. Xử lý thu udon theo vị trí frame t+1, kho và mask từng xe; xử lý tiếp nhiên liệu theo đồng vị trí. Thứ tự tương thích simulator hiện tại là đến ô/trừ xăng → thu udon → tiếp xăng.
5. Ghi lưu lượng trên ô đường cho frame đó, cập nhật các tập loại và suất, tạo X[d,t+1].

Sự kiện thu udon/tiếp xăng có thể xảy ra khi xe đang chờ hoặc vẫn còn ở ô nguồn của một MOVE nhiều bước. Không chỉ xét các sự kiện lúc xe hoàn thành đường tới waypoint. Ở t=S[d] không mở lệnh mới; chốt kết quả ngày.

Ví dụ thời gian, không có spot/tiếp tế trong các ô đang xét: A rảnh ở đồng bằng, B rảnh ở đường thông thoáng, mỗi xe có 10 xăng. Tại X[d,0] chọn cho cả hai MOVE một ô:

| State | Xe A | Xe B |
|---|---|---|
| X[d,0], trước gán lệnh | Ô P, xăng 10, rảnh | Ô Q, xăng 10, rảnh |
| X[d,1] | Vẫn P, xăng 10, MOVE tới P' còn 1 step | Đã tới Q', xăng 8, rảnh |
| Lựa chọn tại t=1 | Chỉ CONTINUE | Chọn WAIT_ONE trong ví dụ |
| X[d,2] | Đã tới P', xăng 9, rảnh | Vẫn Q', xăng 8, rảnh |

Đồng hồ không mất đồng bộ: cả hai xe cùng ở t=1 hoặc cùng ở t=2. Chỉ khác thời điểm hoàn thành action.


### 8.1. Khi thu một phần

Nếu xe `i` là xe tuần tra, ở điểm `v`, điểm còn kho và xe chưa thu ở đó trong ngày:

```text
remaining_stock[v] -= 1
collected_spots_today[i].add(v)
collected_today.add(brand[v])
servings_today += 1
```

Không tăng số loại chỉ vì “đi qua một loại” nếu kho hết và không thu được phần.

Xe đậu sẵn trên điểm bán từ ngày trước có thể thu ở bước 1 ngày mới. Không coi bước 0 đã tự thu phần. Xe tiếp nhiên liệu đứng trên điểm bán vẫn không thu udon.

### 8.2. Khi tiếp nhiên liệu

Khi xe tuần tra và xe tiếp nhiên liệu cùng đội ở cùng ô trong một bước, xe tuần tra được nạp đầy. Chỉ cùng điểm hẹn nhưng khác thời điểm chưa đủ.

Theo hành vi đã kiểm, xe tới ô có xe tiếp nhiên liệu được trừ nhiên liệu di chuyển rồi nạp đầy ngay tại bước tới. Không dựa vào trường hợp đang thiếu xăng nhưng hy vọng được tiếp giữa lúc rời ô: đó là điểm chưa xác minh, và mô hình an toàn hiện tại không chấp nhận.

### 8.3. Khi kết thúc ngày

Chỉ sau khi xác nhận kết quả ngày:

```text
collected_match = collected_match hợp collected_today
cumulative_types_completed += len(collected_today)
servings_completed += servings_today
```

Giữ vị trí, nhiên liệu cuối ngày và cập nhật lịch sử đường. Sang ngày sau reset phần dữ liệu chỉ có hiệu lực trong ngày, nạp lại kho và nhận traffic mới.

Một state đầu ngày đầy đủ cho việc quyết định vì thế cần nhiều hơn danh sách vị trí xe. Hai phương án có điểm hôm nay bằng nhau vẫn có thể để lại tiềm năng ngày mai khác nhau.

### 8.4. Traffic giữa các ngày và phần không biết

Gọi `h[d, team, cell]` là tổng số bước các xe của một đội hiện diện trên ô đường trong ngày `d`. Theo luật, lưu lượng dùng cho ngày `d + 1` là:

```text
load[d + 1, cell] = tổng theo các đội của
                   (h[d, team, cell] + h[d - 1, team, cell]) / N_teams
```

Với ngày chưa tồn tại, lấy đóng góp bằng 0. Ngày đầu đường thông thoáng. So `load` với hai ngưỡng để xác định trạng thái; trạng thái giữ nguyên trong ngày đó.

Solver có thể ghi lại `h` của đội mình. Traffic hiện tại chỉ là ba mức phân loại, không cho biết chính xác toàn bộ lưu lượng và hành động tương lai của đối thủ. Vì vậy `(DayState + lịch sử đội mình)` chưa chứa đủ thông tin để dự đoán chính xác mọi diễn biến của trận nhiều đội. Theo thuật ngữ mô hình hóa, đây chưa phải trạng thái Markov đầy đủ.

Trong benchmark có nhiễu, simulator giữ `ExtTraffic`, nhưng solver chỉ nhận trạng thái đường đầu ngày. Không đưa bảng nhiễu các ngày sau vào đầu vào thuật toán mới. Phần nhiễu tổng hợp là cơ chế thử nghiệm, không phải một trường dữ liệu mà luật cho đội biết trước.

## 9. Hợp đồng đầu vào/đầu ra đề xuất

Đây là mô hình khái niệm, chưa phải thay đổi API hoặc code:

```text
choose_roles(config, initial_positions, selection_deadline)
    -> agent_types

plan_day(config, observation, memory, planning_budget)
    -> joint_actions

evaluate_plan(config, observation, memory, joint_actions, assumptions)
    -> valid / lỗi
    -> loại thu hôm nay, số phần hôm nay
    -> vị trí, nhiên liệu cuối ngày
    -> diễn biến dùng để giải thích kết quả

update_memory(memory, confirmed_execution)
    -> memory của ngày kế tiếp
```

`assumptions` chỉ dùng cho dự báo và phải ghi rõ. Ví dụ giả sử traffic ngày mai giữ nguyên là một giả định, không được biến thành quan sát thật.

Các cache tìm đường, cách chấm heuristic, seed và giới hạn vòng tìm kiếm thuộc cấu hình/cách vận hành của thuật toán. Chúng không thuộc luật vật lý của trận và chưa được quyết định trong tài liệu này.

## 10. Ví dụ kiểm bằng tay

Ví dụ minh họa hợp đồng, không phải một case để xếp hạng solver. Dùng lưới 8×8 toàn đồng bằng; trận có 4 ngày, mỗi ngày 8 bước và 30 giây phản hồi; bình nhiên liệu 10. Chỉ xét ngày đầu.

| Xe | Vai trò đã chọn | Vị trí đầu | Nhiên liệu đầu |
|---|---|---:|---:|
| 0 | Tuần tra | 9 | 10 |
| 1 | Tuần tra | 17 | 10 |
| 2 | Tiếp nhiên liệu | 25 | Không là tài nguyên giới hạn |

Điểm bán: ô 10 loại A, ô 11 loại B, ô 18 loại B, ô 26 loại C. Mỗi điểm có kho tối đa 2. Các ô xuất phát không có điểm bán.

Kế hoạch:

```python
actions = [
    [2, 2, -4],  # Xe 0: 9 -> 10 -> 11, rồi chờ 4 bước.
    [2, -6],     # Xe 1: 17 -> 18, rồi chờ 6 bước.
    [2, -6],     # Xe 2: 25 -> 26, rồi chờ 6 bước.
]
```

- Xe 0 dùng `2 + 2 + 4 = 8` bước, thu A ở ô 10 và B ở ô 11, còn 8 nhiên liệu.
- Xe 1 dùng `2 + 6 = 8` bước, thu B ở ô 18, còn 9 nhiên liệu.
- Xe 2 dùng `2 + 6 = 8` bước, đến ô 26 nhưng **không thu C** vì là xe tiếp nhiên liệu.
- Cả đội thu 3 phần, nhưng chỉ có 2 loại: `{A, B}`.
- Sau ngày đầu: `G1 = 2`, `G2 = 2`, `G3 = 3`; thời gian tính/nộp được đo riêng.
- Sang ngày sau kho được nạp lại. Nếu cả ba xe chỉ chờ, hai xe tuần tra đang ở hai điểm B sẽ thu tổng 2 phần ở bước 1, chỉ thêm 1 loại cho ngày đó, không thêm loại mới cả trận.

Ví dụ cho thấy: số xe ghé điểm, số điểm đã thu, số loại và số phần là các đại lượng khác nhau. Đồng thời **8 bước hoạt động không phải 8 giây tính toán**.

Ví dụ đã được chạy kiểm tra bằng simulator hiện tại: ngày đầu 2 loại/3 phần; ngày sau nếu cả ba xe chỉ chờ thì thêm 1 loại/ngày và 2 phần. Điểm lũy kế sau hai ngày là `(2 loại cả trận, 3 loại theo ngày, 5 phần)`.

## 11. Các giới hạn phải giữ rõ khi xây solver

| Vấn đề | Cách xử lý trong mô hình hiện tại |
|---|---|
| Thiếu xăng lúc bắt đầu nhưng được tiếp trong lúc di chuyển | Không cho phép dựa vào trường hợp này; xem Q5 |
| Đếm thêm bước 0 vào traffic hay không | Lượt đếm đã kiểm là bước 1..S; phần bước 0 còn mở, xem Q3 |
| Mẫu số traffic giữa các chế độ | Dùng traffic server cho ngày hiện tại; không tự lấy `players` áp cho mọi chế độ, xem Q4 |
| Nộp danh sách thiếu số bước | Bù chờ để bằng đúng S theo hợp đồng simulator/API, xem Q6 |
| Kế hoạch không hợp lệ trên server | Không suy ra toàn bộ hậu quả từ cờ invalid của benchmark, xem Q7 |
| Thời gian phản hồi | BTC đo thời điểm phản hồi theo server; simulator hiện đo thời gian chạy `solve_day`, không bao gồm toàn bộ mạng và độ trễ |
| Ngưỡng dự phòng 30% hoặc 50% | Là chính sách thí nghiệm/vận hành, không phải giới hạn cố định của đề |

Những giới hạn này là nguồn gốc giả định cần biết, không phải yêu cầu mở server, thêm gate mới hay dừng việc thiết kế solver.

## 12. Các nguyên tắc đã chốt và bước tiếp theo

1. Dùng tên riêng cho config, quan sát, bộ nhớ và state tìm kiếm.
2. Một lần gọi `plan_day` trả hành động cho toàn đội, có tính đồng thời giữa các xe.
3. Giữ riêng tập loại cả trận, tập loại hôm nay và tập điểm đã thu của từng xe hôm nay.
4. Giữ nguyên thứ tự mục tiêu BTC; không đổi thành tối đa số phần đơn thuần.
5. Kiểm tính hợp lệ bằng timeline; không chỉ cộng khoảng cách hoặc tổng nhiên liệu tĩnh.
6. Đánh giá được vị trí/nhiên liệu cuối ngày để sau này có thể xét tác động nhiều ngày.
7. Không cho solver biết trước dữ liệu nhiễu benchmark; tách quan sát khỏi dự báo.
8. Có thể giải thích một kế hoạch bằng bảng bước: xe ở đâu, còn bao nhiêu xăng, đã thu gì và còn kho gì.

Bước triển khai tiếp theo là dựng ví dụ nhỏ có các xe hoàn thành action khác thời điểm, kiểm X[d,t] sau từng bước và đối chiếu simulator. Sau khi transition đúng mới chọn tìm kiếm nguyên tử hoặc macro và cơ chế giảm nhánh cho toàn đội; chưa chốt BFS, beam hay Dijkstra làm bộ tìm kiếm kế hoạch.

## 13. Đối chiếu với dự án hiện tại

- [Đề chính thức tiếng Việt](<../official/2026_Procon_Problem VI.md>): §Đơn vị thời gian, §Di chuyển, §Các điểm đến, §Kho dự trữ, §Xác định người chiến thắng.
- [Luật và nguồn kiểm chứng](../../context/rules.md): phân biệt luật VN, API, server và simulator.
- [Câu hỏi còn mở](../../context/OPEN_QUESTIONS.md): Q3, Q4, Q5, Q6, Q7.
- [Mô hình dữ liệu hiện có](../../src/core/models.py): `BoardConfig`, `TeamConfig`, `AgentState`, `DayState`, `GameScore`.
- [Giao diện solver](../../src/solvers/base.py): chọn loại xe và trả kế hoạch mỗi ngày.
- [Lưới lục giác](../../src/core/hex_grid.py): mã hướng và ô kề.
- [Simulator](../../src/core/simulator.py): kiểm lệnh, timeline, thu udon, tiếp nhiên liệu và cập nhật traffic.
- [Runner](../../src/lab/runner.py): gọi solver đầu trận và mỗi ngày.

Các liên kết code dùng để hiểu hợp đồng dữ liệu và đối chiếu luật. Không yêu cầu tái sử dụng chiến lược lựa chọn tuyến của các solver cũ.
