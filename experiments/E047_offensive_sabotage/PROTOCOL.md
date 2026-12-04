# E047: Chế độ tấn công gây tắc miễn phí bằng bước thừa xe tiếp xăng (`sabotage_mode="refuel_tail"`), giao thức

- **Ngày lập:** 2026-12-04
- **Nền cơ sở:** `cpp_e046b` (commit `1b67c11`)
- **Mục tiêu:** Kiểm chứng khoa học xem "chế độ tấn công gây tắc đường miễn phí" (dùng bước chờ thừa cuối ngày của xe tiếp xăng để cắm chốt lên các ô đường chiến lược gần đối thủ `others` và xa đội hình mình) có thực sự hạ điểm đối thủ & nâng tỷ lệ thắng `#1` trong trận đối kháng **N2 (1v1)** và **N4 (4 đội)** hay không — hay sẽ tự phản tác dụng (boomerang) sang chính mình vào ngày hôm sau.

## 1. Giả thuyết & Cơ chế

- **Bằng chứng động lực từ E046a:** Khi xe tiếp xăng vô tình đỗ chờ trên ô đường (`road`) trong trận N2/N4 (`th=1/2, 1/3`), nó đủ sức làm tắc ô đường trong 2 ngày tiếp theo và đánh tụt `-1..-2 C2` hoặc `-6..-14 C3`.
- **Cơ chế "tấn công 0 tổn thất hôm nay" (`sabotage_mode="refuel_tail"`):**
  1. Chỉ kích hoạt khi: không phải ngày cuối (`day + 1 < total_days`), trận nhiều đội (`is_multi == True`), số đội đủ nhỏ để 1 xe tiếp xăng có khả năng gây tắc (`n_teams <= 8`, và có thể đo thêm ở `n_teams == 2` vs `4`), có đúng 1 xe tiếp xăng, và xe tiếp xăng có **bước chờ thừa cuối ngày** (`tail_wait >= 8` sau lần gặp tiếp xăng cuối cùng).
  2. Tách phần đuôi chờ `-tail_wait` ở cuối danh sách lệnh xe tiếp xăng (mọi sự kiện tiếp xăng trước đó và toàn bộ lệnh xe tuần tra **giữ nguyên 100%**).
  3. Chấm điểm mọi ô đường `c` (`terrain == ROAD`) trong tầm với của xe tiếp xăng từ vị trí `r_end` (giữ xe tiếp xăng trong bán kính hợp lý so với tâm đội tuần tra mình để ngày mai không bị lạc):
     - **Loại bỏ (cấm bắn vào chân mình):** mọi ô đường nằm gần bất kỳ xe tuần tra nào của mình cuối ngày (`hex_dist <= 3`) hoặc đã `JAMMED` sẵn (không cần tốn bước thêm).
     - **Cộng điểm tấn công bất đối xứng:**
       - Gần vị trí xe tuần tra đối thủ (`day_state.others`, khi `day >= 1`) — càng gần đối thủ càng cao điểm.
       - Nằm sát spot (đặc biệt spot thương hiệu duy nhất `brand_freq == 1`) hoặc là nút giao đường bộ có bậc cao (`road_deg >= 3`) nằm ở **phía xa** đội tuần tra mình (`min_our_dist >= 5`).
  4. Từ `r_end`, chọn chuỗi 1–3 ô đường mục tiêu tốt nhất trong ngân sách `tail_wait`, tại mỗi ô đỗ cắm chốt đúng `camp = ceil(jam_th * n_teams)` bước (hoặc `ceil(busy_th * n_teams)` nếu `tail_wait` không đủ `jam_th * n_teams`), rồi bước ra ô đồng bằng kế cận gần tâm đội mình nhất nếu còn dư bước.
  5. **Chốt xác minh tuyệt đối (`HexudonSimulator.from_day_state`):** chỉ chấp nhận bản tấn công nếu ngày hôm nay vẫn hợp lệ 100%, `(new_brands, today_brands, servings)` giữ nguyên tuyệt đối, và mọi xe tuần tra có `(end_pos, end_fuel)` **trùng khớp 100%** với bản gốc.

## 2. Dự đoán

- **Trận N2 (1v1):** `need_jam = 2 * jam_th` (chỉ `4–12` bước/ô) nên xe tiếp xăng có thể khóa `2–5` ô đường phía đối thủ mỗi ngày. Dự đoán sẽ làm giảm tổng `C2`/`C3` của `seat1 (frozen v50)` trên các map `CH` (cầu cổ chai) và `CL` (cụm lệch). Rủi ro lớn nhất là hiệu ứng boomerang vào ngày `d+1` / `d+2` vì cả 2 đội đều phải thăm mọi thương hiệu mỗi ngày.
- **Trận N4 (4 đội):** `need_jam = 4 * jam_th` (`8–24` bước/ô), ảnh hưởng nhỏ hơn (~1–2 ô/ngày), nhưng vẫn đủ đo được chiều lợi/hại.

## 3. Tiêu chí chấp nhận & bác bỏ

- **Hợp lệ:** `100%` hợp lệ, `0` fallback, `0` lỗi tăng thời gian đáng kể (`< 10ms/ngày`).
- **Chấp nhận (làm chế độ opt-in hoặc tự bật khi `players <= 4`):**
  - Trên **Arena N2 (1v1)** trên `ood_dev`: nâng số trận thắng `#1` so với `E046b` (`> 27/40`), đồng thời tăng hiệu số `(ours - opponent)` về C2/C3 mà không làm giảm tuyệt đối điểm `C2` của chính mình.
  - Trên **Arena N4 (4 đội)** trên `ood_dev`: nâng `#1` (`> 23/40`) và không làm giảm `C2` của mình.
- **Bác bỏ (giữ `sabotage_mode="off"` mặc định):** nếu hiệu ứng boomerang tự làm giảm điểm/tỷ lệ thắng của mình hoặc chênh lệch ngang nhiễu.
