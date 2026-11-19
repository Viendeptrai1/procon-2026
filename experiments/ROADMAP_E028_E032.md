# Lộ trình cải thiện E019 (E028–E032)

Người dùng đồng ý ngày 2026-11-19. Mỗi thí nghiệm chỉ thử một ý, theo đúng `context/solution_process.md`:
PROTOCOL → `tune` (thăm dò) → `dev` (quyết định) → `lowho`/`holdout` (mở một lần) → server → REPORT. Thứ tự dưới
đây là thứ tự làm. Thí nghiệm sau xây trên champion mới nếu thí nghiệm trước được chấp nhận.

| Thứ tự | Thí nghiệm | Điểm yếu nhắm tới | Lợi kỳ vọng | Công sức | Rủi ro |
|---|---|---|---|---|---|
| 1 | **E028** Chọn đội hình xe (0 xe tiếp nhiên liệu, hoặc 1 xe ở từng vị trí) bằng cách chơi thử cả trận | W1: quy tắc `need` cố định | C2 ở nhóm thừa xăng hoặc ít xe; +10–20% số phần trên khoảng 3% bản đồ | Thấp | Thấp |
| 2 | **E029** Chấm ứng viên tốt hơn: kịch bản giao thông (giữ nguyên, hoặc tải mình + tải nền suy từ trạng thái hiện tại), tầm nhìn 2–3 ngày, quy tắc thách đấu không giảm C1/C2, so C2 với cả pool | W2: rollout xếp sai (K012, K066) | Lấy lại phần lớn 10 trận mất loại và một phần 89 trận mất số phần so với E013 | Trung bình | Trung bình |
| 3 | **E030** Chặn loại không tới kịp: cận tiếp cận từng loại từ vị trí cuối ngày so với `daySteps` ngày mai; sinh ứng viên bố trí lại xe; dừng thử seed khi đã chứng minh không tới kịp (làm cụ thể E009) | W3: ngày ngắn (K026, K033, K069, K091) | Giảm số trận hụt C2 (25 → khoảng 10 trên case_batch) | Trung bình | Thấp |
| 4 | **E031** Định tuyến kiểu ALNS: gỡ chuỗi (SISR), gỡ liên quan (Shaw), gỡ giá trị biên thấp; chèn regret-k; chấp nhận kiểu record-to-record; đánh bóng 2-opt/or-opt/cross; chế độ đường đi xuyên spot; đánh giá theo từng tuyến để nhanh hơn | W4: định tuyến chạm trần (0,842 cận) | +1–3% số phần trên mọi tầng | Cao | Trung bình (thời gian) |
| 5 | **E032** Lịch xe tiếp nhiên liệu k ≤ 3–4 điểm dừng có giờ đi, hẹn gặp như một sự kiện trong tuyến; 2 xe tiếp nhiên liệu trên map rất lớn và ít xăng | W5: tầng ít xăng | `lowho`, mock Q18, jp_final | Cao | Cao (C2 theo ngày) |

Hạ tầng hỗ trợ E029/E030: chạy song song các điểm xuất phát, các seed và các rollout trong cùng một trận
(multiprocessing), ngân sách khoảng 50% `daySeconds`. Phép thử 8 so với 2 worker trên Sendai cho thấy thêm CPU đơn
thuần không giúp, nên CPU chỉ dùng cho chấm ứng viên và tầm nhìn.

Quy tắc đo, rút ra từ các lần chạy ngày 2026-11-18 và 19:
- Mỗi so sánh kèm một lần chạy lại champion trên các đề bị ảnh hưởng, để đo nhiễu.
- Báo kết quả theo instance và theo map (gộp các mức giao thông).
- Mức `heavy` cần nhiều seed.
- Hồ sơ kết quả ghi đội hình xe, thời gian thật của từng ngày, và C2 hôm nay của ứng viên tốt nhất so với ứng viên
  được chọn.

Căn cứ: `data/results/e019_case_study_20261116/REPORT.md`, `data/results/comparison_jp_sendai_seed0/REPORT.md`,
`data/results/server_sendai_workers_ab/REPORT.md`, `data/results/comparison_e027_v0_seed0/REPORT.md`,
`docs/research/procon37_japan_top_teams.md`.
