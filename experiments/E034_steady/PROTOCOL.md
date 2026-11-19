# E034: chọn phương án trong ngày ít nhiễu hơn (bước 1)

**Trạng thái:** khoá trước khi chạy, ngày 2026-11-19. **So với:** E019. **Tham số nhánh:** `steady=true`
(mặc định `steady_seeds=2`, `steady_margin=0.01`, `carry=true`).

## Giả thuyết

E019 chọn giữa các phương án trong ngày bằng điểm "hôm nay + ngày mai", với ngày mai do planner nhanh (40 vòng, 1
seed) lập. Mức nhiễu đo được (E019 đổi seed: 233/270 instance khác kết quả) và thất bại của E029 (đổi phương án ở 47%
số ngày) cho thấy phần "ngày mai" nhiễu hơn chênh lệch thật giữa các phương án. Học từ Sendai: đánh giá ngày mai bằng
nhiều seed, chỉ thay phương án chính khi hơn rõ, và giữ lại kế hoạch ngày mai đã lập. Cách chọn ít nhiễu hơn sẽ giữ
nguyên C1/C2 và tăng số phần.

## Cơ chế (đã code, `_steady_score`, `_beats`, `_refit`)

1. **Ngày mai bằng 2 seed:** mỗi phương án được chơi thử ngày mai với 2 seed (cùng 2 seed cho mọi phương án). Điểm
   hai ngày = (min loại mới, min loại, trung bình số phần).
2. **Biên độ thay phương án:** phương án 1 là phương án chính. Phương án khác chỉ thay khi (loại mới, loại) hai ngày
   cao hơn, hoặc bằng và số phần hai ngày ≥ 1,01 × phương án chính.
3. **Giữ kế hoạch ngày mai (`carry`):** kế hoạch ngày mai của phương án được chọn được giữ lại. Hôm sau nó là thêm
   một ứng viên: các bước chờ cuối được chỉnh theo giao thông thật, simulator kiểm tra, rồi chấm như mọi phương án.
- Luật "không thua phương án 1 hôm nay về loại" giữ nguyên. Ngày cuối vẫn chỉ so hôm nay.
- Ghi `steady_log`: phương án được chọn mỗi ngày; số phận của ứng viên `carry` (không hợp lệ, thua hôm nay, thua,
  được giữ).

## Dự đoán

- Tỷ lệ ngày chọn phương án khác phương án 1 thấp hơn E019.
- C1, C2 không giảm ở tầng nào; số phần tăng nhẹ ở tầng A (nơi E031 và E029 cho thấy chọn sai làm mất phần).
- Thời gian mỗi ngày tăng (rollout chạy 2 lần), dự kiến vẫn trong ngân sách 0,8 × `daySeconds`.

Đây là bước 1. Bước 2 (chơi thử tới hết trận, kịch bản giao thông tốt/xấu, bỏ luật loại sớm theo hôm nay) chỉ làm
khi bước 1 cho thấy chọn ít nhiễu hơn có ích.
## Tiêu chí (giống E028, khoá trước khi chạy)

Đơn vị so sánh là **map** (gộp 6 seed 0–5 bằng cách cộng (C1, C2, C3) rồi so theo thứ tự từ điển). Nhánh này chỉ khác
E019 ở một tính năng, cùng seed, cùng bộ đề. Chấm bằng `python3 -m jpbench.arms results/arms --seeds 0,1,2,3,4,5`. Nhánh chạy **một mình**, 30 trận song song, như mốc E019 (bài học E029–E032).

**Qua vòng dev** khi đạt cả 5 điều:
1. Hợp lệ 100% trên `dev` + `lowtune`, mọi seed.
2. Không map nào giảm C1.
3. Tổng C2 không giảm ở tầng nào (A, B, S, LOW).
4. Số map thắng > số map thua, sign test hai phía p ≤ 0,05, với ít nhất 8 map khác nhau (ít hơn thì
   `inconclusive`, không thăng hạng).
5. Ngày chậm nhất ≤ 50% `daySeconds`, đo trên laptop với `--jobs 1` trước khi thăng hạng. Thời gian trên server (30
   trận song song) chỉ để theo dõi: ở đó chính E019 cũng có ngày tới 70%.

**Bác bỏ** khi vi phạm bất kỳ điều 1–3 hoặc 5, hoặc số thua ≥ số thắng.

Qua vòng dev thì mới mở `lowho` và `holdout` một lần (có `--reason`): số thắng ≥ số thua, không map nào giảm C1
hoặc C2. Mức nhiễu của E019 (seed 3–5 so với 0–2: 50 W / 34 L theo map) cho biết mức thắng/thua do may rủi; kết quả nhánh
chỉ có ý nghĩa khi vượt rõ mức đó.

Các nhánh chạy **độc lập**, mỗi nhánh so với E019. Nếu nhiều nhánh cùng qua, thí nghiệm ghép sẽ có
PROTOCOL riêng; không cộng kết quả các nhánh với nhau.
