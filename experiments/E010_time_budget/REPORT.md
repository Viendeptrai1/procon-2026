# E010: Dùng thời gian của mỗi ngày, báo cáo

- **Trạng thái: rejected** theo cổng đã khoá trước. Champion giữ nguyên `planner_rr200`.
- Ứng viên: `planner --param iterations=2000 --param time_fraction=1.0`, 3 seed, chạy song song 6 tiến trình ở commit `744cf8d`. Champion: kết quả `planner_rr200` của E008 (commit `60662b4`, planner không đổi hành vi từ đó). Kết quả thô ở [results/](results/).

## Kết quả

| Phần | W / L / T | p | Cổng |
|---|---|---|---|
| **dev A + B** | **33 / 15 / 0** | 0,013 | qua |
| — A nhiên liệu 160–282 | **5 / 7** | | **trượt** (tầng thua nhiều hơn thắng) |
| — A 283–406 / 407–530 | 10/2 · 10/2 | | qua |
| — B 60–149 / 150–240 | 4/2 · 4/2 | | qua |
| dev S | 5 / 4 / 3 | 1,0 | (không xét) |
| practice | 5 / 3 | 0,73 | qua |
| mock | 4 / 4 | 1,0 | qua |
| Hợp lệ, quay về dự phòng | 100%, 0 ngày | | qua |
| Chạm chốt thời gian | **83 ngày**, đều ở 7 đề stress (DEV_S, tới 51 chuỗi) khi chạy song song | | **trượt** |

Hai điều kiện bị vi phạm, nên ứng viên bị bác bỏ. Không chạy đo thời gian tuần tự, vì kết quả đã được quyết định.

Số phần / trần chặt:

| | A | A 160–282 | A 283–406 | A 407–530 | B | B 60–149 | B 150–240 |
|---|---|---|---|---|---|---|---|
| champion (200 vòng) | 0,664 | 0,611 | 0,673 | 0,708 | 0,657 | 0,537 | 0,776 |
| ứng viên (2000 vòng) | 0,672 | 0,611 | 0,691 | 0,714 | 0,668 | 0,553 | 0,783 |

So với dự đoán: (1) dev A ≥ 0,675: **sai**, chỉ đạt 0,672. (2) dev B trong khoảng ±0,015: đúng (+0,011). (3) Phần lớn thắng thua do `servings` quyết định: đúng (35/48). (4) Loại theo ngày không giảm ở ≥ 90% đề: đúng trên dev; trên đề chính thức thì 6/16 trận thua do loại theo ngày.

## Cơ chế: tìm kiếm lâu hơn khai thác mạnh hơn sự thiển cận về nhiên liệu

Hai trận thua nặng nhất đều ở A nhiên liệu thấp (seed 0):

| Đề | Số vòng | Số phần từng ngày | Nhiên liệu cuối ngày / bình |
|---|---|---|---|
| DEV_A05 (fuel 271) | 200 | 130 93 73 90 77 87 81 **114 100** 48 = 893 | … 0,58 0,67 0,92 0,69 0,69 0,81 |
| | 2000 | 130 93 73 90 80 83 63 **69 40** 38 = 759 | … 0,51 0,47 0,43 **0,28** 0,50 0,54 |
| DEV_A06 (fuel 232) | 200 | 100 110 95 101 43 80 93 77 **89 89** = 877 | … 0,59 0,72 0,57 0,96 0,72 |
| | 2000 | 100 110 95 101 43 80 82 78 **59 55** = 803 | … 0,51 0,54 **0,37** 0,52 0,65 |

- Các ngày đầu giống hệt nhau. Rồi đến một ngày, tìm kiếm lâu hơn tìm được lộ trình thêm vài phần (DEV_A05 ngày 5: +3), nhưng **tốn nhiều nhiên liệu hơn**.
- Mục tiêu của mỗi ngày là (chuỗi mới, loại hôm nay, số phần hôm nay, −chi phí). Nhiên liệu chỉ xuất hiện ở chi phí, tức hạng cuối. Vì vậy ứng viên đổi nhiên liệu lấy phần mà không thấy cái giá.
- Một xe tiếp nhiên liệu chỉ nạp đầy được khoảng một xe tuần tra mỗi ngày, nên phần thiếu hụt dồn lại. Các ngày cuối sụp đổ: DEV_A05 mất 45–60 phần mỗi ngày.
- Đây là cùng một điểm yếu đã thấy ở E003d (B nhiên liệu thấp, nhiên liệu cuối ngày giảm 0,590 → 0,537) và ở Q18 khi tập dượt. Tìm kiếm càng mạnh, lỗi của mục tiêu càng bị khai thác.

## Kết luận

1. Nhiều vòng hơn giúp ở nơi nhiên liệu không ràng buộc (A 283–530: 20 W / 4 L). Nơi nhiên liệu ràng buộc thì nó gây hại.
2. **Điểm nghẽn là mục tiêu, không phải ngân sách tìm kiếm.** Mục tiêu theo ngày không định giá nhiên liệu cuối ngày. Ý tưởng tiếp theo (E011): đưa giá trị nhiên liệu cuối ngày vào mục tiêu, dựa trên dữ liệu bản đồ (nhu cầu nhiên liệu của các ngày còn lại so với lượng xe tiếp nhiên liệu cấp được). Nếu E011 được chấp nhận, mới thử lại ngân sách lớn.
3. Trong trận thật, champion vẫn chạy 200 vòng. Thời gian thừa không được dùng, nhưng hiện chưa có cách dùng nó để tăng điểm một cách an toàn.
