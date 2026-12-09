# E070: trần của hàm giá trị (rollout tới hết trận)

Ngày viết: 2026-12-09, trước khi chạy. Máy: **M5** (người dùng yêu cầu chỉ chạy M5), cả hai nhánh trên M5.

## Câu hỏi

Nên đầu tư học hàm giá trị (dữ liệu tự đấu, mạng hoặc hồi quy) không? Một hàm giá trị học được chỉ xấp xỉ "kết quả nếu chơi tiếp tới hết trận". Nếu thay đuôi 2–3 ngày có giảm dần (0,72 / 0,32 / 0,12 / 0,05) + value head bằng **rollout thật tới hết trận, trọng số bằng nhau** mà không lời, thì một hàm giá trị học được cũng khó lời hơn.

## Nhánh

- `champ`: CHAMPION, `time_limit=50` (để không ngày nào chạm hạn giờ khi máy tải; kết quả tất định).
- `full`: như trên + `full_horizon=True`: Phase 2b luôn rollout tới hết trận (bỏ giới hạn 2 ngày), mọi ngày trọng số 1,0.

Bộ `tune` (30 map, một đội; chỉ dùng để dò, không quyết định thăng hạng). Seed 0.

## Quy tắc đọc (chẩn đoán)

- **Còn trần** nếu `full` hơn `champ` ít nhất +1,0% C3 (hoặc +2 C2) **và** thắng > thua với p ≤ 0,10. Khi đó mới viết phương án học hàm giá trị (E071).
- Ngược lại: **trần thấp**, không mở hướng học hàm giá trị.
- `full` không phải ứng viên thi (thời gian mỗi ngày lớn); chỉ dùng để đo.

## Lệnh

[run.sh](run.sh)
