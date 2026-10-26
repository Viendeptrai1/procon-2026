# Đặc tả Luật Trò chơi & Quy chuẩn Bộ Mô phỏng (Simulator Rules & Ground Truth)

Tài liệu này tổng hợp toàn bộ các quy tắc thi đấu chính thức của cuộc thi **Procon Việt Nam 2026: Tối ưu hoá lộ trình HEXUDON**, đã được **đối chiếu và kiểm chứng 100% khớp với Server Game Engine thực tế của Ban tổ chức** (thông qua đối chiếu từng frame replay và traffic status).

---

## 1. Hệ toạ độ Lưới Lục giác (Hexagonal Grid)

- Kích thước bản đồ: `height` hàng $\times$ `width` cột ($8 \le \text{height}, \text{width} \le 32$).
- Mỗi ô có chỉ số phẳng duy nhất:
  $$\text{pos} = \text{row} \times \text{width} + \text{col}$$
  $$\text{row} = \lfloor \text{pos} / \text{width} \rfloor, \quad \text{col} = \text{pos} \pmod{\text{width}}$$
- **Kiểu bố trí (Layout):** Hàng so le ngang (Row-offset, even-r). Hàng chẵn (`row % 2 == 0`) lệch sang phải so với hàng lẻ (`row % 2 == 1`).

### Bảng 6 Hướng di chuyển (`direction` $\in [0..5]$)

| Hướng (Code) | Ký hiệu | Mũi tên | Độ lệch hàng chẵn (`row % 2 == 0`) `[dRow, dCol]` | Độ lệch hàng lẻ (`row % 2 == 1`) `[dRow, dCol]` | Hướng đối đỉnh ngược lại |
| :---: | :---: | :---: | :---: | :---: | :---: |
| **0** | `UL` | ↖ | `[-1, 0]` | `[-1, -1]` | **3** (`LR`) |
| **1** | `UR` | ↗ | `[-1, 1]` | `[-1, 0]` | **4** (`LL`) |
| **2** | `R`  | → | `[0, 1]`  | `[0, 1]`  | **5** (`L`) |
| **3** | `LR` | ↘ | `[1, 1]`  | `[1, 0]`  | **0** (`UL`) |
| **4** | `LL` | ↙ | `[1, 0]`  | `[1, -1]` | **1** (`UR`) |
| **5** | `L`  | ← | `[0, -1]` | `[0, -1]` | **2** (`R`) |

> **Lệnh Chờ (Wait Action):**
> - Một số nguyên âm $k \le -1$ biểu thị lệnh đứng chờ tại chỗ trong $|k|$ steps.
> - Ví dụ: `-1` là chờ 1 bước, `-20` là chờ 20 bước.
> - Lệnh chờ tiêu thụ **0 nhiên liệu** cho mọi loại xe.

---

## 2. Loại Địa hình & Chi phí Bước đi / Nhiên liệu

Bản đồ gồm 4 loại địa hình cơ bản:

| Giá trị | Loại địa hình | Tên tiếng Anh | Thời gian rời ô (Steps) | Tiêu thụ nhiên liệu (Xe tuần tra) | Ghi chú |
| :---: | :--- | :--- | :---: | :---: | :--- |
| **0** | **Đồng bằng** | Plain | 2 | 1 | Chứa các điểm quán Udon |
| **1** | **Đường bộ** | Road | 1 / 2 / 4 *(tùy tình trạng giao thông)* | 2 | Tình trạng cố định trong suốt ngày |
| **2** | **Núi** | Mountain | 3 | 2 | Đi chậm, tốn xăng |
| **3** | **Ao** | Pond | **Không thể đi vào** | — | Chướng ngại vật cấm vào |

### Chi tiết Thời gian di chuyển trên Đường bộ (`Road` = 1):
- **Thông thoáng (`SMOOTH` = 0):** Mất **1 step** để rời ô.
- **Đông đúc (`CONGESTED` = 1):** Mất **2 steps** để rời ô.
- **Ùn tắc (`JAMMED` = 2):** Mất **4 steps** để rời ô.

> [!IMPORTANT]
> **Quy tắc Tính Chi phí (Start-cell Cost Rule):**
> Thời gian di chuyển (steps) và lượng nhiên liệu tiêu hao được tính dựa trên loại địa hình và tình trạng giao thông của **ô mà tác nhân đang đứng tại thời điểm bắt đầu bước di chuyển** (ô xuất phát).

---

## 3. Quy chuẩn Ràng buộc Nhiên liệu (Fuel Mechanics)

1. **Dung lượng tối đa:** Mọi xe tuần tra có dung lượng nhiên liệu tối đa là `fuelLimits` (ví dụ: 150, 468).
2. **Xe tiếp nhiên liệu (`Refuel` = 1):**
   - Nhiên liệu vô hạn, không bao giờ bị giới hạn nhiên liệu, không tốn nhiên liệu khi di chuyển.
   - Không thể thu thập Udon.
3. **Xe tuần tra (`Patrol` = 0):**
   - Bắt đầu Ngày 0 với bình xăng đầy (`fuel = fuelLimits`).
   - Vào đầu các ngày tiếp theo (`day >= 1`), nhiên liệu bằng mức còn lại ở cuối ngày hôm trước.
