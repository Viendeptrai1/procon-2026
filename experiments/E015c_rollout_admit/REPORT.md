# E015c: E015b với ngân sách thời gian an toàn, báo cáo

- **Trạng thái: accepted.** E015c thay E013 làm champion (`CHAMPION` trong `run_lab.py`, label `planner_e015c_roll3_admit`).
- Ứng viên ở commit `8de7d61`; holdout ở `b0cccab`. Điểm chạy trên Modal; cổng thời gian đo trên laptop khi máy rảnh. Kết quả thô ở [results/](results/).

## Kết quả

| Phần | W / L / T | p |
|---|---|---|
| **dev A + B** | **43 / 4 / 1** | < 0,0001 |
| — A nhiên liệu 160–282 / 283–406 / 407–530 | 11/1 · 11/1 · 10/1/1 | |
| — B 60–149 / 150–240 | 6/0 · 5/1 | |
| mock | 7 / 1 | 0,07 |
| practice | 7 / 1 | 0,07 |
| **holdout A + B** | **28 / 1 / 1** | < 0,0001 |
| — A 160–282 / 283–406 / 407–530 | 6/0 · 5/0/1 · 5/1 | |
| — B 60–149 / 150–240 | 6/0 · 6/0 | |

| | Champion E013 | E015c |
|---|---|---|
| Số phần / trần chặt, dev A · B | 0,757 · 0,834 | **0,763 · 0,846** |
| Số phần / trần chặt, holdout A · B | 0,790 · 0,834 | **0,797 · 0,850** |
| Loại theo ngày / trần, dev A · B | 0,9997 · 0,9990 | 0,9998 · 0,9990 |
| Hợp lệ; `capped_days`; `depot_fallback_days` | | 100%; 0; 0 |
| `skipped_starts` | | 0 trên A, B, practice, mock; 31 ngày trên DEV_S, 12 ngày trên HO_S |
| Ngày lâu nhất trên laptop (tuần tự, practice + mock) | | 9,3 giây; **tối đa 27% `daySeconds`** (Q01, Q02 ngày 30 giây) |
| Server practice Q10 (seed 0) | | **15 / 150 / 725**, khớp offline |

- DEV_A31 được chạy lại một lần vì container Modal bị khựng (xem mục Sửa đổi của PROTOCOL). Kết luận không đổi.
- Điểm seed 0 trên laptop khớp từng đề với Modal.

So với dự đoán:

1. Tương đương E015b: đúng. Dev 43 / 4 / 1, số phần / trần A 0,763, B 0,846, giống E015b.
2. `capped_days = 0`; `skipped_starts` chỉ ở DEV_S: đúng, sau khi chạy lại DEV_A31.
3. Ngày lâu nhất ≤ 0,8 × `daySeconds`: đúng. Trên Modal tối đa 0,70; trên laptop 0,27.

## Đặt cạnh đội dẫn đầu (practice, seed 0)

| Câu | E013 | **E015c** | Phenikaa (tốt nhất) |
|---|---|---|---|
| Q01 | 620 | 624 | 633 |
| Q03 | 657 | 670 | 689 |
| Q04 | 636 | 651 | 664 |
| Q06 | 743 | 768 | 778 |
| Q07 | 841 | 862 | 865 |
| Q08 | 705 | 709 | 708 |
| Q09 | 711 | 719 | 732 |
| Q10 | 714 | **725** | 725 |

Trên server, Q10 bằng Phenikaa 2 ở cả ba tiêu chí. Q08 nhỉnh hơn đội dẫn đầu 1 phần (offline). Các câu khác vẫn thua 3–19 phần.

## Kết luận

- Lập nhiều kế hoạch mỗi ngày rồi chạy thử ngày mai dưới lưu lượng mà chính kế hoạch tạo ra là cải tiến thật, ổn định trên cả dev lẫn holdout. `admit` giữ thời gian an toàn mà không làm mất điểm ở các đề kiểu chính thức.
- Lợi ích lớn nhất ở tầng B và nhiên liệu thấp. Phần tắc đường do mình tự gây ra (10–20% số phần trong phép chẩn đoán) mới được khai thác một phần nhỏ.
- **Rủi ro còn mở:** rollout giả định trận một đội. Trong trận nhiều đội, lưu lượng được chia cho số đội ([Q4](../../context/OPEN_QUESTIONS.md#q4)). Phần chọn theo ngày mai khi đó có thể kém chính xác, nhưng kế hoạch hôm nay không bao giờ kém kế hoạch của E013 về loại udon.
- Hướng tiếp theo: định giá tắc đường theo ngưỡng của từng ô, và dùng phần thời gian còn dư (laptop mới dùng 27% `daySeconds`).
