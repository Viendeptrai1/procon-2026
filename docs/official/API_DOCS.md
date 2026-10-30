# Tài liệu API & Hướng dẫn Tương tác Máy chủ HEXUDON — Procon 2026

Tài liệu này tổng hợp đầy đủ thông tin máy chủ chơi thử, cơ chế xác thực, cấu trúc dữ liệu bản đồ, quy tắc di chuyển/tác nhân, và chi tiết các API endpoint của hệ thống thi đấu **Procon Việt Nam 2026: Tối ưu hoá lộ trình HEXUDON**.

---

## 1. Thông tin Máy chủ & Kênh liên hệ

| Hạng mục | Thông tin / Đường dẫn |
| :--- | :--- |
| **Máy chủ chơi thử (Web UI)** | [https://hexudon.hairbui76.id.vn/](https://hexudon.hairbui76.id.vn/) |
| **Tài liệu API (Swagger UI)** | [https://hexudon.hairbui76.id.vn/docs](https://hexudon.hairbui76.id.vn/docs) |
| **OpenAPI Specification** | [https://hexudon.hairbui76.id.vn/openapi.json](https://hexudon.hairbui76.id.vn/openapi.json) |
| **Cổng thông tin sự kiện OLP** | [https://www.olp.vn/procon-pmmn/procon](https://www.olp.vn/procon-pmmn/procon) |
| **Cấp tài khoản luyện tập** | Liên hệ BTC qua Facebook: [Bùi Hải](https://www.facebook.com/groups/424482840622647/user/100008203630373/) & [Nguyễn Minh Kiên](https://www.facebook.com/groups/424482840622647/user/100000277511324/) |
| **Địa điểm & Thời gian thi** | 08 - 11/12/2026 tại Trường ĐH CNTT & Truyền thông Việt - Hàn (VKU), ĐH Đà Nẵng |
| **Hạn đăng ký đội thi** | 10/11/2026 (theo thông báo OLP) |

---

## 2. Cơ chế Xác thực (Authentication)

Tất cả các API giao tiếp với game engine đều yêu cầu JWT Token qua HTTP Header:

```http
Authorization: Bearer <JWT_TOKEN>
```

- Token được BTC cấp cùng tài khoản đội hoặc lấy sau khi đăng nhập trên hệ thống quản lý đội (`team-manager`).
- Trong chế độ Practice cá nhân: `game_id` thường có định dạng `{question_id}:{team_id}`, hoặc khi gửi kèm Bearer token của đội thì hệ thống có thể tự nhận diện `team_id`.

---

## 3. Quy chuẩn Tọa độ & Cơ chế Di chuyển Hexagon

### 3.1. Hệ tọa độ Lưới lục giác (Offset Coordinates)
- Bản đồ kích thước `height` hàng $\times$ `width` cột.
- Mỗi ô có chỉ số phẳng: 
  $$\text{pos} = \text{row} \times \text{width} + \text{col}$$
  $$\text{row} = \lfloor \text{pos} / \text{width} \rfloor, \quad \text{col} = \text{pos} \pmod{\text{width}}$$
- Các ô lục giác xếp so le theo hàng (Row-offset, hàng chẵn và hàng lẻ có độ lệch khác nhau).

### 3.2. Bảng 6 hướng di chuyển (`direction`)
Mỗi bước di chuyển được biểu diễn bằng một số nguyên `0..5`:

| Hướng (Code) | Ký hiệu | Mũi tên | Độ lệch hàng chẵn (`row % 2 == 0`) `[dRow, dCol]` | Độ lệch hàng lẻ (`row % 2 == 1`) `[dRow, dCol]` |
| :---: | :---: | :---: | :---: | :---: |
| **0** | `UL` | ↖ | `[-1, 0]` | `[-1, -1]` |
| **1** | `UR` | ↗ | `[-1, 1]` | `[-1, 0]` |
| **2** | `R`  | → | `[0, 1]` | `[0, 1]` |
| **3** | `LR` | ↘ | `[1, 1]` | `[1, 0]` |
| **4** | `LL` | ↙ | `[1, 0]` | `[1, -1]` |
| **5** | `L`  | ← | `[0, -1]` | `[0, -1]` |

> **Lệnh Chờ (Wait):**
> - Một số nguyên âm $\le -1$ biểu thị hành động đứng chờ tại ô hiện tại.
> - Ví dụ: `-1` là chờ 1 bước, `-3` là chờ 3 bước. Thời gian chờ được tính bằng $|g|$ steps.

### 3.3. Loại địa hình (`cells`)

Các ô trong `map.cells` nhận 1 trong 4 giá trị:

| Giá trị | Loại địa hình | Tên tiếng Anh | Thời gian rời ô (Steps) | Tiêu thụ nhiên liệu (Xe tuần tra) |
| :---: | :--- | :--- | :---: | :---: |
| **0** | **Đồng bằng** | Plain | 2 | 1 |
| **1** | **Đường bộ** | Road | Tùy tình trạng giao thông: <br>• Thông thoáng (0): 1 step <br>• Đông đúc (1): 2 steps <br>• Ùn tắc (2): 4 steps | 2 |
| **2** | **Núi** | Mountain | 3 | 2 |
| **3** | **Ao** | Pond | **Không thể đi vào** | — |

*Lưu ý:* Thời gian di chuyển và nhiên liệu tiêu hao được tính dựa trên loại địa hình của ô mà tác nhân **đang đứng khi bắt đầu bước di chuyển** (ô xuất phát).

---

## 4. Tác nhân & Luật Chơi

### 4.1. Phân loại tác nhân (`agent_types`)
Mỗi đội điều khiển từ 3 đến 8 tác nhân. Vào đầu trận đấu, đội phải chọn loại cho từng tác nhân:
- **`0`: Xe tuần tra (Patrol):** Tiêu thụ nhiên liệu theo địa hình, đi qua các ô "Điểm đến" (Spots) để thu thập Udon.
- **`1`: Xe tiếp nhiên liệu (Refuel):** Không tốn nhiên liệu, không bị giới hạn nhiên liệu, không thu thập được Udon. Khi ở cùng ô với xe tuần tra $\ge 1$ bước, xe tuần tra sẽ tự động được bơm đầy nhiên liệu đến mức tối đa (`fuelLimits`).

### 4.2. Điểm đến & Udon (Spots)
Mỗi điểm đến nằm trên một ô Đồng bằng (`plain` = 0), có:
- `pos`: Chỉ số ô.
- `brand`: Loại chuỗi nhượng quyền (loại Udon).
- `stocks`: Số phần Udon tối đa có thể lấy mỗi ngày. Mỗi xe tuần tra chỉ lấy tối đa 1 phần Udon tại mỗi điểm mỗi ngày (trong lần ghé thăm đầu tiên). Đầu mỗi ngày, `stocks` được hồi phục đầy.

### 4.3. Ràng buộc Tổng số bước mỗi ngày
Trong kế hoạch hành động gửi lên cho mỗi ngày (`actions`), **mỗi tác nhân phải tiêu tốn đúng chính xác số bước quy định cho ngày đó** (`daySteps[day]`). Nếu hoàn thành đường đi sớm, phải bù thêm lệnh chờ âm (ví dụ: `-k`) để tổng steps bằng đúng yêu cầu.

---

## 5. Chi tiết các API Endpoints

### 5.1. Nhóm Cấu hình (Config)

#### `GET /api/game/config`
Cấu hình trận đấu dành riêng cho đội gọi API (Team-specific config).

- **Headers:** `Authorization: Bearer <TOKEN>`
- **Query Params:** `game_id` (string, required)
- **Response trả về:**
  ```json
  {
    "game_id": "game-uuid",
    "agents": [12, 45, 78], // Vị trí xuất phát của các agent của đội
    "board_withheld": false  // True nếu bàn cờ chưa mở công khai
  }
  ```

#### `GET /api/game/board`
Cấu hình bàn cờ chung (bản đồ, điểm đến, quy định bước đi, nhiên liệu, ngưỡng tắc đường).

- **Headers:** `Authorization: Bearer <TOKEN>`
- **Query Params:** `game_id` (string, required)
- **Response trả về:**
  ```json
  {
    "game_id": "game-uuid",
    "is_practice": false,
    "map": {
      "width": 16,
      "height": 16,
      "cells": [
        [0, 0, 1, 3, ...],
        ...
      ]
    },
    "players": 2,
    "daySteps": [100, 120, 110, ...],      // Số bước cho từng ngày (4..10 ngày)
    "daySeconds": [30.0, 30.0, 30.0, ...], // Thời gian phản hồi tính bằng giây cho từng ngày
    "fuelLimits": 150,                     // Giới hạn nhiên liệu tối đa của xe tuần tra
    "spots": [
      { "pos": 24, "brand": 0, "stocks": 2 },
      { "pos": 89, "brand": 1, "stocks": 3 }
    ],
    "busyThreshold": 2,                    // Ngưỡng đông đúc
    "jammedThreshold": 4,                  // Ngưỡng ùn tắc
    "agent_selection_time_limit": 60.0,    // Giây để chọn loại tác nhân trước khi trận đấu bắt đầu
    "startsAt": 1792404000.0               // Epoch timestamp bắt đầu
  }
  ```

---

### 5.2. Nhóm Thi đấu (Play)

#### `POST /api/game/agent-types`
Lựa chọn phân loại xe tuần tra (`0`) hay xe tiếp nhiên liệu (`1`) cho từng tác nhân trước khi trận đấu mở màn.

- **Headers:** `Authorization: Bearer <TOKEN>`
- **Request Body (`SelectAgentTypesRequest`):**
  ```json
  {
    "game_id": "game-uuid",
    "types": [0, 0, 1, 0] // 0: patrol, 1: refuel (độ dài đúng bằng số agents)
  }
  ```

#### `GET /api/game/day`
Lấy trạng thái đầu ngày hiện tại: vị trí tác nhân, lượng nhiên liệu còn lại, tình trạng đường bộ, thời hạn nộp lệnh.

- **Headers:** `Authorization: Bearer <TOKEN>`
- **Query Params:** `game_id` (string, required)
- **Response trả về:**
  ```json
  {
    "day": 0, // 0-indexed (0 .. N-1): Ngày đầu tiên là day = 0
    "endsAt": 1792404030.0, // Thời điểm hết hạn nộp lệnh cho ngày này
    "agents": [
      { "kind": 0, "pos": 12, "fuel": 150 },
      { "kind": 1, "pos": 45, "fuel": 0 }
    ],
    "others": [], // Tác nhân của các đội đối thủ
    "traffics": [
      { "pos": 18, "status": 0 }, // 0: Smooth, 1: Congested, 2: Traffic Jam
      { "pos": 34, "status": 1 }
    ]
  }
  ```

#### `POST /api/game/actions`
Nộp kế hoạch di chuyển trong ngày của đội.

- **Headers:** `Authorization: Bearer <TOKEN>`
- **Request Body (`SubmitActionsRequest`):**
  ```json
  {
    "game_id": "game-uuid",
    "day": 0,
    "actions": [
      [2, 2, 3, 1, -10],   // Chuỗi hành động cho tác nhân #0 (tổng steps phải đúng bằng daySteps[day])
      [1, 0, 5, -20]       // Chuỗi hành động cho tác nhân #1
    ]
  }
  ```

---

### 5.3. Nhóm Luyện tập (Practice)

Hệ thống cung cấp cơ chế luyện tập độc lập tự do theo nhịp của từng đội (self-paced) hoặc thi đấu luyện tập cạnh tranh (competitive practice).

#### `POST /api/game/practice/actions`
Nộp kế hoạch cho 1 ngày trong phòng tập riêng.
- **Request Body (`PracticeSubmitRequest`):**
  ```json
  {
    "game_id": "{question_id}:{team_id}",
    "day": 1,
    "actions": [ [...] ]
  }
  ```

#### `POST /api/game/practice/reset`
Đặt lại bàn tập về ngày 1 để thử lại thuật toán khác.
- **Request Body (`GameRequest`):**
  ```json
  {
    "game_id": "{question_id}:{team_id}"
  }
  ```

#### `GET /api/game/practice/score`
Đọc kết quả điểm số của trận luyện tập (để xếp hạng trên bảng thành tích chung).
- **Query Params:** `game_id`

#### `GET /api/game/practice/peer`
Xem lại replay luyện tập của một đội khác để so sánh và học hỏi giải thuật.
- **Query Params:** `game_id`

#### `POST /api/game/competitive/actions` & `GET /api/game/competitive/state`
Dành cho chế độ luyện tập đối kháng chia sẻ chung bảng đấu giữa các đội.

---

### 5.4. Nhóm Trạng thái, Lịch sử & Kết quả (State & History)

#### `GET /api/game/state`
Lấy toàn cảnh trạng thái trận đấu: danh sách đội, ngày hiện tại, thời hạn phản hồi còn lại, trạng thái chung (`pending`, `in_progress`, `finished`).
- **Query Params:** `game_id`

#### `GET /api/game/replay`
Lấy dữ liệu diễn biến mô phỏng chi tiết từng bước (step-by-step frames) của các ngày đã hoàn thành để visualizer dựng lại hành trình di chuyển, thu hoạch udon, và tiếp nhiên liệu.
- **Query Params:** `game_id`

#### `GET /api/game/actions`
Lịch sử các plan đã submit theo từng ngày (phục vụ audit/training).
- **Query Params:** `game_id`

#### `GET /api/game/result`
Bảng xếp hạng chung cuộc và chi tiết điểm số của từng đội sau khi trận đấu kết thúc.
- **Query Params:** `game_id`
- **Cấu trúc trả về:**
  ```json
  {
    "ranking": ["team_1", "team_2"],
    "detail": {
      "team_1": {
        "distinct_types": 12,           // 1. Số loại udon khác nhau (ưu tiên cao nhất)
        "cumulative_daily_types": 45,   // 2. Tổng lũy kế các loại udon hàng ngày
        "total_servings": 98,           // 3. Tổng số phần udon thu thập được
        "cumulative_response_time": 4.25 // 4. Thời gian phản hồi lũy kế (giây - càng nhỏ càng tốt)
      }
    }
  }
  ```

---

## 6. Code mẫu Python tương tác với API (Starter Template)

```python
import time
import requests

BASE_URL = "https://hexudon.hairbui76.id.vn"
API_TOKEN = "YOUR_JWT_BEARER_TOKEN"
GAME_ID = "YOUR_GAME_ID"

headers = {
    "Authorization": f"Bearer {API_TOKEN}",
    "Content-Type": "application/json"
}

def get_board():
    res = requests.get(f"{BASE_URL}/api/game/board", params={"game_id": GAME_ID}, headers=headers)
    res.raise_for_status()
    return res.json()

def select_agent_types(types):
    """
    types: danh sách [0, 1, ...] với 0: Patrol, 1: Refuel
    """
    res = requests.post(
        f"{BASE_URL}/api/game/agent-types",
        headers=headers,
        json={"game_id": GAME_ID, "types": types}
    )
    res.raise_for_status()
    return res.json()

def get_day_info():
    res = requests.get(f"{BASE_URL}/api/game/day", params={"game_id": GAME_ID}, headers=headers)
    res.raise_for_status()
    return res.json()

def submit_actions(day, actions):
    """
    actions: danh sách hành động cho từng agent.
    Mỗi hành động là mảng các số nguyên [0..5] hoặc lệnh chờ <= -1.
    """
    res = requests.post(
        f"{BASE_URL}/api/game/actions",
        headers=headers,
        json={"game_id": GAME_ID, "day": day, "actions": actions}
    )
    res.raise_for_status()
    return res.json()

# Ví dụ luồng chạy chính:
if __name__ == "__main__":
    print("1. Đang tải thông tin bàn cờ...")
    board = get_board()
    day_steps = board["daySteps"]
    print(f"Bản đồ {board['map']['width']}x{board['map']['height']}, số ngày: {len(day_steps)}")

    # Bước chọn xe: ví dụ 3 xe patrol và 1 xe refuel
    # select_agent_types([0, 0, 0, 1])

    # Lấy thông tin ngày hiện tại (0-indexed: ngày đầu tiên là day = 0)
    day_info = get_day_info()
    current_day = day_info["day"]
    steps_needed = day_steps[current_day]
    print(f"Ngày {current_day}, cần lập lịch tiêu tốn đúng {steps_needed} steps.")

    # Tạo hành động đứng chờ cho tất cả agents: [-steps_needed]
    dummy_plan = [[-steps_needed] for _ in range(len(day_info["agents"]))]
    # submit_actions(current_day, dummy_plan)
```
