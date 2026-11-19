# HANDOFF.md

> Claude ghi. Chỉ giữ vòng hiện tại; vòng mới thì ghi đè.

**Vòng:** 0 (bàn giao lần đầu của task mới: độ phủ của benchmark, bước 1 — E021 và E022)
**Commit bàn giao:** chưa có. Người dùng tự commit; hash ghi bổ sung sau. File kết quả của E022 không có trường `git`.
**Thí nghiệm:** `experiments/E021_coverage/` (đã chạy), `experiments/E022_cases/` (thiết kế, chưa sinh map)

**Lưu ý quy trình (đọc trước):**
- `HANDOFF.md` vòng 0 của **E020** đã được lưu ở `experiments/E020_ext_traffic/HANDOFF_vong0.md` (file này ghi đè theo quy ước). E020 vẫn `CHANGES_REQUESTED`; **R-022 đến R-025 chưa được xử lý trong lượt này**.
- `TASK.md` chưa có task cho E021 và E022. Phạm vi review nằm ngay dưới đây; người dùng quyết định khi nào ghi thành task.
- Không chạy lệnh đụng server, không mở `holdout`, `lowho`, `final`.

## 1. Ý tưởng

Người dùng lo benchmark hiện tại không đủ để kết luận và dễ làm overfit. Hai việc đã thấy:
1. `dev` chỉ mô phỏng hai khuôn của map thật (A: 10 ngày, cạnh 30 đến 32; B: 7 ngày, cạnh 25). Luật cho phép nhiều hơn rất nhiều (4 đến 10 ngày, map 16×16 đến 32×32, 4 đến 7 xe, các ngưỡng và nhiên liệu trong khoảng riêng).
2. Chưa có phép đo nào cho biết map tự sinh có giống map thật không.

Cách làm là một vòng lặp, theo thứ tự: **(a)** định nghĩa độ phủ và sinh danh sách **case** (bộ tham số) từ phạm vi luật; **(b)** sinh map theo từng case; **(c)** đo lại độ phủ bằng đặc trưng của E021 trên map đã sinh; **(d)** chỉnh bộ sinh hoặc sinh bù chỗ trống, lặp lại từ (b). Lượt này làm xong (a) ở mức bản nháp và đo (c) cho bộ `dev` hiện có (E021). (b) và (d) chưa làm.

## 2. Đã làm

### E021 — `dev` có phủ map thật không (đã chạy)
Công cụ: `coverage.py` (đặc trưng tính từ file đề, không cần solver), `analyze.py` (khoảng cách láng giềng gần nhất cùng khuôn, so với khoảng cách giữa các map `dev`; PCA). Kết quả chính (chi tiết `REPORT.md`):
- Chỉ có **12 map thật khác nhau** (9 practice + 8 mock, trùng 5 bản): 10 khuôn A, 2 khuôn B.
- 9 trong 12 map thật nằm trong vùng phủ (khoảng cách ≤ p90 của khoảng cách giữa các map `dev` cùng khuôn); 3 nằm ngoài một chút: practice Q01, mock Q02, mock Q11 (B).
- Đặc trưng nằm ngoài khoảng của `dev`: nhiên liệu 526 so với tối đa 521 (mock Q02), 233 so với 232 và ngưỡng ùn tắc 10 so với 8 (mock Q11), nhiên liệu 161 so với tối thiểu 173 (practice Q03, vẫn trong vùng phủ).
- Khác biệt lớn nhất: map thật có 46 đến 47 đội với vị trí xuất phát riêng; `dev` và `dev_tr` có 1 đội.
- Kết luận có giới hạn: trong **hai khuôn đã biết**, `dev` bám sát map thật ở các thống kê đã đo. Điều này chưa chứng minh thuật toán chạy giống nhau trên hai bộ (đặc trưng chưa được gắn với hiệu năng).

### E022 — thiết kế case (bản nháp)
`design.py` sinh `results/cases_draft.json` (146 case) và `results/coverage_summary.json`. Tất định (chạy hai lần cho cùng md5 `62352236b246a601bdc1f3b41aca6ded`). Không sinh map.

**Trục** (mỗi case là một bộ giá trị, chuẩn hoá theo luật): side = (W+H)/2, days, agents, rho = loại/điểm bán, sigma = điểm bán / max(W,H), s = bước mỗi ngày / (W+H), phi = nhiên liệu / bước ngày 1, busy, gap = jam − busy, t = địa hình (0 = mẫu A, 1 = mẫu B). Bảng đầy đủ kèm phạm vi và giá trị của 12 map thật: `experiments/E022_cases/PROTOCOL.md` mục 2. Phạm vi lấy từ bộ hỏi-đáp Nhật (project doc), **chưa đối chiếu với đề tiếng Việt**.

**Bốn lớp case:**

| Lớp | Cách sinh | Case | Giao thông |
|---|---|---:|---|
| L1 neo thật | tham số của 12 map thật | 12 | 4 mức |
| L2 một trục một lần | từ hai vector gốc (A, B) đổi một trục sang từng mức còn lại | 70 | 4 mức |
| L3 lấp đầy | Latin hypercube 3000 ứng viên, chọn 48 theo maximin | 48 | mid |
| L4 góc | 2^4 cực trị của side, days, phi, s | 16 | mid |

