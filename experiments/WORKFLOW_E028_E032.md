# Workflow các thí nghiệm E028–E032

Lộ trình và lý do chọn thứ tự nằm ở [ROADMAP_E028_E032.md](ROADMAP_E028_E032.md). Bản 2: đã sửa theo REVIEW thiết kế ngày 2026-11-19 (R-065 đến R-069). E029–E032 hiện là đề cương; mỗi thí nghiệm sẽ có PROTOCOL riêng khi tới lượt. Các con số lợi ích là **nhãn dự đoán**, không phải mục tiêu: không chọn map hay thêm seed để đạt chúng. File này vẽ **cách mỗi thí nghiệm
chạy**: các bước quy trình, cổng quyết định, và luồng thuật toán bên trong solver. Sơ đồ viết bằng Mermaid
(GitHub và VS Code hiển thị được).

---

## 1. Quy trình chung cho mọi thí nghiệm

Theo `COLLAB.md` và `context/solution_process.md`. Mỗi thí nghiệm chỉ thử một ý so với champion hiện tại.

```mermaid
flowchart TD
    A[Người dùng ghi Nhiệm vụ trong TASK.md<br/>Trạng thái PLANNING] --> B[Claude viết Phương án + PROTOCOL.md<br/>giả thuyết · cơ chế · dự đoán · tiêu chí]
    B --> C{Codex phản biện<br/>PLAN_REVIEW}
    C -- cần sửa --> B
    C -- đạt --> D[IMPLEMENTING<br/>code + test, tham số mới mặc định TẮT]
    D --> E[Thăm dò trên tune<br/>đo thời gian, không quyết định]
    E --> F[Quyết định trên dev + lowtune<br/>3 seed, so cặp với champion<br/>kèm chạy lại champion để đo nhiễu]
    F --> G{Đạt tiêu chí<br/>chốt trong PROTOCOL?}
    G -- không --> R[REJECTED<br/>ghi REPORT + dòng REJECTED trong README]
    G -- đạt --> H[Mở lowho / holdout đúng 1 lần<br/>--reason, ghi HOLDOUT_LOG]
    H --> I{Xác nhận?}
    I -- không --> R
    I -- đạt --> J[Kiểm tra server<br/>điểm online = offline<br/>người dùng duyệt lệnh]
    J --> K[REPORT.md + cập nhật CHAMPION<br/>IN_REVIEW → Codex → người dùng nghiệm thu DONE]
    K --> N[Thí nghiệm tiếp theo<br/>xây trên champion mới]
    R --> N
```

Các cổng dùng chung cho mọi thí nghiệm:

| Cổng | Điều kiện |
|---|---|
| Hợp lệ | 100% trên mọi bộ đề và mọi seed |
| C1 | Không đề nào giảm |
| C2 | Tổng C2 không giảm ở tầng nào (A, B, S, `lowtune`, `lowho`, `holdout`). Cùng một chính sách cho bộ quyết định và bộ xác nhận |
| Thời gian | Trần cứng ≤ 50% `daySeconds` mỗi ngày (`context/solution_process.md`), đo trên laptop với `--jobs 1`; trần này tính cả dựng worker, rollout và kiểm bằng simulator. Chọn loại xe ≤ 50% `agent_selection_time_limit`. Báo ngày chậm nhất |
| Nhiễu | Chạy lại champion bằng bộ seed khác trên các đề bị ảnh hưởng; báo kết quả theo từng seed và thời gian thật |
| Thống kê | So cặp cùng map và cùng seed. Đơn vị độc lập là map (gộp seed; gộp các mức giao thông theo case). Sign test hai phía như `compare.py`, p ≤ 0,05. Số tối thiểu tính bằng số map khác hoà |
| Song song | Ghi số worker, số CPU và số lần đánh giá; tách "cùng số core" khỏi "có thêm core" |

---

## 2. Thứ tự và phụ thuộc

```mermaid
flowchart LR
    E19[Champion E019] --> E28[E028<br/>đội hình xe]
    E28 --> E29[E029<br/>chấm ứng viên]
    E29 --> E30[E030<br/>loại không tới kịp]
    E30 --> E31[E031<br/>định tuyến ALNS]
    E31 --> E32[E032<br/>lịch xe tiếp nhiên liệu]
    P[Hạ tầng: chạy song song<br/>trong một trận] -.cần cho.-> E29
    P -.cần cho.-> E30
    style E28 fill:#d6f5d6
```

