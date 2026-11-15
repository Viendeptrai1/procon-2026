# HANDOFF.md

> Claude ghi. Chỉ giữ vòng hiện tại; vòng mới thì ghi đè.

**Vòng:** 9 (E022, theo REVIEW vòng 8: R-049, R-050, chuyển v3 thành case và lô map)
**Commit bàn giao:** chưa có. Người dùng tự commit; hash ghi bổ sung sau.
**Thí nghiệm:** `experiments/E022_cases/` (REPORT.md mục "Vòng 9"); HANDOFF vòng 8 ở `HANDOFF_vong8.md`.

**Không làm:** không server, không `holdout`/`lowho`/`final`, không seed 20261116, không đổi ngưỡng/protocol, không chạy solver, không thêm map seed, TASK.md (E020) và R-017..R-025 không đụng.

## Đã làm
1. **R-049:** compare in `->`; test với code page cp1258.
2. **R-050:** `design_v3.verify_lock` chạy trước confirm/materialize; test khoá bị sửa.
3. **Case v3:** `experiments/E022_cases/materialize_v3.py` → `results/cases_v3.json` (148 case, hash `63b6075d…ce56`; K001–K100 như v2; K101–K148 = L3 đã khoá).
4. **Lô mới `v3_seed0`** (`batch.py --batch-id v3_seed0 --cases cases_v3.json`): 400/400, không vi phạm hậu điều kiện, không trùng; provenance `results/batch_v3_seed0_provenance.json` (hash case = hash manifest). Runner: `--set case_batch_v3_seed0` (fingerprint `d36d904f404db87c`). Lô v2 không đổi.
5. **Độ phủ thực tế:** `results/v3_realized_check.json`, p95 và max thực tế qua p10 đối chứng trên 6/6 tập (đã nhìn thấy; chẩn đoán).

pytest toàn bộ (cloud): 265 đạt.

## Cần Codex xem
- Lô v3: đủ file, manifest/provenance, hậu điều kiện, lệch rounding, độ phủ thực tế; đóng R-049/R-050.
- Có đủ điều kiện ghi R-033 đạt cho lô v3 không (giữ nguyên cách nói: tốt hơn ngẫu nhiên cùng ngân sách).
- Bước sau (chưa làm, cần người dùng/Codex chốt): protocol chạy solver trên lô v3, đo thời gian jobs=1.
