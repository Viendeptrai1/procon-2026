# HANDOFF.md

> Claude ghi. Chỉ giữ vòng hiện tại; vòng mới thì ghi đè.

**Vòng:** 2 (Task 2 của kế hoạch độ phủ: bộ sinh case → map và pilot kỹ thuật; sửa R-033 đến R-036)
**Commit bàn giao:** chưa có. Người dùng tự commit; hash ghi bổ sung sau.
**Thí nghiệm:** `experiments/E022_cases/` (REPORT.md, PROTOCOL.md, CASE_TO_MAP.md, constraints_sources.md, design.py, pilot.py, results/)
**HANDOFF vòng 1** lưu ở `experiments/E022_cases/HANDOFF_vong1.md`, vòng 0 ở `HANDOFF_vong0.md` cùng thư mục. HANDOFF vòng 0 của E020 ở `experiments/E020_ext_traffic/HANDOFF_vong0.md`.

**Lưu ý quy trình:**
- `TASK.md` vẫn là E020 (`CHANGES_REQUESTED`, vòng 1). **R-017 đến R-025 chưa xử lý**; không đóng nhận xét nào của E020. E021 và E022 chưa là task trong `TASK.md`.
- Không chạy lệnh đụng server, không mở `holdout`, `lowho`, `final`, **không dùng tập thử cuối (seed `20261116`)**, không chạy solver nặng. Chỉ chạy `greedy` (nhãn `greedy_sf`, `refuel_policy=need`, `path_metric=steps_fuel`) một lần để kiểm map chơi được.

## 1. Phản hồi review vòng 1

| Mã | Đã làm | Chỗ còn mở |
|---|---|---|
| R-033 (cổng chưa đạt) | Giữ trạng thái **chưa đạt**; không nới ngưỡng, không thử phân bố nào ngoài một phân bố đã công bố | Cổng max vẫn không đạt (xem mục 2) |
| R-034 (validation không đều) | (busy, gap) rút đều trên 34 cặp hợp lệ, cho cả pool L3 và tập thử; ghi phân bố tham chiếu trước khi chạy | — |
| R-035 (hợp đồng case → map) | `CASE_TO_MAP.md` + `src/lab/case_generator.py` + 15 test: bước từng ngày theo `s`, nhiên liệu theo `phi`, kho = số xe, địa hình theo `t`, kiểm liên thông và placement, L1 bọc nguyên file gốc, `case_id` / `map_seed` / `case_hash` / phiên bản; case không dựng được thì ném `CaseNotRealizable` | N của L1 (xem mục 5) |
| R-036 (mô tả generator cũ) | `constraints_sources.md` tách cột "Bộ sinh cũ" (có điều kiện theo profile) và "Quyết định cho bộ mới"; sửa "chưa kiểm soát cấu trúc chuỗi hiếm"; thêm `REPORT.md` | — |

## 2. Thiết kế case: hai lần chạy, cả hai chưa đạt cổng

Quy tắc đạt (đặt trước): p95 **và** max khoảng cách tới 2000 case thử ≤ phân vị 10 của 200 thiết kế ngẫu nhiên cùng L1, L2, L4, pool và hạn ngạch.

| Lần | Thay đổi | Hạn ngạch L3 | p95 (ngưỡng) | Max (ngưỡng) | Đạt |
|---|---|---|---|---|---|
| A | sửa R-034 | **vùng giữa 10/12, chưa đạt** | 0,948 (0,947) | 1,273 (1,125) | không |
| B | chọn L3 ba pha: vùng giữa, ngày và xe, maximin | đạt | **0,940 (0,944)** | 1,178 (1,122) | không (max) |

- **Công bố rõ:** mình đã thấy kết quả cổng của lần A khi quyết định sửa cách chọn L3. Lý do sửa là hạn ngạch vùng giữa không đạt (vi phạm ràng buộc thiết kế đã công bố), không phải cổng; nhưng đây là hai lần chạy, không phải một. Lần B là bản hiện hành; không có lần thứ ba.
- Lần B: thiết kế tốt bằng hoặc hơn 98% thiết kế ngẫu nhiên ở p95 và 40% ở max. `dev` p95 1,386, max 1,706.
- L3 lần B: ngày {4: 14, 5: 9, 6: 4, 7: 4, 8: 5, 9: 5, 10: 7}; xe {4: 12, 5: 7, 6: 10, 7: 19}; vùng giữa 12. Ngoài miền do làm tròn: K113, K121 (rho 0,909 và 0,917).
- 148 case, 400 instance. Hash canonical `d1dc2409cb0cde2803ef71d2c2b38a0b0c8b31ac554ac90e8663ae7b60c577e2`; `cases_draft.json` md5 `03ff1ac0bfd922face91e02705cd57aa`; chạy hai lần cho cùng nội dung; không có ký tự CR.

## 3. Bộ sinh và pilot

