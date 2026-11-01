# E011b: Kiểm lại E011 trên holdout lớn hơn, báo cáo

- **Trạng thái: accepted.** Đây là champion mới. Đã qua mọi cổng offline, và server cho đúng kết quả offline.
- Ứng viên: E011 giữ nguyên (`depot_lam=true` trên champion E005c), code solver không đổi từ `abda27e`. Holdout seed 4001, fingerprint `f41c1a5b3716d4c2`, mở một lần cho mỗi solver (ghi trong HOLDOUT_LOG). Kết quả thô ở [results/](results/).

## Kết quả

| Phần | W / L / T | p | Cổng |
|---|---|---|---|
| **HO_A + HO_B** | **28 / 2 / 0** | < 0,0001 (ngưỡng 0,025) | qua |
| — HO_A 160–282 / 283–406 / 407–530 | 6/0 · 6/0 · 6/0 | | qua |
| — HO_B 60–149 / 150–240 | 4/2 · 6/0 | | qua (không tầng nào L > W) |
| HO_S | 7 / 3 / 2 | 0,34 | (không xét) |
| Hợp lệ; `capped_days`; `depot_fallback_days` | 100%; 0; 0 (cả hai solver) | | qua |

| | HO_A số phần / trần | HO_B số phần / trần | HO_A loại theo ngày / trần | HO_B loại theo ngày / trần |
|---|---|---|---|---|
| E005c | 0,751 | 0,806 | 0,9991 | 0,9990 |
| E011 | **0,776** | **0,822** | 0,9994 | **1,0000** |

- Hai trận thua (HO_B05 −0,3 phần, HO_B09 −2 phần) đều quyết định bởi số phần, không mất loại theo ngày nào.
- So với dự đoán:
  1. p ≤ 0,025: đúng.
  2. Số phần tăng khoảng +0,02: đúng (A +0,025, B +0,016).
  3. Loại theo ngày không giảm: đúng; tăng ở cả A và B.

## Kết luận

Trên holdout lớn hơn, với ngưỡng đã chỉnh cho lần thử thứ hai, E011 tốt hơn E005c ở mọi tầng. Kết quả này cùng chiều với E011 trên dev (44/4) và holdout cũ (22/2). Lần trượt trước là do cổng theo tầng với 3 đề quá nhiễu.

## Kiểm trên server

- 2026-11-01, practice Q03 (nhiên liệu 161), có người dùng đồng ý. Lệnh: `submit -q Q03 -s planner` với đủ tham số champion cộng `depot_lam=true`.
- Server: **20 / 200 / 673**. Offline seed 0: 20 / 200 / 673, **khớp chính xác**.
- Trên bảng practice Q03, đội mình từ hạng 6 (192 / 469) lên **hạng 2**, sau Phenikaa 2 (200 / 689) và trước CTU 1 (200 / 670).
