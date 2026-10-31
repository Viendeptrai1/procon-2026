# Điểm practice của các đội khác: mình đứng ở đâu

- Ngày, server, chế độ: 2026-10-31 khoảng 19:00 +07, hexudon.hairbui76.id.vn, Practice Match #11 (23 đội)
- Cách làm: **chỉ đọc**. `GET /api/game/practice/score?game_id={câu}:{đội}` cho 23 đội × 9 câu, và `GET /api/game/practice/peer` (replay) của Phenikaa 1 (61) và Phenikaa 2 (62) ở Q03, Q06, Q09. Không nộp gì.
- Commit: `01371dd`. Dữ liệu thô ở [2026-10-31_competitor_practice/](2026-10-31_competitor_practice/).

## Thiết lập

- Danh sách đội lấy từ `GET /manager/api/match`.
- Đã kiểm `GET /api/game/board` của cả 9 câu: `map`, `spots`, `fuelLimits`, `daySteps` và các ngưỡng **giống hệt** bản cache trong `data/questions/`. Điểm của các đội và bench của mình vì vậy so được trực tiếp: cùng bản đồ, cùng chế độ practice (mẫu số giao thông là 1).
- Điểm của mình: `planner_rr200` từ E010, seed 0 (3 seed ở cột cuối).

## Quan sát

Các đội có chơi, xếp theo luật chính thức (loại, loại theo ngày, số phần):

| Câu | Nhất | Nhì | Mình (seed 0) | Hạng của mình | Mình, 3 seed |
|---|---|---|---|---|---|
| Q01 | Phenikaa 2: 20/200/633 | HAUI 3: 20/200/563 (CTU 1 có 610 phần nhưng chỉ 199 loại theo ngày) | 20/200/596 | 2 / 7 | 596, 572, 587 (seed 2 chỉ 197 loại theo ngày) |
| Q03 | Phenikaa 2: 20/200/689 | CTU 1: 20/200/670 | 20/**192**/469 | 6 / 8 | 469, 314, 402 (loại theo ngày 192, 183, 188) |
| Q04 | Phenikaa 2: 20/200/664 | Phenikaa 1: 20/200/663 | 20/**199**/496 | 6 / 6 | 496, 480, 521 |
| Q06 | Phenikaa 2: 15/150/778 | Phenikaa 1: 15/150/774 | 15/150/567 | 4 / 6 | 567, 564, 553 |
| Q07 | Phenikaa 1: 15/150/865 | Phenikaa 2: 15/150/851 | 15/150/789 | 4 / 7 | 789, 779, 787 |
| Q08 | Phenikaa 1: 15/150/708 | Phenikaa 2: 15/150/705 | 15/150/681 | 3–4 / 7 | 681, 672, 675 |
| Q09 | Phenikaa 1: 15/150/732 | Phenikaa 2: 15/150/727 | 15/150/528 | 5 / 6 | 528, 443, 530 |
| Q10 | Phenikaa 2: 15/150/725 | Phenikaa 1: 15/150/718 | 15/150/658 | 3 / 7 | 658, 666, 670 |

- Chỉ 5–7 trong 23 đội có điểm ở mỗi câu. Đội nhất luôn là Phenikaa 1 hoặc 2; các đội có điểm thường xuyên khác là CTU 1, HAUI 3, HCMUTE 1/2, IUH 1.
- `days_submitted` là 55 hoặc 110 trên trận 10 ngày, nghĩa là các đội đã chơi lại (reset) nhiều lần. `cumulative_response_time` = 0,0 ở mọi đội: practice không đo thời gian. Có thể điểm này là lần chạy tốt nhất, hoặc được tính với thời gian suy nghĩ không giới hạn.

Replay của Phenikaa (chỉ có frame cuối mỗi ngày):

- Cả hai đội dùng **đúng 1 xe tiếp nhiên liệu**, giống quy tắc `need` của mình. Mọi ngày đều đạt đủ loại (15/15, 20/20), trừ ngày cuối Q03 của Phenikaa 1 (4 loại).
- Số phần từng ngày ở Q06 (`daySteps` = 81, 147, 72, 198, 91, 62, 184, 119, 193, 85):

