# So sánh: `planner` E019 / E033 (Python) và `cpp_planner` (C++17, v3.1 → v4.4 → v4.5)

- **Ngày lập:** 2026-11-30
- **Nhánh:** `traffic-and-rollout`
- **Nguồn số liệu:** các file `results/*.json` trong `experiments/E019_mobile_start`, `E037_cpp_planner`, `E038_cpp_v4_multiteam` và `E039_pick_mode`. Mọi con số W/L/T và chênh lệch trong file này được **tính lại từ record gốc**, không chép từ `REPORT.md` (cách tính ở mục 8).

## 1. Tóm tắt

- So với E019, bản C++ **không thua ván nào**, trên mọi bộ đề có đối chứng, ở cả ba phiên bản v3.1, v4.4 và v4.5.
  - Tính lại theo thứ tự xếp hạng chính thức, v3.1 đạt **175 W / 0 L / 8 T trên 183 bản đồ**, đúng như con số trong `E037/REPORT.md`.
  - Hòa chỉ xảy ra ở các đề stress đã đạt trần.
- **Phần lớn lợi thế đến từ số phần (C3).**
  - C1 (số loại cả trận) không đổi, vì E019 đã đạt trần.
  - C2 (số loại theo ngày) chỉ tăng rõ trên bộ đề mới khó (`practice_m28`: **+75 C2** trên 5 đề).
  - Số phần tăng **+2,6–2,9%** ở tầng A/B, **+6,1%** ở bộ xăng thấp `lowho` và **+15,6%** ở `practice_m28`.
- **Phần lớn bước nhảy đến ngay từ v3.1.**
  - v4.4 chỉ cộng thêm khoảng +0,1–0,3% số phần so với v3.1.
  - v4.5 chỉ khác v4.4 ở cách chọn loại xe đầu trận; nó tạo khác biệt chủ yếu ở đề stress `HO_S` (`HO_S08` **+125** phần).
- **So với E033** (bản Python có hẹn gặp, chưa được thăng hạng), tính trên file kết quả gốc của E033:
  - Bản C++ thắng **mọi bản đồ không hòa**: `dev` 56 / 0 / 4, `holdout` 70 / 0 / 2 (v4.5), `lowho` 30 / 0 / 0, Match #28 5 / 0.
  - Số phần cao hơn +2,4–2,7% ở tầng A/B và +5,1% ở `lowho`.
  - Ở `HO_S10`, bản đồ làm E033 trượt xác nhận, bản C++ được C2 cao hơn (mục 4b).
- **Hợp lệ 100%** ở mọi lượt chạy có trong file kết quả, và `fallback_days = 0`.
- **Những điểm cần nhớ khi đọc kết quả** (chi tiết ở mục 6):
  - Bản C++ chạy 1 seed trên `dev`/`holdout`/`lowho`, còn E019 chạy 3 seed.
  - Holdout seed 5001 đã được mở cho 5 lần thăng hạng.
  - Chưa thấy bằng chứng nộp bản C++ lên server để xác nhận điểm online khớp offline.

## 2. Hai phiên bản được so sánh

| | Bản của bạn: E019 | Bản nâng cấp: `cpp_planner` |
|---|---|---|
| Label | `planner_e019_mstart` | `cpp_v31` (E037), `cpp_v44` (E038), `cpp_v44_rollout` = v4.5 (E039, champion hiện tại) |
| Ngôn ngữ | Python, 1 luồng | C++17 đa luồng (mặc định 8 luồng), gọi qua `ctypes` từ `src/solvers/cpp_planner.py`; lõi ở `src/solvers/cpp_core/hex_engine.cpp` (~4000 dòng) |
| Ngân sách mỗi ngày | Cố định theo số vòng (200 vòng R&R); trên laptop ngày lâu nhất dùng 19–24% `daySeconds` | Theo thời gian: `budget = 0.35 × daySeconds`, dừng khi hết giờ |
| Kiểm tra trước khi nộp | Simulator Python (guard) | Simulator Python kiểm tra **mọi** kế hoạch C++ trả về; không hợp lệ thì lùi về `greedy` |

## 3. Khác biệt về thuật toán

