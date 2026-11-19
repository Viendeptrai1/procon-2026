# HANDOFF.md

> Claude ghi. Chỉ giữ vòng hiện tại; vòng mới thì ghi đè.

**Vòng:** 8 (E022, theo REVIEW vòng 7: 3 việc tiếp theo)
**Commit bàn giao:** chưa có. Người dùng tự commit; hash ghi bổ sung sau.
**Thí nghiệm:** `experiments/E022_cases/` (REPORT.md mục "Vòng 8"); HANDOFF vòng 7 ở `HANDOFF_vong7.md`.

**Không làm:** không server/`fetch`/`submit`/`test-conn`, không `holdout`/`lowho`/`final`, không seed 20261116, không đổi ngưỡng 0.944/1.122 hay protocol, không sinh lô bản đồ mới, không đụng TASK.md (E020), R-017..R-025 chưa đóng. R-033 chưa đóng.

## Đã làm
1. **Runner nối lô** (`src/lab/instances.py::load_for_runner`, `benchmark.py` tham số `keys`, `scripts/run_lab.py`): bench `--set case_batch_draft1_seed0 -q <tên|case|key>`; record có `benchmark_instance_key`, kết quả có khối `batch`; `compare --by layer`. Tập thường không đổi. Test: `tests/test_runner_batch.py` (7).
2. **R-048**: `r033_analysis.same_rows` so cả hàng; test phản ví dụ; kết quả phân tích giống hệt.
3. **Vòng v3** (`PROTOCOL_v3.md` + `results/PROTOCOL_v3.sha256`, viết trước khi chạy; `design_v3.py` stage dev/lock/confirm, không ghi đè): chọn V3b (trung bình 5% xa nhất, probe tham chiếu 20261118). Dev 20261115: điểm 0.942 < v2 1.023. Khoá `cases_v3_draft.json` hash 3973de59…347b. Xác nhận một lần trên 20261201–05: **v3 đạt 5/5** (v2: 2/5) → chấp nhận theo quy tắc ≥4/5. Test: `tests/test_design_v3.py` (5).

Toàn bộ pytest: 259 đạt.

## Cần Codex xem
- Quy tắc/protocol v3 có hợp lệ không; v3 tối ưu trên probe tham chiếu còn đối chứng ngẫu nhiên: "tốt hơn ngẫu nhiên", không phải "phủ đủ".
- Seed 20261201–05 đã nhìn thấy; nếu cần xác nhận tiếp phải dùng seed mới.
- `cases_v3_draft.json` mới chỉ có vector L3 + chỉ số pool; chưa thành case đầy đủ/lô bản đồ. Việc đó chỉ làm khi người dùng đồng ý.
