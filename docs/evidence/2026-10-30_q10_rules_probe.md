# Kiểm chứng luật trên server luyện tập: Q1, Q2, Q3, Q4 (một phần), Q5 (một phần), Q8

- Ngày, server, chế độ: 2026-10-30, hexudon.hairbui76.id.vn, practice tự chơi theo nhịp riêng (trận #11)
- Đề: Q10 (`483dd871-8ccf-402d-971b-9f17c4615a8a`), đội 58, loại xe `[0, 0, 0, 0, 1]`
- Simulator đối chiếu: commit `1f04c1e` (trước khi sửa cách đếm lưu lượng)
- Dữ liệu thô: [2026-10-30_q10_rules_probe.json](2026-10-30_q10_rules_probe.json). File này lưu actions đã nộp, trạng thái `/day` của ngày 0–2, và các frame replay của ngày 0–1 (vị trí, nhiên liệu, udon thu được ở từng bước)

## Thiết lập

Q10 có `busyThreshold = 2`, `jammedThreshold = 3`, `daySteps[0..1] = 221, 94`, `fuelLimits = 335`.

Trước khi nộp, mình liệt kê 100 cách hiểu luật giao thông có thể có. Mỗi cách hiểu là một tổ hợp của:
- đếm theo xe hay theo ô;
- tính những bước nào: `1..S`, `0..S-1`, `0..S`, chỉ bước đang chờ, hay chỉ bước đứng yên;
- có tính xe tiếp nhiên liệu hay chỉ xe tuần tra;
- chia cho 1, 5, 19, 20 hay 47.

Kế hoạch được thiết kế sao cho các cách hiểu này cho ra tình trạng đường khác nhau, và điều này đã được kiểm offline trước khi nộp. Vai trò từng xe:

| Xe | Ngày 0 | Ngày 1 |
|---|---|---|
| A0 (tuần tra) | Đi tới spot 140 rồi đứng yên tới hết ngày | Chờ cả ngày trên spot 140 (Q1) |
| A1 + A2 (tuần tra) | Gặp nhau ở ô đường 348, rồi đi chung một chuỗi ô đường, chờ chung 0/1/0/2/3/10/20/30 bước (Q2). Sau đó A1 về ô đồng bằng 292; A2 tới ô đường mới 233 ở bước S−1 và đứng tới bước S (bước biên, Q3) | A2 chờ thêm 1 bước trên 233 rồi rời đi |
| A3 (tuần tra) | Đi một mình qua chuỗi ô đường, chờ 0/1/0/2/3/5/8/13/25/45 bước (mẫu số, Q4) | Quay lại ô 517 (đang ùn tắc) chờ 3 bước rồi rời đi (cộng 2 ngày, và thời gian rời ô ùn tắc) |
| A4 (tiếp nhiên liệu) | Đứng 2 bước trên ô đường 659 (xe tiếp nhiên liệu có được tính không), rồi tới ô 292 chờ A1 | Chờ |

Kế hoạch ngày 1 được dựng **sau khi** đọc tình trạng đường thật của ngày 1 từ server.

## Quan sát

- **Các frame replay khớp hoàn toàn với simulator.** Ngày 0 có 222 frame, ngày 1 có 95 frame, mỗi frame gồm 5 xe. Vị trí, nhiên liệu và udon thu được ở từng bước đều trùng, không lệch bước nào.
  - Phạm vi đã phủ: cả 12 tổ hợp hướng × hàng chẵn/lẻ; nước đi xuất phát từ đồng bằng (25), đường (57) và núi (13); rời ô đường đông đúc (2 bước) và ô đường ùn tắc (4 bước).
- **Nhiên liệu** hiện ra bị trừ ở bước tới ô mới. Ví dụ ở pilot: xe rời ô đồng bằng ở bước 0, bước 1 vẫn ở ô cũ với fuel 335, bước 2 sang ô mới với fuel 334.
- **Tiếp nhiên liệu:** A1 tới ô 292, nơi A4 đang đứng, ở bước 108. Frame bước 108 ghi fuel 335 (đầy), tức là tiếp nhiên liệu được áp dụng sau khi trừ nhiên liệu của nước đi vừa xong.
- **Q1:** A0 đứng yên trên spot 140 từ cuối ngày 0. Ngày 1, frame bước 1 ghi `collected: [140]`; server tính ngày 1 là 1 phần và 1 loại.
- **Giao thông:** trong 100 cách hiểu, chỉ có `(theo xe, 1..S, gồm cả xe tiếp nhiên liệu, chia 1)` và `(theo xe, 0..S, gồm cả xe tiếp nhiên liệu, chia 1)` khớp đúng tình trạng của **mọi** ô đường ở ngày 1 và ngày 2. Một vài ô quyết định:

| Ô | Lượt đếm ngày 0 (theo xe / theo ô) | Ngày 1 (theo xe) | Server ngày 1 | Server ngày 2 | Ý nghĩa |
|---|---|---|---|---|---|
| 289 | 2 / 1 | 0 | đông đúc | đông đúc | Đếm theo xe (theo ô sẽ ra 1, tức thông thoáng) |
| 233 | 2 / 2 | 2 | đông đúc | ùn tắc | Có tính bước t = S; bỏ t = S thì chỉ còn 1, tức thông thoáng. Ngày 2 là tổng 2 + 2 |
| 659 | 3 / 3 | 0 | ùn tắc | ùn tắc | Xe tiếp nhiên liệu cũng được tính |
| 545 | 1 / 1 | 2 | thông thoáng | ùn tắc | Ngày 2 dùng tổng 1 + 2 = 3 của hai ngày |

- **Mẫu số:** dù `players = 19`, server luyện tập vẫn chia cho 1 (bảng xếp hạng của ván chỉ có đội 58).
- **Kiểm tra toàn trận:** sau khi sửa simulator, `run_lab.py submit -q Q10 -s greedy` chạy đủ 10 ngày và được `15 / 66 / 188`. Kết quả offline của `bench -q Q10 -s greedy` cũng là `15 / 66 / 188`.
- **Ghi chú phụ:**
  - Trong chế độ practice, ngày được xử lý ngay khi nộp và `cumulative_response_time` luôn là 0.
  - `days_submitted` không trở về 0 khi reset.

## Kết luận

- **Q1:** xe đậu sẵn trên spot thu được udon ở bước 1 của ngày hôm sau. Simulator đúng.
- **Q2:** lưu lượng đếm theo **từng xe**. Simulator sai (đang đếm theo ô) và đã được sửa ở `simulate_day` bước 5, kèm test `test_road_traffic_counts_each_agent`.
- **Q3:** bước t = S được tính. Đi ngang qua một ô đường cũng tính là lưu lại ở ô đó. Xe tiếp nhiên liệu cũng được tính. Chưa phân biệt được `1..S` với `0..S`.
- **Q4:** ở chế độ practice tự chơi, mẫu số là 1. Trận nhiều đội vẫn chưa kiểm chứng.
- **Q5:** nhiên liệu bị trừ khi tới ô mới, và tiếp nhiên liệu được áp dụng sau đó trong cùng bước. Chưa thử trường hợp nhiên liệu không đủ lúc bắt đầu nhưng được tiếp trong lúc rời ô.
- **Q8:** bảng hướng đi, cách đánh số ô và thời gian đi theo từng loại địa hình và trạng thái đường đều khớp.