| Thành phần | E019 (Python) | `cpp_planner` |
|---|---|---|
| Khởi đầu lời giải | 4 start: chèn rẻ nhất, beam brands-first, beam servings-only, lịch hai trạm (`0:0m`, chỉ khi ngày > 1,3 bình) | Danh mục 18–30 start chạy song song: `MEET` (13 biến thể λ/κ/seed), `DEPOT` (4), `PLAIN` (1), `MOBILE` (2, khi ngày > 1,1 bình), cộng thêm start theo ngưỡng tắc và chế độ nhiều đội |
| Tìm kiếm | 200 vòng phá rồi dựng lại, chia giữa các start | 4000 vòng R&R (có tuỳ chọn SA), beam 400, `local_search` đa xe (2-opt, relocate giữa các xe, swap 1-1), `pack_route_pool` (96 tuyến/xe ghép lại), `detour_polish` 5 lượt ở cấp ô hex (v4.4) |
| Tiếp nhiên liệu | Xe tiếp nhiên liệu đứng trạm cả ngày (1 trạm hoặc 2 trạm), cứu 1 xe ít xăng nhất qua đêm | **Hẹn gặp (`MeetRoutes`)**: tối đa 2 lần mỗi xe mỗi ngày, cho phép hẹn ngay ô xuất phát (`k = -1`); tiếp xăng chủ động dọc tuyến cho nhiều xe; Reverse Dijkstra để tránh gai thời gian |
| Spot đi ngang | Không tính | Chèn có nhận biết spot nằm trên đường đi (pass-through) |
| Thiếu loại trong ngày | Thử thêm tới 8 seed (`complete`) | Toán tử `repair_missing_brands()` đẩy chuỗi còn thiếu vào tuyến; v4.4 thêm `stop_after_brands` + phân tán Voronoi/K-center khi C2 có nguy cơ tụt (`spread_mode`) |
| Chọn kế hoạch theo tương lai | Rollout 1 ngày (planner nhanh 40 vòng) | Rollout 3 ngày, chiết khấu C3 theo γ = 0,82ᵗ (C1/C2 cộng nguyên), 320 vòng, beam 120 |
| Giao thông | Giả định một đội, tự ghi lịch sử đường | Như E019, cộng phạt đường gần ngưỡng tắc (`kappa_load`, v4.4); `traffic_mode="auto"` tự phát hiện trận nhiều đội (ngày 0 qua `others`, các ngày sau so traffic dự đoán với traffic quan sát) |
| Chọn loại xe đầu trận | Quy tắc `need` (xe cuối làm xe tiếp nhiên liệu) | v3.1, v4.4: xe trung tâm nhất (`central`). v4.5: chơi thử cả trận (4 seed × 350 vòng) cho phương án 0 xe tiếp nhiên liệu và từng vị trí 1 xe; chỉ đổi khỏi `central` khi hơn ≥ 0,8% C3 (≥ 1,0% với 0 xe); giữ `central` khi rollout nhanh < 99% trần C2 |

Theo chẩn đoán trong `docs/evidence/2026-11-20_practice_m28.md`, E019 yếu nhất trên đề ngày ngắn, xăng thấp:
- Lịch hai trạm không bao giờ bật, vì ngày ≤ 1,3 bình.
- Phần dự trữ để quay về trạm làm cụt tuyến.
- Mỗi đêm chỉ cứu được 1 xe, nên có những ngày 2 xe gần cạn bình.

Cơ chế hẹn gặp và tiếp xăng chủ động của bản C++ nhắm đúng vào chỗ này. Bộ `practice_m28` và `lowho` cũng là nơi chênh lệch lớn nhất (mục 4).

## 4. Kết quả so với E019 (tính lại)

Cách đọc:
- **W/L/T:** so từng bản đồ theo thứ tự chính thức (C1 → C2 → C3), lấy trung bình các seed của mỗi bên.
- **p:** sign test hai phía, bỏ các ván hòa.
- **Tỉ lệ / trần:** trung bình của `servings / servings_bound` (trần chặt).