E028 → E030 nhắm vào C1/C2, tiêu chí đứng trước nên làm trước. E031 nhắm vào C3. E032 chỉ bật ở tầng ít xăng. Nếu
một thí nghiệm bị bác bỏ, thí nghiệm sau vẫn so với champion còn hiệu lực.

---

## 3. E028: chọn đội hình xe bằng cách chơi thử cả trận

**Điểm yếu:** quy tắc `need` luôn chọn đúng 1 xe tiếp nhiên liệu. Sendai chọn 0 xe ở 13 instance và thắng E019 cả
13. **Chỉ chạy một lần, trong 60 s chọn loại xe.** Từ ngày 1 trở đi giữ nguyên E019.

```mermaid
flowchart TD
    S[Đề + vị trí xuất phát] --> L[Danh sách đội hình<br/>need hiện tại · 1 xe tiếp nhiên liệu ở từng vị trí · 0 xe<br/>tối đa n+1]
    L --> Q[Lọc nhanh: chơi thử mọi đội hình<br/>planner rẻ iterations=20, có trạm<br/>trên CÙNG k ngày đầu]
    Q --> F2[Tập xét kỹ = top 2 ∪ đội hình gốc G<br/>tối đa 3, bỏ trùng]
    F2 --> F3[Chơi xen kẽ từng ngày, CÙNG planner iterations=40<br/>checkpoint bộ ba sau mỗi ngày<br/>dừng khi hết 0,5 × agent_selection_time_limit]
    F3 --> CMP[So bộ ba sau h = số ngày chung của vòng xét kỹ<br/>không trộn điểm vòng lọc · h = 0 thì giữ G]
    CMP --> D{Đội hình khác<br/>tốt hơn hẳn?}
    D -- có --> NEW[Dùng đội hình mới]
    D -- hoà / không --> OLD[Giữ đội hình need<br/>→ trận trùng E019 từng bit]
    NEW --> RUN[Ngày 1…D: E019 không đổi<br/>0 xe tiếp nhiên liệu thì tắt nhánh trạm]
    OLD --> RUN
```

| | |
|---|---|
| Bộ đề | `tune` thăm dò, `dev` + `lowtune` quyết định, `lowho` + `holdout` xác nhận; 13 instance case_batch chỉ để chẩn đoán |
| Chấp nhận | Trên các map bị đổi đội hình: thắng > thua, p ≤ 0,05 hai phía, đơn vị map (ít hơn 8 map khác hoà thì chưa kết luận); không đề nào giảm C1; tổng C2 không giảm theo tầng |
| Bác bỏ | Giảm C1 ở bất kỳ đề nào; tổng C2 giảm ở một tầng; thua ≥ thắng; chọn loại xe vượt `0,5 × agent_selection_time_limit` |
| Lưu ý | 13 ca Sendai chọn 0 xe chỉ là lý do mở giả thuyết, không phải bằng chứng; E028 là phép bóc tách kiểm cơ chế đó |
| Chi tiết | [E028_kinds_rollout/PROTOCOL.md](E028_kinds_rollout/PROTOCOL.md) |

---

## 4. E029: chấm ứng viên chính xác hơn

**Điểm yếu:** rollout giả định một đội và chỉ nhìn 1 ngày, nên xếp sai ứng viên. Ở K012 ngày 5 và K066 ngày 4,
ứng viên tốt cho cả trận đã có sẵn nhưng bị loại. **Chạy mỗi ngày,** thay phần chọn ứng viên của E015c.

```mermaid
flowchart TD
    P[Pool ứng viên hôm nay<br/>gốc · phụ phí đường · seed+1 · mobile · complete] --> SC[Tạo kịch bản giao thông<br/>K1 giữ nguyên hôm nay<br/>K2 tải mình + tải nền suy từ trạng thái hiện tại]
    SC --> RO[Rollout mỗi ứng viên × mỗi kịch bản<br/>tầm nhìn 2–3 ngày, planner nhanh + 1 khởi đầu beam<br/>chạy song song]
    RO --> TUP[Bộ ba C1, C2, C3 dự đoán<br/>cho từng ứng viên × kịch bản]
    TUP --> RULE{Ứng viên thách đấu<br/>không giảm C1/C2 ở MỌI kịch bản<br/>và tốt hơn ứng viên chính?}
    RULE -- có --> PICK[Chọn ứng viên thách đấu]
    RULE -- không --> KEEP[Giữ ứng viên chính]
    PICK --> GUARD[So C2 hôm nay với ứng viên tốt nhất CẢ POOL<br/>ghi lại nếu solver hy sinh một loại]
    KEEP --> GUARD
    GUARD --> SIM[Kiểm bằng simulator → nộp]
```

