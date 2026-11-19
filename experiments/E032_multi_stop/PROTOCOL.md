# E032: lịch xe tiếp nhiên liệu 3 trạm

**Trạng thái:** khoá trước khi chạy, ngày 2026-11-19. **So với:** E019. **Tham số nhánh:** `multi_stop=3`.

## Giả thuyết

Ở ngày dài hơn 1,3 bình, E019 có thể cho xe tiếp nhiên liệu đổi 1 lần giữa 2 trạm (start `0:0m`). Trên map ít
xăng và trải dài, 2 trạm vẫn bỏ xa một phần ba số spot. Thêm lịch 3 trạm (quét theo trục dài của map) vào cùng
start `m`, vẫn chỉ giữ qua lựa chọn "hôm nay + ngày mai" của rollout, sẽ tăng C3 trên tầng LOW mà không giảm C2
theo ngày.

## Cơ chế (đã code, `_three_stop_routes`)

- Chia spot làm 3 theo trục dài; mỗi phần một trạm là ô đồng bằng (không phải spot) mà xe tiếp nhiên liệu tới được
  và tổng số bước từ các spot của phần đó nhỏ nhất. Quét từ đầu gần xe tiếp nhiên liệu.
- 3 lịch đổi trạm: (1/3, 2/3), (1/4, 1/2), (1/2, 3/4) của ngày. Mỗi lịch dựng tuyến bằng `MobileRoutes` như E017.
- Lịch 3 trạm cạnh tranh với lịch 2 trạm trong start `m`; start `m` chỉ được giữ khi thắng ở rollout (E019), không
  bao giờ đổi thua loại hôm nay. Ngưỡng `mobile_gate = 1,3` giữ nguyên, nên ngày ngắn không đổi.
- Ghi `multi_log`: trạm, số lịch dựng được.
- Chưa làm: 4 trạm, giờ đi linh hoạt, 2 xe tiếp nhiên liệu trên map rất lớn. Mỗi thứ là thí nghiệm sau.

## Dự đoán

Chỉ tác động ngày dài trên map ít xăng: phần lớn map `dev` trùng E019, khác biệt tập trung ở `lowtune`. Nếu số map
khác nhau < 8 thì kết luận `inconclusive` và cần thêm bộ `lowtune` lớn hơn, không vá code.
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
