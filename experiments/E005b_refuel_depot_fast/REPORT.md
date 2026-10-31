# E005b: Trạm tiếp nhiên liệu, code nhanh hơn, báo cáo

- **Trạng thái: rejected** ở bước xác nhận holdout. Tầng B nhiên liệu 150–240 thua 1 W / 2 L, vi phạm điều kiện "không tầng nào thua nhiều hơn thắng".
- Ứng viên: `planner --param iterations=200 --param depot=true` ở commit `dd8b81a`. Kết quả thô ở [results/](results/).

## Kết quả

| Cổng | Kết quả | |
|---|---|---|
| (a) Giống hệt E005 ở mọi cặp không chạm chốt | dev 177/177, practice 24/24, mock 24/24 | qua |
| (b) `capped_days = 0` | 0 trên mọi bộ; ngày lâu nhất trên dev 3,8 giây (E005: 13,5) | qua |
| (c) dev A + B | 41 W / 7 L, p < 0,0001; mọi tầng W > L | qua |
| (c) mock | 6 / 1 / 1 | qua |
| (c) thời gian tuần tự, practice + mock | tối đa 2% `daySeconds` | qua |
| **Holdout A + B** (mở lần đầu cho ý tưởng này, ghi trong HOLDOUT_LOG) | **20 W / 4 L, p = 0,0015** | qua |
| — HO_A nhiên liệu 160–282 / 283–406 / 407–530 | 6/0 · 5/1 · 5/1 | qua |
| — HO_B 60–149 | 3 / 0 | qua |
| — **HO_B 150–240** | **1 / 2** | **trượt** |
| Holdout S | 6 / 0 / 6 | (không xét) |

Số phần / trần chặt trên holdout: A 0,674 → 0,719, B 0,712 → 0,770, S 0,880 → 0,898. Loại theo ngày / trần: A 0,9990 → 0,9998, B 0,9881 → 0,9970.

## Cơ chế của hai trận thua

- HO_B04 và HO_B06 mất đúng 1 lượt loại theo ngày (112 → 111) **ở cả 3 seed**. Đây là thua có hệ thống, không phải nhiễu.
- Trên dev cũng có cùng kiểu thua ở tiêu chí 2: DEV_B10, DEV_B12, DEV_A26, DEV_A30. Chẩn đoán trên dev (không xem chi tiết holdout) cho thấy hai nguyên nhân:
  1. **Tìm kiếm yếu hơn ở ngày ngắn.** DEV_B10 ngày 3 có 60 bước. Từ đúng trạng thái đầu ngày đó, chế độ trạm với 200 vòng ra 15 loại, còn planner không có trạm ra 16. Chế độ trạm cần 3000 vòng mới tới 16. Lý do là 2/5 số vòng được dành cho thêm hoặc bỏ điểm ghé trạm, vô ích khi nhiên liệu dư.
  2. **Không còn nạp qua đêm.** Ràng buộc dự trữ chỉ đòi xe quay về được trạm, nên xe có thể kết thúc ngày gần trạm với 2–13 nhiên liệu. Sáng hôm sau, xe đó phải vòng qua trạm trước. DEV_A26 ngày 6 (98 bước) mất 2 loại.

## Kết luận

Ý tưởng trạm vẫn đúng, với mức tăng lớn trên mọi bộ. Theo quy trình, không được chỉnh rồi mở lại holdout này cho cùng ý tưởng. [E005c](../E005c_refuel_depot_guard/PROTOCOL.md) sửa hai nguyên nhân trên và được xác nhận trên holdout sinh mới.
