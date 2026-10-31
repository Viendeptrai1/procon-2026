# E005: Trạm tiếp nhiên liệu giữa ngày, báo cáo

- **Trạng thái: rejected** theo cổng đã khoá trước. Lý do duy nhất là **chạm chốt thời gian**: `capped_days` = 3 trên dev. Mọi điều kiện điểm số đều qua với khoảng cách lớn. Thuật toán được giữ nguyên và chạy lại, với code nhanh hơn, ở [E005b](../E005b_refuel_depot_fast/PROTOCOL.md).
- Ứng viên: `planner --param iterations=200 --param depot=true`, 3 seed, chạy song song 6 tiến trình ở commit `412ab9f`. Champion: `planner_rr200` của E010. Kết quả thô ở [results/](results/).

## Kết quả

| Phần | W / L / T | p | Cổng |
|---|---|---|---|
| **dev A + B** | **41 / 7 / 0** | < 0,0001 | qua |
| — A nhiên liệu 160–282 / 283–406 / 407–530 | 11/1 · 10/2 · 10/2 | | qua |
| — B 60–149 / 150–240 | 6/0 · 4/2 | | qua |
| dev S | 6 / 1 / 5 | 0,13 | (không xét) |
| mock | 6 / 1 / 1 | 0,13 | qua (W ≥ L) |
| practice (không sạch, xem PROTOCOL §2) | 7 / 0 / 1 | 0,016 | chỉ báo cáo |
| Hợp lệ; quay về dự phòng; `depot_fallback_days` | 100%; 0; 0 / 2067 ngày | | qua |
| Thời gian tuần tự, practice + mock | tối đa 5,2 giây, tức 17% `daySeconds` | | qua |
| **Chạm chốt thời gian** | **3 ngày**, đều ở DEV_S01 (51 chuỗi), mỗi seed một ngày | | **trượt** |

- **Chạm chốt.** Chốt là 0,4 × 30 = 12,0 giây. Ứng viên mất 12,04–12,07 giây ở ngày lâu nhất; champion trên cùng đề mất 11,4–11,9 giây.
  - Lúc chạy song song, máy cũng đang chạy game. Chạy lại riêng DEV_S01 khi máy rảnh **vẫn chạm chốt** (2–3 ngày mỗi seed), nên nguyên nhân là code chậm, không phải máy bận.
  - Profile cho thấy `DepotRoutes.best_insertion` chiếm 85% thời gian: 42 triệu lần gọi `leg()`.

Tỉ lệ so với trần chặt (trung bình mọi đề và seed):

| | dev A | dev B | dev S | practice | mock |
|---|---|---|---|---|---|
| số phần, champion | 0,664 | 0,657 | 0,777 | 0,618 | 0,608 |
| số phần, ứng viên | **0,716** | **0,788** | 0,815 | 0,701 | 0,707 |
| loại theo ngày, champion | 0,9988 | 0,9824 | 0,9905 | 0,9912 | 0,9792 |
| loại theo ngày, ứng viên | 0,9997 | 0,9970 | 0,9997 | 0,9990 | 0,9956 |

So với dự đoán:

1. Dev A ≥ 0,72: **gần đúng nhưng chưa đạt**, 0,716.
2. Dev B ≥ 0,70: đúng, 0,788.
3. Loại theo ngày không giảm ở ≥ 90% đề A + B: đúng (4/48 giảm, mỗi đề ≤ 0,7 trên trung bình 3 seed). Tăng mạnh ở đề nhiên liệu thấp: DEV_A20 194 → 200, DEV_B07 98 → 111,7, mock Q03 187,7 → 199,3, Q18 101 → 109,3.
4. Mock thắng ≥ 6/8: đúng, 6/1/1.
5. Thời gian không quá 2 lần champion: đúng, ngày lâu nhất 5,2 giây so với 3,5 giây.

## Cơ chế

- Mức tăng lớn nhất nằm ở nơi champion bị kẹt nhiên liệu: DEV_A24 695 → 944, DEV_A20 332 → 556, DEV_B01 163 → 287, mock Q18 129 → 215.
- Ở tầng nhiên liệu cao (407–530), tăng ít hơn nhưng vẫn 10/2.
- Ngày 1 không đổi (Q06 vẫn 53). Phần thiếu so với đội dẫn đầu ở ngày 1 nằm ở λ, là việc của E011.

## Kết luận

1. Trạm tiếp nhiên liệu là thay đổi lớn nhất từ trước tới nay: số phần / trần ở dev B tăng từ 0,657 lên 0,788.
2. Bị bác bỏ chỉ vì chậm trên đề stress lớn nhất. Đã tăng tốc `best_insertion` mà không đổi kết quả: 10/10 lần chạy giống hệt, DEV_S01 giảm từ 12+ xuống 7,5 giây mỗi ngày. Chạy lại ở E005b.
