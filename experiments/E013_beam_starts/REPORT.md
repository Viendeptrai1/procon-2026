# E013: Beam search làm lời giải khởi đầu, báo cáo

- **Trạng thái: accepted.** Đây là champion mới. Đã qua mọi cổng offline, và server cho đúng kết quả offline.
- Ứng viên: champion E011b cộng `beam=200`, label `planner_rr200_depot_guard_lam_beam`, 3 seed, commit `cec35b1`. Kết quả thô ở [results/](results/).

## Kết quả

| Phần | W / L / T | p | Cổng |
|---|---|---|---|
| **dev A + B** | **42 / 5 / 1** | < 0,0001 | qua |
| — A nhiên liệu 160–282 / 283–406 / 407–530 | 11/1 · 10/2 · 12/0 | | qua |
| — B 60–149 / 150–240 | 4/1/1 · 5/1 | | qua |
| dev S | 5 / 2 / 5 | 0,45 | (không xét) |
| mock | 6 / 2 / 0 | 0,29 | qua |
| practice (không sạch) | 7 / 1 / 0 | 0,07 | chỉ báo cáo |
| Hợp lệ; `capped_days`; `depot_fallback_days` | 100%; 0; 0 | | qua |
| Thời gian tuần tự, practice + mock | tối đa 13,3% `daySeconds` (champion: 4,9%) | | qua |
| **Holdout A + B** (seed 4001, lần mở thứ hai của bộ này; lần đầu là E011b) | **29 / 1 / 0** | < 0,0001 | qua |
| — HO_A 160–282 / 283–406 / 407–530 | 6/0 · 6/0 · 6/0 | | qua |
| — HO_B 60–149 / 150–240 | 5/1 · 6/0 | | qua |
| Holdout S | 7 / 1 / 4 | 0,07 | (không xét) |

Tỉ lệ so với trần chặt:

| | dev A | dev B | holdout A | holdout B | practice | mock |
|---|---|---|---|---|---|---|
| số phần, E011b | 0,740 | 0,824 | 0,776 | 0,822 | 0,731 | 0,741 |
| số phần, E013 | **0,757** | **0,834** | **0,790** | **0,834** | **0,745** | **0,752** |
| loại theo ngày, E011b | 0,9994 | 0,9998 | 0,9994 | 1,0000 | 0,9994 | 0,9990 |
| loại theo ngày, E013 | 0,9997 | 0,9990 | 0,9997 | 1,0000 | 0,9998 | 0,9994 |

So với dự đoán:

1. W > L và số phần / trần tăng ≥ +0,01 ở cả A và B: đúng (A +0,017, B +0,010).
2. Loại theo ngày không giảm quá 0,001: đúng (B −0,0008; A tăng).
3. Thắng chủ yếu nhờ `servings` (40/47): đúng. Thua tập trung ở nhiên liệu thấp: **sai**. Năm trận thua trên dev rải đều; ba trận thua ở loại theo ngày chỉ −0,33 tới −1.

## Kết luận

- Beam search sửa được điểm yếu đã chẩn đoán: chèn rẻ nhất tham lam kẹt ở cực trị địa phương khi các xe nên chồng lên cùng cụm spot.
- Mức tăng đều trên mọi bộ đề và mọi tầng; holdout thậm chí tăng nhiều hơn dev.
- Chi phí là thời gian: ngày lâu nhất khi chạy tuần tự tăng từ 4,9% lên 13,3% `daySeconds`, vẫn còn rất xa hạn nộp.

## Kiểm trên server

- 2026-11-02, practice Q09, có người dùng đồng ý. Lệnh: `submit -q Q09 -s planner` với đủ tham số champion cộng `beam=200`.
- Server: **15 / 150 / 711**. Offline seed 0: 15 / 150 / 711, **khớp chính xác**.
- Trên bảng practice Q09, đội mình đứng **hạng 3** (711), sau Phenikaa 1 (732) và Phenikaa 2 (727), trước HAUI 3 (608).
