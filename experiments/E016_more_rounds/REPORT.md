# E016: 600 vòng phá rồi dựng lại, báo cáo

- **Trạng thái: rejected** (cổng thời gian: `capped_days` và `skipped_starts`). Điểm số tốt hơn champion, nhưng ứng viên không vừa ngân sách thời gian trên Modal. Champion giữ nguyên E015c. Không mở holdout; holdout seed 5001 vẫn chưa bị mở.
- Ứng viên ở commit `46224e8`, chạy trên Modal. Kết quả thô ở [results/](results/).

## Kết quả

| Phần | W / L / T | p |
|---|---|---|
| **dev A + B** | **35 / 10 / 3** | 0,0002 |
| — A nhiên liệu 160–282 / 283–406 / 407–530 | 9/2/1 · 10/1/1 · 9/3 | |
| — B 60–149 / 150–240 | 4/2 · 3/2/1 | |
| mock | 5 / 3 | 0,73 |
| practice | 6 / 2 | 0,29 |

| | E015c | E016 |
|---|---|---|
| Số phần / trần chặt, dev A · B | 0,763 · 0,846 | 0,766 · 0,848 |
| Loại theo ngày / trần, dev A · B | 0,9998 · 0,9990 | 0,9998 · 0,9985 |
| **`capped_days`** | 0 | **10** (DEV_S01) |
| **`skipped_starts` trên A, practice, mock** | 0 | **DEV_A: 11 đề, tối đa 18 ngày mỗi đề; practice Q01, Q03; mock Q01–Q04** |
| Ngày lâu nhất trên Modal | 0,70 `daySeconds` | 0,86 |

So với dự đoán:

1. W > L, số phần +0,003 tới +0,006: đúng (A +0,003, B +0,002).
2. Không tầng nhiên liệu thấp nào thua nhiều hơn thắng: đúng.
3. Loại theo ngày không giảm quá 0,001: đúng (B −0,0005).

## Kết luận

- 600 vòng giúp được một chút, khoảng +2–3 phần mỗi đề, nhưng tốn gấp khoảng 3 lần thời gian. Trên CPU của Modal (chậm khoảng 2 lần so với laptop), kế hoạch thứ 2–3 thường bị bỏ ở các đề mức A, nên thuật toán đầy đủ không chạy trên các đề kiểu chính thức.
- Các cổng thời gian xét trên Modal khắt khe hơn trên laptop. Ứng viên có thể vừa thời gian trên laptop, nhưng PROTOCOL đặt cổng trên các lượt Modal, nên E016 bị bác.
- Tìm kiếm mạnh hơn bằng cách chạy nhiều vòng hơn cho lợi ích nhỏ so với chi phí. Hướng có triển vọng hơn là một bộ tối ưu trong ngày tốt hơn trên mỗi vòng (vì ngày 1 vẫn thua Phenikaa 3 phần), không phải thêm vòng.
- Không mở lại với cùng thiết lập. Nếu mở lại, cần đặt cổng thời gian theo máy thi và nêu rõ điều đó trong PROTOCOL trước khi chạy.
