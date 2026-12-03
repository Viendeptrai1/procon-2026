# E044: Champion trong trận nhiều đội: chế độ giao thông `multi` hay `self`, báo cáo

- **Trạng thái:** **đo lường xong, không có ý nghĩa thống kê** theo tiêu chí gộp đã khóa. Giữ `traffic_mode="auto"` (trận thật dùng `multi`), không mở E045.
- **Commit:** `30ba46c` (giao thức + công cụ), `c97dcca` (sửa đường dẫn trong container). Cả hai chặng chạy trên `c97dcca`, cây sạch.
- **Chạy:** Modal `hzkhalid02`, 148 trận, mỗi trận một container 4 nhân. Chặng `official` 224 s wall, chặng `tight` 171 s wall; tổng thời gian container 4,68 giờ, ước tính khoảng **$0,96**.

## Kết quả

Ứng viên `ours_self`, nền `ours_multi`, so điểm đội mình theo C1 → C2 → C3 (`run_lab.py compare`, sign test hai phía).

| Nhóm | `self` W / L / T | p | Cặp khác C2 (`self` W / L) | ΔC2 | ΔC3 |
|---|---|---|---|---|---|
| official N4 | 10 / 7 / 0 | 0,63 | 0 / 0 | 0 | −7 |
| official N8 | 4 / 13 / 0 | 0,049 | 1 / 0 | +2 | −67 |
| tight N4 | 11 / 8 / 1 | 0,65 | 6 / 6 | +5 | −76 |
| tight N8 | 4 / 15 / 1 | 0,019 | 0 / 4 | −7 | −312 |
| N4 (gộp hai chặng) | 21 / 15 / 1 | 0,41 | 6 / 6 | +5 | −83 |
| N8 (gộp hai chặng) | 8 / 28 / 1 | 0,0012 | 1 / 4 | −5 | −379 |
| **Gộp toàn bộ (quyết định)** | **29 / 43 / 2** | **0,12** | 7 / 10 | 0 | −462 |

- Hợp lệ 100% ở cả 148 trận và cả 4 đội. Đội mình `fallback_days = 0`, `capped_days = 0` ở mọi trận.
- C1 hòa ở cả 37 bản đồ.
- Thời gian mỗi ngày không đo được trong harness nhiều đội (`run_match` không ghi `day_duration_sec`, nên cột "max day" bằng 0); `capped_days = 0` cho thấy không ngày nào chạm chốt thời gian.

## Chẩn đoán

- **Quyết định theo tiêu chí:** gộp 29 W / 43 L, p = 0,12, nên rơi vào nhánh "không có ý nghĩa thống kê". Chiều lệch nghiêng về `multi`, tức chế độ champion đang dùng trên server, nên giữ nguyên là đúng.
- **N8 (đường thoáng):** `self` thua rõ (8 W / 28 L, p = 0,001, −379 phần). Khi lưu lượng bị chia cho 8, các công cụ tránh tắc của `self` (khử tắc nội ngày, xe tiếp xăng tránh đường đông, cấu hình phạt theo tải) phạt những con đường thật ra vẫn thông, và mất phần. `multi` thay chúng bằng cấu hình tìm kiếm đa dạng nên được lợi.
- **N4 (đường đông):** hai chế độ ngang nhau (21 W / 15 L, p = 0,41; C2 6 / 6). Dự báo "giao thông tự gây" của `self` không chính xác hơn dự báo "giữ nguyên hôm nay" của `multi` đủ để tạo khác biệt.
- **Đòn bẩy thật nằm ở C2 khi giao thông chung dày.** Ở N4, đội mình (`multi`) mất 83 loại theo ngày so với trần trên 16/37 bản đồ; ở N8 chỉ mất 14 loại trên 4 bản đồ. Các đội `cpp_planner` trong field mất ở mức tương tự (`tight` N4: đội mình C2 tổng 6327, field 6339 và 6332), nên đây là chỗ để vượt lên chứ không phải lỗi riêng của đội mình. Ví dụ M28 Q1 (ngưỡng `1/2`), N4: đội mình chỉ còn 30 và 28 loại ở ngày 7–8 (tối đa 32), C2 311/320.

## Kết luận

- Giữ champion `cpp_planner` v5.0 với `traffic_mode="auto"`. Không mở E045 (đổi sang `self` hay dự báo lai).
- Ưu tiên tiếp theo: giữ C2 ở các ngày ngắn có ngưỡng tắc gắt **dưới lưu lượng nhiều đội** (kịch bản N4), đo bằng harness của E044 (`e044_probe.py`, field cố định) chứ không chỉ trên bộ đề một đội.
