## Nhiệm vụ

> Người dùng ghi.

E028: chọn loại xe (0 xe tiếp nhiên liệu, hoặc 1 xe ở từng vị trí) bằng cách chơi thử cả trận, thay cho quy tắc
`need` cố định của E019.

Vì sao: khi đối chiếu với Sendai gốc (`data/results/comparison_jp_sendai_seed0/REPORT.md`), Sendai chọn 0 xe tiếp
nhiên liệu ở 13/400 instance và thắng E019 cả 13: C2 đạt trần ở K055 và K069, C3 tăng 14–23% ở các map thừa nhiên
liệu. E014 đã bị bác vì chỉ nhìn ngày 1; sổ REJECTED cho phép mở lại nếu dùng tiêu chí nhiều ngày.

Yêu cầu đã chốt:
- Mọi đội hình phải được so trên cùng số ngày.
- Khi đội hình không đổi, kết quả phải trùng E019 từng bit.
- Thời gian chọn loại xe ≤ 50% `agent_selection_time_limit`.
- Theo quy trình `context/solution_process.md`. PROTOCOL nháp ở `experiments/E028_kinds_rollout/PROTOCOL.md`.