4. **Thời điểm kiểm tra & trừ nhiên liệu (Move Initiation Check):**
   - Xe tuần tra phải có **đủ nhiên liệu ngay tại thời điểm bắt đầu thực hiện lệnh di chuyển**.
   - Nếu `current_fuel < fuel_cost` tại thời điểm bắt đầu di chuyển $\to$ **Lệnh không hợp lệ (Invalid Action)**!
5. **Cơ chế Tiếp nhiên liệu:**
   - Khi một xe tiếp nhiên liệu và một xe tuần tra ở cùng một ô trong **$\ge 1$ bước** (tính từ `step = 1 .. expected_steps`), xe tuần tra sẽ tự động được **bơm đầy bình xăng về `fuelLimits`**.

---

## 4. Thu thập Udon & Quán ăn (Spots & Brands)

1. **Vị trí Điểm đến (Spot):** Nằm trên các ô Đồng bằng (`Plain` = 0), có:
   - `pos`: Chỉ số ô.
   - `brand`: Loại chuỗi nhượng quyền Udon ($0 \le \text{brand} < \text{tổng số chuỗi}$).
   - `stocks`: Số phần Udon tối đa có thể lấy mỗi ngày.
2. **Quy tắc Thu hoạch:**
   - Mỗi xe tuần tra chỉ lấy tối đa **1 phần Udon tại mỗi điểm mỗi ngày** (trong lần ghé thăm đầu tiên của xe đó tại điểm đó).
   - Việc thu thập diễn ra khi xe hoàn thành bước di chuyển và có mặt tại ô Spot ở `step = 1 .. expected_steps`.
   - Mỗi lần lấy, `spot.stocks` giảm đi 1. Nếu `stocks == 0`, xe tuần tra ghé thăm sau sẽ không thể lấy thêm Udon trong ngày đó.
   - Đầu mỗi ngày, kho dự trữ `stocks` của tất cả các điểm được hồi phục đầy về mức tối đa.

---

## 5. Ràng buộc Tổng số bước trong Ngày (`daySteps`)

- Mỗi ngày thi đấu quy định một số bước chính xác: `day_steps[day]`.
- **Ràng buộc tuyệt đối:** Chuỗi hành động của **mỗi tác nhân** phải có tổng thời gian thực hiện (tính bằng steps) **bằng đúng `day_steps[day]`**.
- Nếu hoàn thành lộ trình sớm, bắt buộc phải chèn thêm lệnh chờ âm (ví dụ: `[-remaining_steps]`) ở cuối kế hoạch.

---

## 6. Công thức Tính Tải Giao thông Đường bộ (Road Traffic)

1. **Ngày 0:** Toàn bộ các ô đường bộ đều ở trạng thái **Thông thoáng (`SMOOTH` = 0)**.
2. **Đếm bước lưu trú (`road_stays`):**
   - Với mỗi ngày thi đấu có $S = \text{daySteps}[d]$, hệ thống xét tại các bước $t \in [1 .. S]$.
   - Tại mỗi bước $t$, nếu ô đường $p$ có ít nhất 1 tác nhân của đội chiếm giữ, số bước lưu trú của ô đó tăng thêm 1.
3. **Tính tải giao thông bình quân (`load_per_team`):**
   - Tại Ngày $d+1$:
     - Với Ngày 1 ($d+1 = 1$): $\text{load} = \text{stays}[0]$.
     - Với Ngày $d+1 \ge 2$: $\text{load} = \text{stays}[d] + \text{stays}[d-1]$ (tổng số bước lưu trú trong 2 ngày trước đó).
   - Tải bình quân mỗi đội:
     $$\text{load\_per\_team} = \frac{\text{load}}{\text{num\_teams}}$$
     *(Trong chế độ Practice cá nhân: $\text{num\_teams} = 1$).*
4. **Phân loại trạng thái đường:**
   - Nếu $\text{load\_per\_team} < \text{busyThreshold}$: **Thông thoáng (`SMOOTH` = 0)**.
   - Nếu $\text{busyThreshold} \le \text{load\_per\_team} < \text{jammedThreshold}$: **Đông đúc (`CONGESTED` = 1)**.
   - Nếu $\text{load\_per\_team} \ge \text{jammedThreshold}$: **Ùn tắc (`JAMMED` = 2)**.

---

## 7. Bốn Tiêu chí Chấm Điểm & Xếp Hạng (Ranking Criteria)

Người chiến thắng được xác định theo thứ tự ưu tiên tuyệt đối sau:

1. **Tiêu chí 1 (Ưu tiên cao nhất) — `distinct_types`:**
   - Số loại Udon khác nhau (`brand`) thu thập được trong **toàn bộ các ngày** của trận đấu.
   - *Càng cao càng tốt* (tối đa bằng tổng số brand trên map).
2. **Tiêu chí 2 — `cumulative_daily_types`:**
   - Tổng lũy kế số loại Udon thu thập được ở từng ngày: $\sum_{d=0}^{N-1} (\text{số brand thu hoạch trong ngày } d)$.
   - *Càng cao càng tốt*.
3. **Tiêu chí 3 — `total_servings`:**
   - Tổng số phần (tô) Udon thu hoạch được trong toàn bộ trận đấu.
   - *Càng cao càng tốt*.
4. **Tiêu chí 4 — `cumulative_response_time`:**
   - Tổng thời gian phản hồi (giây) của thuật toán qua các ngày.
   - *Càng nhỏ càng tốt*.
