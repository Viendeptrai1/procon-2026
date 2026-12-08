# Luật trò chơi HEXUDON

Nguồn duy nhất cho luật hiện hành mà [simulator.py](../src/core/simulator.py) và các solver dựa vào.
Cập nhật 30/10/2026. Mỗi luật có nhãn nguồn:

| Nhãn | Nghĩa |
|---|---|
| **[Đề §…]** | Đề chính thức: [2026_Procon_Problem VI.md](../docs/official/2026_Procon_Problem%20VI.md), mục § |
| **[API]** | [API_DOCS.md](../docs/official/API_DOCS.md): đội tự tổng hợp từ Swagger, không phải văn bản luật của BTC |
| **[Sim]** | Cách simulator hiện tại hiểu; đề không nói rõ và **chưa kiểm chứng trên server** |
| **[Server YYYY-MM-DD]** | Đã kiểm chứng trên server, bằng chứng nằm trong [docs/evidence/](../docs/evidence/) |

Ngày 30/10/2026, một thí nghiệm trên server luyện tập (Q10, 2 ngày, so từng bước replay) đã kiểm chứng
phần lớn luật bên dưới; xem [Server 2026-10-30](../docs/evidence/2026-10-30_q10_rules_probe.md). Sau thí nghiệm đó, simulator khớp với server ở mọi bước, và một trận
GreedyBFS chạy đủ 10 ngày cho cùng điểm offline lẫn online. Các điểm còn [Sim] được theo dõi trong
[OPEN_QUESTIONS.md](OPEN_QUESTIONS.md).

## 1. Lưới lục giác và lệnh

- Bản đồ `height × width`, mỗi chiều từ 8 đến 32. Mọi ô đi được đều liên thông với nhau. [Đề §Bản đồ, §Loại địa hình]
- Chỉ số ô `pos = row × width + col`. [API, [Server 2026-10-30](../docs/evidence/2026-10-30_q10_rules_probe.md)]
- Các hàng lệch nhau xen kẽ: hàng chẵn lệch sang phải so với hàng lẻ. Độ lệch phụ thuộc tính chẵn lẻ của hàng hiện tại ([`HexGrid.DELTA`](../src/core/hex_grid.py)). [API, [Server 2026-10-30](../docs/evidence/2026-10-30_q10_rules_probe.md): đủ 12 tổ hợp hướng × hàng chẵn/lẻ]

| Mã | Ký hiệu | Hàng chẵn `[dRow, dCol]` | Hàng lẻ `[dRow, dCol]` | Ngược hướng |
|:-:|:-:|:-:|:-:|:-:|
| 0 | UL ↖ | `[-1, 0]` | `[-1, -1]` | 3 |
| 1 | UR ↗ | `[-1, 1]` | `[-1, 0]` | 4 |
| 2 | R → | `[0, 1]` | `[0, 1]` | 5 |
| 3 | LR ↘ | `[1, 1]` | `[1, 0]` | 0 |
| 4 | LL ↙ | `[1, 0]` | `[1, -1]` | 1 |
| 5 | L ← | `[0, -1]` | `[0, -1]` | 2 |

- Số nguyên âm `-k` nghĩa là chờ tại chỗ `k` bước và không tốn nhiên liệu. [Đề §Di chuyển, API]
- Nhiều tác nhân được đứng chung một ô. [Đề §Di chuyển]
- Đi vào Ao, ra ngoài bản đồ hoặc tới ô không liền kề làm **cả câu trả lời không hợp lệ**. [Đề §Di chuyển]

## 2. Địa hình: thời gian và nhiên liệu

| | Đồng bằng (0) | Đường bộ (1) | Núi (2) | Ao (3) |
|---|:-:|:-:|:-:|:-:|
| Số bước để rời ô | 2 | 1 / 2 / 4 (thông thoáng / đông đúc / ùn tắc) | 3 | không vào được |
| Nhiên liệu (xe tuần tra) | 1 | 2 | 2 | — |

