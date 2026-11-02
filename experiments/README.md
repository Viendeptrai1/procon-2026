# Experiments

Hồ sơ của mọi thí nghiệm về solver. Quy trình nằm ở [context/solution_process.md](../context/solution_process.md).

Mỗi thí nghiệm là một thư mục `ENNN_<slug>/`, chép từ [`_template/`](_template/), gồm:
- `PROTOCOL.md`: viết và commit **trước khi chạy**;
- `REPORT.md`: viết sau khi có kết quả;
- `results/*.json`: kết quả do `bench --out` sinh ra.

Mọi lần mở holdout đều được ghi tự động vào [HOLDOUT_LOG.md](HOLDOUT_LOG.md).

## Champion hiện tại

| Solver | Tham số | Thăng hạng ở | Đề thật (loại / loại theo ngày so với trần) | Dev (loại theo ngày / trần) | Holdout (loại theo ngày / trần) |
|---|---|---|---|---|---|
| `planner` (RoutePlanner) | `iterations=200, depot=true, rescue=true, guard=true, depot_lam=true, beam=200` (label `planner_rr200_depot_guard_lam_beam`) | [E013](E013_beam_starts/REPORT.md) | practice 1.000 / 1.000 · mock 1.000 / 0.999; số phần / trần chặt 0.745 · 0.752 | A 1.000 · B 0.999; số phần 0.757 · 0.834 | (holdout seed 4001) A 1.000 · B 1.000; số phần 0.790 · 0.834 |
| ~~`planner`~~ | `iterations=200, depot=true, rescue=true, guard=true, depot_lam=true` (label `planner_rr200_depot_guard_lam`) | [E011b](E011b_depot_lambda_retest/REPORT.md), bị thay ở E013 | practice 1.000 / 0.999 · mock 1.000 / 0.999; số phần / trần chặt 0.731 · 0.741 | A 0.999 · B 1.000; số phần 0.740 · 0.824 | (holdout seed 4001) A 0.999 · B 1.000; số phần 0.776 · 0.822 |
| ~~`planner`~~ | `iterations=200, depot=true, rescue=true, guard=true` (label `planner_rr200_depot_guard`) | [E005c](E005c_refuel_depot_guard/REPORT.md), bị thay ở E011b | practice 1.000 / 0.999 · mock 1.000 / 0.999; số phần / trần chặt 0.709 · 0.725 | A 1.000 · B 0.999; số phần 0.720 · 0.804 | (holdout seed 3001) A 0.999 · B 0.996; số phần 0.713 · 0.759 |
| ~~`planner`~~ | `iterations=200` (label `planner_rr200`) | [E003d](E003d_ruin_recreate/REPORT.md), bị thay ở E005c | practice 1.000 / 0.991 · mock 1.000 / 0.979; số phần / trần chặt 0.618 · 0.608 | A 0.999 · B 0.982; số phần 0.664 · 0.657 | (holdout mới) A 0.999 · B 0.988; số phần 0.674 · 0.712 |
| ~~`planner`~~ | `iterations=0` | [E003b](E003b_route_insertion/REPORT.md), bị thay ở E003d | practice 1.000 / 0.995 · mock 1.000 / 0.975; số phần / trần chặt 0.567 · 0.576 | A 0.996 · B 0.969; số phần 0.601 · 0.628 | A 0.987 · B 1.000; số phần 0.627 · 0.758 |
| ~~`greedy`~~ | `refuel_policy="need"`, `path_metric="steps_fuel"` (label `greedy_sf`) | [E003c](E003c_fuel_aware_paths/REPORT.md), bị thay ở E003b | practice 1.000 / 0.964 · mock 1.000 / 0.942; số phần / trần chặt 0.443 · 0.450 | A 0.990 · B 0.940; số phần 0.515 · 0.497 | A 0.973 · B 0.999; số phần 0.514 · 0.665 |
| ~~`greedy`~~ | `refuel_policy="need"` (label `greedy_need`) | [E001](E001_refuel_need/REPORT.md), bị thay ở E003c | practice 1.000 / 0.950 · mock 1.000 / 0.908 | A 0.983 · B 0.922 | A 0.968 · B 0.996 |
| ~~`greedy`~~ | mặc định (`threshold`) | [E000](E000_baseline/REPORT.md) (mốc ban đầu), bị thay ở E001 | practice 1.000 / 0.669 · mock 1.000 / 0.683 | A 0.505 · B 0.922 · S 0.834 | A 0.561 · B 0.996 · S 0.950 |