**Bộ sinh** (`src/lab/case_generator.py`): trên 136 case tổng hợp, dựng được 136/136 (một seed map). Sai lệch lớn nhất so với yêu cầu: s 0,0031, phi 0,0084, tỉ lệ địa hình 0,0076 (đều trong giới hạn công bố). 6/136 case có khoảng cách xuất phát nhỏ hơn 9 (map cạnh 16 đến 18 với 5 đến 7 xe; khoảng cách thực 7 hoặc 8), được ghi trong `realized`. `src/lab/generator.py` không sửa; fingerprint `dev` `2d82b50941c62751`, `dev_tr` `cfab6949823cbffe` được test giữ.

**Pilot** (kỹ thuật, không phải mẫu thống kê): 12 case chọn theo quy tắc cố định (2 L1, 4 L2, 4 L3, 2 L4), một seed map, quiet và mid, 24 file ở `data/instances/case_pilot/` (fingerprint `8869e7d4fd3dd527`). Dựng 12/12; `greedy_sf` hợp lệ 24/24.
- L1 giữ nguyên bản đồ, bước, nhiên liệu; khoảng cách tới `dev` gần nhất 3,77 và 3,62, trùng E021.
- Case tổng hợp cách map thật gần nhất từ 3,4 (K040, 30×30) đến 12,4 (K085, 16×16, 4 ngày, s 1,2, phi 1,0).
- Độ vón cục địa hình (`adj_same`) của map khuôn A tổng hợp 0,248 đến 0,254, hơi thấp hơn map thật (min 0,2557), trong khoảng `dev` (0,2472): giới hạn đã biết của bộ sinh, không phải lỗi mới.

## 4. Kiểm tra

| Kiểm tra | Kết quả |
|---|---|
| `pytest -q` (bản sao đám mây) | **146 passed** (131 cũ + 15 mới), 88 giây; **chưa chạy trên máy bạn** |
| `tests/test_case_generator.py` | 15 qua: mọi case dựng được, tính đúng giá trị thực, tất định theo seed, điểm bán và xe đúng luật, liên thông, L1 không sửa file gốc, fingerprint bộ cũ |
| `design.py` chạy lại | cùng nội dung, md5 trùng |
| Sửa `src/lab/instances.py` | chỉ thêm `"case_pilot"` vào `SETS` (2 dòng) |

## 5. Chưa làm / giới hạn

- Cổng dừng chưa đạt; bộ 148 case chưa là chính thức. Chưa sinh 400 instance; pilot chỉ một seed map mỗi case nên chưa tách hiệu ứng tham số khỏi cấu trúc ngẫu nhiên.
- Thứ tự ngày dài ngắn, cấu trúc chuỗi, xuất phát gần xa điểm bán không được kiểm soát.
- L1: giao thông dùng N = 46 (hằng số E020), file thật có 46 hoặc 47 đội; `real_team_count` ghi trong metadata.
- Phạm vi nhiên liệu, bước, ngưỡng chưa xác minh từ đề VN; chưa holdout đối ứng; 12 map thật là mẫu nhỏ.
- E020: R-017 đến R-025 mở. `design.py` chưa có test riêng (case_generator có).

## 6. Câu hỏi cho Codex (vòng 2)

1. Việc đổi cách chọn L3 sau lần A (vì hạn ngạch, đã công bố hai lần chạy) có chấp nhận được không?
2. Cổng max vẫn không đạt. Hướng xử lý: (a) giữ "chưa đạt" và đi tiếp với pilot nhiều seed, (b) tăng số L3 hoặc đổi L4 để phủ góc (cần xác nhận lại bằng tập thử cuối, seed `20261116`), (c) đổi quy tắc có ghi lý do. Chọn hướng nào?
3. Hợp đồng case → map có chỗ nào thiếu hoặc sai (hình dạng bước từng ngày [0,386; 1,614], kho = số xe, giây mỗi ngày, khoảng cách xuất phát có thể < 9 trên map nhỏ)?
4. L1: giữ N = 46 hay dùng số đội thật của file (46 hoặc 47)?
5. Pilot đã đủ để mở bước tiếp theo (sinh một lô lớn hơn với nhiều seed map mỗi case, vẫn chưa chạy solver nặng) chưa?

## 7. File mới và sửa (để commit)

Mới: `src/lab/case_generator.py`, `tests/test_case_generator.py`, `data/instances/case_pilot/` (24 file), `experiments/E022_cases/{CASE_TO_MAP.md,REPORT.md,pilot.py,results/pilot_report.json}`, và `HANDOFF_vong0.md`, `HANDOFF_vong1.md` cùng thư mục. Sửa: `src/lab/instances.py`, `experiments/README.md`, `experiments/E022_cases/{design.py,PROTOCOL.md,constraints_sources.md,results/cases_draft.json,results/coverage_summary.json}`, `experiments/E021_coverage/REPORT.md` (đã ghi ở lượt trước).

## 8. Cách chạy lại

```
python experiments/E022_cases/design.py
python experiments/E022_cases/pilot.py
python -m pytest tests/test_case_generator.py -q
```
Không cần mạng, không cần solver nặng.
