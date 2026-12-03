# E045: Kiểm chứng niêm phong cuối trên bộ `final` (seed 9001), báo cáo

- **Ngày:** 2026-12-03
- **Trạng thái:** **verified — khóa champion `cpp_planner` v5.0 cho ngày thi**
- **Commit đo (sạch, `dirty = false`):** `9e79244` (chứa `ae13ad9` bảng điều khiển web ngày thi + `b821ae5` sửa chốt `LiveMatch` & nhận diện `multi_team`)
- **Bộ đề:** `final` (`72` đề: `36 FN_A`, `24 FN_B`, `12 FN_S`, fingerprint `d001955ba50d99c0`), mở lần đầu và duy nhất, đã ghi `[FINAL]` trong [HOLDOUT_LOG.md](../HOLDOUT_LOG.md).
- **Runner:** `cpp_v50` và `planner_e019_mstart` chạy trên Modal (`hzkhalid02`, container 4 nhân / 8 luồng cho C++); `greedy_sf` chạy local; 4 bản đồ nặng nhất được đo lại trực tiếp trên laptop thi (Apple M2, `--jobs 1`) để xác nhận cổng thời gian.

---

## 1. Kết quả đối chứng trên 72 đề `final` chưa từng thấy

### `cpp_v50` vs `planner_e019_mstart` (champion Python E019)

| Nhóm | Số map | W / L / T | Sign-test `p` | Tiêu chí phân định | Chênh `C2` | Chênh `C3` | `Servings` (%) |
|---|---:|---:|---:|---|---:|---:|---:|
| `FN_A` `fuel_bin=0` | 12 | **12 / 0 / 0** | `0.0005` | 11 servings, 1 cumulative (`FN_A20`) | +1 | — | **+4.6%** |
| `FN_A` `fuel_bin=1` | 12 | **12 / 0 / 0** | `0.0005` | 12 servings | 0 | — | **+2.4%** |
| `FN_A` `fuel_bin=2` | 12 | **12 / 0 / 0** | `0.0005` | 12 servings | 0 | — | **+3.1%** |
| `FN_B` `fuel_bin=0` | 12 | **12 / 0 / 0** | `0.0005` | 12 servings | 0 | — | **+7.5%** |
| `FN_B` `fuel_bin=1` | 12 | **12 / 0 / 0** | `0.0005` | 12 servings | 0 | — | **+2.4%** |
| **`FN_A + FN_B` (chính)** | **60** | **60 / 0 / 0** | **`0.0000`** | **59 servings, 1 cumulative** | **+1** | **+1300** | **+3.6%** |
| `FN_S` (stress) | 12 | **10 / 0 / 2** | `0.0020` | 10 servings (`FN_S03`, `FN_S10` hòa) | 0 | +290 | **+8.7%** |
| **TỔNG 72 ĐỀ `final`** | **72** | **70 W / 0 L / 2 T** | **`< 10⁻²⁰`** | **69 servings, 1 cumulative** | **+1** | **+1590** | **+4.0%** |

### `cpp_v50` vs `greedy_sf` (`SAFE` trong `LiveMatch`)
- **71 W / 0 L / 1 T** (`p = 0.0000`), phân định bởi `32 cumulative` + `39 servings` (chỉ hòa duy nhất trên `FN_S10` 2 loại đã chạm trần tuyệt đối `48/48`).
- Tổng `C3`: `26,460 → 40,970` (**+54.8%**); tổng `C2`: `9,481 → 9,771` (**+290 loại theo ngày**).

### Tổng hợp 3 solver trên bộ `final`

| Solver | Hợp lệ | `fallback` | `FN_A` (`C1` / `C2` / `C3`) | `FN_B` (`C1` / `C2` / `C3`) | `FN_S` (`C1` / `C2` / `C3`) |
|---|---:|---:|---|---|---|
| `greedy_sf` | `72/72` | 0 | `1.0000` / `0.9852` / `19,497` | `1.0000` / `0.9323` / `4,537` | `1.0000` / `0.9808` / `2,426` |
| `planner_e019_mstart` | `72/72` | 0 | `1.0000` / `0.9998` / `28,470` | `1.0000` / `1.0000` / `7,562` | `1.0000` / `1.0000` / `3,348` |
| **`cpp_v50` (CHAMPION)** | **`72/72`** | **0** | **`1.0000` / `1.0000` / `29,414`** | **`1.0000` / `1.0000` / `7,918`** | **`1.0000` / `1.0000` / `3,638`** |