| Bộ đề | Số map | Bản C++ | W / L / T | p | ΔC2 (tổng) | ΔC3 (tổng) | ΔC3 % | Số phần / trần: E019 → C++ |
|---|---:|---|---:|---:|---:|---:|---:|---|
| `dev` A+B | 48 | v3.1 | 48 / 0 / 0 | < 10⁻¹⁴ | +2,7 | +880 | +2,81% | 0,785 → 0,809 |
| | | v4.4 | 48 / 0 / 0 | < 10⁻¹⁴ | +2,7 | +906 | +2,89% | 0,785 → 0,809 |
| `dev` S | 12 | v3.1 | 8 / 0 / 4 | 0,0078 | 0 | +143 | +2,04% | 0,831 → 0,842 |
| | | v4.4 | 8 / 0 / 4 | 0,0078 | 0 | +155 | +2,21% | 0,831 → 0,843 |
| `holdout` A+B | 60 | v3.1 | 60 / 0 / 0 | < 10⁻¹⁷ | +1,0 | +900 | +2,57% | 0,804 → 0,826 |
| | | v4.4 | 60 / 0 / 0 | < 10⁻¹⁷ | +1,0 | +962 | +2,75% | 0,804 → 0,827 |
| | | **v4.5** | **60 / 0 / 0** | < 10⁻¹⁷ | +1,0 | +963 | +2,75% | 0,804 → 0,827 |
| `holdout` S | 12 | v3.1 | 8 / 0 / 4 | 0,0078 | +5,3 | +59 | +1,24% | 0,800 → 0,807 |
| | | v4.4 | 8 / 0 / 4 | 0,0078 | +4,3 | +76 | +1,59% | 0,800 → 0,808 |
| | | **v4.5** | **10 / 0 / 2** | 0,0020 | +4,3 | +214 | +4,50% | 0,800 → 0,831 |
| `lowho` (xăng thấp) | 30 | v3.1 | 30 / 0 / 0 | < 10⁻⁸ | +0,7 | +559 | +6,00% | 0,830 → 0,879 |
| | | **v4.4 = v4.5** | **30 / 0 / 0** | < 10⁻⁸ | +0,7 | +569 | +6,11% | 0,830 → 0,880 |
| `practice` (Match #11) | 8 | v3.1 | 8 / 0 / 0 | 0,0078 | 0 | +195 | +3,42% | 0,754 → 0,780 |
| | | v4.4 | 8 / 0 / 0 | 0,0078 | 0 | +208 | +3,65% | 0,754 → 0,781 |
| `mock` (Contest #14) | 8 | v3.1 | 8 / 0 / 0 | 0,0078 | 0 | +184 | +3,86% | 0,765 → 0,800 |
| | | v4.4 | 8 / 0 / 0 | 0,0078 | 0 | +200 | +4,19% | 0,765 → 0,803 |
| `practice_m28` (Match #28) | 5 | v3.1 | 5 / 0 / 0 | 0,0625 | **+75,3** | +310 | +15,85% | 0,503 → 0,583 |
| | | v4.4 | 5 / 0 / 0 | 0,0625 | **+76,7** | +306 | +15,63% | 0,503 → 0,582 |

Ghi chú:
- Không có bản đồ nào mà bản C++ kém E019 ở C1 hoặc C2.
- Ván "thắng sát nút" nhất vẫn hơn E019 khoảng +1 đến +4 phần (ví dụ `HO_B03` 365,7 → 367; `DEV_B04` 388,3 → 391).
- Thắng lớn nhất:
  - `HO_S08` 550 → 675, v4.5, nhờ chọn loại xe bằng rollout.
  - `LH_B16` 329 → 402.
  - `LH_B18` 268 → 333.
  - `DEV_B07` 267 → 322.
  - `Q1` của Match #28: 278,3 → 314,3 C2 và 327 → 388 C3.
- Nếu chỉ lấy seed 0 của E019 để so 1 seed với 1 seed, kết quả gần như không đổi. Trường hợp đổi nhiều nhất là `holdout` A+B với v3.1: 58 W / 2 L thay vì 60 / 0. Lợi thế không phải do cách lấy trung bình.

### Bước cải tiến giữa các bản C++ (theo `REPORT.md` của E038, E039; tôi không tính lại)

| Bước | Kết quả nêu trong báo cáo | Nhận xét |
|---|---|---|
| v3.1 → v4.4 (E038) | 103 W / 59 L / 41 T trên 203 map, p = 0,00068, +15 C2, +125 C3 | Thắng chủ yếu nhờ C3 rất nhỏ; trên `holdout` A+B chỉ 26/21/13 (p = 0,56). Tăng C2 tập trung ở `tight_dev` (+15) |
| v4.4 → v4.5 (E039) | 19 W / 7 L / 177 T trên 203 map, p = 0,029, +209 C3 | 177/203 map hòa (chọn cùng đội hình); +117 trong số đó đến từ một map (`HO_S08`) |

## 4b. So với E033 (`meet=true`)

E033 là bản E019 thêm phương án hẹn gặp. Đây là bản Python mạnh nhất trước khi có bản C++, nhưng **chưa bao giờ được thăng hạng**: nó qua vòng dev nhưng làm giảm C2 ở `HO_S10` trên holdout. Vì vậy E037 so bản C++ với E019, không so với E033.

**Nguồn dữ liệu.** Kết quả E033 lấy từ bản repo ở `D:\NguyenHoangHa_nam4\procon\procon-2026\data\results\`:
- `e033_e034.tgz` → `results/arms/e033__{dev,lowtune}__s0..s5.json` (6 seed, máy khoa-gpu, 30 trận song song)
- `e033_confirm.tgz` → `holdout__e033.json`, `lowho__e033.json` (3 seed, commit `5f13ac9`, cùng máy)

Fingerprint bộ đề khớp với kết quả C++ (`dev` `2d82b50941c62751`, `holdout` `9ade33a7cff0c05d`, `lowho` `08c49ac38e153a00`). Tôi đã chạy lại phép so E033 với E019 trên `holdout` và `lowho` để kiểm tra, và ra đúng số trong báo cáo E033: `lowho` 24 W / 0 L / 6 T; `holdout` 33 W / 5 L / 34 T; giảm C2 ở `HO_S10`. Các file gốc được chép vào `experiments/E033_meet/results/`.

Cách tính giống mục 4: mỗi bản đồ lấy trung bình các seed của mỗi bên (E033 có 6 hoặc 3 seed, bản C++ có 1 seed), so theo thứ tự C1 → C2 → C3.

| Bộ đề | Số map | Bản C++ | W / L / T | p | ΔC2 (tổng) | ΔC3 (tổng) | ΔC3 % | Số phần / trần: E033 → C++ |
|---|---:|---|---:|---:|---:|---:|---:|---|
| `dev` A+B | 48 | v3.1 | 48 / 0 / 0 | < 10⁻¹⁴ | +2,5 | +818 | +2,61% | 0,788 → 0,809 |
| | | v4.4 | 48 / 0 / 0 | < 10⁻¹⁴ | +2,5 | +844 | +2,69% | 0,788 → 0,809 |
| `dev` S | 12 | v3.1 | 8 / 0 / 4 | 0,0078 | 0 | +134 | +1,90% | 0,832 → 0,842 |
| | | v4.4 | 8 / 0 / 4 | 0,0078 | 0 | +146 | +2,08% | 0,832 → 0,843 |
| `holdout` A+B | 60 | v3.1 | 60 / 0 / 0 | < 10⁻¹⁷ | +1,0 | +836 | +2,38% | 0,805 → 0,826 |
| | | v4.4 | 60 / 0 / 0 | < 10⁻¹⁷ | +1,0 | +898 | +2,56% | 0,805 → 0,827 |
| | | **v4.5** | **60 / 0 / 0** | < 10⁻¹⁷ | +1,0 | +899 | +2,56% | 0,805 → 0,827 |
| `holdout` S | 12 | v3.1 | 8 / 0 / 4 | 0,0078 | +6,3 | +55 | +1,15% | 0,801 → 0,807 |
| | | v4.4 | 8 / 0 / 4 | 0,0078 | +5,3 | +72 | +1,51% | 0,801 → 0,808 |
| | | **v4.5** | **10 / 0 / 2** | 0,0020 | +5,3 | +210 | +4,41% | 0,801 → 0,831 |
| `lowho` | 30 | v3.1 | 30 / 0 / 0 | < 10⁻⁸ | 0 | +467 | +4,96% | 0,838 → 0,879 |
| | | **v4.4 = v4.5** | **30 / 0 / 0** | < 10⁻⁸ | 0 | +477 | +5,06% | 0,838 → 0,880 |
| `practice_m28` (seed 0, số của E033 lấy từ file bằng chứng) | 5 | v3.1 | 5 / 0 / 0 | 0,0625 | +43 | +264 | +13,1% | — |
| | | v4.4 | 5 / 0 / 0 | 0,0625 | +45 | +231 | +11,4% | — |

Nhận xét:
- **Bản C++ thắng E033 ở mọi bản đồ không hòa**, trên mọi bộ đề, ở cả ba phiên bản. Không bản đồ nào bản C++ kém E033 ở C1 hoặc C2.
- **`HO_S10`** là bản đồ làm E033 trượt xác nhận. Ở đây bản C++ đạt C2 = 325–326, so với 319,7 của E033 và 321 của E019, dù số phần thấp hơn E033 1,3 (344 so với 345,3). Theo thứ tự chính thức, đây vẫn là thắng.
- **Phần lợi của E033 so với E019 quá nhỏ để thay đổi bức tranh.** So cùng máy, E033 chỉ hơn E019 +0,19% số phần trên `holdout` A+B và +0,99% trên `lowho`. Vì vậy bản C++ hơn E033 gần như đúng bằng mức nó hơn E019, chỉ thấp hơn khoảng 0,2 điểm phần trăm ở tầng A/B và khoảng 1 điểm ở `lowho` (5,1% thay vì 6,1%).
- **Chênh lệch lớn nhất nằm ở bản đồ ít xăng và đề stress:**
  - `LH_B16` +71
  - `HO_S08` +124 (v4.5)
  - `HO_B21` +57
  - `DEV_S03` +54
  - `LH_B18` +48

  Cả hai bản đều dùng ý tưởng hẹn gặp. Như vậy phần lợi thêm đến từ những thứ chỉ bản C++ có:
  - hẹn 2 lần mỗi ngày và hẹn ngay tại ô xuất phát;
  - tiếp xăng chủ động cho nhiều xe;
  - nhận biết spot đi ngang;
  - tìm kiếm sâu hơn.
- **Không so được `lowtune`** vì bản C++ chưa chạy bộ này.
- **Không so được thời gian.** Ngày chậm nhất của E033 (66–80% `daySeconds`) đo trên khoa-gpu khi chạy 30 trận song song, không cùng điều kiện với bản C++.

## 5. Bộ đề không có đối chứng E019

| Bộ đề | Bản | Kết quả | Ngày lâu nhất / `daySeconds` |
|---|---|---|---|
| `tight_dev` (20 đề tầng C: 32 chuỗi = 32 spot, ngày ngắn) | v3.1 | C2 6335 / 6400 = 0,990 | 9,5% |
| | v4.4 | C2 6350 / 6400 = 0,992 | 20,3% |
| `tight_ho` (20 đề tầng C chưa thấy) | v4.4 | C2 6384 / 6400 = 0,9975 | 18,5% |
| `dev_tr` (48 map × 4 mức nhiễu giao thông, 46 đội) | v4.4 | 192 / 192 hợp lệ, C2 = trần | 13,1% |

So với bảng xếp hạng server Match #28 (ngày 2026-11-20, trích từ `docs/evidence/2026-11-20_practice_m28.md`):
- Lấy đội tốt nhất của từng đề, cộng 5 đề được **1593 C2 / 2269 C3**.
- Bản C++ v4.4 (trung bình 3 seed, offline) đạt **1593 C2 / 2264 C3**.
- E019 đạt 1516 / 1958.

Bản C++ ngang mức tốt nhất server ở C2 và chỉ kém 5 phần ở C3. Đây là điểm offline; chưa nộp lên server để kiểm.

## 6. Những điểm cần lưu ý khi đọc kết quả

1. **Số seed không cân.** E019 chạy 3 seed ở mọi bộ, còn bản C++ chỉ chạy seed 0 trên `dev`, `holdout`, `lowho`, `tight_*`, `dev_tr`. So 1 seed với 1 seed vẫn cho kết quả tương tự (mục 4), nhưng độ dao động giữa các seed của bản C++ chưa được đo trên các bộ này.
2. **Holdout 5001 đã mở nhiều lần.** Theo `HOLDOUT_LOG.md`, bộ này đã được dùng cho E018, E019, E037, E038 và E039. Quy ước trong repo là sinh lại sau khoảng 3 lần thăng hạng. Hai bước v4.4 và v4.5 được quyết định trên holdout đã quen. Lần thăng hạng tới nên dùng holdout mới. Bộ `final` (9001) vẫn còn niêm phong.
3. **Thời gian không so trực tiếp được.**
   - Số giây trong file E019 ở `dev`/`holdout` đo trên Modal, còn bản C++ đo trên laptop M2. Bảng tính ra ngày lâu nhất 45–74% (E019) so với 10–35% (C++), nhưng hai con số này không so được với nhau.
   - So cùng máy laptop thì E019 dùng 19–24% `daySeconds`, bản C++ dùng 28–30%. Khoản 30% này là ngân sách 35% được dùng có chủ đích, kèm tải nền khi đo.
   - Cả hai đều dưới cổng 50%.
4. **Bản C++ được dùng nhiều tài nguyên hơn hẳn.** Nó chạy 8 luồng, theo thời gian, và theo E037 thì tìm kiếm sâu hơn khoảng 20 lần. Một phần lợi thế đến từ việc dùng hết thời gian cho phép, không chỉ từ ý tưởng thuật toán. Luật cho phép làm vậy, nhưng nếu máy thi ít lõi hơn M2 thì điểm có thể thấp hơn. Nên đo lại với `threads=2` hoặc `4` trên máy sẽ dùng khi thi.
5. **Chưa xác nhận trên server.** Quy trình trong `CLAUDE.md` có bước "xác nhận điểm trên server". `E037/REPORT.md` ghi bước này là việc tiếp theo, cần người dùng đồng ý, và tôi không thấy file bằng chứng nào trong `docs/evidence/` cho bản C++. Với E019, việc này đã làm (8/8 câu practice khớp offline).
6. **Một số kết quả v3.1 chạy trên code chưa commit.** Các file `dev`, `practice`, `mock`, `practice_m28`, `tight_dev` của E037 có `dirty = true` (commit `18182fd`). Riêng `holdout`/`lowho` của E037, và toàn bộ kết quả E038, E039, đều sạch.
7. **Môi trường build.**
   - `cpp_planner.py` biên dịch bằng `clang++ -O3 -march=native` lúc chạy, và đặt đuôi `.so` cho mọi hệ không phải macOS.
   - Trên Windows cần kiểm tra có `clang++` không, và file `.so` có nạp được bằng `ctypes` không. Nếu không, phải chạy trong WSL hoặc trên Mac.
   - `-march=native` nghĩa là thư viện build trên máy này có thể không chạy trên máy khác.
8. **Văn phong của các `REPORT.md` E037–E039 mạnh hơn số liệu.** Ví dụ "chống overfit xuất sắc", hay "loại bỏ hoàn toàn sai lệch" chỉ dựa trên 24 trận. Số liệu gốc vẫn ủng hộ kết luận chính, nhưng nên đọc các chênh lệch nhỏ (v3.1 → v4.4 trên holdout A+B, p = 0,56) đúng như mức nhiễu của chúng.

## 7. Việc nên làm tiếp

- Nộp `cpp_planner` v4.5 lên practice server (Match #28), rồi ghi bằng chứng vào `docs/evidence/`. Việc này đụng server thật, cần bạn đồng ý.
- Chạy thêm seed 1, 2 cho bản C++ trên `dev`, `lowho` (rẻ trên Modal) để đo độ dao động.
- Đo bản C++ với số luồng của máy thi, kèm diễn tập `play --fake`.
- Sinh lại holdout trước lần thăng hạng kế tiếp.

## 8. Cách tính lại

- Với mỗi cặp (bộ đề, bản), ghép record theo `instance`. Mỗi bên lấy trung bình C1 = `distinct`, C2 = `cumulative`, C3 = `servings` qua các seed.
- So bộ ba (C1, C2, C3) theo thứ tự từ điển. Thời gian phản hồi là tiêu chí thứ 4 của BTC; offline tiêu chí này không phân định, nên được bỏ.
- **p** là sign test hai phía trên số W và L.
- **Tỉ lệ / trần** là trung bình `servings / servings_bound` của các bản đồ.
- Đối chứng E019:
  - `experiments/E019_mobile_start/results/{dev,holdout,lowho,practice,mock}__planner_e019_mstart.json`
  - `experiments/E037_cpp_planner/results/practice_m28__e019.json` (cho `practice_m28`)
- Lệnh tương đương trong repo, ví dụ với holdout:

```bash
python3 scripts/run_lab.py compare experiments/E019_mobile_start/results/holdout__planner_e019_mstart.json \
    experiments/E039_pick_mode/results/holdout__cpp_v44_rollout.json --prefix HO_A --prefix HO_B --by fuel_bin
```
