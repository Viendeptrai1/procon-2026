# E018: Gom đủ loại bằng kế hoạch thêm, kèm xe tiếp nhiên liệu đổi trạm, báo cáo

- **Trạng thái: rejected** (cổng holdout p ≤ 0,05). Champion giữ nguyên E015c.
- Holdout seed 5001 đã được mở **một lần** (2026-11-03, commit `43bafeb`), cho cả champion lẫn ứng viên. Từ nay không dùng kết quả này để chọn tham số; bộ này còn dùng được để xác nhận khoảng 2 lần thăng hạng nữa trước khi phải tạo lại.
- Ứng viên ở commit `aecac3e` (PROTOCOL cùng commit), chạy trên Modal. Kết quả thô ở [results/](results/), số đo thời gian trên laptop ở [results/laptop/](results/laptop/).

## Kết quả

| Cổng | Kết quả | Qua? |
|---|---|---|
| Hợp lệ; `capped_days`; `skipped_starts`; `depot_fallback_days` | 100%; 0; 0; 0 trên mọi bộ | ✅ |
| Dev (`DEV_A` + `DEV_B`) | **6 W / 0 L / 42 T** (p = 0,031); không đề nào thua tiêu chí 1–2 | ✅ |
| Mock | 1 W / 1 L / 6 T; không thua tiêu chí 1–2. **Q18 giữ 112 loại theo ngày ở cả 3 seed**, số phần 244,3 → 266,3 (+9%); Q03 673 → 671,3 | ✅ |
| Practice (báo cáo) | 0 W / 1 L / 7 T (Q03 −1,7 phần) | – |
| Laptop, tuần tự, practice + mock | ngày lâu nhất 5,3 giây = 0,18 `daySeconds` (mock Q02) | ✅ |
| **Holdout 5001** | **7 W / 4 L / 49 T, p = 0,55**; không thua tiêu chí 1–2 (tiêu chí phụ: thua 0 ≤ thắng 0) | ❌ |

- Đối chứng `complete=8` không có mobile: dev 0 W / 0 L / 48 T, mock 0 / 0 / 8. Kế hoạch thêm chạy 40 lần trên dev nhưng không đổi kết quả của đề nào.
- Holdout, các đề đổi kết quả (đều do số phần):
  - thắng: HO_B21 329,3 → 362,3 (+10%, bình 60), HO_B11 +3,0, HO_B19 +2,7, HO_A03 +2,3, HO_B15 +2,0, HO_A05 +1,7, HO_B09 +0,3;
  - thua: HO_B17 −1,3, HO_B05 −1,4, HO_B13 −0,7, HO_B23 −0,4.
  - Thắng và thua không tách được theo dung tích bình hay tỉ lệ ngày dài nhất / bình (ví dụ HO_B13 thua với bình 95, HO_B11 thắng với bình 91).

So với dự đoán:

1. Dev: các đề không bị tác động trùng khớp, W > L, không thua tiêu chí 1–2. **Đúng.**
2. Mock Q18 giữ 112 và tăng số phần. **Đúng.**
3. Đối chứng gần như toàn hòa. **Đúng.**

## Kết luận

- **Chẩn đoán vẫn có giá trị.** Lỗi mất loại của E017 nằm ở tìm kiếm của ngày ngắn, không phải ở việc đổi trạm. 200 vòng chỉ gom đủ loại ở 4/10 seed, trong khi ngày ngắn bỏ phí hơn 95% thời gian. Với `complete`, lỗi này không còn xuất hiện trên dev, mock, holdout.
- **Đổi trạm chỉ thắng lớn ở vài bản đồ cực thiếu xăng** (DEV_B07 +15%, HO_B21 +10%, Q18 +9%). Ở các bản đồ còn lại thì lời lỗ vài phần như nhiễu, nên sign test trên holdout không đủ mạnh. Thứ tự xếp hạng tính từng đề như nhau, nên một +33 phần cũng chỉ được tính là một thắng.
- **Không tinh chỉnh cổng mobile theo holdout này.** Mọi biến thể dựa trên các đề thắng/thua ở trên phải được chọn trên `tune` và xác nhận bằng một holdout khác.
- Code giữ các tham số `complete`, `complete_until`, `mobile`, `mobile_gate`, mặc định tắt.
