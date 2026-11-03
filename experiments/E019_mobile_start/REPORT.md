# E019: Đổi trạm thành kế hoạch khởi đầu riêng, báo cáo

- **Trạng thái: accepted.** Champion mới: `planner_e019_mstart` (`CHAMPION` trong `scripts/run_lab.py`).
- PROTOCOL ở commit `2940d9e`. Sửa đổi duy nhất: `lowho` và holdout được mở trước khi đo thời gian trên laptop; cổng thời gian vẫn chạy và qua.
- `lowho` (seed 5501) mở lần đầu; holdout 5001 mở lần thứ hai (lần đầu ở E018). Kết quả thô ở [results/](results/), số đo laptop ở [results/laptop/](results/laptop/).

## Kết quả

| Cổng | Kết quả | Qua? |
|---|---|---|
| Hợp lệ; `capped_days`; `skipped_starts`; `depot_fallback_days` | 100%; 0; 0; 0 trên mọi bộ | ✅ |
| Dev (`DEV_A` + `DEV_B`) | 5 W / 0 L / 43 T; không thua tiêu chí 1–2 | ✅ |
| Mock | 1 W / 0 L / 7 T: Q18 244,3 → 253,7; Q03 không còn thua như E017/E018 | ✅ |
| Practice (báo cáo) | 0 / 0 / 8, trùng khớp champion | – |
| Laptop, tuần tự, practice + mock | ngày lâu nhất 7,3 giây = 0,24 `daySeconds` (mock Q01); kết quả trùng Modal seed 0 | ✅ |
| **`lowho`** | **14 W / 0 L / 16 T, p = 0,0001** (cổng 0,025); không thua tiêu chí 1–2 | ✅ |
| **Holdout 5001** | 5 W / 0 L / 55 T; không thua tiêu chí 1–2 | ✅ |
| **Server** (3/11, practice) | cả 8 câu khớp offline seed 0: Q01 624, Q03 673, Q04 651, Q06 768, Q07 862, Q08 709, Q09 719, Q10 725 | ✅ |

Số phần / trần chặt:

| Bộ | Champion cũ | E019 |
|---|---|---|
| dev B | 0,846 | 0,852 |
| holdout 5001 B | 0,852 | 0,854 |
| `lowho` | 0,822 | 0,830 |

Các mức tăng lớn:

| Đề | Champion cũ | E019 | Tăng |
|---|---|---|---|
| LH_B16 | 286 | 329 | +15% |
| DEV_B07 | 244,7 | 267,3 | +9% |
| LH_B02 | 314,7 | 331,3 | +5% |
| LH_B10 | 320 | 331,7 | +4% |
| HO_B21 | 329,3 | 339,7 | +3% |
| mock Q18 | 244,3 | 253,7 | +4% |

So với dự đoán:

1. `lowho` W > L rõ, không thua tiêu chí 1–2. **Đúng.**
2. Dev và holdout: chỉ vài đề ít xăng đổi kết quả, không thua tiêu chí 1–2. **Đúng.**
3. Mock Q18 tăng số phần, giữ 112 loại. **Đúng.** Mức tăng (+4%) nhỏ hơn E017/E018 (+9%), vì rollout loại bớt những lịch hai trạm gây hại cho ngày sau.

## Kết luận

- Lịch hai trạm có ích thật trên bản đồ thiếu xăng. Nó chỉ hỏng khi được chọn mà không nhìn tới ngày mai. Đưa nó thành một kế hoạch riêng, để rollout của E015c so trên hôm nay + ngày mai, đã bỏ hết các lần thua (E018: holdout 7 W / 4 L, `lowtune` 13 W / 8 L; E019: 0 lần thua trên 90 đề quyết định).
- Trên các bản đồ không có ngày nào > 1,3 × bình, kế hoạch thứ 4 bị bỏ qua nên champion mới chạy y hệt champion cũ (practice, đa số dev và holdout trùng khớp).
- Gom đủ loại (`complete=8`) chạy ở 16–40 ngày mỗi bộ và không làm hỏng đề nào.
- Bộ `lowho` mới mở một lần; holdout 5001 đã mở hai lần (E018, E019), còn dùng được khoảng một lần nữa trước khi phải tạo lại.
