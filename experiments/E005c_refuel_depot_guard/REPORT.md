# E005c: Trạm tiếp nhiên liệu, có chốt chặn và nạp qua đêm, báo cáo

- **Trạng thái: accepted.** Đây là champion mới. Đã qua mọi cổng offline, cả holdout mới, và server cho đúng kết quả offline.
- Ứng viên: `planner --param iterations=200 --param depot=true --param rescue=true --param guard=true`, label `planner_rr200_depot_guard`, 3 seed, commit `7081c05`. Kết quả thô ở [results/](results/).

## Kết quả

| Phần | W / L / T | p | Cổng |
|---|---|---|---|
| **dev A + B** | **44 / 4 / 0** | < 0,0001 | qua |
| — A nhiên liệu 160–282 / 283–406 / 407–530 | 11/1 · 11/1 · 11/1 | | qua |
| — B 60–149 / 150–240 | 6/0 · 5/1 | | qua |
| dev S | 9 / 0 / 3 | 0,004 | (không xét) |
| mock | 7 / 1 / 0 | 0,07 | qua |
| practice (không sạch) | 7 / 1 / 0 | 0,07 | chỉ báo cáo |
| Hợp lệ; quay về dự phòng; `depot_fallback_days` | 100%; 0; 0 | | qua |
| `capped_days` | 0, sau khi đo lại 6 lần chạy bị máy khựng (PROTOCOL, mục Sửa đổi) | | qua |
| Thời gian tuần tự, practice + mock | tối đa 5,4% `daySeconds` | | qua |
| **Holdout mới A + B** (seed 3001, mở một lần) | **22 / 2 / 0** | < 0,0001 | qua |
| — HO_A 160–282 / 283–406 / 407–530 | 5/1 · 6/0 · 5/1 | | qua |
| — HO_B 60–149 / 150–240 | 3/0 · 3/0 | | qua |
| Holdout S | 5 / 1 / 6 | 0,22 | (không xét) |

Tỉ lệ so với trần chặt:

| | dev A | dev B | holdout A | holdout B | practice | mock |
|---|---|---|---|---|---|---|
| số phần, champion | 0,664 | 0,657 | 0,670 | 0,566 | 0,618 | 0,608 |
| số phần, E005c | **0,720** | **0,804** | **0,713** | **0,759** | **0,709** | **0,725** |
| loại theo ngày, champion | 0,9988 | 0,9824 | 0,9993 | 0,9375 | 0,9912 | 0,9792 |
| loại theo ngày, E005c | 0,9996 | **0,9990** | 0,9986 | **0,9960** | 0,9990 | 0,9990 |

- Chốt chặn chọn kế hoạch không trạm ở 243 trong 1605 ngày trên dev (15%).
- Ablation (chỉ báo cáo): bỏ nạp qua đêm thì dev A + B 42 W / 6 L; số phần / trần A 0,717, B 0,780. Nạp qua đêm có đóng góp riêng, nhất là ở tầng B.
- **Khoảng cách tổng quát hoá:** mức tăng số phần ở tầng A là +0,056 trên dev và +0,043 trên holdout; ở tầng B là +0,147 và +0,193. Không có dấu hiệu khớp quá mức.

So với dự đoán:

1. Dev ≥ 41 W: đúng (44). Thua ở `cumulative` ≤ 2 đề: **sai**, 3 đề (DEV_A01, A28, B10), mỗi đề thua ≤ 0,33 trên trung bình 3 seed.
2. Dev A ≥ 0,71 và B ≥ 0,77: đúng (0,720 / 0,804).
3. Loại theo ngày không thấp hơn E005b: B đúng (0,9990 so với 0,9970); A **thấp hơn rất ít** (0,9996 so với 0,9997).
4. Holdout W > L với p ≤ 0,05: đúng.

## Điểm yếu còn lại

- Holdout HO_A02 và HO_A14 thua ở loại theo ngày (−2 và −1,7 trên trung bình 3 seed), dù số phần tăng. Loại theo ngày / trần trên holdout A giảm nhẹ, từ 0,9993 xuống 0,9986.
- Chốt chặn chỉ so hai kế hoạch **từ cùng trạng thái của ngày**, mà trạng thái các ngày sau đã khác champion. Đây vẫn là điểm yếu thiển cận ở ngày ngắn (E003d, E009).

## Tập dượt trận thật offline

`play -q Q06 --set mock --fake --day-seconds 10` với ứng viên:
- cả 10 ngày `final=main`, solver chính mất 0,6–1,2 giây, còn khoảng 9 giây trước hạn;
- tổng 708 phần, khớp offline seed 0.

## Kiểm trên server

- 2026-11-01, practice Q06, có người dùng đồng ý. Lệnh: `run_lab.py submit -q Q06 -s planner --param iterations=200 --param depot=true --param rescue=true --param guard=true`. Server reset ván practice của đội rồi nhận cả 10 ngày, mỗi ngày trả `{'ok': True}`.
- Server: **distinct 15, cumulative 150, servings 708**. Offline seed 0: 15 / 150 / 708, **khớp chính xác**.
- Trên bảng practice Q06, đội mình giờ đứng thứ 3: sau Phenikaa 2 (778) và Phenikaa 1 (774), trước HAUI 3 (677).
