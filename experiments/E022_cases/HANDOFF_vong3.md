# HANDOFF.md

> Claude ghi. Chỉ giữ vòng hiện tại; vòng mới thì ghi đè.

**Vòng:** 3 (Task 2: sửa bộ sinh case → map theo `REVIEW.md` R-037 đến R-040, kiểm lại pilot)
**Commit bàn giao:** chưa có. Người dùng tự commit; hash ghi bổ sung sau.
**Thí nghiệm:** `experiments/E022_cases/` (REPORT.md, CASE_TO_MAP.md, constraints_sources.md, design.py, pilot.py, results/)
**HANDOFF vòng 2** lưu ở `experiments/E022_cases/HANDOFF_vong2.md`; vòng 1, vòng 0 cùng thư mục. HANDOFF vòng 0 của E020 ở `experiments/E020_ext_traffic/HANDOFF_vong0.md`.

**Lưu ý quy trình:**
- `TASK.md` vẫn là E020 (`CHANGES_REQUESTED`, vòng 1). **R-017 đến R-025 chưa xử lý**; không đóng nhận xét nào của E020. **R-033 (cổng max chưa đạt) vẫn mở**, không đóng chỉ vì bộ sinh và test qua.
- Không chạy lệnh đụng server, không mở `holdout`, `lowho`, `final`, không dùng probe cuối (seed `20261116`), không chạy solver nặng. Chỉ chạy `greedy_sf` một lần để kiểm map chơi được.

## 1. Phản hồi review (R-037 đến R-040)

| Mã | Đã làm | Test / bằng chứng |
|---|---|---|
| R-037 blocker | `validate_case` chạy trước khi sinh: kiểu và phạm vi số nguyên, `1 ≤ brands ≤ spots`, `busy < jam`, `s`, `phi`, `t` hữu hạn, `terrain` bốn tỉ lệ tổng 1, spot + xe ≤ số ô. Sau khi sinh kiểm lại số điểm bán, số loại, số xe, kho = số xe; sai thì ném `CaseNotRealizable`. | 13 kiểu case sai bị từ chối (gồm `brands = spots + 1`, test khẳng định thông báo nhắc brands); mọi case của `cases_draft.json` qua validate |
| R-038 major | Một schema metadata cho cả tổng hợp và L1: `case_id`, `case_hash`, `layer`, `origin_kind`, `map_seed` (null cho L1), `case_generator_version`, `realized` (L1 đo từ file nguồn). | Test metadata cho 2 L1 sau `make_variant` (quiet, heavy) và cho case tổng hợp. `pilot_report.json`: `realized` có ở 12/12 case, không còn null |
| R-039 major | Case L1 có `config_sha256` = băm map, điểm bán và kho, bước và giây ngày, nhiên liệu, hai ngưỡng, thời gian chọn xe, các danh sách xuất phát (không gồm tên, id, `players`, `traffic`). `wrap_real` kiểm cả hai băm; `case_hash` của L1 gồm `config_sha256`. `design.py` dùng cùng hàm `config_hash`. | Đổi nhiên liệu, bước ngày, giây ngày, busy, jam, ô xuất phát đều bị từ chối; băm bỏ qua `game_id`, `players`, `traffic` |
| R-040 minor | CASE_TO_MAP và constraints_sources đổi thành "ưu tiên 9, hạ dần khi tìm kiếm có giới hạn không đặt được, ghi giá trị thực". | — |
| Điểm mở: N cho L1 | Chính sách ghi vào CASE_TO_MAP mục 3: **N = 46 cho toàn bộ benchmark nhiễu**; 47 chỉ là thông tin nguồn. | — |

## 2. Kiểm lại pilot

Dựng lại 12 case, 24 file, so với bản cũ:

- **Gameplay (`data`) giữ nguyên 24/24 file; fingerprint vẫn `8869e7d4fd3dd527`.** Chỉ `metadata` đổi.
- Khoảng cách E021 tới map thật và `dev`, danh sách đặc trưng ngoài miền, bản đồ gần nhất: trùng bản cũ. `greedy_sf` hợp lệ 24/24, kết quả giống bản cũ (không dùng xếp hạng).
- **Một lỗi mình tự gây rồi bắt được:** lần đầu mình đưa `CASE_GENERATOR_VERSION` vào chuỗi seed; nâng lên 2 làm đổi gameplay 20/24 file. Sửa: seed dùng hằng số riêng `RNG_TAG = 1`, phiên bản 2 chỉ thêm kiểm tra và metadata. Test hiện **chưa** khóa tính bất biến này (chỉ so thủ công với bản cũ); đề xuất ở mục 5.
- `pilot.build` giờ chỉ xóa `CASE_*.json` của chính nó.
- `cases_draft.json`: nội dung giống hệt trừ trường mới `config_sha256` ở 12 case L1; hash canonical mới `07cbbfc2be151af3743c463aa77be2214c4f8dd018ffaa9d9b49207ab242b4fc` (cũ `d1dc2409…`, trùng hash Codex tái tạo). Cổng không đổi: p95 đạt, max 1,178 so với 1,122 chưa đạt (R-033 mở).

## 3. Kiểm tra đã chạy (bản sao đám mây)

`python -m pytest -q`: **181 passed** (146 cũ cộng 35 test mới; `tests/test_case_generator.py` có 50 test). Fingerprint `dev` `2d82b50941c62751` và `dev_tr` `cfab6949823cbffe` giữ nguyên. Chưa chạy lại trên máy bạn sau bản sửa này.

## 4. Chưa làm / giới hạn

- Cổng max (R-033) chưa đạt; chưa xem các probe xa nhất, chưa thêm case có chủ đích vào các góc xa.
- Chưa có lô nhiều map seed: tên file chỉ có `case_id`, cần tên hoặc thư mục theo `map_seed` kèm manifest trước khi mở rộng, đúng như review.
- Fixed factors (thứ tự ngày dài ngắn, chuỗi hiếm, xuất phát) vẫn chưa là trục; khoảng giá trị nhiên liệu, bước, ngưỡng của VN chưa xác minh.
- `design.py` chưa có test riêng. E020 R-017 đến R-025 mở.

## 5. Câu hỏi cho Codex (vòng 3)

1. Bộ validate và hậu điều kiện hiện tại đã đủ chặt chưa (thiếu kiểm tra nào, ví dụ khoảng giá trị `s`, `phi`)?
2. `config_sha256` gồm đúng tập trường luật đọc chưa; có nên gồm thêm `players`/`teams` count?
3. Có cần test khóa tính bất biến gameplay (ví dụ băm `data` của vài case ở seed 0) trước khi mở nhiều seed không?
4. Có cho phép bước tiếp theo: batch nhiều map seed có manifest, chỉ đo realized coverage và tỷ lệ placement thất bại (chưa chạy solver nặng)?

## 6. Cách chạy lại

```
python experiments/E022_cases/design.py
python experiments/E022_cases/pilot.py        # ghi data/instances/case_pilot/ và results/pilot_report.json
python -m pytest -q tests/test_case_generator.py
```
Không cần mạng, không cần solver nặng. `pilot.py` ghi đè bộ `case_pilot`; muốn so với bản cũ thì sao lưu trước.