| | |
|---|---|
| Nhãn đánh giá (R-067) | "Thứ hạng thật" = điểm khi chấm lại từng ứng viên từ **cùng trạng thái**, với cùng chính sách tiếp nối (ghi rõ) và cùng bảng nhiễu ngoài; tắc đường do mình gây ra được tính lại theo hành động của ứng viên. Đây là kết quả dưới một chính sách tiếp nối, không phải tối ưu thật |
| Chỉ số | Kendall τ, cộng thêm sai số chọn top 1, số lần chọn sai C1/C2, và regret so với ứng viên tốt nhất trong pool |
| Kịch bản K2 | Trạng thái đường chỉ cho biết tải vượt ngưỡng nào, không cho biết tải nền chính xác. K2 phải công bố giả định, mẫu số số đội và cách dùng lịch sử hai ngày; đó là một kịch bản, không phải tái dựng duy nhất |
| Đầy đủ | Mọi ứng viên có cùng tầm nhìn trên từng kịch bản; thiếu rollout ở một kịch bản bắt buộc thì không coi là đạt điều kiện "không giảm ở mọi kịch bản", giữ ứng viên chính |
| Không làm | Không đưa `ExtTraffic` tương lai vào solver; chỉ evaluator phân tích được dùng |

---

## 5. E030: chặn loại không tới kịp ở ngày ngắn

**Điểm yếu:** vị trí cuối ngày làm một loại không thể tới kịp ngày mai (K026 ngày 3: cần ≥ 65 bước, ngày chỉ có
57). Thử thêm seed không cứu được. **Chạy cuối mỗi ngày, trước khi chốt kế hoạch.**

```mermaid
flowchart TD
    C[Ứng viên đã chọn hôm nay] --> E[Vị trí + xăng cuối ngày dự kiến của các xe]
    E --> B[Cận dưới LẠC QUAN: mọi đường bộ thông thoáng, bỏ qua xăng<br/>min qua mọi xe tuần tra và mọi spot của loại đó]
    B --> X{Ngay cận dưới đã > daySteps ngày mai?<br/>ưu tiên loại chỉ có 1 spot}
    X -- không --> OK[Giữ ứng viên]
    X -- có --> GEN[Sinh ứng viên bố trí lại:<br/>một xe kết thúc ở ô đón gần loại đó]
    GEN --> EVAL[Đưa vào bước chấm E029]
    EVAL --> OK2[Chọn theo bộ ba cả trận]
    X -.loại đã không thể tới kịp HÔM NAY.-> STOP[Dừng thử thêm seed complete<br/>tiết kiệm thời gian]
```

| | |
|---|---|
| Mục tiêu | Giảm số đề hụt C2 (E019 hụt 25/400 trên case_batch; nhãn dự đoán) |
| Ràng buộc | Số phần không giảm quá 0,5% |
| Cận an toàn (R-068) | Đường Dijkstra theo `bước + λ·xăng` không chứng minh được là không tới kịp, và xe tiếp tế có thể bù xăng. Chỉ kết luận không tới kịp khi cận lạc quan đã vượt. Ngày hiện tại dùng giao thông đã biết; ngày mai giả định thông thoáng. Cận ≤ số bước chỉ có nghĩa là chưa loại được, không bảo đảm tới được. Xe đỗ qua đêm trên spot thu được ở tick 1 |
| Dừng seed | Chỉ dừng thử seed `complete` khi chứng minh được mọi loại còn thiếu đều không cứu được; không dừng cả tìm kiếm vì một loại |

---

## 6. E031: định tuyến kiểu ALNS

**Điểm yếu:** phá-dựng ngẫu nhiên, chèn rẻ nhất, chỉ nhận lời giải không tệ hơn. Tăng số vòng thì không giúp
(E010, E016). **Thay vòng phá-dựng bên trong planner.**

