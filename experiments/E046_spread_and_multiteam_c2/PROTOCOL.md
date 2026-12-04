# E046: Khắc phục sụp C3 do `stop_after_brands` & phòng thủ C2 nhiều đội (Day-0 traffic prior + Voronoi full-C3), giao thức

- **Ngày lập:** 2026-12-04
- **Champion nền:** `cpp_planner` v5.0 (E040 / E045, commit `edd5b72`)
- **Mục tiêu:** Sửa 2 lỗ hổng gốc vừa phát hiện trên bộ OOD mới `ood_dev` (Solo + Arena N4) mà không làm hồi quy `dev` hay `tight_dev`.

## 1. Giả thuyết & Cơ chế

1. **Khắc phục lỗi sụp 60–92 C3 từ `stop_after_brands=true` (`spread_mode=1/2`):**
   - Trong `cpp_v5.0`, `tight_c2_regime` kích hoạt `stop_after_brands=true` ngay cả khi `next_S > 105` (chỉ vì `next2_S <= 95`, làm `OD_CH10` mất 64 C3 ngay Ngày 0) và tung 4 job `stop_after_brands=true` trong `multi_team` dù dừng sớm không làm giảm tắc đường ngoại sinh (làm `OD_EX08` mất 67–137 C3, `OD_EX03` mất 56–82 C3, `OD_CL05` mất ~82 C3).
   - Đồng thời nhánh `spread_mode=3/4` (ăn đầy đủ C3 + tản vị trí cuối ngày Voronoi) không được gắn cờ `is_spread` để đặc cách vào Phase 2b `top_k`.
   - **Thay đổi:**
     - Thêm `spread_mode=5` (`serv = 2*serv - (sum_d + 8*max_d)`, không `stop_after_brands`) và gắn `is_spread = (spread_mode > 0)` để đặc cách Phase 2b, tách riêng cờ `is_stop_brand` cho `detour_polish`.
     - Chỉ sinh `stop_after_brands=true` khi **chính ngày mai** chật (`tight_c2_next`), không sinh trước 2 ngày (`next_S > 105`). Trong `multi_team`, thay 4 slot `stop_after_brands` bằng `spread_mode=3/4/5` (giữ tối đa 1 slot `stop_after_brands` khi `eff_next_S <= 62`). Trong `self` mode, chỉ dùng `stop_after_brands` khi `S <= 150 || eff_next_S <= 72` để giữ nguyên hiệu quả trên `practice_m28`/`tight_dev` nhưng không vứt 85 C3 trên ngày 220 bước.
2. **Phòng thủ C2 nhiều đội (Day-0 shared traffic prior + congestion-aware `tight_c2_regime` + road proactive refuel):**
   - Ở `multi_team` Ngày 0, mọi đội xuất phát cùng ô nên dự báo Ngày 1 toàn xanh (`ds0.traffic`) làm rollout mù kẹt xe Ngày 1 (`OD_EX03` rớt `-4 C2` Ngày 1).
   - **Thay đổi:** Trên Ngày 0 `multi_team`, dựng **một bảng `day1_traffic_prior` chung cố định** từ trung bình `cur_road_stays` của top ứng viên C3 Ngày 0 (nhân hệ số bảo thủ `0.75` để tránh ảo giác tắc ở N8), dùng **cùng một bảng cố định** đó cho mọi ứng viên trong `rollout_future` (không gây thiên lệch `self`-mode).
   - Tính `eff_next_S` theo tỷ lệ ô đường đang đông/tắc trong `ds.traffic` để kích hoạt `tight_c2_next` / `c2_at_risk` đúng lúc khi bản đồ đã đỏ.
   - Cho phép `build_proactive_refuel` cắt mặt tiếp xăng trên ô đường khi `multi_team == true` (tải thêm không đáng kể, giữ đầy bình trước ngày ngắn).

## 2. Dự đoán

- `ood_dev` Solo: thắng rõ `cpp_v50` (cứu lại `OD_CH10 +50..60 C3`, `OD_CL05 +80 C3`, cải thiện `OD_AR06`/`OD_EX08`), không thua `planner_e019` ở `OD_CH10`.
- `ood_dev` Arena N4: tăng tổng C2 (giảm `MissC2` từ `18`, đặc biệt ở `OD_EX03` Ngày 1) và tăng rõ tổng C3 + số trận hạng `#1` (nhờ không vứt 60–70 C3 ở `OD_EX03`, `OD_EX08`).
- `tight_dev` & `dev`: không hồi quy (`W >= L`, `ΔC2 >= 0`, `capped_days = 0`).

## 3. Tiêu chí chấp nhận & bác bỏ

- **Bắt buộc:** Hợp lệ `100%` mọi bộ, `fallback_days = 0`, `capped_days = 0`, thời gian tối đa trên laptop thi ≤ `50% daySeconds`.
- **Chấp nhận để chuyển sang kiểm chứng mù (`ood_sealed` + `holdout`):**
  - Trên `ood_dev` **Arena N4**: thắng `cpp_v50` (`W > L` theo C1→C2→C3, `ΔC2 >= 0`, `ΔC3 > 0`, số `#1` tăng).
  - Trên `ood_dev` **Solo**: `W >= L`, `ΔC2 >= 0`, `ΔC3 > 0`.
  - Trên `tight_dev` và `dev`: không có hồi quy có ý nghĩa thống kê (`ΔC2 >= 0`, không thua ngược `p <= 0.10`).
- **Bác bỏ:** Vi phạm bất kỳ điều kiện bắt buộc nào hoặc tụt C2 trên `ood_dev` N4 / `tight_dev`.

## 4. Khóa niêm phong

- Không mở `ood_sealed` hay `holdout` trong quá trình chạy dev của E046. Chỉ mở sau khi hoàn thành Chặng 1 (và Chặng 2 nếu cần so sánh) trên một commit sạch.