[Đề Bảng 1, [Server 2026-10-30](../docs/evidence/2026-10-30_q10_rules_probe.md): đồng bằng, núi, đường thông thoáng / đông đúc / ùn tắc]

- Thời gian và nhiên liệu tính theo **ô đang đứng khi nhận lệnh** (ô xuất phát), không theo ô đích. Xe chỉ sang ô mới sau khi đã đi hết số bước của ô xuất phát. [Đề §Di chuyển, Hình 4]
- Simulator lập vị trí theo từng bước: một lệnh đi bắt đầu ở bước `s` và mất `d` bước thì xe ở ô xuất phát trong các bước `s+1 … s+d−1` và có mặt ở ô mới tại bước `s+d`. Mọi luật tính "theo bước" (thu udon, tiếp nhiên liệu, đếm lưu lượng) đều dựa trên cách đánh số này. [Server 2026-10-30](../docs/evidence/2026-10-30_q10_rules_probe.md)

## 3. Ràng buộc một ngày

- Không được ra lệnh đi nếu số bước còn lại trong ngày không đủ, nghĩa là một nước đi không được vắt qua cuối ngày. [Đề §Di chuyển]
- Tổng số bước của mỗi tác nhân phải **bằng đúng** `daySteps[day]`; thiếu hay thừa đều làm cả bài bị từ chối. Nếu xong sớm thì bù lệnh chờ âm ở cuối. [API, [KOSEN Q&A 2026-12-08](../docs/evidence/2026-12-08_kosen_source_rules.md) A6]
- `day` trong API bắt đầu từ 0, còn đề đếm từ "Ngày 1". [API]

## 4. Nhiên liệu và tiếp nhiên liệu

- Xe tuần tra có dung lượng tối đa `fuelLimits`, như nhau cho mọi xe của mọi đội. Ngày đầu tiên bình đầy; các ngày sau bắt đầu bằng lượng còn lại cuối ngày hôm trước. [Đề §Di chuyển, §Tham số]
- Ra lệnh đi khi không đủ nhiên liệu làm **cả câu trả lời không hợp lệ**. [Đề §Di chuyển]
- Nhiên liệu bị trừ tại **bước tới ô mới**. [Server 2026-10-30](../docs/evidence/2026-10-30_q10_rules_probe.md)
- Nếu nhiên liệu không đủ lúc bắt đầu đi thì nước đi không hợp lệ, kể cả khi xe được tiếp trong lúc đang rời ô: hợp lệ được kiểm lúc nhận bài, và nhiên liệu vừa nạp chỉ dùng được từ bước sau. [[KOSEN Q&A 2026-12-08](../docs/evidence/2026-12-08_kosen_source_rules.md) A6, A22]
- Khi xe tiếp nhiên liệu và xe tuần tra ở cùng ô trong ≥ 1 bước, xe tuần tra được nạp đầy. [Đề §Tiếp nhiên liệu]
- Xe tuần tra tới ô có xe tiếp nhiên liệu ở bước `t` thì frame bước `t` đã đầy bình (trừ nhiên liệu trước, rồi mới nạp). [Server 2026-10-30](../docs/evidence/2026-10-30_q10_rules_probe.md)
- Xe tiếp nhiên liệu không có giới hạn nhiên liệu, đi không tốn nhiên liệu và không thu udon. Xe tuần tra không tiếp nhiên liệu cho xe khác. [Đề §Tác nhân]
- Loại của từng xe (0 = tuần tra, 1 = tiếp nhiên liệu) được chọn một lần trước trận, trong `agent_selection_time_limit` giây, và không đổi được nữa. [Đề §Tác nhân, API]

## 5. Điểm đến (spot) và udon

