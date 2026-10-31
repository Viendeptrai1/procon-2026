# E003d: Cải thiện lộ trình bằng phá rồi dựng lại, báo cáo

- **Trạng thái: accepted**, kèm một điểm yếu đã biết (ngày ngắn, xem Phân tích). Champion mới: `planner --param iterations=200` (label `planner_rr200`).
- **Commit đo:** `9cd912b` (sạch) cho mọi bộ, kể cả holdout. Fingerprint: practice `a8ca2020c80d9330`, mock `687e21d900f38b56`, dev `2d82b50941c62751`, holdout mới `9c15f0df70839fee` (lần mở đầu tiên).
- Ứng viên chạy 3 seed (0, 1, 2); `compare` so trung bình 3 seed của mỗi đề.
- Script: [mechanism.py](mechanism.py), [budget_curve.py](budget_curve.py), [short_days.py](short_days.py), [fresh_gap.py](fresh_gap.py). Kết quả thô: [results/](results/).

## Kết quả

| Phần | W / L / T | p |
|---|---|---|
| **dev A + B** | **47 / 1 / 0** | < 0,0001 |
| — A nhiên liệu 160–282 / 283–406 / 407–530 | 12/0 · 12/0 · 12/0 | |
| — B nhiên liệu 60–149 / 150–240 | 5/1 · 6/0 | |
| dev S | 9 / 0 / 3 | 0,004 |
| practice | 5 / 3 | 0,73 |
| mock | 5 / 3 | 0,73 |
| **holdout A + B** | **21 / 3 / 0** | 0,0003 |
| — A 160–282 / 283–406 / 407–530 | 6/0 · 6/0 · 4/2 | |
| — B 60–149 / 150–240 | 2/1 · 3/0 | |
| holdout S | 4 / 1 / 7 | 0,38 |

Hợp lệ 100% ở mọi seed. Không ngày nào phải quay về kế hoạch dự phòng, và không ngày nào chạm chốt thời gian. Thời gian một ngày tối đa khi chạy song song 8 tiến trình: 0,11 × `daySeconds` trên practice/mock; 0,40 trên dev, rơi vào một đề stress có 51 chuỗi (DEV_S01). Kết quả vẫn dưới cổng 0,5, nhưng vượt dự đoán 0,10.

**Xác nhận trên server** (bước 6): `submit -q Q08 -s planner --param iterations=200 --param seed=0` cho `15 / 150 / 681`, đúng bằng offline. Champion cũ đạt 619 phần. Tổng thời gian phản hồi thực tế là 5,8 giây cho 10 ngày.

## Khoảng cách tổng quát hoá

Số phần / trần chặt (loại theo ngày / trần chặt):

| Bộ | Champion | Ứng viên | Mức tăng |
|---|---|---|---|
| dev A | 0.601 (0.996) | 0.664 (0.999) | +0.063 |
| dev B | 0.628 (0.969) | 0.657 (0.982) | +0.028 |
| holdout A | 0.610 (0.997) | 0.674 (0.999) | +0.063 |
| holdout B | 0.664 (0.996) | 0.712 (0.988) | +0.048 |
| fresh A (seed 0) | 0.595 | 0.653 | +0.058 (thắng 16/18) |
| fresh B (seed 0) | 0.696 | 0.742 | +0.046 (thắng 4/6) |
| practice | 0.567 (0.995) | 0.618 (0.991) | +0.052 |
| mock | 0.576 (0.975) | 0.608 (0.979) | +0.032 |

Số phần tăng nhất quán. Riêng **loại theo ngày trên đề chính thức không tăng**, và tỉ lệ thắng thấp hơn: 12 bản đồ chính thức khác nhau cho 9 W / 3 L, so với 47 / 1 trên dev. Đây là cờ vàng theo [quy tắc chống overfit](../../context/solution_process.md); nguyên nhân được phân tích bên dưới.

## Cơ chế (seed 0)

| Tầng | Số phần mỗi xe-ngày | Chờ với bình rỗng | Nhiên liệu cuối ngày / bình |
|---|---|---|---|
| A 160–282 | 13.5 → **15.9** | 0.008 → 0.003 | 0.589 → 0.643 |
| A 283–406 | 15.7 → **17.0** | 0.003 → 0.000 | 0.750 → 0.765 |
| A 407–530 | 16.1 → **17.4** | 0 → 0 | 0.827 → 0.838 |
| B 60–149 | 9.3 → **9.0** | 0.035 → 0.032 | 0.590 → **0.537** |
| B 150–240 | 12.7 → **13.7** | 0.009 → 0.000 | 0.763 → 0.779 |

