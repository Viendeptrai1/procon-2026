# E065: giá trị của việc biết chính xác kế hoạch đối thủ (oracle)

Ngày viết: 2026-12-09, trước khi chạy. Máy: M5. Người dùng duyệt chuỗi E065 → E066 → rollout bền vững.

## Câu hỏi

Trong trận nhiều đội, các đội chỉ tương tác qua giao thông ([reading map, góc nhìn đối kháng](../../docs/books/notes/hexudon_reading_map.md)). Giao thông hôm nay đã biết. Thứ ta phải đoán là giao thông **ngày mai**, phụ thuộc vào kế hoạch hôm nay của đối thủ. Hiện engine giả định "giao thông giữ nguyên"; riêng ngày 0 nó dùng một prior lấy từ chính kế hoạch của ta.

**Nếu biết chính xác** đối thủ đi đâu hôm nay, ta hơn được bao nhiêu? Đó là trần của mọi mô hình đối thủ (E066, ML, …). Thí nghiệm này chỉ để đo, không đổi champion.

## Cách đo

- **Code** (commit kèm PROTOCOL này):
  - `run_match(..., oracle_seats=(0,))`: mỗi ngày các đội khác giải và đi trước; ghế 0 nhận tổng bước dừng thật của họ trên từng ô đường (hôm nay cộng hôm qua) qua `exo_next`.
  - Engine C++ dùng số đó để tính giao thông ngày mai **cho từng ứng viên**, theo đúng luật: (đối thủ + bước dừng của ứng viên + bước dừng hôm qua của ta) / số đội.
  - Các ngày xa hơn vẫn dùng mô hình cũ. Khi không có `exo_next`, engine chạy y như v5.2.1.
- **Map và nhánh champion:** y hệt cổng E063, đọc lại từ `../E063_short_day_boost/results/`:
  - G1: `base` + `steps_swing`, rep 101–108, 4 profile V1, N4, 3 × v5.0 (64 cặp).
  - G3: `base`, rep 101–104, V3_med + V3_hard, N10, đối thủ mặc định (8 cặp).
- **Nhánh oracle:** `CHAMPION` cộng `--oracle`.

## Quy tắc quyết định (chốt trước)

Gộp G1 + G3 (72 cặp; so (C1, C2, C3) của ta theo thứ tự từ điển):
- **"Trần cao", làm E066 (mô hình đối thủ đi như ta):** thắng − thua ≥ 7 (≈ 10% số cặp), **và** tổng ΔC3 ≥ +0,5% tổng suất của champion **hoặc** tổng ΔC2 ≥ +3.
- **"Trần thấp", bỏ E066:** không đạt điều trên. Chuyển sang rollout bền vững, và ghi rõ là ngay cả biết trước đối thủ cũng không đáng.

Oracle chỉ cho biết **ngày mai**; các ngày sau vẫn phải đoán. Vì vậy đây là trần của một mô hình đối thủ 1 ngày, đúng phạm vi E066 định làm.

## Lệnh

[run.sh](run.sh): chờ cổng E064, chạy `g1_oracle` và `g3_oracle`, rồi [analyze.py](analyze.py) in VERDICT.

## Sửa thứ tự chạy (2026-12-09, khoảng 11:05, trước khi có kết quả)

Cổng E063 đã rút, nên chính hàng đợi E065 chạy các nhánh champion g1 và g3, với lệnh y hệt `../E063_short_day_boost/run_gate.sh`, và lưu vào `../E063_short_day_boost/results/`. Thứ tự: g1_champ, g1_oracle, g3_champ, g3_oracle. Quy tắc quyết định không đổi.

## Hoãn (2026-12-09 11:15, trước khi có nhánh oracle nào)

Người dùng yêu cầu ưu tiên kết quả nhanh: E067 (ứng viên v5.3-A) chạy trước. Nhánh champion g1 vẫn chạy cho xong, vì E067 cần nó. Các nhánh oracle và g3 chạy sau, quy tắc quyết định không đổi.

## Amendment 2026-12-09: arms on Modal

Every arm runs on Modal so pairs never mix platforms. The champion G1 arm is E067's `g1_champ_modal` (same maps, rivals and parameters). G3 runs both arms on Modal. Maps, gates and the decision rule are unchanged. Script: `run_modal.sh`.