| | N1 | N2 | N3 | N4 | N5 | N6 | N7 | N8 | N9 | N10 | Tổng |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Phenikaa 2 | 57 | 102 | 45 | 122 | 60 | 38 | 119 | 75 | 106 | 54 | 778 |
| Mình | 53 | 79 | 39 | 113 | 43 | 37 | 90 | 34 | 41 | 38 | 567 |

- Q09, ngày 1: Phenikaa 57 và 55 phần, mình 50. Ngày 4: Phenikaa 92–93, mình 52.
- Nhiên liệu cuối ngày của xe tuần tra nhà Phenikaa ở Q06 và Q09: trung bình 100–180 trên bình 208 và 189. Chỉ thấp ở ngày cuối, khi không còn cần dành nhiên liệu.

## Kết luận

- **Mình chưa đứng đầu.** Trên practice, mình xếp thứ 2–6, và Phenikaa hơn mình 4–47% số phần (Q06 +37%, Q09 +39%, Q03 +47%).
- **Ở Q03 và Q04, mình thua ngay ở tiêu chí 2:** đội đứng đầu đạt 200/200 loại theo ngày, mình chỉ 192 và 199. Đây là khoảng thua nặng nhất, vì tiêu chí 2 được xét trước số phần.
- Khoảng cách có ở cả hai chỗ:
  - **Ngày 1**, khi mọi đội có cùng vị trí, bình đầy và đường thông. Đây là bài toán một ngày thuần túy, và lộ trình của mình kém hơn 7–14%.
  - **Các ngày sau**, khoảng cách nới rộng (Q06 ngày 8–10: 75/106/54 so với 34/41/38). Phenikaa phục vụ nhiều hơn mà nhiên liệu vẫn dồi dào; mình thì cạn dần. Đây là điểm yếu thiển cận đã thấy ở E010.
- Trần khả thi cao hơn nhiều so với mức của champion: Q06 có ít nhất 778/1039 = 0,75 trần lỏng, trong khi champion ở 0,55. Câu hỏi "còn dư địa không" đã có câu trả lời mà không cần chạy oracle.
- Lưu ý khi so: practice không giới hạn thời gian và cho chơi lại, nên trận thật (30–45 giây mỗi ngày) có thể kéo điểm của họ xuống. Dù vậy, khoảng cách ở ngày 1 và ở tiêu chí 2 không thể giải thích chỉ bằng điều đó.

## Đính chính (cùng ngày)

- **Đội 58 "HCMUTE 2" là đội mình.** Các điểm của nó là những lần mình nộp để kiểm chứng trước đây: Q03 277 (E003c), Q07 607 (E001), Q08 681 (E003d), Q10 621 (E003b). Không được tính nó là đối thủ. Bỏ đội 58 ra, hạng của champion (seed 0) so với các đội đã chơi đủ 10 ngày là: Q01 2/5, Q03 6/7, Q04 6/6, Q06 4/6, Q07 4/6, **Q08 3/6** (không phải 3–4/7), Q09 5/6, Q10 3/6.
- **`days_submitted` = 55 không có nghĩa là đã chơi lại nhiều lần.** Đội mình chơi Q03 đúng một lần mà vẫn có 55. 55 = 1 + 2 + … + 10, nên nhiều khả năng đây là tổng chỉ số các ngày đã nộp của một lần chơi; HAUI 3 có 110, có thể đã chơi 2 lần. Câu "các đội đã chơi lại (reset) nhiều lần" ở trên là sai. Điểm của Phenikaa có thể là lần chơi đầu tiên của họ.
- Practice Match #11 có 23 đội, nhưng chỉ 7 đội (tính cả đội mình) có điểm ở trên 2 câu: Phenikaa 1, Phenikaa 2, HAUI 3, IUH 1, HCMUTE 1, CTU 1 và đội mình. 13 đội chưa nộp câu nào.