**Đường cong ngân sách** (số phần / trần chặt, seed 0; thời gian một ngày tối đa khi chạy song song):

| Mức | 0 vòng | 50 | 200 | 800 |
|---|---|---|---|---|
| A | 0.601 (≤1,2 s) | 0.648 (≤1,8 s) | 0.666 (≤4,1 s) | 0.676 (≤11,2 s) |
| B | 0.628 (≤0,2 s) | **0.666** (≤0,3 s) | 0.647 (≤0,7 s) | 0.660 (≤2,4 s) |

**Các ngày bị mất loại** ([short_days.py](short_days.py), 558 ngày gồm dev A + B, practice và mock mới, seed 0):
- ứng viên mất loại ở 7 ngày, được thêm ở 28 ngày;
- **86% số ngày bị mất nằm trong 30% ngày ngắn nhất của trận** (nếu ngẫu nhiên thì 30%); các ngày được thêm cũng nghiêng về ngày ngắn (57%).

## So với dự đoán

| # | Dự đoán | Kết quả |
|---|---|---|
| 1 | dev A số phần / trần chặt ≥ 0,65 | Đúng: 0,664 |
| 2 | Loại theo ngày không giảm ở ≥ 95% đề A + B | Đúng trên dev (chỉ 1 đề thua); trên đề chính thức thì 3/12 bản đồ thua về loại |
| 3 | Tầng nhiên liệu thấp tăng ít, có thể không tăng | **Một nửa:** đúng ở B thấp (số phần mỗi xe-ngày giảm, nhiên liệu cuối ngày giảm, đường cong ngân sách không tăng đều); sai ở A thấp (tăng mạnh nhất) |
| 4 | Thời gian một ngày ≤ 10% `daySeconds` | **Sai** trên dev: tối đa 0,40, trên đề stress 51 chuỗi khi chạy song song. Đúng trên practice/mock (0,11) |
| 5 | Hợp lệ 100%, không quay về dự phòng, không chạm chốt thời gian | Đúng |

## Phân tích

1. **Phá rồi dựng lại cải thiện số phần đều và đáng kể** (+0,03 tới +0,06 trên mọi nhóm), đồng thời sửa phần lớn các lần bỏ lỡ chuỗi của E003b (dev: 7 trận thua loại theo ngày còn 1).
2. **Điểm yếu: thiển cận theo ngày.** Mục tiêu chỉ tính ngày hiện tại, nên:
   - **Vị trí cuối ngày:** lộ trình tối đa số phần hôm nay có thể kết thúc ở nơi bất lợi. Khi hôm sau là ngày ngắn, xe không kịp phủ đủ chuỗi. Ví dụ Q03 (20 chuỗi, 13 chuỗi chỉ có 1 spot) mất loại đúng vào hai ngày ngắn nhất (72 và 88 bước).
   - **Nhiên liệu ở mức B tầng thấp:** nhiên liệu cuối ngày giảm, và thêm vòng lặp không làm điểm tăng đều.
   - Vì loại theo ngày xếp trên số phần, một ngày mất 7–8 loại có thể làm thua cả đề.
3. Mọi ngày đều biết `daySteps` từ đầu trận, nên có thể sửa điểm yếu này bằng cách tính tới ngày hôm sau khi chọn lộ trình và nơi kết thúc.

## Quyết định

- **Thăng hạng `planner_rr200`** theo cổng đã khoá: thắng áp đảo trên dev và holdout, số phần tăng trên mọi nhóm đề, server khớp.
- **Ưu tiên kế tiếp — E008:** lộ trình có nhìn trước ngày mai (mục tiêu tính vị trí và nhiên liệu cuối ngày theo độ dài và nhu cầu của ngày hôm sau). Gộp ý tưởng E002 (đậu xe cuối ngày trên spot các chuỗi khác nhau) vào đây, vì cả hai cùng quyết định "kết thúc ngày ở đâu".
- Ngân sách khi thi thật (số vòng / thời gian) sẽ được chọn trong một thí nghiệm riêng, từ đường cong ở trên và E008. Mức B cho thấy cứ tăng số vòng chưa chắc tốt hơn, cho tới khi xử lý được tính thiển cận.
