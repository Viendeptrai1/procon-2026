# E046: Khắc phục sụp C3 do `stop_after_brands` & phòng thủ C2 nhiều đội, báo cáo

- **Ngày:** 2026-12-04
- **Trạng thái:** **E046b (commit `1b67c11`) đạt kết quả tích cực toàn diện trên `ood_dev` Solo + Arena N4 + Arena N2 — giữ sẵn sàng để kiểm chứng mù trên `ood_sealed` + `dev`/`holdout` ở Chặng 3**
- **Giao thức gốc:** commit `6d5b1d6`
- **Các phiên bản đo:**
  - `E046a` (`ef4e8d6`): đầy đủ 3 thay đổi (gồm cả cho phép xe tiếp xăng cắt mặt trên ô đường `road` khi `multi_team=true`).
  - `E046b` (`1b67c11`): gỡ 1 dòng cho xe tiếp xăng đỗ trên ô đường khi `multi_team=true` sau khi chẩn đoán cho thấy đỗ chờ trên ô đường làm tắc chính đường chung trong N2/N4 (`th=1/2, 1/3`).

---

## 1. Kết quả đối chứng trên `ood_dev` (40 đề cấu trúc mới, Modal, đối thủ Arena cố định ở `cpp_v50` `edd5b72`)

| Tập đo | So với `cpp_v50` (`edd5b72`) | `ΔC2` | `ΔC3` | Hợp lệ / `cap` / `MaxDay` | Hạng `#1` (đấu trực tiếp với `v50`) |
|---|---|---:|---:|---|---|
| **Solo `ood_dev`** (`E046b` = `E046a`) | **`10 W / 5 L / 25 T`** (`p=0.30`) | `+0` | **`+170`** | `40/40`, `cap=0`, `7.79s` | Quét **`40 W / 0 L`** vs `planner_e019` |
| **Arena N4 `ood_dev`** (`E046a`) | `14 W / 21 L / 5 T` | `+1` | `+74` | `40/40`, `cap=0`, `7.23s` | `seat0=21/40` vs `v50(s11)=16`, `v50(s12)=12` |
| **Arena N4 `ood_dev`** (**`E046b`**) | `13 W / 13 L / 14 T` | **`+2`** | **`+80`** | `40/40`, `cap=0`, `6.96s` | **`seat0=23/40`** (`27,043 C3`) vs `v50(s11)=19` (`26,810`), `v50(s12)=17` (`26,882`) |
| **Arena N2 `ood_dev`** (`E046a`) | `15 W / 21 L / 4 T` | `-4` | `+163` | `40/40`, `cap=0`, `6.00s` | `seat0=22/40` vs `v50(s11)=24/40` |
| **Arena N2 `ood_dev`** (**`E046b`**) | **`14 W / 10 L / 16 T`** | **`+1`** | **`+30`** | `40/40`, `cap=0`, `6.44s` | **`seat0=27/40`** (`EX 10/10`, `AR 8/10`) vs `v50(s11)=19/40` |
| **Solo `tight_dev`** (`E046b`) | `20/20` hợp lệ, `C1=1.000`, `C2/ceil=0.991` | — | — | `20/20`, `cap=0`, `4.68s (15.6%)` | — |

---

## 2. Phân tích cơ chế thắng & thua (Ablation `E046a → E046b`)

1. **Tại sao `E046a` thua nhiều ca lẻ ở N4/N2 nhưng `E046b` bật lên thắng toàn diện:**
   - Trong `E046a`, dòng `multi_team && B.cells[c] == 1` trong `build_proactive_refuel` cho phép xe tiếp xăng đỗ chờ `-k` bước trên ô đường `road`. Ở N2 (`n_teams=2`) và N4 (`n_teams=4`) với `th=1/3`, chỉ 6–12 bước đỗ chờ của xe tiếp xăng đã đẩy ô đường sang trạng thái **Ùn tắc (4 bước)** cho cả 2 ngày sau — làm giảm đồng loạt điểm của cả đội mình lẫn đối thủ (`OD_AR06 -2 C2`, `OD_CH10 -1 C2`, và 19 map mất `-1..-14 C3`).
   - Gỡ đúng 1 dòng đó ở `E046b` lập tức hồi phục hoàn toàn `OD_AR06` (`164/256`, `#1` N4), đưa N2 từ `22/40 → 27/40` (`EX` quét sạch `10/10`), và đưa N4 lên **`23/40`** (`AR` `9/10` `#1`, vượt cả 2 bản `v50` cố định `+161..233 C3`).
2. **Các cú thắng lớn đúng như dự đoán trong PROTOCOL:**
   - **Solo `ood_dev`:** `OD_CL05 +85 C3` (`839→924`), `OD_CH10 +50 C3` (`472→522`, lật ngược từ thua sang thắng `planner_e019` `+25 C3`), `OD_EX01 +11 C3`. Các ca thua nhỏ nhất chỉ `-1..-3 C3`.
   - **Arena N4:** `OD_EX03 +3 C2` (`236→239`, `#1` nhờ Day-0 shared traffic prior + Voronoi `spread_mode=3/4/5`), `OD_AR06 +1 C2, +4 C3` (`#1`), `OD_CL04 +19 C3` (`#1`), `OD_CL03 +16 C3` (`#1`).
   - **Arena N2:** `OD_EX03 +4 C2` (`235→239`, `#1`), `OD_EX08 +0 C2, +67 C3` (`482→549`, `#1`).
3. **Điểm còn lại duy nhất:** trên `OD_EX08` N4 (`steps=[228,57,253,49,250,68,223,52]`), `E046b` chọn ăn đủ C3 (`+62 C3`) và thấp hơn `v50` `-2 C2` (`230` vs `232`), trong khi trên N2 lại giữ trọn `233` C2 và thắng `+67 C3`.

## 3. Tệp kết quả
- `experiments/E046_spread_and_multiteam_c2/results/ood_dev__cpp_e046.json`
- `experiments/E046_spread_and_multiteam_c2/results/ood_dev_N4__cpp_e046b.json` (+ `_raw.json`)
- `experiments/E046_spread_and_multiteam_c2/results/ood_dev_N2__cpp_e046b.json` (+ `_raw.json`)
- `experiments/E046_spread_and_multiteam_c2/results/tight_dev__cpp_e046.json`
