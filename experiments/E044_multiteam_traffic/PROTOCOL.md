# E044: Champion trong trận nhiều đội: chế độ giao thông `multi` hay `self`

Viết và commit file này **trước khi** chạy. Sau đó không sửa các mục 1–5; mọi thay đổi ghi ở mục "Sửa đổi".

**Loại: đo lường.** Không đổi champion. Kết quả quyết định có mở E045 (đổi cách champion dự báo giao thông trong trận thật) hay không.

## 1. Giả thuyết

Trong trận nhiều đội có lưu lượng chung (cộng mọi đội, chia cho số đội), đội mình chạy `cpp_planner` v5.0 với `traffic_mode="self"` đạt điểm khác với `traffic_mode="multi"`.

`multi` là chế độ champion **thật sự dùng trên server**: ở trận thật `others` khác rỗng ngay từ ngày 1, nên `auto` chuyển sang `multi` suốt trận ([cpp_planner.py](../../src/solvers/cpp_planner.py), `_resolve_multi_team`). Mọi bộ đề offline (dev, holdout, tight, practice) chỉ đo `self`, vì ở đó chỉ có một đội.

## 2. Cơ chế

Hai chế độ khác nhau ở ba điểm:
- **Dự báo giao thông các ngày sau.** `multi` giả định giao thông hôm nay giữ nguyên ([hex_engine.cpp:3672](../../src/solvers/cpp_core/hex_engine.cpp#L3672)); ngày 1 mọi đường thông thoáng nên nó giả định thông thoáng mãi. `self` dự báo từ số bước dừng của chính mình.
- **Công cụ tránh tắc:** `self` bật khử tắc nội ngày, xe tiếp xăng tránh đường đông, các cấu hình phạt theo tải (E040); `multi` tắt cả ba và thay bằng thêm cấu hình tìm kiếm đa dạng.
- Mọi đội xuất phát ở cùng các ô và đi tới cùng các spot, nên các đội mạnh đi những tuyến giống nhau. Khi đó lưu lượng trung bình gần với lưu lượng tự gây của một đội, và `self` có thể dự báo đúng hơn `multi`. Ngược lại, tránh tắc trong `self` chỉ đổi được 1/N lưu lượng, nên lợi ích dự tính của nó bị thổi phồng.

Không biết trước hiệu ứng nào thắng; đó là lý do đo.

## 3. Dự đoán

- Kịch bản N4 (4 đội cùng chơi, chia 4), bản đồ ngưỡng tắc thấp (M28 Q1 `1/2`, Q4 `2/4`, nhiều đề `tight_dev`): `self` ≥ `multi`, khác biệt chủ yếu ở số phần.
- Kịch bản N8 (4 đội chơi + 4 đội đứng im, chia 8): đường thông thoáng hơn, hai chế độ gần như hoà.
- Không chế độ nào làm mất loại cả trận (C1).

## 4. Tiêu chí (khoá trước)

Đơn vị so sánh: một cặp (bản đồ, kịch bản), so điểm **đội mình** theo đúng thứ tự xếp hạng (C1 → C2 → C3) bằng `run_lab.py compare`, nền là `ours_multi`, ứng viên là `ours_self`. Gộp N4 + N8 của cả hai chặng để ra quyết định; báo cáo thêm theo từng kịch bản và từng chặng.

- **`self` thắng** (W > L, sign test p ≤ 0,05 trên các cặp gộp, và không thua C2 ở đa số cặp có C2 khác nhau): mở E045, đổi hành vi giao thông của champion trong trận thật (dùng `self`, hoặc dự báo lai `self`/quan sát), xác nhận trên field đối thủ khác seed trước khi đổi `CHAMPION`.
- **`multi` thắng** (L > W, p ≤ 0,05): giữ `auto`; ghi nhận chế độ trận thật đã đúng.
- **Không có ý nghĩa thống kê:** giao thông nhiều đội không phải đòn bẩy của champion; chuyển ưu tiên sang giữ C2 ở ngày ngắn ngưỡng tắc gắt.
- Hợp lệ phải 100% ở mọi trận và mọi đội; `fallback_days`/`capped_days` của đội mình > 0 ở trận nào thì ghi rõ trong REPORT.

## 5. Thiết lập

- Công cụ: [`src/lab/multi.py::run_match`](../../src/lab/multi.py) (thêm tham số `n_teams` cho đội đứng im) và [e044_probe.py](e044_probe.py). Mỗi trận chạy trong một container Modal 4 nhân (image C++ của [modal_bench.py](../../src/lab/modal_bench.py), 8 luồng, account `hzkhalid02`). Chỉ so các lần chạy trên Modal với nhau: bản build x86/clang không trùng từng bit với bản arm64 trên laptop (kiểm 2026-12-03 trên `practice_m28` seed 0: Modal `160/1594/2309`, laptop E040 `160/1596/2269`, cùng mức dao động giữa các seed).
- Đội mình: `cpp_planner` mặc định, seed 0, `traffic_mode` ∈ {`multi`, `self`}.
- Field cố định (giống hệt nhau giữa hai arm): `cpp_planner` seed 11 và seed 12 (`traffic_mode="multi"`, như một đội mạnh khác ở trận thật), và `planner` E019 (`planner_e019_mstart`).
- Kịch bản: `N4` (chia 4), `N8` (chia 8, thêm 4 đội đứng im).
- Bộ đề:
  - Chặng `official` (17 bản đồ chính thức khác nhau): `practice` (8), `mock` chỉ các câu không trùng practice (`Q02`, `Q05`, `Q11`, `Q18`), `practice_m28` (5).
  - Chặng `tight` (20): `tight_dev`.
  - Tổng 37 bản đồ × 2 kịch bản × 2 chế độ = 148 trận.
- Ngân sách: champion mặc định (`budget=0.35` × `daySeconds`). Chi phí ước tính dưới $2 (container 4 nhân, khoảng 2–3 phút mỗi trận).
- Lệnh chạy:

```bash
MODAL_PROFILE=hzkhalid02 python3 experiments/E044_multiteam_traffic/e044_probe.py --stage official
MODAL_PROFILE=hzkhalid02 python3 experiments/E044_multiteam_traffic/e044_probe.py --stage tight
E=experiments/E044_multiteam_traffic/results
python3 scripts/run_lab.py compare $E/official_N4__ours_multi.json $E/official_N4__ours_self.json
python3 scripts/run_lab.py compare $E/official_N8__ours_multi.json $E/official_N8__ours_self.json
python3 scripts/run_lab.py compare $E/tight_N4__ours_multi.json $E/tight_N4__ours_self.json
python3 scripts/run_lab.py compare $E/tight_N8__ours_multi.json $E/tight_N8__ours_self.json
```

## Sửa đổi

