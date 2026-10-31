# E008: Lộ trình có nhìn trước ngày mai (phủ chuỗi), báo cáo

- **Trạng thái: rejected** theo cổng đã khoá trước. Không mở holdout, không chạy trên server.
- **Commit đo:** `60662b4` (sạch). Fingerprint: practice `a8ca2020c80d9330`, mock `687e21d900f38b56`, dev `2d82b50941c62751`.
- **Điều kiện đo không lý tưởng:** trong lúc chạy dev, các ứng dụng khác (game, trình duyệt) chiếm phần lớn CPU (load average lên tới 137 trên 8 nhân). Ứng viên chậm hơn champion khoảng 2–3,5 lần nên chạm chốt thời gian (40% `daySeconds`) ở 75 ngày, thuộc 32 lượt chạy (9/36 đề dev A, 3 đề stress, practice Q01). Champion không bị cắt lần nào. Kết luận vẫn giữ nguyên khi bỏ các đề bị cắt (xem dưới).

## Kết quả

`planner_la` so với `planner_rr200` (trung bình 3 seed mỗi đề):

| Phần | W / L / T | p |
|---|---|---|
| **dev A + B** | **15 / 12 / 21** | **0,70** |
| — A nhiên liệu 160–282 / 283–406 / 407–530 | 5/4 · 4/2 · **1/2** | |
| — B nhiên liệu 60–149 / 150–240 | 5/1 · **0/3** | |
| dev A + B, bỏ các đề có lượt bị cắt | 11 / 10 / 18 | 1,0 |
| dev S | 2 / 2 / 8 | 1,0 |
| practice | 3 / 3 / 2 | 1,0 |
| mock | 3 / 4 / 1 | 1,0 |

Hợp lệ 100%. Số phần / trần chặt: dev A 0,664 → 0,663, dev B 0,657 → 0,658. Loại theo ngày / trần chặt: dev A 0,9988 → 0,9988, dev B 0,9824 → 0,9861.

Đề chính thức (trung bình 3 seed, loại theo ngày / số phần):

| Bản đồ | Champion | Ứng viên |
|---|---|---|
| Q03 (nhiên liệu 161) | 187,7 / 395 | **193,7** / 397 |
| Q04 (203) | 199,7 / 499 | 199,3 / **453** |
| Q06 (208) | 150,0 / 561 | 149,7 / 560 |
| Q01 | 199,0 / 585 | 198,7 / 580 |
| Q09 | 149,7 / 500 | 150,0 / 488 |
| mock Q18 (68) | 101,0 / 129 | **102,7** / 124 |
| Các bản đồ khác | gần như không đổi | |

## So với dự đoán

| # | Dự đoán | Kết quả |
|---|---|---|
| 1 | Loại theo ngày không giảm trên bản đồ chính thức nào; tăng ở ≥ 2/3 bản đồ Q03, Q04, Q06 | **Sai:** chỉ Q03 tăng (+6); Q01, Q04, Q06 giảm nhẹ (−0,3) |
| 2 | Thắng chủ yếu nhờ `cumulative`, thua chủ yếu do `servings` | Một phần: trận quyết định bởi `servings` 15, bởi `cumulative` 12, cả hai chiều |
| 3 | Số phần dev A giảm ≤ 0,03 | Đúng: gần như không đổi |
| 4 | Thời gian ≤ 25% `daySeconds` | **Sai:** chạm chốt 40% ở 75 ngày (một phần do máy bận) |

## Phân tích

1. **Nhìn trước ngày mai sửa được đúng ca đã chẩn đoán:** Q03 tăng 6 loại theo ngày, mock Q18 tăng 1,7. Vậy cơ chế "kết thúc ngày sai chỗ trước một ngày ngắn" là có thật.
2. **Nhưng ở mọi nơi khác, nó thêm nhiễu.** Ước lượng ngày mai là chèn rẻ nhất không có tìm kiếm, nên khác nhau giữa các lời giải chỉ vì cách chèn tham lam, chứ không phản ánh thật khả năng phủ chuỗi ngày mai. Vì số loại hai ngày đứng trước số phần trong cách so sánh, tìm kiếm bị kéo theo nhiễu đó. Kết quả là thắng thua gần như tung đồng xu trên dev (15/12), và có những mất mát rõ như Q04 (−46 phần).
3. **Chi phí thời gian cao:** khoảng 2–3,5 lần, khiến tìm kiếm dễ bị cắt khi máy bận. Đây cũng là rủi ro trong trận thật.
4. Champion vẫn có điểm yếu ở ngày ngắn. Cách sửa cần một tín hiệu **ít nhiễu hơn** và **chỉ bật khi có nguy cơ thật**.

## Quyết định

- **Rejected.** Champion giữ nguyên `planner_rr200`. Ghi vào REJECTED: nhìn trước số chuỗi ngày mai bằng ước lượng chèn rẻ nhất, đặt trước số phần trong cách so sánh.
- Ý tưởng mới (E009), không vá trong E008:
  - Chỉ bật khi ngày mai **thực sự có nguy cơ** không phủ đủ chuỗi (ước lượng của lời giải hiện tại < số chuỗi), và chỉ dùng như **ràng buộc không được làm tệ hơn** thay vì mục tiêu để tối đa hoá.
  - Hoặc thay ước lượng bằng một chỉ số ổn định hơn: tổng khoảng cách từ nơi kết thúc tới các chuỗi, so với số bước ngày mai.
- Công cụ: `bench` giờ in tiến độ khi chạy lâu.
