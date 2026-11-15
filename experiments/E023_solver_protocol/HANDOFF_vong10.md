# HANDOFF.md

> Claude ghi. Chỉ giữ vòng hiện tại; vòng mới thì ghi đè.

**Vòng:** 10 (E023, bước 3 chống overfit; sau khi Codex nghiệm thu E022: R-049..R-053 đóng, R-052 là giới hạn công bố)
**Commit bàn giao:** chưa có. Người dùng tự commit; hash ghi bổ sung sau.
**Thí nghiệm:** `experiments/E023_solver_protocol/` (PROTOCOL.md + `PROTOCOL.sha256`, REPORT.md); HANDOFF vòng 9 ở `experiments/E022_cases/HANDOFF_vong9.md`.

**Không làm:** không server/`fetch`/`submit`/`test-conn`, không `holdout`/`lowho`/`final`, không seed 20261116, không đổi lô v3 / thiết kế / ngưỡng, không chạy `planner` hay solver nặng, không sinh lô holdout, TASK.md (E020) không đụng.

## Đã làm
1. **PROTOCOL.md (đặt trước):** lô đóng băng fingerprint d36d904f404db87c; **đơn vị phân tích là case (148)**; tầng dev / practice+mock / holdout hình học `v3_holdout_seed1` (map seed 1, L2–L4, **chưa sinh**, mở một lần mỗi lần thăng hạng) / `fresh` tham số; tiêu chí chấp nhận/bác bỏ mặc định; seed solver 0,1,2; thời gian đo trên laptop jobs=1 ≤ 30% daySeconds; nhiễu v1 gắn nhãn stress, bảng độ nhạy bỏ 7 case heavy vượt cận (R-052).
2. **Công cụ:** `compare --unit case` (`src/lab/compare.py::collapse_by`, `scripts/run_lab.py`): 4 mức nhiễu của một map là một cặp. `tests/test_compare_unit.py` (4).
3. **Kiểm tra đường ống:** `wait` và `greedy` trên 400 instance: greedy hợp lệ 400/400, distinct/brands 1.000, cumulative/ceiling 0.737; greedy vs wait **148 W / 0 L / 0 T** theo case (`REPORT.md`; git `+dirty`, chỉ kiểm đường ống).

## Cần Codex xem
- Protocol có chống overfit đủ chưa; ngưỡng mặc định (W>L p≤0,05 trên 148 case, không thua đa số ở lớp nào, ≤2 case thua ở tiêu chí 1–2) có hợp lý không.
- Giới hạn đã nêu: holdout hình học dùng lại vector tham số (kiểm hình học/seed, không kiểm không gian tham số; việc đó của `fresh`).
- Chờ người dùng chốt trước khi chạy ứng viên đầu tiên: champion nào, ngưỡng thời gian 30%, có sinh holdout ngay không.
