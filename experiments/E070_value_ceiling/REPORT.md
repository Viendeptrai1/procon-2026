# E070 REPORT: trần của hàm giá trị thấp

Máy M5, bộ `tune` (30 map, một đội), seed 0, `time_limit=50`, cả hai nhánh cùng máy.

| Nhánh | C2 | C3 | Số phần / cận trên | Ngày chậm nhất | Hợp lệ |
|---|---|---|---|---|---|
| champion | 4494 | 18335 | 0,8107 | 7,9 s | 30/30 |
| rollout tới hết trận, trọng số bằng nhau | 4494 | 18319 | 0,8100 | 11,8 s | 30/30 |

`full` so với champion: 11 thắng / 13 thua / 6 hòa, p = 0,84, ΔC3 −16 (−0,09%).

**Kết luận theo PROTOCOL: trần thấp.** Đánh giá tương lai bằng chính việc chơi tiếp tới hết trận không hơn đuôi 2–3 ngày có giảm dần + value head hiện tại. Một hàm giá trị học từ dữ liệu tự đấu chỉ xấp xỉ đúng đại lượng này, nên không mở hướng học hàm giá trị (E071 cũ). Cùng với E065 (biết trước đối thủ: +0,18%) và E069 (tìm kiếm gấp 4 và 16 lần: +0,3%, bão hòa), cả ba trục tìm kiếm, đánh giá tương lai và mô hình đối thủ đều đã chạm trần.
