# 00 — Nền tảng chung

Phần này mô tả những gì mọi thuật toán (hoặc ít nhất Dijkstra và luyện kim) cùng dùng. Đọc phần này trước rồi mới đọc từng thuật toán.

## 1. Thuật toán nhận gì, trả gì

Mỗi thuật toán là một lớp cài `BaseSolver` (`src/solvers/base.py`):

```python
select_agent_types(board, initial_agents) -> [0, 0, 0, 1, ...]   # trước trận
solve_day(day, day_state, board, team_config) -> [[2, 2, 3, -5], [...], ...]   # mỗi ngày
```

`day_state` giống hệt dữ liệu `GET /api/game/day` của server BTC:

| Trường | Nội dung |
| --- | --- |
| `agents[i]` | Loại xe (`kind`), vị trí (`pos`), xăng (`fuel`) đầu ngày của xe i |
| `traffics` | Trạng thái từng ô đường hôm nay: 0 thông thoáng, 1 đông, 2 tắc |
| `others` | Vị trí xe các đội khác (hiện chưa thuật toán nào dùng) |

Kết quả là **một danh sách lệnh cho mỗi xe**:
- `0..5`: đi sang ô kề theo hướng ↖ ↗ → ↘ ↙ ←;
- `-k`: đứng chờ k step.

Tổng số step của mỗi xe phải đúng bằng `daySteps[day]`. Một lệnh sai, hoặc một xe thiếu xăng lúc bắt đầu bước đi, là cả đội phải đứng yên cả ngày.

## 2. Chi phí mỗi bước đi

Thời gian và xăng của một bước đi tính theo **ô đang đứng lúc bắt đầu đi** (không phải ô tới):

| Ô xuất phát | Thời gian (step) | Xăng (chỉ xe tuần tra) |
| --- | --- | --- |
| Đồng bằng | 2 | 1 |
| Núi | 3 | 2 |
| Đường thông thoáng / đông / tắc | 1 / 2 / 4 | 2 |
| Ao | không vào được | — |

Xe tiếp nhiên liệu không tốn xăng và không lấy được udon. Trong lúc đang đi, xe vẫn được tính là đứng ở ô cũ cho tới khi tới nơi.

## 3. Tìm đường theo thời gian thật (`src/arena/pathfind.py`, lớp `DayGraph`)

Dijkstra và luyện kim dùng chung đồ thị của ngày:
- **Đỉnh** là các ô (trừ ao). **Cạnh** nối 6 ô kề.
- **Trọng số cạnh** = thời gian rời ô xuất phát **theo trạng thái đường hôm nay**. Ô đường đang tắc tốn 4 step, nên đường đi tự né khi có lối khác nhanh hơn.
- **Khi hai đường cùng thời gian, chọn đường ít xăng hơn** (khoá so sánh = thời gian × 4096 + xăng).
- `tree(ô_xuất_phát)` tính một lần cho mọi ô tới, rồi lưu lại (cache). Các câu hỏi "từ A tới B mất bao lâu" và "đi đường nào" sau đó trả lời ngay.

`greedy_bfs` thì **không dùng** phần này: nó tìm đường bằng BFS theo số ô (`src/core/hex_grid.py`), nên coi 1 ô núi bằng 1 ô đường thông thoáng, dù thực tế núi chậm gấp 3.

## 4. Chọn xe nào làm xe tiếp nhiên liệu (`central_order` trong `src/arena/teams/base.py`)

Áp dụng cho Dijkstra và luyện kim:
1. Với mỗi xe, tính tổng thời gian (đường thông thoáng) từ vị trí xuất phát của nó tới vị trí xuất phát của mọi xe khác.
2. Xe có tổng nhỏ nhất là xe "ở giữa nhất".
3. `k` xe ở giữa nhất làm xe tiếp nhiên liệu, còn lại là xe tuần tra.

Lý do: xe tiếp nhiên liệu ở giữa thì tới được với mọi xe tuần tra nhanh nhất. `greedy_bfs` thì luôn lấy xe **cuối danh sách** làm xe tiếp nhiên liệu, bất kể vị trí.

## 5. Bộ giải mã lộ trình (`execute_routes` trong `src/arena/teams/routing.py`)

Đây là trái tim của Dijkstra và luyện kim. Nó biến **"danh sách điểm udon mỗi xe tuần tra cần ghé"** thành **chuỗi lệnh hợp lệ cho mọi xe**, kể cả xe tiếp nhiên liệu.

### Đầu vào và đầu ra

- **Vào:** `routes[i]` = danh sách điểm udon xe tuần tra i nên ghé, theo thứ tự (có thể rỗng); và (tuỳ chọn) một hàm `chooser` chọn điểm tiếp theo khi hết danh sách.
- **Ra:** kế hoạch lệnh của mọi xe, và danh sách điểm mỗi xe thực sự đã nhắm tới (luyện kim dùng lại danh sách này).

### Vòng lặp chính: cả đội cùng tiến theo thời gian

