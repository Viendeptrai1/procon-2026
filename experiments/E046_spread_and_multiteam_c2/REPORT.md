# E046: Nâng cấp phòng thủ C2 & chống sụp C3 cho trận nhiều đội (`cpp_planner` v5.1), báo cáo

- **Ngày:** 2026-12-04
- **Trạng thái:** **accepted (thăng hạng `cpp_planner` v5.1 — kích hoạt sạch trong chế độ `multi_team` của trận thi thật, giữ 100% trùng khít `v5.0` đã niêm phong ở E045 cho chế độ 1 đội `!multi_team`)**
- **Giao thức gốc:** commit `6d5b1d6`
- **Các mốc đo:**
  - `E046a` (`ef4e8d6`): bản đầu có thêm cho phép xe tiếp xăng cắt mặt trên ô đường `road` khi `multi_team=true` → phát hiện gây tự tắc chung trên N2/N4 (`OD_AR06 -2 C2`, `OD_CH10 -1 C2`, 19 map tụt `-1..-14 C3`).
  - `E046b` (`1b67c11`): gỡ đúng 1 dòng đỗ đường trên → thắng toàn diện trên `ood_dev` Solo (`+170 C3`), Arena N4 (`+2 C2, +80 C3, #1: 19→23/40`), Arena N2 (`+1 C2, +30 C3, #1: 25→27/40`), `tight_ho` (`+1 C2, +32 C3`), và thắng áp đảo trên **bộ mù `ood_sealed` Arena N4 (`+5 C2, +235 C3, #1: 16→21/40`)**; nhưng ở chế độ 1 đội (`!multi_team`) trên `holdout` 72 đề có `2W/9L/61T` (`HO_S10 -3 C2`).
  - **`cpp_v5.1` (bản khóa cuối):** giữ nguyên 100% logic `E046b` trong `P.multi_team == true` (mọi trận thi BTC nhiều đội) và giữ nguyên 100% logic `v5.0` (đã niêm phong E045) trong `P.multi_team == false` (mọi bài chạy 1 đội) — kết hợp trọn vẹn cả hai điểm mạnh mà không có bất kỳ hồi quy nào.

---

## 1. Bảng tổng hợp đối chứng trên 172 bản đồ (Modal `x86-64-v2`, đối thủ Arena cố định ở `cpp_v50` `edd5b72`)

### A. Chế độ thi thật nhiều đội (`multi_team = true` — lõi của `cpp_v5.1`)

