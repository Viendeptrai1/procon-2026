# Workflow của champion E019 (`planner_e019_mstart`)

Lập ngày 19/11/2026, đọc từ `src/solvers/route_planner.py` và `src/solvers/greedy_bfs.py`. Trang này mô tả code
đang làm gì, theo thứ tự chạy. Lý do của từng phần và kết quả đo nằm trong hồ sơ thí nghiệm ở
[experiments/](../experiments/README.md) (E001, E003c/d, E005c, E011b, E013, E015c, E017–E019). Khi code của
champion đổi, sửa trang này cùng lúc.

Tham số (`CHAMPION` trong `scripts/run_lab.py`):

```
iterations=200  depot=true  rescue=true  guard=true  depot_lam=true  beam=200
starts="0:0,0.5:0,0:1,0:0m"  rollout=40  admit=1.25  mobile_gate=1.3  complete=8
mặc định giữ nguyên: budget=0.8, time_fraction=0.4, rollout_days=1
```

## Sơ đồ

```mermaid
flowchart TD
    K["Trước trận: quy tắc need<br/>xăng chạy cả trận > fuelLimits ⇒ xe cuối là xe tiếp nhiên liệu"] --> D

    D["Mỗi ngày: ngân sách 0,8 × daySeconds cho mọi phương án"] --> S1
    subgraph STARTS["Bước 1: tối đa 4 phương án"]
        S1["1) 0:0 bản gốc"] --> S2["2) 0.5:0 phụ phí 0,5 mỗi bước từ ô đường"]
        S2 --> S3["3) 0:1 seed + 1"]
        S3 --> S4["4) 0:0m xe tiếp nhiên liệu đổi trạm<br/>chỉ khi daySteps > 1,3 × fuelLimits"]
    end
    S1 -. "mỗi phương án" .-> G
    subgraph GUARD["Bước 2: guard (trong mỗi phương án)"]
        G["a) kế hoạch không trạm"] --> GD["b) kế hoạch có trạm (thời gian còn lại)"]
        GD --> GC{"c) simulator: không trạm hơn hẳn?"}
    end
    GC -- "không" --> P["giữ kế hoạch có trạm"]
    GC -- "có" --> PL["giữ kế hoạch không trạm"]
    P --> R
    PL --> R
    S4 --> R
    R{"Bước 4: thua phương án 1 hôm nay<br/>về (loại mới, loại)?"} -- "có" --> X["loại"]
    R -- "không" --> T["điểm = hôm nay + ngày mai<br/>(planner nhanh 40 vòng, giao thông của riêng mình)"]
    T --> B["giữ phương án có (C1, C2, C3) lớn nhất"]
    B --> C{"Bước 5: còn thiếu loại hôm nay?"}
    C -- "có, và dự kiến xong trong 0,5 × daySeconds" --> CS["thêm tối đa 8 phương án seed mới,<br/>chấm như bước 4"]
    CS --> C
    C -- "không" --> N["Bước 6: nộp; cập nhật loại đã lấy và lịch sử đường"]
```

## A. Trước trận: chọn loại xe (quy tắc `need`, E001)

1. Ước lượng xăng một xe tiêu nếu chạy mọi bước của cả trận: tổng `daySteps` × xăng trung bình mỗi bước, tính theo
   tỷ lệ ô đồng bằng / đường / núi trên map (coi mọi đường thông).
2. Nếu lớn hơn `fuelLimits`: **xe cuối cùng là xe tiếp nhiên liệu**, các xe khác tuần tra. Ngược lại: mọi xe tuần
   tra.

## B. Mỗi ngày

**Thời gian:** mọi phương án của ngày dùng chung 0,8 × `daySeconds`. Mỗi lần dựng tuyến (`_plan`) còn bị chặn ở
min(0,4 × `daySeconds`, thời gian còn lại).

### Bước 1. Dựng tối đa 4 phương án (`starts`, E015c + E019)

| Phương án | Khác biệt |
|---|---|
| `0:0` | Bản gốc |
| `0.5:0` | Phụ phí 0,5 cho mỗi bước bắt đầu từ ô đường, chỉ trong lúc lập kế hoạch (né đường, giảm tắc do chính mình) |
| `0:1` | Như bản gốc, seed + 1 |
| `0:0m` | Cho phép xe tiếp nhiên liệu đổi trạm giữa ngày. Bỏ qua khi `daySteps` ≤ 1,3 × `fuelLimits` |

Trước phương án 2–4: nếu thời gian còn lại < 1,25 × thời gian phương án 1 đã tốn thì dừng (`admit`).

### Bước 2. Guard (E005c)

Trong mỗi phương án:
1. Dựng kế hoạch **không trạm**. Xe tiếp nhiên liệu chạy về ô cuối ngày của xe tuần tra còn ít xăng nhất.
2. Dựng kế hoạch **có trạm** trong thời gian còn lại.
3. Chạy cả hai qua simulator, so theo (loại mới của trận, loại hôm nay, số phần). Giữ kế hoạch có trạm trừ khi kế
   hoạch không trạm hơn hẳn. Cả hai lỗi thì dùng `greedy` dự phòng.

### Bước 3. Dựng một kế hoạch (`_plan`)

1. **Chi phí chặng:** Dijkstra từ mọi spot và vị trí mọi xe tuần tra, giao thông hôm nay. Chi phí mỗi bước =
   `bước + λ × xăng` (+ phụ phí đường của phương án 2). Mỗi chặng giữ đúng số bước, xăng và hướng đi.
   - Không trạm: λ = `daySteps` × số xe tuần tra / `fuelLimits` (khoảng 2–3, E003c).
   - Có trạm: λ = 2 × số bước trung bình từ spot tới ô đồng bằng trung tâm / `fuelLimits` (khoảng 0,25, E011b).
