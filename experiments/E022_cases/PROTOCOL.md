# E022 — Thiết kế bộ case phủ miền khảo sát (bước 1 của kế hoạch benchmark)

- Viết ngày 2026-11-14, **bản sửa 2** (sau `REVIEW.md` vòng 1: R-033 đến R-036; bản sửa 1 theo R-026 đến R-032). Chỉ thiết kế: không sinh map, không chạy solver, không đụng server, không mở `holdout`, `lowho`, `final`.
- Trạng thái: chờ Codex review lại. Chưa là task trong `TASK.md`.
- **Tuyên bố phủ:** bộ case phủ **miền khảo sát** (vùng ban tổ chức có thể ra, quanh map thật và các góc của nó), **không** phủ toàn bộ phạm vi luật VN. Bảng nguồn từng ràng buộc: `constraints_sources.md`.

## 1. Câu hỏi

Một **case** là bộ tham số của một đề. Tập case nào phủ miền khảo sát, và khi nào dừng được?

## 2. Trục (chuẩn hoá trong miền khảo sát)

| Trục | Định nghĩa | Miền khảo sát | Map thật (12) |
|---|---|---|---|
| side | (W+H)/2 | 16 đến 32 | 25 đến 32 |
| days | số ngày | 4 đến 10 | 7, 10 |
| agents | số xe mỗi đội | 4 đến 7 | 4 đến 6 |
| rho | loại udon / điểm bán | 0,5 đến 0,9 | 0,5 đến 0,8 |
| sigma | điểm bán / max(W, H) | 0,5 đến 1,0 | 0,67 đến 1,0 |
| s | trung bình bước mỗi ngày / (W+H) | 1,2 đến 3,8 | 2,05 đến 2,97 |
| phi | nhiên liệu / bước ngày 1 | 1 đến 3 | 1,15 đến 2,70 |
| busy | ngưỡng đông | 1 đến 5 | 1 đến 5 |
| gap | ngưỡng ùn tắc − ngưỡng đông (jam ≤ 10) | 1 đến 8 | 1 đến 6 |
| t | địa hình: 0 = mẫu A, 1 = mẫu B | 0 đến 1 | 0 hoặc 1 |

Mỗi case lưu `requested` (giá trị yêu cầu), giá trị thực (các trường chính của case), `adjustments` (kiểu `rounding` hoặc `adjusted`, kèm lý do), `changed_axes` và `out_of_domain_axes`. Số điểm bán và số loại udon là số nguyên nên sigma và rho thực lệch giá trị yêu cầu một chút.

**Quy tắc làm tròn (đặt trước):** sigma thực được lệch yêu cầu tối đa 0,5/max(W,H), rho thực tối đa 0,5/số điểm bán. Lệch trong ngưỡng này là `rounding` và case L2 vẫn là `ofat` (ghi `rounded_axes`). Lệch lớn hơn, hoặc ngưỡng ùn tắc bị chặn ở 10, là `adjusted` và case L2 đổi nhãn thành `interaction`, không gọi là OFAT.

## 3. Bốn lớp case

| Lớp | Cách sinh | Số case | Giao thông |
|---|---|---:|---|
| L1 neo thật | 12 map thật; mỗi case lưu đường dẫn file, băm map + điểm bán, danh sách ô xuất phát, số đội. Dùng **file gốc**, không sinh lại | 12 | 4 mức |
| L2 một trục một lần | từ hai vector gốc (A, B) đổi một trục sang từng mức còn lại | 72 | 4 mức |
| L3 lấp đầy | 3000 ứng viên Latin hypercube (10 cột: W, độ lệch H, ngày, xe, rho, sigma, s, phi, **cặp (busy, gap)**, t), chọn 48 theo ba pha: hạn ngạch vùng giữa, hạn ngạch ngày và xe, rồi maximin | 48 | mid |
| L4 góc | 2^4 cực trị của side {16, 32}, days {4, 10}, phi {1, 3}, s {1,2; 3,8}; các trục khác theo gốc A | 16 | mid |

Gốc A: 30×30, 10 ngày, 5 xe, rho 0,5, sigma 1,0, s 2,5, phi 2,0, busy 3, gap 3, t 0. Gốc B: 25×25, 7 ngày, 4 xe, rho 0,8, sigma 0,8, s 2,0, phi 1,5, busy 3, **gap 5** (bản trước là 6; gap 6 cộng busy 5 vượt trần 10 và làm case K078 đổi hai trục), t 1.