```text
mỗi xe có: vị trí, thời điểm hiện tại (step), xăng, chuỗi lệnh đã có, các điểm đã ghé hôm nay
cả đội có: kho còn lại của từng điểm, các loại đã lấy hôm nay, các loại đang có xe nhắm tới

nếu xe tuần tra đứng sẵn ở điểm udon -> lấy ngay ở step 1

lặp:
    chọn xe tuần tra CHƯA XONG có thời điểm hiện tại SỚM NHẤT (hoà thì xe số nhỏ)
    điểm tiếp = phần tử tiếp theo trong routes[xe] còn đáng đi
                (chưa ghé, kho > 0, tới kịp trong ngày)
              hoặc chooser(xe) nếu hết danh sách
    nếu không còn điểm nào -> xe xong
    đi theo đường Dijkstra tới điểm đó, từng bước:
        nếu bước này làm quá số step của ngày -> xe xong
        nếu không đủ xăng cho bước này -> GỌI XE TIẾP NHIÊN LIỆU (mục 6)
            không ai tới kịp -> xe xong
        ghi lệnh hướng đi; cộng thời gian; trừ xăng
        nếu tới điểm udon chưa ghé và còn kho -> lấy (cả đội -1 kho, +1 loại hôm nay)
cuối ngày: xe tiếp nhiên liệu rảnh tới cạnh xe ít xăng (mục 7)
mọi xe: thêm lệnh chờ cho đủ số step của ngày
```

Chọn **xe đang ở thời điểm sớm nhất** để đi tiếp giúp các xe cùng "chạy song song" theo thời gian. Nhờ vậy việc trừ kho và gọi xe tiếp nhiên liệu xảy ra gần đúng thứ tự thật.

### Vì sao kế hoạch luôn hợp lệ

- Xăng được trừ ngay lúc bắt đầu bước đi. Trên server, xăng được kiểm tra lúc bắt đầu và trừ khi tới nơi, nên cách tính của bộ giải mã luôn thận trọng hơn.
- Nếu xe đi ngang chỗ xe tiếp nhiên liệu và được đổ xăng "ngoài ý muốn", xe chỉ có thêm xăng. Kế hoạch vẫn hợp lệ.
- Mọi xe đều được thêm lệnh chờ cho đủ đúng số step.
- Sau cùng, thuật toán vẫn chạy kế hoạch qua simulator (`simulate_day`) để chắc chắn.

## 6. Gọi xe tiếp nhiên liệu giữa ngày (`_request_refuel`)

Khi xe tuần tra T không đủ xăng cho bước tiếp theo:

1. Với mỗi xe tiếp nhiên liệu R, tính **thời điểm R tới được chỗ T** = thời điểm hiện tại của R + thời gian Dijkstra từ vị trí R tới vị trí T.
2. Chọn R tới sớm nhất.
3. Điểm hẹn `gặp = max(R tới nơi, thời điểm hiện tại của T, 1)`. Phải từ step 1 trở đi, vì đổ xăng ở step 0 không được tính.
4. Nếu `gặp` ≥ số step của ngày thì không kịp; T dừng tới hết ngày.
5. Ngược lại: R đi tới chỗ T rồi chờ tới `gặp`; T đứng chờ tới `gặp`. Ở step `gặp` hai xe cùng ô, nên T được đổ đầy bình rồi đi tiếp.

Đây là kiểu **"gọi thì tới"**: xe tiếp nhiên liệu không đi theo trước, chỉ chạy tới khi được gọi. Hệ quả trong `giai_dau_v1`:
- Xe tiếp nhiên liệu rảnh ~62–67% thời gian.
- Xe tuần tra đôi khi phải đứng chờ (~0,3–0,8% thời gian).

## 7. Đổ xăng cuối ngày

Sau khi mọi xe tuần tra đã xong:
- Mỗi xe tiếp nhiên liệu (xe rảnh sớm nhất trước) chọn **xe tuần tra ít xăng nhất chưa được ai phục vụ** (và chưa đầy bình).
- Đi tới vị trí cuối ngày của xe đó, đi được bao xa thì đi.
- Nếu tới kịp trước khi hết ngày, hai xe đứng cùng ô ở step cuối nên xe tuần tra **bắt đầu ngày mai với bình đầy**.

Đây là lý do ở ví dụ Q03, nhiều xe tuần tra kết thúc ngày đúng ô của xe tiếp nhiên liệu và có xăng = 161 (đầy bình).

## 8. Kiểm tra và ghi nhớ sau mỗi ngày (`ArenaTeam.solve_day`)

Sau khi có kế hoạch:
1. Chạy kế hoạch qua `simulate_day` (cùng luật với đấu trường) để biết những loại nào thực sự lấy được.
2. Cộng các loại đó vào `match_brands` (loại đã có trong trận). Ngày mai, "loại mới" được hiểu là loại chưa có trong tập này.

Khi thi thật, server không trả về loại đã lấy, nên đội phải tự tính như vậy.