- Spot nằm trên ô Đồng bằng. Mỗi spot thuộc đúng một chuỗi (`brand` = loại udon). Vị trí và chuỗi của spot cố định suốt trận. [Đề §Điểm đến, §Chuỗi]
- Mỗi xe tuần tra chỉ thu tối đa 1 phần tại mỗi spot mỗi ngày, ở lần ghé đầu tiên. [Đề §Điểm đến]
- Kho của mỗi spot có mức tối đa từ 1 đến số tác nhân của một đội, được nạp đầy đầu mỗi ngày. Kho bằng 0 thì xe đến cũng không thu được gì. Kho **tính riêng cho từng đội**. [Đề §Kho dự trữ]
- Vị trí xuất phát ban đầu là ô Đồng bằng không có spot. [Đề §Tác nhân]
- Udon được thu ở mọi bước `t = 1 … S` mà xe đang đứng trên spot, **kể cả xe đã đậu sẵn trên spot từ cuối ngày hôm trước**: xe đó thu ở bước 1 mà không cần di chuyển. [Server 2026-10-30](../docs/evidence/2026-10-30_q10_rules_probe.md)
  Hệ quả chiến thuật: kết thúc mỗi ngày bằng cách đậu xe trên spot thuộc các chuỗi khác nhau thì ngày sau được thêm phần và loại udon miễn phí.

## 6. Giao thông trên đường bộ