Tổng 148 case, 400 instance (L1, L2 đủ 4 mức giao thông; L3, L4 mức mid).

**Cách chọn L3 (bản sửa 2):** chọn theo ba pha để hạn ngạch luôn đạt được: (1) đủ 12 case vùng giữa, (2) các mức ngày và xe còn thiếu, (3) phần còn lại. Mỗi pha chọn maximin (hoặc ngẫu nhiên cho thiết kế đối chứng). Bản đầu của chọn lọc một pha để lại hạn ngạch vùng giữa chưa đạt (10/12) ở lần chạy đầu của bản sửa 2; đã sửa thành ba pha vì lý do hạn ngạch, không phải vì cổng dừng.

**Hạn ngạch L3, kiểm trên giá trị thực:** mỗi mức ngày (4 đến 10) có ít nhất 4 case; mỗi mức số xe ít nhất 6 case; ít nhất 12 case "vùng giữa", nghĩa là ít nhất 6 trong 10 trục chuẩn hoá nằm trong [1/3, 2/3].

## 4. Tiêu chí dừng (đặt trước khi chạy)

- **Phân bố tham chiếu (đặt trước, R-034):** (busy, gap) **đều trên 34 cặp hợp lệ** (busy 1 đến 5, gap 1 đến 8, busy + gap ≤ 10), cho cả pool L3 và tập thử. Bản sửa 1 rút busy và gap độc lập rồi chặn jam ở 10, làm 25,65% tập thử có jam = 10 thay vì 11,76%. Chỉ thử một phân bố này.
- **Tập thử (validation):** 2000 case hợp lệ rút độc lập, seed khác với pool (`PROBE_SEED`). Dùng để quyết định dừng nên **là tập validation, không phải holdout**. Seed của tập holdout cuối được ghi trước (`HOLDOUT_PROBE_SEED`) và **chưa sinh, chưa xem**.
- Với mỗi case thử, khoảng cách tới case gần nhất của thiết kế (trên các trục chuẩn hoá, giá trị thực). Báo trung vị, p90, p95, max.
- **Đạt** nếu p95 **và** max đều ≤ phân vị thứ 10 của 200 thiết kế ngẫu nhiên cùng số case, cùng miền hợp lệ, cùng L1, L2, L4, cùng pool và cùng hạn ngạch L3 (chỉ phần L3 chọn ngẫu nhiên thay cho maximin).
- Phủ cặp trục (tỉ lệ ô 3×3 của 45 cặp trục có case) giữ làm chỉ số phụ.
- Sau khi sinh map: tính lại đặc trưng E021 trên map thật sự sinh ra, rồi mới tuyên bố độ phủ. Hợp đồng case → map: `CASE_TO_MAP.md`; kết quả pilot: `REPORT.md`.
- Không thử thêm phân bố hay đổi ngưỡng để cổng đạt. Có thể chỉnh cách chọn hoặc số case L3 trên validation nếu ghi phiên bản, rồi xác nhận lại bằng tập thử cuối (seed `20261116`, chưa dùng).

## 5. Giới hạn đã biết

- Phủ cặp trục thiên về thiết kế; không dùng làm cổng dừng.
- Trục do mình chọn; chưa có bằng chứng trục nào quyết định độ khó. L2 để đo việc đó.
- Kho, lịch ngày, kiểu chuỗi, xuất phát, giây mỗi ngày bị cố định (xem `constraints_sources.md`); độ phủ không bao gồm các yếu tố này.
- Cùng bộ tham số có thể ra map dễ hoặc khó. Mỗi case sau này cần nhiều seed map nếu muốn tách hiệu ứng tham số khỏi hiệu ứng cấu trúc ngẫu nhiên.
- Hai khuôn địa hình chỉ có hai điểm neo thật; t giữa là suy diễn.
- Nhiều mức giao thông và nhiều seed solver trên cùng một map không phải mẫu độc lập.
- L3 và L4 chỉ chạy mức mid nên chưa đo tương tác cực trị × nặng (có thể thêm tập con cân bằng sau).