2. **Kế hoạch không trạm:** chèn rẻ nhất theo 3 lượt, đúng thứ tự xếp hạng chính thức:
   loại chưa lấy trong trận → loại chưa lấy hôm nay → spot bất kỳ.
   Ràng buộc: tuyến vừa `daySteps` và xăng hiện có; mỗi xe ghé một spot tối đa 1 lần/ngày; tổng lần ghé một spot
   ≤ số hàng. Xe sáng nay đứng sẵn trên spot được tính là đã lấy spot đó.
3. **Kế hoạch có trạm (E005):**
   - Trạm ứng viên: ô hiện tại của xe tiếp nhiên liệu + 4 ô đồng bằng có tổng số bước tới mọi spot nhỏ nhất, xe
     tiếp nhiên liệu tới được trong nửa ngày.
   - Xe tiếp nhiên liệu tới trạm lúc `open_at` và đứng cả ngày. Xe tuần tra ghé trạm, tới sớm thì chờ, đổ đầy bình.
   - Trừ ngày cuối, xe tuần tra phải kết thúc ngày với đủ xăng để quay về trạm (`reserve`).
   - Với mỗi trạm: chèn rẻ nhất, thử thêm cho từng xe một lần ghé trạm, giữ trạm có điểm cao nhất.
   - Chỉ phương án 4: thêm lịch 2 trạm (E017). Spot chia đôi theo trục dài của map; đổi trạm ở 1/3, 1/2, 2/3 ngày
     (và chiều ngược lại ở 1/2).
4. **Điểm khởi đầu beam (E013, chỉ kế hoạch có trạm):** thêm 2 lời giải bằng beam search rộng 200 theo từng xe
   (ưu tiên loại; chỉ số phần). Tổng 3 điểm khởi đầu.
5. **Ruin-and-recreate (E003d):** 200 vòng chia đều cho các điểm khởi đầu.
   - Gỡ: ngẫu nhiên 10–30% số lần ghé, một cụm spot gần nhau, hoặc cả tuyến một xe. Với kế hoạch có trạm, 40% số
     vòng là thêm hoặc bỏ một lần ghé trạm.
   - Chèn lại bằng cách ở mục 2. Giữ khi không tệ hơn theo (loại mới, loại hôm nay, số phần, chi phí thấp hơn).
6. **Đổi thành hành động:** đi theo đường từng chặng, chờ ở trạm nếu tới sớm, chèn bước chờ cuối cho đủ đúng
   `daySteps`.
   - Xe tiếp nhiên liệu: tới trạm, chờ. **Rescue (E005c):** sau lần ghé trạm cuối, chạy tới ô cuối ngày của xe tuần
     tra còn ít xăng nhất nếu kịp.
   - Kiểm tra trong simulator; kế hoạch lỗi bị bỏ.

### Bước 4. So các phương án (rollout, E015c)

1. Chạy từng phương án qua simulator. Thua phương án 1 hôm nay ở (loại mới, loại) thì bị loại.
2. Điểm = hôm nay + ngày mai. Ngày mai do planner nhanh lập: 40 vòng, có trạm, rescue, guard; không beam, không
   nhiều phương án. Giao thông ngày mai tính từ lịch sử đường của **riêng đội mình**.
3. Giữ phương án có (C1, C2, C3) cộng hai ngày lớn nhất. Ngày cuối chỉ so hôm nay.

### Bước 5. Thử thêm khi thiếu loại (`complete`, E018/E019)

Khi phương án đang giữ thiếu loại hôm nay: thêm tối đa 8 phương án (không phụ phí đường, seed mới). Mỗi phương án
chỉ dựng nếu dự kiến xong trong 0,5 × `daySeconds`. Chấm như bước 4.

### Bước 6. Nộp

Nộp phương án đã chọn; cập nhật loại đã lấy trong trận và lịch sử đường (cho rollout những ngày sau).

## C. Những điểm code cho thấy, chưa đo

Các điểm dưới đây đọc từ code ngày 19/11/2026, chưa có thí nghiệm. Dùng làm đầu vào cho PROTOCOL, không phải kết
luận.

1. **Đi ngang spot `[Sim]`:** simulator lấy hàng ở mọi spot xe đứng trên đó ở bất kỳ bước nào (mỗi xe mỗi spot một
   lần mỗi ngày), kể cả spot nằm giữa chặng. Planner chỉ tính spot trong danh sách ghé. Có thể dẫn tới: (a) tính
   thiếu số phần, không chủ động chọn đường qua spot; (b) lần đi ngang làm giảm hàng, khiến lần ghé đã lên kế hoạch
   của xe khác không lấy được gì.
2. **Vị trí cuối ngày** chỉ bị ràng buộc bởi `reserve`. Không có phần thưởng cho việc kết thúc ngày trên spot còn
   hàng, dù xe đậu trên spot qua đêm lấy hàng ở bước 1 hôm sau `[Server 2026-10-30]`.
3. **Giao thông trong rollout** chỉ tính từ một đội; trận thật chia theo số đội trong trận (OPEN_QUESTIONS Q4).
4. **Mục tiêu theo từng ngày.** Nhìn xa chỉ có rollout 1 ngày bằng planner nhanh, vốn nhiễu (xem E029).