- Ngày đầu tiên mọi ô đường đều thông thoáng. Ngày thứ hai tính theo lưu lượng của ngày đầu. Từ ngày thứ ba tính theo hai ngày liền trước. [Đề §Đường bộ]
- Lưu lượng của một ô đường bằng **tổng số bước dừng lại của tất cả tác nhân, của tất cả các đội** trên ô đó trong hai ngày trước, rồi **chia cho số đội**. [Đề §Đường bộ]
- Phân loại: lưu lượng `< busyThreshold` là thông thoáng; `< jammedThreshold` là đông đúc; còn lại là ùn tắc. [Đề §Đường bộ]
- Tình trạng đường do server gửi đầu mỗi ngày, cố định trong ngày và giống nhau cho mọi đội. [Đề §Đường bộ]
- Cách đếm đã kiểm chứng: với mỗi bước `t = 1 … S` và mỗi xe (**kể cả xe tiếp nhiên liệu**) đang ở trên một ô đường, ô đó được +1. Hai xe đứng chung ô thì được +2. Đi ngang qua ô đường (1 bước) cũng tính +1. Ở chế độ practice tự chơi, mẫu số là 1. [Server 2026-10-30](../docs/evidence/2026-10-30_q10_rules_probe.md)
- Bước `t = 0` không được tính; bước cuối có tính. [[KOSEN Q&A 2026-12-08](../docs/evidence/2026-12-08_kosen_source_rules.md) A27] Mẫu số trong trận nhiều đội: xem [Q4](OPEN_QUESTIONS.md#q4).

## 7. Tiến trình trận và nộp bài

- Trận kéo dài 4–10 ngày, mỗi đội có 3–8 tác nhân. Số ngày, số bước mỗi ngày và thời gian phản hồi mỗi ngày (`daySeconds`) do từng trận quy định. [Đề §Đơn vị thời gian, §Lưu ý]
- Nhiều đội chơi đồng thời. Đầu mỗi ngày server gửi vị trí tác nhân và tình trạng giao thông; `others` chứa tác nhân của các đội khác. [Đề §Tiến trình, API]
- Trình tự của trận thật: [Server 2026-10-31](../docs/evidence/2026-10-31_live_match_flow.md)
  - **Cửa sổ chọn xe** (`status = selecting_agents`, dài `agent_selection_time_limit` giây): `GET /api/game/config` trả **đủ bản đồ** cùng vị trí xe của đội. `/api/game/board` và `/api/game/day` trả 409 trong lúc này. Đội lỡ cửa sổ thì mọi xe là xe tuần tra.
  - **Mỗi ngày** mở ngay khi ngày trước đóng, kéo dài khoảng `daySeconds[d]`, rồi đóng theo đồng hồ dù đội có nộp hay không. Hạn nộp là `endsAt` trong `/day` hoặc `day_deadline_in` trong `/state`.
  - Server chỉ tiến đồng hồ khi có yêu cầu đọc, nên phải chủ động hỏi trạng thái.
  - Mọi đội xuất phát ở **cùng các ô**. `state.teams[id]` cho biết `distinct_types` (chuỗi đã thu) và kho riêng của từng đội.
- Được nộp lại trong hạn, và **câu trả lời hợp lệ cuối cùng** được dùng. Đã thấy trên trận mock: nộp đè được nhận và kế hoạch nộp sau được chấm; thời gian phản hồi đo từ lúc ngày mở tới lần nộp cuối. [Server 2026-10-31](../docs/evidence/2026-10-31_live_rehearsal_q18.md) Nộp quá nhiều lần hoặc gửi file quá lớn có thể bị coi là gây rối và bị loại. [Đề §Lưu ý, [Q7](OPEN_QUESTIONS.md#q7)]

## 8. Xếp hạng

So sánh lần lượt từng tiêu chí, chỉ xét tiêu chí sau khi tiêu chí trước hòa [Đề §Xác định người chiến thắng]:

1. `distinct_types`: số loại udon khác nhau thu được trong cả trận (càng cao càng tốt).
2. `cumulative_daily_types`: tổng theo ngày của số loại udon thu được trong ngày đó (càng cao càng tốt).
3. `total_servings`: tổng số phần udon (càng cao càng tốt).
4. `cumulative_response_time`: tổng thời gian phản hồi mỗi ngày, tính theo câu trả lời hợp lệ cuối cùng (càng thấp càng tốt).
5. Nếu vẫn hòa: tung xúc xắc hoặc xử hòa.

Tiêu chí 4 là tổng theo ngày của thời gian từ lúc ngày mở tới **bài hợp lệ cuối cùng**, đơn vị giây. [[KOSEN Q&A 2026-12-08](../docs/evidence/2026-12-08_kosen_source_rules.md) A32, A56] Simulator đo tiêu chí 4 bằng thời gian chạy `solve_day`, không phải thời điểm nộp lên server. [Sim]

## 9. Tham số các đề chính thức đã thấy

Lấy từ `data/questions/` (trận luyện tập #11) và `data/mock/` (Mock Contest #14, tải về 31/10/2026). Đề thi có thể có mức khác. Phân tích chi tiết, gồm các ràng buộc đặt spot và đặt xe của generator BTC: [bằng chứng 31/10](../docs/evidence/2026-10-31_instance_realism.md).

| | Mức A (luyện tập, mock Q01–Q06) | Mức B (mock Q11, Q18) |
|---|---|---|
| Kích thước bản đồ | 30×30 đến 32×32 | 25×25, 25×30 |
| Đường / núi / ao | chính xác 34% / 20% / 25% | chính xác 24% / 15% / 15% |
| Số ngày | 10 | 7 |
| `daySteps` | 61–255 bước mỗi ngày | 59–206 |
| `daySeconds` | 30 hoặc 45 | 45 |
| Số tác nhân mỗi đội | 4–6 | 4 |
| Spot | 30–32 spot (= chiều rộng), thuộc 15–20 chuỗi | 20 spot, 16 chuỗi |
| `fuelLimits` | 161–526 | 68, 233 |
| `busyThreshold` / `jammedThreshold` | từ 2/3 đến 5/9 | 4/10, 1/6 |

Ràng buộc chung: mọi spot nằm cạnh ít nhất một ô đường; các xe xuất phát cách nhau ≥ 9 ô.

Trường `players` của board là 19–20, còn `teams` liệt kê 46–47 đội có cùng vị trí xuất phát. Server practice không dùng `players` làm mẫu số giao thông ([Q4](OPEN_QUESTIONS.md#q4)).

Ở chế độ practice, ngày được xử lý ngay khi nộp, và `cumulative_response_time` luôn là 0.
