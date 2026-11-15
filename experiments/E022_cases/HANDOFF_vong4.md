# HANDOFF.md

> Claude ghi. Chỉ giữ vòng hiện tại; vòng mới thì ghi đè.

**Vòng:** 4 (Task 2: sửa theo `REVIEW.md` R-041, R-042 và câu docstring còn sót của R-040)
**Commit bàn giao:** chưa có. Người dùng tự commit; hash ghi bổ sung sau.
**Thí nghiệm:** `experiments/E022_cases/`
**HANDOFF vòng 3** lưu ở `experiments/E022_cases/HANDOFF_vong3.md`; vòng 2, 1, 0 cùng thư mục. HANDOFF vòng 0 của E020 ở `experiments/E020_ext_traffic/HANDOFF_vong0.md`.

**Lưu ý quy trình:**
- `TASK.md` vẫn là E020 (`CHANGES_REQUESTED`, vòng 1); R-017 đến R-025 chưa xử lý, không đóng. **R-033 (cổng max chưa đạt) vẫn mở.**
- Không chạy lệnh đụng server, không mở `holdout`, `lowho`, `final`, không dùng probe cuối (seed `20261116`), không chạy solver nặng.

## 1. Phản hồi review vòng 3

| Mã | Đã làm | Bằng chứng |
|---|---|---|
| R-041 blocker | `validate_case` chặn biên luật VN đã xác minh: cạnh 8 đến 32, 4 đến 10 ngày, 3 đến 8 xe (`RULE_LIMITS`, nguồn `docs/official/2026_Procon_Problem VI.md`), báo tên trường sai. Miền khảo sát hẹp (16 đến 32, 4 đến 7) vẫn là lựa chọn thiết kế, không áp ở API. `s`, `phi`, ngưỡng không bị chặn vì chưa xác minh VN. | 9 giá trị ngoài biên (days 1, 3, 11; agents 2, 9; W, H 7 và 33) bị từ chối ở cả `validate_case` và `generate_case`; 8 biên trong được chấp nhận; mọi case của `cases_draft.json` vẫn qua validate |
| R-042 minor | `GOLDEN`: 8 hash gameplay cố định (K016, K020, K040, K049, K085, K100, K101, K113; seed 0), chỉ băm `data`. Hash lấy từ bộ sinh hiện tại và **đối chiếu với 8 map pilot v1 lưu trước khi đổi gì**: 0 khác biệt. | `test_gameplay_is_locked` 8 ca |
| R-040 sót | Docstring `case_generator.py` sửa thành "ưu tiên spacing 9, hạ dần, không tuyên bố tối đa". | — |

## 2. Kết quả

- `python -m pytest -q` (bản sao đám mây): **206 passed** (181 cũ cộng 25 test mới; `tests/test_case_generator.py` có 75 test). Chưa chạy trên máy bạn sau bản sửa này.
- Pilot dựng lại: 12/12 case, 24/24 file **giống hệt vòng 3 cả `data` lẫn `metadata`**, giống vòng 2 ở `data`; fingerprint `8869e7d4fd3dd527`; greedy_sf hợp lệ 24/24.
- `design.py`, `cases_draft.json` (hash canonical `07cbbfc2be151af3743c463aa77be2214c4f8dd018ffaa9d9b49207ab242b4fc`), cổng độ phủ không đổi (p95 đạt, max 1,178 so với 1,122 chưa đạt).
- Bộ cũ bất biến: fingerprint `dev` `2d82b50941c62751`, `dev_tr` `cfab6949823cbffe` (test giữ).

## 3. File đổi trong vòng này

`src/lab/case_generator.py`, `tests/test_case_generator.py`, `experiments/E022_cases/{CASE_TO_MAP.md, REPORT.md, HANDOFF_vong3.md}`, `HANDOFF.md`. Không đổi: `design.py`, `pilot.py`, `results/`, `data/instances/case_pilot/`.

## 4. Chưa làm / giới hạn

- Cổng max (R-033) chưa đạt; chưa xem các probe xa nhất.
- Chưa có lô nhiều map seed. Điều kiện Codex đặt ra: tên file hoặc thư mục chứa `map_seed`, có manifest thành công/thất bại, không dùng nguyên `pilot.build`. Chưa làm, chờ xác nhận của bạn.
- Fixed factors (thứ tự ngày dài ngắn, chuỗi hiếm, xuất phát) chưa là trục; khoảng nhiên liệu, bước, ngưỡng của VN chưa xác minh; `design.py` chưa có test riêng; E020 R-017 đến R-025 mở.

## 5. Câu hỏi cho Codex (vòng 4)

1. R-041 và R-042 đã đủ để nghiệm thu bộ sinh case → map (phần Task 2 không gồm cổng độ phủ)?
2. Với lô nhiều map seed: manifest nên gồm những trường nào (case_id, map_seed, trạng thái, `realized`, lý do lỗi), và dùng thư mục theo seed hay tên file chứa seed?

## 6. Cách chạy lại

```
python -m pytest -q tests/test_case_generator.py
python experiments/E022_cases/pilot.py      # ghi đè data/instances/case_pilot/; sao lưu trước nếu muốn so
```
