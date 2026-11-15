# HANDOFF.md

> Claude ghi. Chỉ giữ vòng hiện tại; vòng mới thì ghi đè.

**Vòng:** 5 (Task 2: sinh lô draft 400 instance với 1 map seed, theo hướng Codex cho phép ở vòng 4)
**Commit bàn giao:** chưa có. Người dùng tự commit; hash ghi bổ sung sau.
**Thí nghiệm:** `experiments/E022_cases/` (`batch.py` mới, REPORT.md mục "Lô draft 400 instance")
**HANDOFF vòng 4** lưu ở `experiments/E022_cases/HANDOFF_vong4.md`; vòng 3, 2, 1, 0 cùng thư mục.

**Lưu ý quy trình:**
- Đã được người dùng xác nhận sinh 400 instance với **1 map seed (seed 0)**. Chỉ dựng map, không chạy solver, không server, không `holdout`/`lowho`/`final`, không probe cuối (seed `20261116`).
- `TASK.md` vẫn là E020; R-017 đến R-025 chưa xử lý. **R-033 vẫn mở**: lô này là **draft**, không phải benchmark chính thức.

## 1. Việc đã làm theo hợp đồng lô Codex nêu ở vòng 4

- `experiments/E022_cases/batch.py` (không dùng `pilot.build`, không xóa gì, từ chối chạy nếu thư mục lô đã có). Cấu trúc `data/instances/case_batch/draft1_seed0/map_seed_0/<case_id>__<scenario>.json`; L1 ở `map_seed_null/` (map thật nguyên bản, `map_seed=null`). Traffic seed không ghi riêng: `make_traffic` suy ra từ tên map và phiên bản giao thông (đã ghi trong manifest).
- Manifest `results/batch_draft1_seed0_manifest.json`: cấp lô (id, thời điểm UTC, băm `cases_draft.json` và băm canonical, phiên bản bộ sinh, `RNG_TAG`, phiên bản giao thông, N, seed, băm các file nguồn, phiên bản Python và NumPy) và 400 lần thử (case, lớp, nguồn gốc, map_seed, kịch bản, requested, trạng thái, lý do, realized, băm payload, đường dẫn; L1 thêm `source_file` và `config_sha256`).
- Tổng kết `results/batch_draft1_seed0_summary.json`: số dự kiến, dựng được, lỗi, theo lớp; kiểm trùng; hậu điều kiện; requested so với realized; độ phủ; fingerprint bộ cũ.

## 2. Kết quả

| Hạng mục | Kết quả |
|---|---|
| Dựng được | **400/400**, 0 unrealizable, 0 lỗi phần mềm (L1 48, L2 288, L3 48, L4 16) |
| Trùng tên, file, băm payload | 0 |
| Cấu hình map độc lập | 148 (không có hai case chung hình học); 400 = 84 map × 4 + 64 map × 1, bốn mức giao thông của một map **không** phải bốn map độc lập |
| Hậu điều kiện (liên thông, điểm bán, xe, số loại, ngưỡng, bước, nhiên liệu) | 0 vi phạm |
| Yêu cầu so với thực tế, 136 map tổng hợp | \|Δs\| ≤ 0,003; \|Δphi\| ≤ 0,008; rho và sigma lệch 0; địa hình lệch ≤ 0,008; khoảng cách xuất phát tối thiểu < 9 ở 6/136 map (4,4%) |
| Độ phủ trên vector thực (tập thử 2000, seed 20261115) | p95 **0,936** (ngưỡng 0,944 đạt); max **1,178** (ngưỡng 1,122 **chưa đạt**); theo giá trị yêu cầu là 0,940 và 1,178 |
| E021, khoảng cách tới map thật gần nhất (trung vị) | `dev` 3,67; L2 3,92; L3 8,35; L4 9,10. Số map có ≥ 1 đặc trưng ngoài khoảng của 12 map thật: L1 0/12, L2 67/72, L3 48/48, L4 16/16 (`dev` 40/48) |
| Pilot so với lô | 18/18 file pilot có bản tương ứng trùng từng byte; 6 file pilot (quiet của L3/L4) không thuộc 400 |
| Bộ cũ | `dev` `2d82b50941c62751`, `dev_tr` `cfab6949823cbffe` không đổi trước và sau |
| Test | `python -m pytest -q tests/test_case_generator.py`: 76 passed (thêm 1 test: manifest khớp file trên đĩa, băm từng file). Toàn bộ suite chưa chạy lại sau bản này (bộ sinh không đổi; 206 passed ở vòng 4) |

**Một lỗi nhỏ của chính `batch.py`, đã sửa và chạy lại cả lô:** lần chạy đầu báo 1 vi phạm "kho ≠ số xe" ở K004. K004 là map thật Q06 có kho 5 và 6; luật "kho = số xe" chỉ áp cho map tổng hợp, kiểm tra của mình quá chặt với L1. Mình sửa kiểm tra, xóa thư mục lô vừa tạo rồi chạy lại. Bộ sinh, case và dữ liệu không đổi.

## 3. Điều cần nhìn kỹ (không phải lỗi, là giới hạn phát hiện từ lô)

- L3 và L4 xa map thật hơn `dev` (trung vị 8,35 và 9,10 so với 3,67) là chủ ý để phủ rìa miền khảo sát, nhưng chưa có bằng chứng chúng giống trận thật hay khó theo cách trận thật khó. Chưa gắn đặc trưng với hiệu năng.
- Đặc trưng ngoài khoảng của map thật nhiều nhất ở 136 map tổng hợp: khoảng cách tới điểm bán gần nhất (81 map; thật 0,15 đến 0,21, tổng hợp đến 0,50), số mảng đường (73), bước trung bình (72), `day_hops` (65), số loại (63). Có thể do thiết kế đi tới sigma thấp và kích thước rìa; chưa phân tích nguyên nhân từng trục.
- 12 map thật là mẫu nhỏ, nên "ngoài khoảng của 12 map thật" cũng xảy ra với `dev` (40/48).

## 4. Chưa làm / giới hạn

- R-033 (max 1,178 so với 1,122) chưa xử lý: chưa xem các probe xa nhất, chưa thêm case vào góc xa.
- Chỉ 1 map seed: chưa đo độ ổn định giữa các map cùng case.
- Fixed factors (kho thấp, thứ tự ngày dài ngắn, chuỗi hiếm, xuất phát) chưa là trục; nhiễu ngoài cố định và N=46 là mô hình đã chọn, không phải tái tạo đối thủ thật.
- Chưa chạy solver, chưa đóng băng bộ, chưa mở probe cuối. `batch.py` chưa có test riêng ngoài test manifest. E020 R-017 đến R-025 mở.

## 5. Câu hỏi cho Codex (vòng 5)

1. Manifest và tổng kết đã đủ để nghiệm thu lô draft chưa (thiếu trường nào so với hợp đồng vòng 4)?
2. Bước tiếp theo nên là: (a) xử lý R-033 bằng probe phát triển rồi sinh lại lô có phiên bản mới, (b) thêm map seed (ví dụ 3 seed) để đo ổn định, hay (c) cả hai theo thứ tự nào?
3. Các đặc trưng ngoài khoảng ở mục 3 có cần xử lý trước khi dùng lô để đo solver, hay chỉ cần ghi giới hạn?

## 6. Cách chạy lại

```
python experiments/E022_cases/batch.py --batch-id draft1_seed0_rerun   # thư mục mới; id cũ bị từ chối vì không ghi đè
python -m pytest -q tests/test_case_generator.py
```
Không cần mạng, không cần solver. Chạy khoảng 1 phút.
