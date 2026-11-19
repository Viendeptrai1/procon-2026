# E030: chặn loại không tới kịp ngày mai bằng cận tiếp cận

**Trạng thái:** khoá trước khi chạy, ngày 2026-11-19. **So với:** E019. **Tham số nhánh:** `reach=true`
(mặc định `reach_brands=2`, `reach_patrols=2`).

## Giả thuyết

Ở ngày ngắn (K026, K033, K069, K091) E019 hụt loại vì cuối hôm trước không xe nào đứng đủ gần loại đó. Một cận
dưới lạc quan cho biết sớm loại nào chắc chắn không tới kịp ngày mai; thử bố trí lại 1 xe về phía loại đó và chỉ
giữ khi "hôm nay + ngày mai" tốt hơn sẽ giảm số ngày hụt C2. Cận này cũng cho phép dừng thử seed `complete` sớm khi
loại còn thiếu hôm nay đã chắc chắn không tới được.

## Cơ chế (đã code, `_brand_bounds`, `_reach_fix`, `_reposition`)

- **Cận dưới:** mọi ô đường coi như thông (1 bước), bỏ qua nhiên liệu, lấy min theo xe tuần tra và theo các spot
  của loại; 0 nếu xe đứng ngay trên spot. Cận > `daySteps` ngày mai ⇒ loại đó chắc chắn không lấy được ngày mai.
- Với tối đa 2 loại như vậy (xa nhất trước) và 2 xe gần nhất: giữ đoạn đầu dài nhất của tuyến hôm nay sao cho xe
  vẫn tới spot gần nhất trước hết ngày (giao thông hôm nay), phần còn lại lái tới spot đó.
- Phương án bố trí lại chỉ thay khi hợp lệ, **không thua hôm nay** theo (loại mới, loại) và tốt hơn theo
  "hôm nay + ngày mai" (planner nhanh). Toàn bộ bước này ≤ 15% `daySeconds`.
- Dừng thử thêm seed `complete` khi mọi loại còn thiếu hôm nay có cận > `daySteps` hôm nay.
- Ghi `reach_log`: loại không tới kịp, cận, có sửa hay không.

## Dự đoán

Chỉ tác động khi có loại không tới kịp, nên phần lớn map trùng E019. Trên `case_batch` (chẩn đoán) số trận hụt C2
giảm từ khoảng 25 về khoảng 10; C3 giảm nhẹ ở ngày bị bố trí lại (K069: C2 100 → 101, C3 162 → 155).
## Tiêu chí (giống E028, khoá trước khi chạy)

Đơn vị so sánh là **map** (gộp 3 seed bằng cách cộng (C1, C2, C3) rồi so theo thứ tự từ điển). Nhánh này chỉ khác
E019 ở một tính năng, cùng seed, cùng bộ đề. Chấm bằng `python3 -m jpbench.arms results/arms`.

**Qua vòng dev** khi đạt cả 5 điều:
1. Hợp lệ 100% trên `dev` + `lowtune`, mọi seed.
2. Không map nào giảm C1.
3. Tổng C2 không giảm ở tầng nào (A, B, S, LOW).
4. Số map thắng > số map thua, sign test hai phía p ≤ 0,05, với ít nhất 8 map khác nhau (ít hơn thì
   `inconclusive`, không thăng hạng).
5. Ngày chậm nhất ≤ 50% `daySeconds` (E019: 24%). Đo lại trên laptop `--jobs 1` trước khi thăng hạng.

**Bác bỏ** khi vi phạm bất kỳ điều 1–3 hoặc 5, hoặc số thua ≥ số thắng.

Qua vòng dev thì mới mở `lowho` và `holdout` một lần (có `--reason`): số thắng ≥ số thua, không map nào giảm C1
hoặc C2. Lần chạy lại E019 với seed 3 4 5 (`run_e028.sh noise`) cho biết mức thắng/thua do may rủi; kết quả nhánh
chỉ có ý nghĩa khi vượt rõ mức đó.

Các nhánh E029–E032 chạy **độc lập**, mỗi nhánh so với E019. Nếu nhiều nhánh cùng qua, thí nghiệm ghép sẽ có
PROTOCOL riêng; không cộng kết quả các nhánh với nhau.