---

## 2. Khoảng cách tổng quát hóa (`dev` → `holdout` → `final`)

So sánh `cpp_planner` v5.0 qua 3 tập độc lập theo tỷ lệ trên trần chặt (`C2 / cumulative_bound`, `C3 / servings_bound`):

| Tầng | `dev` (`E040`) | `holdout` (`E040`) | **`final` (`E045`, chưa từng mở)** | `final` `E019` | `final` `greedy_sf` |
|---|---|---|---|---|---|
| **Tier A** | `1.0000` / `0.7882` | `1.0000` / `0.7951` | **`1.0000` / `0.8066`** | `0.9999` / `0.7808` | `0.9854` / `0.5378` |
| **Tier B** | `1.0000` / `0.8898` | `1.0000` / `0.8878` | **`1.0000` / `0.8865`** | `1.0000` / `0.8470` | `0.9323` / `0.5099` |
| **Tier S** | `1.0000` / `0.8603` | `0.9840` / `0.8267` | **`1.0000` / `0.9399`** | `1.0000` / `0.8583` | `0.9846` / `0.7158` |

Không có dấu hiệu overfit: hiệu năng trên `final` khớp hoặc cao hơn cả `dev` lẫn `holdout` trên mọi tầng.

---

## 3. Kiểm tra thời gian trên laptop thi & giải trình ca `capped` trên Modal

Trên Modal x86, `71/72` bản đồ có `capped_days = 0`; riêng 1 container (`FN_A27`) bị chậm cục bộ trên Modal (`10.97s`, `capped_days = 8`, vẫn hợp lệ `15/150/968`). Đo lại 4 bản đồ nặng nhất của `final` ngay trên **laptop thi (Apple M2, `--jobs 1`)**:

| Bản đồ | Modal x86 `max_day` (`cap`) | Laptop thi M2 `max_day` / `daySeconds` (`cap`, `fb`) | Điểm M2 |
|---|---|---|---|
| `FN_A27` | `10.97s` (`cap=8`) | **`3.64s` / `30s` (`12.1%`, `cap=0`, `fb=0`)** | `15 / 150 / 974` |
| `FN_A05` | `6.55s` (`cap=0`) | **`4.42s` / `45s` (`9.8%`, `cap=0`, `fb=0`)** | `15 / 150 / 951` |
| `FN_A23` | `6.04s` (`cap=0`) | **`3.55s` / `30s` (`11.8%`, `cap=0`, `fb=0`)** | `15 / 150 / 879` |
| `FN_S12` *(8 xe, 41 spot, 34 loại)* | `6.88s` (`cap=0`) | **`6.05s` / `30s` (`20.2%`, `cap=0`, `fb=0`)** | `34 / 238 / 842` |

Trên laptop thi thực tế, ngay cả map stress nặng nhất `FN_S12` (8 xe, 34 chuỗi) cũng chỉ tốn `20.2% daySeconds` với `capped_days = 0`, `fallback_days = 0`, đạt trọn `34/34` C1 và `238/238` C2.

Các mức tăng nổi bật nhất so với `E019`: `FN_S11` (`+119 C3`), `FN_B23` (`+61 C3`), `FN_B15` (`+61 C3`), `FN_A22` (`+61 C3`), `FN_A23` (`+46 C3`), và `FN_A20` (`+1 C2`, `199→200`).

---

## 4. Kết luận

Toàn bộ tiêu chí xác nhận trong [PROTOCOL.md](PROTOCOL.md) đều đạt tuyệt đối (`72/72` hợp lệ, `C1 = C2 = 1.0000` cả 3 tầng, bất bại `70W/0L/2T` trước `E019` và `71W/0L/1T` trước `greedy_sf`, không overfit, thời gian trên laptop thi `≤ 20.2%`). **Khóa chính thức `cpp_planner` v5.0 cùng bản vá `LiveMatch`/`multi_team` (commit `9e79244`) cho ngày thi.**

## 5. Tệp kết quả lưu trữ
- `experiments/E045_final_verification/results/final__greedy_sf.json`
- `experiments/E045_final_verification/results/final__planner_e019_mstart.json`
- `experiments/E045_final_verification/results/final__cpp_v50.json`
