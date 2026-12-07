# Cấu hình Đề thi & Bảng xếp đội Chính thức — Procon Vietnam 2026 (HEXUDON)

> Nguồn: Thông báo chính thức BTC (lưu ngày 2026-12-07). Đội nhà: **`HCMUTE.AlwaysYou`** (Bảng 1.1).

---

## 1. Cấu hình 6 profile map thi chính thức

| Thông số | `easy (V1 - V2)` | `medium (V1 - V2)` | `hard (V1 - V2)` | `very_hard (V1 - V2)` | `medium (V3)` | `hard (V3)` |
|---|---:|---:|---:|---:|---:|---:|
| **`width`** | 32 | 20 | 26 | 32 | 24 | 32 |
| **`height`** | 32 | 20 | 26 | 32 | 24 | 32 |
| **`days_per_game`** | 6 | 7 | 8 | 10 | 7 | 8 |
| **`seconds_per_day`** | **30s** | **45s** | **45s** | **45s** | **60s** | **60s** |
| **`steps_per_day`** | `[64, 256]` | `[40, 160]` | `[52, 208]` | `[64, 256]` | `[48, 192]` | `[64, 256]` |
| *(công thức chung)* | `[(w + h), 4 * (w + h)]` | `[(w + h), 4 * (w + h)]` | `[(w + h), 4 * (w + h)]` | `[(w + h), 4 * (w + h)]` | `[(w + h), 4 * (w + h)]` | `[(w + h), 4 * (w + h)]` |
| **`spot_num`** | 32 | 20 | 26 | 32 | 24 | 32 |
| **`brand_num`** | *(chưa điền)* | 16 | 24 | **32** | 18 | 26 |
| **`spot_capacity`** | *(chưa điền)* | 4 | 5 | 5 | 5 | **7** |
| **`agent_per_team`** | **7** | 4 | 5 | 5 | 5 | **7** |
| **`agent_selection_seconds`** | 30s | 45s | 45s | 45s | **90s** | **120s** |
| **`fuel_limits`** | `recommended` | `recommended` | `recommended` | `recommended` | `recommended` | `recommended` |
| **`TIME (minute)`** | 3.5 | 6 | 6.75 | 8.25 | 8.5 | 10 |

---

## 2. Cấu trúc bảng đấu & Số đội mỗi trận (`players`)

### Vòng 1 — 6 bảng, **4 đội / bảng** (`players = 4`)
| Bảng 1.1 | Bảng 1.2 | Bảng 1.3 | Bảng 1.4 | Bảng 1.5 | Bảng 1.6 |
|---|---|---|---|---|---|
| HCMUE.Codex | UET.TLE Speedrun | HaUI.HIT-HK | IUH.Vichdo | FPTU CT.PizzaHuTieu | PTIT.DeepThink |
| FPTU CT.BanhXeo | HCMUE.Platinum | UET.The Agents | DAU.Second Procon | PKA.M10isGOAT | DAU.First Procon |
| HaUI.DopamineRush | PTIT.SonicBusters | UMT.Fenila::Solitude | PKA.CR7isGOAT | IUH.Brainiac | HUTECH.01 |
| **HCMUTE.AlwaysYou** | HUIT.SkyNova | VKU.PhoenixPA | CTU.ctu.edu.vn | BKDN.PROCON | USTH.Nguyễn Ngọc Hiếu |

### Vòng Vớt — 2 bảng, **6 đội / bảng** (`players = 6`)
- **Bảng v.1:** Hạng 3 các bảng `1.1, 1.3, 1.5` + Hạng 4 các bảng `1.1, 1.3, 1.5`.
- **Bảng v.2:** Hạng 3 các bảng `1.2, 1.4, 1.6` + Hạng 4 các bảng `1.2, 1.4, 1.6`.

### Vòng 2 — 2 bảng, **8 đội / bảng** (`players = 8`)
- **Bảng 2.1:** Hạng 1 & Hạng 2 các bảng `1.1, 1.3, 1.5` + Hạng 1 & Hạng 2 bảng `v.1`.
- **Bảng 2.2:** Hạng 1 & Hạng 2 các bảng `1.2, 1.4, 1.6` + Hạng 1 & Hạng 2 bảng `v.2`.

### Vòng Chung kết (V3) — 1 bảng, **10 đội** (`players = 10`)
- Top 5 bảng `2.1` + Top 5 bảng `2.2`.

---

## 3. Lưu ý kỹ thuật quan trọng cho solver (`cpp_planner`)

1. **Ngân sách thời gian lớn hơn Practice (`30s` → `45s` ở V1–V2, `60s` ở V3; chọn đội hình tới `90s–120s` ở V3):**
   Solver cần tự động co giãn độ sâu tìm kiếm (`iterations`, `beam_width`, `rollout_iters`, `rollout_beam`, `kind_time`) theo `day_seconds` và `agent_selection_time_limit` thay vì cố định ở mức `30s` (tránh bỏ phí 80–90% thời gian BTC cho).
2. **Các chế độ biên cần stress-test 100% không lỗi / không fallback:**
   - `steps_per_day` tới **`256`** trên map `32×32` (`easy`, `very_hard`, `hard V3`).
   - `agent_per_team = 7` và `spot_capacity = 7` (`tot_stock = 224` ở `hard V3`).
   - `brand_num = spot_num = 32` (`very_hard V1-V2`, 100% tight C2 dưới shared traffic `N4`/`N8`).
3. **Script mô phỏng & benchmark đúng 6 profile chính thức:** [scripts/bench_contest_2026.py](file:///Users/kotori/Documents/procon/scripts/bench_contest_2026.py).
