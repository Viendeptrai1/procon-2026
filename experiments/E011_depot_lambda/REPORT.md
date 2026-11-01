# E011: Giá nhiên liệu theo trạm, báo cáo

- **Trạng thái: rejected** ở bước holdout. Tầng HO_B nhiên liệu 150–240 thua 1 W / 2 L, vi phạm điều kiện "không tầng nào thua nhiều hơn thắng". Mọi điều kiện khác đều qua với khoảng cách lớn. Champion giữ nguyên E005c.
- Ứng viên: E005c cộng `depot_lam=true`, label `planner_rr200_depot_guard_lam`, 3 seed, commit `abda27e`. Kết quả thô ở [results/](results/).

## Kết quả

| Phần | W / L / T | p | Cổng |
|---|---|---|---|
| **dev A + B** | **44 / 4 / 0** | < 0,0001 | qua |
| — A nhiên liệu 160–282 / 283–406 / 407–530 | 12/0 · 11/1 · 10/2 | | qua |
| — B 60–149 / 150–240 | 5/1 · 6/0 | | qua |
| dev S | 7 / 2 / 3 | 0,18 | (không xét) |
| mock | 7 / 1 / 0 | 0,07 | qua |
| practice (không sạch) | 8 / 0 / 0 | 0,008 | chỉ báo cáo |
| Hợp lệ; `capped_days`; `depot_fallback_days` | 100%; 0; 0 | | qua |
| Thời gian tuần tự, practice + mock | tối đa 4,9% `daySeconds` | | qua |
| **Holdout A + B** (seed 3001, lần mở thứ hai của bộ này; lần đầu là E005c) | **22 / 2 / 0** | < 0,0001 | qua |
| — HO_A 160–282 / 283–406 / 407–530 | 6/0 · 6/0 · 6/0 | | qua |
| — HO_B 60–149 | 3 / 0 | | qua |
| — **HO_B 150–240** | **1 / 2** | | **trượt** |
| Holdout S | 5 / 1 / 6 | 0,22 | (không xét) |

Tỉ lệ so với trần chặt:

| | dev A | dev B | holdout A | holdout B | practice | mock |
|---|---|---|---|---|---|---|
| số phần, E005c | 0,719 | 0,804 | 0,713 | 0,759 | 0,709 | 0,725 |
| số phần, E011 | **0,740** | **0,824** | **0,738** | **0,775** | **0,731** | **0,741** |
| loại theo ngày, E005c | 0,9996 | 0,9990 | 0,9986 | 0,9960 | 0,9990 | 0,9990 |
| loại theo ngày, E011 | 0,9994 | 0,9998 | 0,9994 | 0,9965 | 0,9994 | 0,9990 |

- Hai trận thua trên holdout là HO_B02 (112 → 111,67) và HO_B04 (111,67 → 111,33). Ở mỗi đề, đúng 1 trong 3 seed mất 1 lượt loại theo ngày; số phần đều tăng (+8, +13). Trên dev, cùng tầng này thắng 6/0.
- Chốt chặn chọn kế hoạch không trạm ở 96 ngày trên dev (E005c: 243). Với λ' mới, kế hoạch có trạm thắng thường xuyên hơn.

So với dự đoán:

1. Dev A ≥ 0,735: đúng (0,740). Dev B ≥ 0,81: đúng (0,824).
2. Loại theo ngày không giảm quá 0,001: đúng (A −0,0002, B +0,0008).
3. Thắng chủ yếu nhờ `servings` (42/48), thắng ở cả ba khoảng nhiên liệu của tầng A: đúng.

## Nhận xét về cổng theo tầng

- Mỗi tầng HO_B chỉ có 3 đề. Ở mức độ đó, một seed mất 1 lượt loại theo ngày là đủ để thua cả đề.
- Ngay trên holdout này, E005c ở tầng HO_B 150–240 thắng champion cũ 3/0, còn E011 thua E005c 1/2. Cổng theo tầng với n = 3 có khả năng cao bác bỏ một ứng viên tốt hơn.
- Đây là nhận xét cho các thí nghiệm sau, **không** dùng để đảo kết quả E011. Đề xuất ở mục Kết luận.

## Kết luận

1. Giá nhiên liệu theo trạm tăng số phần đều trên mọi bộ đề (+0,016 tới +0,025 số phần / trần), không làm hại loại theo ngày tính trung bình. Nhưng nó trượt cổng theo tầng đã khoá, nên không được thăng hạng.
2. Theo quy trình, không mở lại holdout này cho cùng ý tưởng. Nếu muốn kiểm lại E011 mà không đổi gì, cần một holdout mới, có đủ số đề tầng B để cổng theo tầng có ý nghĩa. Vì đây là lần thử thứ hai cho cùng ứng viên, ngưỡng p phải chặt hơn (Bonferroni cho 2 lần: p ≤ 0,025). Việc này cần một PROTOCOL riêng.