## Nhật ký

| ID | Ngày | Giả thuyết | Trạng thái | Kết quả |
|---|---|---|---|---|
| [E000](E000_baseline/) | 2026-10-30, đo lại 31/10 trên bộ đề v3 | Hiệu chuẩn: đo `wait` và `greedy` trên mọi bộ đề để lập mốc | done | `greedy` gom đủ 100% số loại udon; loại theo ngày đạt khoảng 0,95 trần khi fuel < 250, nhưng chỉ 0,33–0,48 khi fuel ≥ 250, vì greedy bỏ xe tiếp nhiên liệu; mức B (fuel ≤ 240) đạt 0,92–1,00 |
| [E001](E001_refuel_need/) | 2026-10-31 | Chọn loại xe theo nhu cầu nhiên liệu cả trận, thay cho ngưỡng cứng `fuel < 250`. Trên mọi đề hiện có, điều này tương đương "luôn có một xe tiếp nhiên liệu" | **accepted** | Dev A+B 29 W / 0 L (p < 0,0001), holdout 12 W / 0 L; dev A tăng từ 0,505 lên 0,983; 5 ngày cuối tăng từ 0,05 lên 0,99; server Q07 khớp offline (15/150/607) |
| E002 | — | Gộp vào E008 | merged | — |
| [E003a](E003a_step_paths/) | 2026-10-31 | Tìm đường theo số bước thật (Dijkstra) thay vì số ô (BFS) trong greedy | **rejected** | Dev A+B 26 W / 22 L (p = 0,67). Thắng 11/1 ở nhiên liệu cao, thua 3/9 ở A nhiên liệu thấp và đa số ở B: đường bộ tốn 2 nhiên liệu mỗi bước nên xe cạn bình nhiều hơn (thời gian chờ từ 0,21 lên 0,30), tắc đường tăng khoảng 1,6 lần |
| [E003c](E003c_fuel_aware_paths/) | 2026-10-31 | Chi phí đường đi `bước + λ·nhiên liệu`, λ = số bước của ngày × số xe tuần tra / bình chứa (không tham số tự do) | **accepted** | Dev A+B 41 W / 7 L (p < 0,0001), mọi tầng thắng; holdout 20 W / 4 L (p = 0,0015); số phần / trần chặt tăng +0,03 tới +0,06 trên mọi nhóm đề; thời gian chờ với bình rỗng giảm ở tầng thấp; server Q03 khớp offline (20/177/277) |
| [E003b](E003b_route_insertion/) | 2026-10-31 | Solver mới `planner`: xếp lộ trình cả ngày cho cả đội bằng chèn rẻ nhất (chuỗi mới trong trận, rồi chuỗi mới trong ngày, rồi số phần), vừa số bước và nhiên liệu hiện có | **accepted** | Dev A+B 41 W / 7 L, holdout 23 W / 1 L, practice 8/0, mock 8/0; số phần / trần chặt +0,09 tới +0,14 trên mọi nhóm, lớn nhất trên đề chính thức; thời gian chờ với bình rỗng gần như về 0; server Q10 khớp offline (15/150/621) |
| [E003d](E003d_ruin_recreate/) | 2026-10-31 | Phá rồi dựng lại trên lộ trình `planner` (gỡ ngẫu nhiên / theo cụm / cả lộ trình một xe, dựng lại bằng chèn rẻ nhất, giữ nếu không tệ hơn), 200 vòng mỗi ngày | **accepted** | Dev A+B 47 W / 1 L, holdout mới 21 W / 3 L; số phần / trần chặt +0,03 tới +0,06 trên mọi nhóm; server Q08 khớp offline (15/150/681). Điểm yếu: thiển cận theo ngày, mất loại ở ngày ngắn (Q03 −8, HO_B05 −7); 12 bản đồ chính thức 9 W / 3 L |
| [E008](E008_lookahead/) | 2026-10-31 | So sánh lời giải bằng số chuỗi hôm nay + ước lượng ngày mai (chèn rẻ nhất từ nơi kết thúc, với `daySteps` thật của ngày mai) | **rejected** | Dev A+B 15 W / 12 L (p = 0,70; bỏ các đề bị cắt thời gian: 11/10). Sửa được Q03 (+6 loại) nhưng ước lượng không có tìm kiếm quá nhiễu, kéo tìm kiếm sai hướng ở nơi khác (Q04 −46 phần); thời gian ×2–3,5 |
| [E010](E010_time_budget/) | 2026-10-31 | Dùng thời gian của mỗi ngày: 2000 vòng phá rồi dựng lại thay vì 200 | **rejected** | Dev A+B 33 W / 15 L (p = 0,013) nhưng A nhiên liệu thấp 5 W / 7 L, và chạm chốt thời gian ở 7 đề stress. Tìm kiếm lâu hơn đổi nhiên liệu lấy phần hôm nay, rồi các ngày cuối sụp đổ (DEV_A05 −134 phần). Điểm nghẽn là mục tiêu không định giá nhiên liệu (E011) |
| [E011](E011_depot_lambda/) | 2026-11-01 | Trong kế hoạch có trạm, giá nhiên liệu λ' = chi phí một lần vòng về trạm trung tâm / dung tích bình (khoảng 0,25), thay cho một ngày của cả đội / dung tích bình (khoảng 2–3). Kế hoạch không trạm của chốt chặn giữ λ cũ | **rejected** (tầng holdout) | Dev A+B 44 W / 4 L, mọi tầng thắng; holdout 22 W / 2 L (p < 0,0001), nhưng HO_B 150–240 thua 1/2 (mỗi đề 1 seed mất 1 loại theo ngày). Số phần / trần chặt dev A 0,719 → 0,740, B 0,804 → 0,824, holdout A 0,713 → 0,738. Cổng theo tầng với 3 đề rất nhiễu (xem REPORT) |
| [E011b](E011b_depot_lambda_retest/) | 2026-11-01 | Kiểm lại E011 (không đổi code) trên holdout mới có 6 đề mỗi tầng B; ngưỡng p ≤ 0,025 (lần thử thứ hai, Bonferroni); trượt là bác bỏ hẳn | **accepted** | Holdout A+B 28 W / 2 L (p < 0,0001), mọi tầng W ≥ L; số phần / trần HO_A 0,751 → 0,776, HO_B 0,806 → 0,822; loại theo ngày HO_B 0,9990 → 1,0000; server Q03 khớp offline (20/200/673) |
| [E013](E013_beam_starts/) | 2026-11-02 | Beam search theo từng xe làm thêm hai lời giải khởi đầu cho kế hoạch có trạm (ưu tiên chuỗi / ưu tiên số phần), 200 vòng phá rồi dựng lại chia đều. Chẩn đoán: ở Q03 ngày 1, planner kẹt ở 61–64, beam một xe đạt 70, Phenikaa 69 | **accepted** | Dev A+B 42 W / 5 L / 1 T, mọi tầng thắng; holdout 29 W / 1 L; số phần / trần dev A 0,740 → 0,757, B 0,824 → 0,834, holdout A 0,776 → 0,790; thời gian tuần tự tối đa 13% `daySeconds`; server Q09 khớp offline (15/150/711) |
| [E014](E014_pick_refuel/) | 2026-11-02 | Chọn xe làm xe tiếp nhiên liệu bằng cách lập kế hoạch ngày 1 (planner rẻ) cho từng lựa chọn, thay cho luôn chọn xe cuối. Đội dẫn đầu chọn xe khác nhau theo bản đồ | **rejected** | Dev A+B 20 W / 19 L / 9 T (p = 1,0); ngày 1 ngang đội dẫn đầu (Q06 57, Q09 55) nhưng không còn lợi thế khi tính cả trận. Chỉ mở lại với tiêu chí nhiều ngày |
| [E015](E015_multi_start_rollout/) | 2026-11-02 | Nhiều kế hoạch mỗi ngày trong cùng ngân sách thời gian: (a) 3 seed, chọn theo hôm nay; (b) champion / phụ phí đường bộ κ = 0,5 / seed khác, chọn theo hôm nay + ngày mai do planner nhanh lập dưới lưu lượng mà kế hoạch tạo ra. Chẩn đoán: tự gây tắc đường làm mất 10–20% số phần | running | — |
| E009 | — | Nhìn trước ngày mai có chọn lọc: chỉ bật khi ngày mai có nguy cơ không phủ đủ chuỗi, dùng như ràng buộc "không làm tệ hơn" thay vì mục tiêu; hoặc dùng chỉ số ổn định hơn (khoảng cách từ nơi kết thúc tới các chuỗi so với số bước ngày mai) | planned | — |
| [E004](E004_bounds/) | 2026-10-31 | Phân tích: trần chặt cho số phần và loại theo ngày | done | Trần chặt bằng khoảng 0,65 trần lỏng, và chỉ lỏng tối đa khoảng 14% ở cấp một xe. Champion đạt 0,46 trần số phần (dev A), 0,45 (dev B). Nguyên nhân: chọn đường (mọi tầng) và tiếp nhiên liệu (22% thời gian chờ ở tầng nhiên liệu thấp). Theo quy tắc khoá trước: ưu tiên E003 |
| [E005](E005_refuel_depot/) | 2026-10-31 | Trạm tiếp nhiên liệu: xe tiếp nhiên liệu đứng ở một trạm cả ngày, lộ trình xe tuần tra được ghé trạm để nạp đầy, cuối ngày phải đủ nhiên liệu quay về trạm. Theo cách của đội dẫn đầu practice ([bằng chứng](../docs/evidence/2026-10-31_competitor_practice.md)) | **rejected** (chỉ vì thời gian) | Dev A+B 41 W / 7 L (p < 0,0001), mọi tầng thắng; mock 6/1/1; số phần / trần chặt A 0,664 → 0,716, B 0,657 → 0,788. Trượt cổng `capped_days = 0`: DEV_S01 mất 12,04 giây so với chốt 12,0 giây. Chạy lại ở E005b |
| [E005b](E005b_refuel_depot_fast/) | 2026-10-31 | Giống hệt E005, `best_insertion` nhanh hơn (kết quả phải trùng E005 ở mọi đề không chạm chốt) | **rejected** (holdout) | Trùng E005 ở 225/225 cặp, không chạm chốt; dev 41/7, mock 6/1/1; holdout A+B 20 W / 4 L (p = 0,0015) nhưng HO_B 150–240 thua 1/2: HO_B04, HO_B06 mất 1 loại theo ngày ở cả 3 seed. Nguyên nhân (chẩn đoán trên dev): tìm kiếm yếu ở ngày ngắn, và mất nạp qua đêm |
| [E005c](E005c_refuel_depot_guard/) | 2026-10-31 | Trạm + chốt chặn (mỗi ngày giữ kế hoạch tốt hơn giữa có trạm và không trạm, theo simulator) + nạp qua đêm sau lần dùng trạm cuối. Xác nhận trên holdout mới (seed 3001) | **accepted** | Dev A+B 44 W / 4 L, mọi tầng thắng; holdout mới 22 W / 2 L (p < 0,0001); mock 7/1; số phần / trần chặt dev A 0,664 → 0,720, B 0,657 → 0,804, holdout B 0,566 → 0,759; loại theo ngày holdout B 0,9375 → 0,9960; server Q06 khớp offline (15/150/708) |
| E006 | — | Ước tính nhu cầu nhiên liệu từ độ dài lộ trình thật, thay cho giả định "chạy suốt trận", để không bỏ xe tuần tra trên bản đồ nhỏ ít spot (các trận thua trên stress ở E001) | planned | — |
| E007 | — | Công cụ đánh giá độ bền: đo champion khi có tắc đường từ đội khác (thêm lưu lượng ngẫu nhiên hoặc lưu lượng của nhiều bản sao solver vào cách tính giao thông) và khi ngân sách thời gian bị rút gọn. Mục tiêu: biết điểm giảm bao nhiêu khi giả định một đội sai ([Q4](../context/OPEN_QUESTIONS.md#q4)) | planned | — |

Trạng thái: `planned` → `running` → `accepted` (thăng hạng) / `rejected` / `inconclusive`.

## REJECTED

Các ý tưởng đã bị bác bỏ, kèm lý do. Chỉ được mở lại khi có lý do mới, và phải ghi rõ lý do đó.

| Ý tưởng | Experiment | Lý do |
|---|---|---|
| Chọn xe tiếp nhiên liệu theo kế hoạch ngày 1 | [E014](E014_pick_refuel/REPORT.md) | Ngày 1 tăng nhưng cả trận ngang champion (20/19/9). Tiêu chí chỉ nhìn ngày 1 bỏ qua ảnh hưởng tới các ngày sau. Chỉ mở lại với tiêu chí nhiều ngày |
| Tăng số vòng phá rồi dựng lại lên 2000 (dùng thời gian thừa trong trận) | [E010](E010_time_budget/REPORT.md) | Giúp khi nhiên liệu dư, hại khi nhiên liệu ràng buộc: mục tiêu theo ngày không định giá nhiên liệu nên tìm kiếm mạnh hơn làm cạn bình. Chỉ thử lại sau E011 |
| Nhìn trước số chuỗi ngày mai bằng ước lượng chèn rẻ nhất, đặt trước số phần | [E008](E008_lookahead/REPORT.md) | Sửa được ca ngày ngắn (Q03 +6) nhưng ước lượng không có tìm kiếm quá nhiễu: thắng thua ngẫu nhiên trên dev (15/12), mất số phần ở nơi khác, thời gian ×2–3,5. Chỉ mở lại với tín hiệu ít nhiễu hơn, bật có chọn lọc (E009) |
| Tìm đường chỉ theo số bước thật, bỏ qua nhiên liệu | [E003a](E003a_step_paths/REPORT.md) | Thắng khi nhiên liệu dư, nhưng thua ở tầng nhiên liệu thấp vì đường bộ tốn 2 nhiên liệu mỗi bước, và tự làm tăng tắc đường. Chỉ mở lại nếu chi phí có tính nhiên liệu (xem E003c) |

## Thay đổi bộ đề

| Ngày | Thay đổi |
|---|---|
| 2026-10-30 | Tạo `dev` (DEV_P01–12, DEV_R01–12) và `holdout` (HO_P01–12, HO_R01–12), generator v1 |
| 2026-10-31 | **Thay toàn bộ `dev` và `holdout` bằng generator v2.** v1 lệch đề thật ở 6 điểm (spot không cạnh đường, các xe xuất phát quá gần nhau, số ô địa hình không chính xác); v2 khớp cả 16 điểm ([bằng chứng](../docs/evidence/2026-10-31_instance_realism.md)). Bộ mới: `DEV_O01–36` phân tầng nhiên liệu × số xe × số chuỗi, `DEV_S01–12` stress; `HO_O01–18`, `HO_S01–12`. Kết quả E000 trên dev/holdout cũ không còn so sánh được; holdout mới chưa bị mở lần nào |
| 2026-10-31 | **Thay holdout (seed 1001 → 2001), generator v3 giữ nguyên.** Holdout cũ đã dùng cho 4 lần thăng hạng (E000, E001, E003c, E003b). Bộ mới `HO_A01–18`, `HO_B01–06`, `HO_S01–12`, fingerprint `9c15f0df70839fee`; `check_instances.py` không báo lệch nào. Chưa mở lần nào |
| 2026-10-31 | **Generator v3, thay lại `dev` và `holdout`.** Đề Mock Contest #14 (`data/mock/`) cho thấy BTC có mức độ khó thứ hai (B: 25 ô, 7 ngày, địa hình 24/15/15%, nhiên liệu tới 68), và nhiên liệu mức A lên tới 526. Bộ mới: `DEV_A01–36`, `DEV_B01–12`, `DEV_S01–12`; `HO_A01–18`, `HO_B01–06`, `HO_S01–12`. Holdout v2 mới mở 1 lần (E000) và được thay; E000 được đo lại |
| 2026-10-31 | **Sinh lại holdout (seed 2001 → 3001), generator v3 giữ nguyên.** E005b trượt trên holdout cũ; theo quy trình không được chỉnh rồi mở lại cùng holdout cho cùng ý tưởng, nên bản sửa E005c cần đề chưa ai thấy. Fingerprint `6678592f2861d629`; `check_instances.py`: không lệch, 1 WATCH (độ cụm địa hình mức A, p = 0,012) |
| 2026-11-01 | **Sinh lại holdout (seed 3001 → 4001), 6 đề cho mỗi khoảng nhiên liệu tầng B thay vì 3** (`HO_A01–18`, `HO_B01–12`, `HO_S01–12`, fingerprint `f41c1a5b3716d4c2`). Cổng theo tầng với 3 đề đã bác bỏ E011 chỉ vì 1 seed mất 1 loại theo ngày ở 2 đề. `check_instances.py`: không lệch, không cần theo dõi |
