# Tập dượt trận thật trên Mock #14 Q18: nộp đè và thời gian phản hồi (Q7)

- Ngày, server, chế độ: 2026-10-31 khoảng 17:38 +07, hexudon.hairbui76.id.vn, Mock Contest #14 (`is_practice: false`), câu Q18 (`004df232-875a-4ce9-92dd-81cbf8aa8e3b`)
- Đội 58 là đội duy nhất có nộp bài trong lượt chạy này (mọi đội khác `days_submitted = 0`)
- Commit: `c18d6db` cùng các thay đổi chưa commit của `src/lab/live.py`, chạy qua `LiveMatch`. Log đầy đủ ở `runs/20261031_173830_rehearsal_Q18_004df232/` (gitignored)

## Thiết lập

- Vào trận khi cửa sổ chọn xe còn 55 giây. Đọc bản đồ từ `/config` rồi nộp loại xe `[0, 0, 0, 1]` (quy tắc `need`).
- Mỗi ngày (7 ngày, `daySeconds` = 45) nộp hai lần: kế hoạch `greedy_sf` ngay khi thấy ngày mở, rồi kế hoạch của champion `planner_rr200`.

## Quan sát

- `POST /api/game/agent-types` trả `200 {"ok": true, "team_id": "58"}`.
- Mỗi `POST /api/game/actions` trả `200 {"ok": true, "day": d}`. Cả 14 lần nộp đều được nhận.
- `GET /api/game/actions` lưu **một kế hoạch mỗi ngày, kèm `submit_count: 2`**. Kế hoạch được lưu **giống hệt kế hoạch nộp sau** (kế hoạch của champion) ở cả 7 ngày.
- Kết quả của server: `distinct_types 16, cumulative_daily_types 102, total_servings 131, cumulative_response_time 12.0`.
  - Tính bằng simulator trên các kế hoạch của champion, tổng các ngày là 16 / 102 (16+16+14+16+15+10+15) / 131 (19+26+18+24+17+10+17). Kết quả này **khớp đúng** với server. Nếu server dùng kế hoạch an toàn thì điểm sẽ thấp hơn: 98 loại theo ngày, 109 phần.
- Thời gian, tính theo đồng hồ máy mình, với giờ mở ngày = hạn nộp − 45 giây:
  - Mình thấy ngày mới muộn hơn lúc nó mở 0,5–0,9 giây: lúc thấy, `day_deadline_in` chỉ còn 44,1–44,5 giây, do độ trễ của vòng hỏi trạng thái.
  - Khoảng cách từ lúc ngày mở tới lần nộp cuối (theo `submitted_at` của server) là 1,35 / 1,37 / 1,53 / 1,56 / 1,90 / 1,63 / 1,70 giây. Tổng là 11,0 giây.
  - Server ghi 12,0 giây. Con số này khớp nếu server **làm tròn mỗi ngày tới giây gần nhất** rồi cộng lại (1+1+2+2+2+2+2 = 12). Đây mới là giả thuyết, chưa phải kết luận.

## Kết luận

- **Nộp đè được chấp nhận, và kế hoạch nộp sau cùng là kế hoạch được chấm.** Chiến lược "nộp an toàn trước, nộp đè sau" chạy đúng trên server thật.
- **Simulator khớp server ở trận không phải practice**, khi dùng đúng tình trạng đường mà server gửi (xem mục giao thông bên dưới).
- Thời gian phản hồi gần như chắc chắn được đo **từ lúc ngày mở tới lần nộp hợp lệ cuối cùng**. Có thể server làm tròn tới giây cho mỗi ngày. Mỗi lần nộp đè vì vậy làm tăng tiêu chí 4, nhưng tiêu chí này chỉ được xét khi ba tiêu chí trước hòa.
- **Giao thông chia cho số đội trong trận, không phải số đội có chơi (Q4).**
  - Cả 7 ngày, server báo **mọi ô đường đều thông thoáng**: 180 ô, tất cả `status = 0`.
  - Nếu chỉ tính riêng đội 58 với mẫu số 1, simulator cho 21 ô đông đúc từ ngày 2, vì `busyThreshold` = 1 và lưu lượng 2 ngày của đội mình lên tới 4.
  - Mô phỏng lại các kế hoạch đã nộp với mọi đường thông thoáng thì **khớp đúng** vị trí và nhiên liệu của mọi xe ở cả 7 ngày, và ra đúng 16 / 102 / 131.
  - Vậy mẫu số ít nhất là 5, phù hợp với `players` = 46 (số đội đăng ký trong trận), không phải 1 (số đội thật sự chơi). Mẫu số đúng bằng 46 thì chưa chứng minh được.
  - Đây cũng là lý do điểm trên server cao hơn `bench` offline (101 / 129): offline giả định đường bị tắc do chính đội mình.
- Còn chưa biết: server trả gì khi kế hoạch không hợp lệ, và nộp bao nhiêu lần thì bị coi là quá nhiều.
