# E029: chấm lại các phương án trong ngày bằng nhiều kịch bản giao thông và tầm nhìn 2 ngày

**Trạng thái:** khoá trước khi chạy, ngày 2026-11-19. **So với:** E019 (`CHAMPION`). **Tham số nhánh:** `judge=true`
(mặc định `judge_days=2`, `judge_scen=2`, `judge_frac=0.4`).

## Giả thuyết

E019 giữ phương án tốt nhất theo "hôm nay + ngày mai" với một kịch bản giao thông, và chỉ so C2 với phương án đầu.
Trên K012 và K066 cách này chọn sai (phương án được giữ hụt loại so với một phương án khác trong cùng pool). Chấm
mọi phương án hợp lệ trong pool trên 2 kịch bản giao thông, cùng tầm nhìn 2 ngày, và chỉ thay phương án chính khi
không thua ở kịch bản nào, sẽ giảm số ngày hụt loại mà không làm mất phần.

## Cơ chế (đã code, `src/solvers/route_planner.py`, `_judge_pool`)

- Sinh phương án dùng (1 − 0,4) ngân sách ngày; 40% còn lại để chấm.
- **Kịch bản 1:** giao thông do chính mình tạo (như E019). **Kịch bản 2:** như kịch bản 1, nhưng mỗi ô đường không
  thấp hơn trạng thái quan sát được hôm nay (giả định tải nền của đội khác giữ nguyên ít nhất một ngày).
- Mỗi phương án × kịch bản được chơi tiếp bằng planner nhanh (`iterations = rollout`), xen kẽ từng ngày, tới
  min(2, số ngày còn lại). So trên **số ngày chung** mọi phương án đã chơi xong; nếu chưa xong ngày nào thì chọn
  theo hôm nay.
- **Quy tắc thách đấu:** phương án chính là phương án E019 sẽ chọn. Một phương án khác chỉ thay khi (C1, C2) ≥
  phương án chính ở **mọi** kịch bản và tốt hơn hẳn ở kịch bản 1.
- Ghi `judge_log` vào hồ sơ: pool, độ sâu, phương án chọn, C2 hôm nay của phương án chọn so với tốt nhất.

## Dự đoán

Phương án đổi ở 5–20% số ngày. Thắng chủ yếu ở C2 trên map `heavy` và ngày ngắn; C3 có thể giảm nhẹ ở vài map.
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
