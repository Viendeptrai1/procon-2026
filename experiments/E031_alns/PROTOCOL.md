# E031: ruin-and-recreate kiểu ALNS (bước 1)

**Trạng thái:** khoá trước khi chạy, ngày 2026-11-19. **So với:** E019. **Tham số nhánh:** `alns=true regret=true`
(mặc định `rrt=0.03`, `alns_react=0.2`, `alns_segment=20`).

## Giả thuyết

E019 chạm khoảng 0,84 cận số phần. Vòng ruin-and-recreate hiện chọn toán tử gỡ ngẫu nhiên đều và chỉ nhận phương
án không tệ hơn, nên dễ kẹt. Bước 1 của ALNS (trọng số toán tử thích nghi, chấp nhận record-to-record, chèn
regret-2, thêm toán tử gỡ chuỗi) với **cùng số vòng (200)** sẽ tăng C3 1–3% mà không giảm C1/C2.

## Cơ chế (đã code, trong `_plan` và `DayRoutes`)

- 4 toán tử gỡ: ngẫu nhiên, cụm không gian, cả tuyến một xe (3 toán tử cũ), và **gỡ chuỗi** (một đoạn liên tiếp
  quanh một spot ở tuyến chứa nó và ở tối đa 2 tuyến gần nhất).
- Chọn toán tử theo trọng số (roulette). Cứ 20 vòng, trọng số dịch 20% về phần thưởng trung bình: 3 nếu ra kỷ lục
  mới, 1 nếu được nhận, 0 nếu bị bỏ; sàn 0,05.
- **Chấp nhận record-to-record:** luôn nhận cải thiện; nhận phương án bằng kỷ lục ở (loại mới, loại) khi số phần
  ≥ (1 − độ lệch) × kỷ lục, độ lệch giảm tuyến tính từ 3% về 0. Kỷ lục giữ như cũ.
- **Chèn regret-2:** trong từng pha xếp hạng, spot có chênh lệch giữa xe rẻ thứ hai và xe rẻ nhất lớn nhất được
  chèn trước.
- Chưa làm ở bước này: gỡ Shaw, gỡ giá trị biên thấp, 2-opt/or-opt, đánh giá theo từng tuyến. Mỗi thứ là một bước
  sau, có PROTOCOL riêng.
- Ghi `alns_log`: trọng số cuối mỗi start.

## Dự đoán

Tác động mọi map (khác E028–E030). Thắng chủ yếu ở C3 trên tầng A. Rủi ro: chấp nhận rộng hơn có thể làm cạn
nhiên liệu trên map ít xăng như E010; tiêu chí 3 (C2 theo tầng, có LOW) chặn trường hợp này. Thời gian mỗi vòng
tăng nhẹ vì regret.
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
