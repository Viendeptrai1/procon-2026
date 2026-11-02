# E015: Nhiều kế hoạch mỗi ngày, báo cáo

- **Trạng thái: rejected** (cổng `capped_days = 0`). Cả hai ứng viên thắng rõ trên dev theo điểm số, nhưng chạm chốt thời gian trên 3 đề stress. Champion giữ nguyên E013. Không mở holdout.
- Ứng viên ở commit `d0b19a5`; chạy trên Modal (`6020a14`, xem mục Sửa đổi của PROTOCOL). Kết quả thô ở [results/](results/).
- Practice và mock chưa chạy: lần chạy bị dừng sau dev, và dev đã trượt cổng.

## Kết quả dev (A + B, trung bình 3 seed)

| | E015a `multi3` | E015b `roll3` |
|---|---|---|
| **W / L / T** | **35 / 12 / 1**, p = 0,0011 | **43 / 4 / 1**, p < 0,0001 |
| A nhiên liệu 160–282 / 283–406 / 407–530 | 8/4 · 11/1 · 9/3 | 11/1 · 11/1 · 10/1/1 |
| B 60–149 / 150–240 | 3/2/1 · 4/2 | 6/0 · 5/1 |
| Số phần / trần chặt A · B (champion 0,757 · 0,834) | 0,760 · 0,838 | 0,763 · 0,846 |
| Loại theo ngày / trần A · B (champion 0,9997 · 0,9990) | 0,9999 · 0,9993 | 0,9998 · 0,9990 |
| Hợp lệ; `depot_fallback_days` | 100%; 0 | 100%; 0 |
| **`capped_days`** | **19** (DEV_S01 17, S05 1, S12 1) | **36** (DEV_S01 25, S05 4, S12 7) |
| Ngày lâu nhất trên Modal | 36,0 giây (DEV_S05, ngày 45 giây) | 43,1 giây (DEV_S05) |

So với dự đoán:

1. W > L ở cả hai: đúng. Số phần tăng ≥ +0,01 ở A và B: chỉ đúng cho B của E015b (+0,012); A tăng +0,003 / +0,006.
2. E015b hơn E015a, nhất là ở nhiên liệu thấp: đúng (A 160–282: 11/1 so với 8/4; B 60–149: 6/0 so với 3/2).
3. Loại theo ngày không giảm quá 0,001: đúng.

## Vì sao chạm chốt

- Trên DEV_S01 (51 spot, 7 xe, ngày 30 giây), một kế hoạch của champion đã tốn khoảng 65% thời gian của ngày.
- Kế hoạch thứ 2 và 3 nhận phần thời gian còn lại, nên tìm kiếm của chúng bị cắt giữa chừng. Lượt đang chạy vẫn chạy hết, nên ngày lâu nhất vượt ngân sách 0,8 × `daySeconds`: 28,9 giây trên ngày 30 giây.
- Trong trận thật, ngày như vậy sẽ phải dùng kế hoạch an toàn (`main_late`). Đây là lỗi thật của thiết kế, không phải nhiễu đo.

## Kết luận

- **Lập nhiều kế hoạch rồi chạy thử ngày mai (E015b) là cải tiến thật**: 43 W / 4 L và thắng ở mọi tầng. Điều đó xác nhận chẩn đoán rằng planner thiển cận giữa các ngày và tự gây tắc đường.
- Phần cần sửa là quản lý thời gian. Chỉ nên bắt đầu thêm một kế hoạch khi chắc còn đủ thời gian. Phần này được kiểm ở [E015c](../E015c_rollout_admit/PROTOCOL.md).
- Code giữ các tham số `starts`, `rollout`, `budget`; mặc định tắt.
