# HANDOFF.md

> Claude ghi. Chỉ giữ vòng hiện tại; vòng mới thì ghi đè.

**Vòng:** 11 (E023, theo REVIEW vòng 10: R-054 blocker, R-055 blocker, R-056 major, R-057 minor)
**Commit bàn giao:** chưa có. Người dùng tự commit; hash ghi bổ sung sau.
**Thí nghiệm:** `experiments/E023_solver_protocol/` (PROTOCOL.md mục 3a và "Sửa đổi", REPORT.md); HANDOFF vòng 10 ở `HANDOFF_vong10.md`.

**Không làm:** không server, không `holdout`/`lowho`/`final`, không seed 20261116, không sinh map holdout/fresh (chỉ có file case), không chạy ứng viên/solver nặng, TASK.md (E020) không đụng.

## Đã sửa
- **R-055** `src/lab/compare.py`: `check_result` (mỗi instance đúng một bản ghi cho mỗi seed, không trùng), `collapse_by` yêu cầu đủ mọi mức nhiễu của một case, `compare` yêu cầu hai bên cùng tập instance, `--cand-seeds`. Lỗi `IncompleteResult`. Test: `tests/test_compare_complete.py` (5) gồm đúng ca thiếu `heavy` biến thua thành thắng.
- **R-054** `src/lab/holdout.py` + `run_lab.py`: `holdout-lock` (khóa solver/nhãn/tham số/seed/git sha trên cây sạch) rồi `bench --set case_batch_v3_holdout_seed1 --round R --reason`: cần khóa khớp, cả tập, chưa mở (set, round, nhãn), ghi OPEN trước khi chạy; một holdout một vòng; web và `build_viewer.py` từ chối nạp. Lô holdout đã đăng ký trong `BATCHES` (352) nhưng chưa sinh. Test: `tests/test_holdout_lock.py` (9).
- **R-056** `materialize_v3.py --holdout` → `results/cases_v3_holdout.json` (136 case, không L1; 352 instance); lệnh sinh trong protocol sửa lại; báo cáo bốn tầng `run_lab.py gap`; dev nhiều seed qua `--cand-seeds`. Test: `tests/test_holdout_cases.py` (3), `tests/test_gap_report.py` (5).
- **R-057** `--unit case` chỉ nhận `--by layer`, `--by scenario` báo lỗi. Test trong `tests/test_compare_unit.py`.

pytest toàn bộ (cloud): 295 đạt.

## Cần Codex xem
- Chuỗi khóa/mở có đủ chặn mở lại holdout không (ràng buộc nằm trong mã; `HOLDOUT_LOG.md` là nhật ký thêm vào, người dùng có thể sửa tay, nên không phải bằng chứng chống giả mạo).
- Cờ đỏ của `gap` là báo cáo, không tự quyết.
- `PROTOCOL.md` đã sửa trước khi chạy ứng viên đầu tiên (mục "Sửa đổi" ghi hash cũ).
