# Luồng trận thật: cửa sổ chọn xe, đồng hồ từng ngày, trạng thái các đội

- Ngày, server, chế độ: 2026-10-31 (khoảng 17:00–17:20 +07), hexudon.hairbui76.id.vn, **Mock Contest #14** (`is_practice: false`, 46 đội) và Practice Match #11
- Cách làm: **chỉ đọc** (GET `state`, `day`, `config`, `result`, `replay`, `actions`, cùng `openapi.json` công khai). Không nộp gì lên server.
- Commit lúc đọc: `c18d6db`

## Thiết lập

1. Tải `openapi.json` và đọc mô tả các endpoint.
2. Gọi 6 endpoint GET cho 8 câu của Mock #14, dùng id câu hỏi gốc (không kèm `:team_id`).
3. Theo dõi `state` và `day` của Mock Q06 mỗi giây trong 100 giây (`poll_clock.py` trong scratchpad của phiên).

## Quan sát

**Bản đồ có ngay trong cửa sổ chọn xe, nhưng nằm ở `config`, không ở `board`.**
- `GET /api/game/board`, theo mô tả trong OpenAPI: *"Before the match opens a team gets a 409 here: the board is published when play starts, not during the agent-kind window."*
- `GET /api/game/config` ở trạng thái `selecting_agents` trả về 200 với các khoá `startsAt, daySeconds, daySteps, map, spots, agents, fuelLimits, players, busyThreshold, jammedThreshold, agent_selection_time_limit`. Đây là đủ dữ liệu để chọn loại xe; khớp bước 1 của §Tiến trình trận đấu trong đề.
- `GET /api/game/day` trong cửa sổ chọn xe trả `409 {"detail":"no day is open yet (the match starts with the agent-kind window)"}`.

**Trạng thái (`GET /api/game/state`):**
- Các khoá: `status` (`selecting_agents` → `in_progress` → `finished`), `day`, `steps_today`, `day_deadline_in`, `selection_deadline_in`, `selection_opens_in`, `agent_selection_time_limit`, `road_condition`, `teams`.
- `teams["<team_id>"]` gồm `types_selected`, `missed_selection`, `days_submitted`, `agents` (loại, ô, nhiên liệu), `stock` (kho **riêng của đội**, theo từng spot), `total_servings`, `distinct_types` (danh sách chuỗi đã thu).

**Đồng hồ (Mock Q06, `daySeconds` = 45, các mốc t tính bằng giây từ lúc bắt đầu theo dõi):**

| t | `state.day` | `day_deadline_in` | `/day`: `endsAt − now` |
|---|---|---|---|
| 0.6 | 1 | 12.5 | 12.3 |
| 10.4 | 1 | 2.5 | 2.4 |
| 14.0 | 2 | 44.0 | 43.9 |
| 58.5 | 3 | 44.5 | 44.4 |

- Ngày mới mở **ngay khi ngày trước hết hạn** và còn gần đủ `daySeconds`.
- `endsAt` lệch so với `day_deadline_in` dưới 0,4 giây (lệch đồng hồ cộng độ trễ mạng).
- Mô tả của `/result` trong OpenAPI cho biết server tiến đồng hồ khi có yêu cầu đọc (`_sync_game`, "one tick (5 s)").

**Mock #14 lúc đọc:**
- Các trận đang được khởi động lại liên tục. `startsAt` của Q06 cách lúc đọc khoảng 30 giây, trong khi bản tải về lúc 10:44 sáng có giá trị khác. Q02, Q05, Q11 đang ở ngày 1, 6, 3; Q06 đang chọn xe; Q01, Q03, Q04, Q18 đã xong.
- Không đội nào thật sự chơi: các trận đã xong đều có `missed_selection: true` và `days_submitted: 0` cho cả 46 đội, kể cả đội 58 (đội mình). Đội lỡ cửa sổ chọn xe thì mọi xe được gán **tuần tra**.
- **Mọi đội xuất phát ở cùng các ô.** Trong 8 câu mock và 2 câu practice đã kiểm, `teams[*].agents` chỉ có một bộ vị trí duy nhất; `others` trong `/day` cũng cho thấy điều này.
- `players` trong `config` = 46 ở Q06 (số đội trong trận), còn bản tải sáng ghi 19–20.

## Kết luận

- **Luồng trận thật đã rõ:** cửa sổ chọn xe (đọc `config`, nộp `agent-types`), rồi mỗi ngày mở đúng lúc ngày trước đóng, đóng theo đồng hồ dù đội có nộp hay không. Vòng `LabRunner.run_online` cũ (gọi `board` trước, giả định nộp xong là sang ngày) **sẽ hỏng ở trận thật**. Đã thay bằng `src/lab/live.py`, có server giả `src/lab/fake_server.py` dựng theo các quan sát trên.
- **Đối thủ chỉ ảnh hưởng qua giao thông.** Kho tính riêng cho từng đội (khớp đề §Kho dự trữ), nên không có tranh giành udon. Mọi đội xuất phát cùng chỗ, nên ngày đầu tất cả đi qua cùng các con đường gần điểm xuất phát.
- Chưa kiểm được: mẫu số của giao thông nhiều đội ([Q4](../../context/OPEN_QUESTIONS.md#q4)), vì không đội nào di chuyển; cách đo thời gian phản hồi và phản hồi khi nộp ([Q7](../../context/OPEN_QUESTIONS.md#q7)). Cả hai cần đội mình **chơi** một trận mock đang chạy vòng lặp.