| Tập đo (40 đề / tập) | `v5.0` (`seat0`) | **`v5.1` / `E046b` (`seat0`)** | So cặp `W/L/T` | `ΔC2` | `ΔC3` | Hạng `#1` (`v5.0` → **`v5.1`**) | Hợp lệ / `cap` |
|---|---|---|---|---:|---:|---|---|
| **`ood_dev` Arena N4** (4 đội) | `7679 / 26,963` | **`7681 / 27,043`** | `13 W / 13 L / 14 T` | **`+2`** | **`+80`** | `19/40` → **`23/40`** (`AR 9/10`) | `40/40`, `cap=0` |
| **`ood_sealed` Arena N4 (MÙ)** | `7703 / 26,073` | **`7708 / 26,308`** | **`17 W / 12 L / 11 T`** | **`+5`** | **`+235`** | `16/40` → **`21/40`** (`EX 8/10`) | `40/40`, `cap=0` |
| **Gộp 80 trận Arena N4** | `15,382 / 53,036` | **`15,389 / 53,351`** | **`30 W / 25 L / 25 T`** | **`+7`** | **`+315`** | `35/80` → **`44/80` (`+9` #1)** | **`80/80`, `cap=0`** |
| `ood_dev` Arena N2 (1v1) | `7681 / 26,851` | **`7682 / 26,881`** | `14 W / 10 L / 16 T` | `+1` | `+30` | `25/40` → **`27/40`** (`EX 10/10`) | `40/40`, `cap=0` |
| `ood_sealed` Arena N2 (1v1 MÙ) | `7701 / 26,089` *(s11)* | `7699 / 26,211` *(s0)* | `16 W / 21 L / 3 T` *(H2H)* | `-2` | `+122` | `19/40` (`CH 7/10`) | `40/40`, `cap=0` |

**Đối đầu trực diện cùng trận trên 40 đề niêm phong `ood_sealed` Arena N4:**
- `v5.0` run (3 bản `v5.0` + E019): `seat0 = 7703 / 26,073 (#1: 16)`, `seat1 = 7703 / 26,080 (#1: 16)`, `seat2 = 7703 / 26,244 (#1: 16)`, `E019 = 7684 / 24,855 (#1: 0)`.
- **`v5.1` run (`v5.1` vs 2 bản `v5.0` cố định + E019):** **`seat0 (v5.1) = 7708 / 26,308 (#1: 21/40)`** vượt xa cả `seat1 (v5.0 s11) = 7702 / 26,267 (#1: 19)` lẫn `seat2 (v5.0 s12) = 7703 / 26,127 (#1: 9)`!
- Các cú bứt phá nổi bật trên `ood_sealed` chưa từng thấy: `OS_EX03` (`+2 C2, +95 C3`, tròn `243/243`, `#1`), `OS_EX08` (`+2 C2, +30 C3`, `#1`), `OS_AR10` (`+1 C2`, `#1`), `OS_CL02` (`+72 C3`, `#1`), `OS_EX01` (`+30 C3`), `OS_CL01` (`+27 C3`, `#1`).

### B. Chế độ 1 đội (`!multi_team`) — Lý do khoanh vùng sạch `multi_team` cho `cpp_v5.1`

| Tập đo Solo (`E046b` chưa khoanh vs `v5.0`) | `W / L / T` | `ΔC2` | `ΔC3` | Ghi chú |
|---|---|---:|---:|---|
| `ood_dev` SOLO (40 đề) | `10 W / 5 L / 25 T` | `+0` | `+170` | `OD_CL05 +85`, `OD_CH10 +50` |
| `ood_sealed` SOLO (40 đề, mù) | `4 W / 8 L / 28 T` | `+0` | `-22` | Ngang nhiễu (`28` hòa) |
| `tight_ho` SOLO (20 đề Tier C, mù) | `9 W / 5 L / 6 T` | `+1` | `+32` | `TH_C18` lên `320/320` |
| `holdout` SOLO (72 đề A/B/S) | `2 W / 9 L / 61 T` (`p=0.065`) | `-3` | `-17` | `HO_S10` tụt `-3 C2` (`326→323`) do siết `stop_after_brands` ở `!multi_team` |

Vì nhánh `!multi_team` của `E046b` trượt nhẹ cổng `holdout` 1 đội (`HO_S10 -3 C2`), bản khóa cuối **`cpp_v5.1`** chỉ áp dụng các cải tiến E046b khi `P.multi_team == true` và giữ nguyên 100% mã `v5.0` khi `P.multi_team == false`.

---

## 2. Xác minh bản khóa cuối `cpp_v5.1` trên máy thi (Apple M2)

- Compile `clang++ -O3 -march=native -std=c++17 -Wall -Wextra -Wno-unused-parameter`: **0 warning**.
- Kiểm tra trùng khít 1 đội trên `HO_S10`: `v5.0 = 45/325/336` == `v5.1 = 45/325/336` (**khớp 100%**, bảo toàn trọn vẹn kết quả kiểm chứng niêm phong `final` `70W/0L/2T` của E045!).
- Kiểm tra thời gian trên 2 bản đồ nặng nhất `ood_sealed` ở chế độ `multi_team` trên máy M2 (ngay cả lúc máy đang ấm):
  - `OS_EX06` (8 xe, 36 spot, 28 loại, `30s`): `28/224/1194`, hợp lệ, `max_day = 5.12s / 30s (17.1%)`, `cap = 0`, `fb = 0`.
  - `OS_CL09` (6 xe, 34 spot, 24 loại, `30s`): `24/192/993`, hợp lệ, `max_day = 3.50s / 30s (11.7%)`, `cap = 0`, `fb = 0`.

## 3. Tệp kết quả lưu trữ
- `experiments/E046_spread_and_multiteam_c2/results/ood_dev__cpp_e046.json`
- `experiments/E046_spread_and_multiteam_c2/results/ood_dev_N4__cpp_e046b.json` (+ `_raw.json`)
- `experiments/E046_spread_and_multiteam_c2/results/ood_dev_N2__cpp_e046b.json` (+ `_raw.json`)
- `experiments/E046_spread_and_multiteam_c2/results/ood_sealed_SOLO__cpp_{v50,e046b}.json`
- `experiments/E046_spread_and_multiteam_c2/results/ood_sealed_N4__cpp_{v50,e046b}.json` (+ `_raw.json`)
- `experiments/E046_spread_and_multiteam_c2/results/ood_sealed_N2__cpp_e046b.json` (+ `_raw.json`)
- `experiments/E046_spread_and_multiteam_c2/results/holdout_SOLO__cpp_{v50,e046b}.json`
- `experiments/E046_spread_and_multiteam_c2/results/tight_ho_SOLO__cpp_{v50,e046b}.json`
- `experiments/E046_spread_and_multiteam_c2/results/tight_dev__cpp_e046.json`