```mermaid
flowchart TD
    S0[Lời giải đầu: chèn rẻ nhất + các khởi đầu beam] --> L{Còn thời gian?}
    L -- không --> OUT[Lời giải tốt nhất]
    L -- có --> R[Chọn toán tử gỡ theo trọng số thích nghi]
    R --> R1[Gỡ chuỗi SISR quanh 1 spot hạt giống, cắt ngang nhiều tuyến]
    R --> R2[Gỡ liên quan Shaw: gần nhau, cùng loại]
    R --> R3[Gỡ spot có giá trị biên / bước thấp nhất]
    R --> R4[Gỡ ngẫu nhiên / theo cụm / cả tuyến: toán tử cũ]
    R1 & R2 & R3 & R4 --> I[Dựng lại: chèn regret-2/3<br/>chế độ đường có thưởng đi xuyên spot]
    I --> LS[Đánh bóng: 2-opt, or-opt, swap, cross-exchange]
    LS --> EV[Đánh giá ĐẦY ĐỦ toàn đội<br/>bản tăng tốc chỉ dùng sau khi khớp bản đầy đủ]
    EV --> ACC{Record-to-record:<br/>không tệ hơn best quá ngưỡng?}
    ACC -- có --> UPD[Nhận; cập nhật best; thưởng trọng số toán tử]
    ACC -- không --> REJ[Bỏ]
    UPD --> L
    REJ --> L
```

| | |
|---|---|
| Điều kiện tiên quyết | Giá nhiên liệu trong mục tiêu (E011b, đã có), nên không lặp lại lỗi của E010; vẫn kiểm trên `lowtune` / `lowho` |
| Đánh giá (R-069) | Đổi tuyến một xe có thể đổi thứ tự tới spot, tồn kho còn lại của xe khác (kể cả spot đi ngang) và giờ hẹn gặp. Cache hình học và trace từng tuyến được, nhưng khi chấm phải gộp lại sự kiện thu theo thời gian và chỉ số xe; simulator toàn đội là nguồn kiểm cuối |
| Bóc tách | Coi cả gói là một baseline ALNS, kèm các bước nhỏ: (1) toán tử gỡ cũ + cách nhận mới; (2) thêm regret; (3) thêm toán tử gỡ mới và local search. Không chạy mọi biến thể trên 400 instance |
| Chấp nhận | `dev` +1% số phần trở lên (nhãn dự đoán), không giảm C1, tổng C2 không giảm theo tầng, ngày chậm nhất ≤ 50% `daySeconds` |

---

## 7. E032: lịch xe tiếp nhiên liệu nhiều điểm dừng

**Điểm yếu:** chỉ có trạm cố định và lịch hai trạm. Ở tầng ít xăng (jp_final, mock Q18), xe tuần tra kẹt ở 0–3
xăng. **Chỉ bật khi ngày dài hơn 1,3 bình**, như ngưỡng của E019.

```mermaid
flowchart TD
    A[Ngày dài hơn 1,3 bình?] -- không --> D0[Trạm như E019]
    A -- có --> B[Lịch xe tiếp nhiên liệu: tối đa 3–4 điểm dừng có giờ đi]
    B --> C[Tuyến xe tuần tra có sự kiện hẹn gặp<br/>chờ tới khi xe tiếp nhiên liệu đến, rời đi ngay bước tiếp nhiên liệu]
    C --> LNS[LNS chung: đổi ô dừng, giờ đi, thêm/bớt điểm dừng, chèn/bỏ hẹn gặp]
    LNS --> G{Rào C2 theo ngày:<br/>không giảm loại hôm nay so với lịch trạm}
    G -- đạt --> E[Đưa vào bước chấm E029]
    G -- không --> D0
    A2[Map rất lớn + rất ít xăng] -.-> K[E028 xét thêm đội hình 2 xe tiếp nhiên liệu]
```

| | |
|---|---|
| Bộ đề | `lowtune` → `lowho`, mock Q18. `jp_final` là map Nhật công khai, không phải bộ `final` niêm phong; nếu dùng thì gắn nhãn stress ngoài phân phối, không đưa vào cổng thăng hạng |
| Kích hoạt | `S > 1,3F` là heuristic có sẵn, không chứng minh ngày dưới ngưỡng không cần cứu xe. Ghi số trường hợp bị bỏ qua; cân nhắc kích hoạt thêm theo xăng và vị trí thật |
| 2 xe tiếp tế | Là phép bóc tách đội hình riêng, không nằm trong E028 (0–1 xe) |
| Rủi ro | E017 từng bị bác vì mất loại theo ngày, nên rào C2 là bắt buộc |

---

## 8. Hồ sơ mỗi thí nghiệm

```
experiments/ENNN_<slug>/
├── PROTOCOL.md      # viết TRƯỚC khi chạy: giả thuyết, cơ chế, dự đoán, tiêu chí
├── results/         # *.json của bench (git sha, fingerprint, tham số, seed)
└── REPORT.md        # kết quả, khoảng cách tổng quát hoá, 1 đề thắng + 1 đề thua giải thích trên visualizer
```

Mỗi thí nghiệm có một dòng trong [README.md](README.md), kể cả khi bị bác bỏ.