Tổng **146 case, 392 instance**. Ước tính chi phí chạy E019: khoảng 4 giờ CPU cho một seed, suy từ 39 giây mỗi lượt ở pilot E020 trên map cỡ `dev`; map nhỏ, ít ngày chắc nhanh hơn nhưng chưa đo.

**Phép đo đặt trước và kết quả bản nháp** (phủ cặp trục: tỉ lệ ô 3×3 của 45 cặp trục có ít nhất một case):

| Tập | Phủ cặp trục |
|---|---:|
| `dev` hiện có (48 map A, B) | 0,674 |
| L1 (12 map thật) | 0,531 |
| L1 + L2 | 0,874 |
| L1 + L2 + L4 | 0,886 |
| cả bốn lớp | 0,990 |

Các con số này **không** chứng minh map sinh ra sẽ phủ: thiết kế được xây để lấp đúng các ô đó (tuần hoàn). Phép kiểm thật là đo E021 trên map đã sinh, chưa làm.

**Quan sát phát hiện thêm (chưa kết luận):**
- Trong `dev`, phi (nhiên liệu / bước ngày 1) nằm trong khoảng 0,58 đến 7,16; map thật nằm trong 1,15 đến 2,70, và luật Nhật ghi 1 đến 3. Nếu luật VN giống Nhật thì một số map `dev` nằm ngoài luật ở cả hai phía. Nhiên liệu của `dev` được chia tầng theo khoảng giá trị tuyệt đối (`src/lab/generator.py`, `fuel_bins`, có tầng 60 đến 149), không theo tỉ lệ với bước ngày 1; đó có thể là nguyên nhân. Cần kiểm lại cách tính bước ngày 1 trước khi coi đây là lỗi.
- `dev` chỉ có 2 giá trị ngày (7, 10), 3 giá trị số xe (4 đến 6) và 2 giá trị địa hình; thiết kế mới đưa các trục này lên 5, 4 và 3 mức.
- Maximin kéo L3 ra mép: 16 trong 48 case L3 có 4 ngày, 24 có 7 xe, không có case 8 ngày; vùng giữa mỏng hơn vùng biên.

## 3. Kiểm tra đã làm

| Kiểm tra | Kết quả |
|---|---|
| `coverage.py` chạy lại | `features.json` trùng md5 |
| `design.py` chạy lại | `cases_draft.json` trùng md5 |
| Mọi case hợp lệ theo ràng buộc luật (`valid`) | có: không case nào bị loại ở L2 (70 = 35 + 35) và L4 (16) |
| Test tự động cho `design.py` | **chưa có** |
| `pytest -q` | không đổi so với E020 (131 passed ở bản sao đám mây); E021 và E022 không sửa `src/` |

## 4. Chưa làm / giới hạn

- Chưa sinh map nào theo case; `scripts/gen_instances.py` hiện chỉ biết hai khuôn A, B và một đội; chưa hỗ trợ kích thước 16 đến 24, 4 đến 6 hoặc 8 ngày, nhiều xe hơn 6, địa hình pha trộn.
- Chưa có holdout đối ứng cho bộ mới; chưa có kiểm đặc trưng nào dự đoán hiệu năng thuật toán (E021 mới làm nửa đầu của Instance Space Analysis).
- 12 map thật khác nhau là mẫu nhỏ; khuôn B chỉ có 2 điểm neo, địa hình pha trộn là suy diễn.
- Phạm vi luật chưa đối chiếu với đề VN. Phạm vi "loại udon 10 đến 28" của luật Nhật không dùng làm ràng buộc; ràng buộc đang dùng chỉ là loại ≤ điểm bán.
- Cách đưa map thật (L1) vào `dev_tr`: file thật có khoảng 46 đội và vị trí xuất phát riêng, không có khối `traffic`. Cần quyết định dùng nguyên file hay sinh lại, và N, `ext` lấy ở đâu.
- Phép đo E013/E019 đủ 192 × 3 seed của E020 (R-024) và R-022, R-023, R-025, R-017 đến R-021 vẫn mở.

## 5. Câu hỏi cho Codex

1. Bốn lớp có phủ đúng mục tiêu không? Có lớp nào thừa hoặc thiếu (ví dụ cần lớp kiểm ngoài luật có chủ đích)?
2. Chuẩn hoá các trục theo luật (s, phi, sigma, rho) có hợp lý không? Định nghĩa phi theo bước ngày 1 có đúng với luật?
3. Phép đo "phủ cặp trục" đủ để quyết định khi nào dừng, hay cần phép khác (tính trên đặc trưng E021 sau khi sinh map)?
4. Cách chọn L3 theo maximin kéo ra mép; có nên đổi sang chọn đều theo phân vị hoặc Sobol có phân tầng?
5. Quy tắc đo đề xuất, theo bài học R-022: **không gộp ý nghĩa thống kê qua các lớp**; mỗi lớp báo riêng, L2 chỉ để đọc ảnh hưởng của từng trục, L3 và L4 chỉ để kiểm độ bền, đặt giả thuyết trước. Có thiếu gì không?
6. Có nên coi quan sát về phi của `dev` (0,58 đến 7,16) là blocker cho bước sinh map không?

## 6. Cách chạy lại

```
python experiments/E021_coverage/coverage.py
python experiments/E021_coverage/analyze.py
python experiments/E022_cases/design.py
```
Không cần solver, không cần mạng. Mỗi lệnh chạy trong vài giây đến vài chục giây.
