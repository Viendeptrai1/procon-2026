# E040: `cpp_planner` có lợi gì khi được tìm kiếm lâu hơn?

- Viết ngày 2026-11-30, **trước khi** chạy sweep. Sau khi chạy không sửa mục 1–4; mọi thay đổi ghi ở mục "Sửa đổi".
- Loại: **thăm dò** (bước 1 của ý tưởng "chạy hết thời gian, nộp lại ở các mốc 30/50/75/90%"). Không phải cổng thăng hạng.

## 1. Câu hỏi và giả thuyết

Lần `smoke` ngày 2026-11-30 (12 map, laptop 8 nhân) cho thấy `cpp_planner` v4.5 dừng vì đã chạy hết số vòng trong config, không phải vì hết giờ. Thời gian giải mỗi ngày trung bình 7,8% `daySeconds`, lớn nhất 28,5%, không ngày nào chạm ngân sách 35%. Câu hỏi: dùng phần thời gian còn thừa thì được thêm bao nhiêu điểm, và nên dồn thời gian vào đâu?

Lõi C++ có hai pha. Tăng riêng từng pha để biết pha nào đáng đầu tư:
- **Pha sinh phương án:** `iterations`, số vòng phá rồi dựng lại của các start, chạy tới 62% ngân sách.
- **Pha chấm phương án:** `rollout_iters`, độ mạnh của planner chơi thử 3 ngày tới, dùng để chọn phương án.

Giả thuyết:
- **H1:** thêm vòng ở pha sinh làm tăng điểm.
- **H2:** thêm vòng ở pha chấm làm tăng điểm, nhờ chọn đúng phương án hơn (E029, E035: chọn sai là nguồn mất điểm).
- **H0:** v4.5 đã gần hội tụ; chênh lệch không vượt mức nhiễu khi chỉ đổi seed.

## 2. Thiết lập

- **Bộ đề:** 12 instance trong `tools/jpbench/sets/e033_cpp_smoke.txt`, lấy từ `case_batch_v3_seed0` (fingerprint `d36d904f404db87c`). Mười hai instance này được chọn trải đều theo thời gian giải của E019. Đây là tầng `dev` của E023, được xem tự do. Không đụng holdout hình học `v3_holdout_seed1`, `holdout`, `lowho`, `final`.
- **Seed:** 0 và 1.
- **Cấu hình:** mọi tham số khác giữ mặc định v4.5. Mọi cấu hình dùng `budget=0.9`, kể cả mốc `it4000`; ở mốc thì ngân sách này không ràng buộc vì nó chỉ dùng tối đa 28,5%.

  | Nhãn | Thay đổi so với v4.5 |
  |---|---|
  | `it4000` (mốc) | không |
  | `it8000`, `it16000`, `it32000` | `iterations` ×2, ×4, ×8 |
  | `ro640`, `ro1280` | `rollout_iters` ×2, ×4 |
  | `it16000ro1280` | cả hai ×4 |

- **Máy:** laptop của người dùng, 1 trận một lúc, `threads=8`, máy không chạy việc nặng khác. Windows build không AVX (`-msse4.2 -mtune=native`).
- **Lệnh:**
  ```powershell
  cd D:\procon2026\tools\jpbench
  python run_e033_cpp.py sweep                      # 7 cấu hình × 2 seed
  python run_e033_cpp.py sweep-analyze              # chấm lại từ file đã có
  ```
  Kết quả nằm ở `results/e033_cpp/sweep/`: `cpp_<cấu hình>__s<seed>.json`, log chi tiết `detail_<...>`, và `analysis/SWEEP.md` cùng `sweep_maps.csv`.

## 3. Đo gì

- **Theo map:** trung bình các seed, so theo thứ tự (hợp lệ, C1, C2, C3) với mốc. Báo W / L / T, sign test, ΔC1, ΔC2, ΔC3, ΔC3 %, số phần / trần, và các map giảm C1/C2.
- **Mức nhiễu tham chiếu:** chính mốc `it4000` seed 1 so với seed 0.
- **Thời gian:** thời gian dùng / `daySeconds` (trung bình và lớn nhất), số ngày chạm chốt, số nhân CPU bận (thời gian CPU / thời gian thực), tổng thời gian chạy.

## 4. Tiêu chí (đặt trước)

Một cấu hình X được coi là **có ích** nếu thoả cả bốn điều:
1. Hợp lệ 24/24, không ngày nào lùi về greedy.
2. Không map nào giảm C1 hoặc C2 so với mốc.
3. ΔC3 ≥ +0,5% **và** lớn hơn trị tuyệt đối ΔC3 của mức nhiễu tham chiếu.
4. W ≥ 2 × L theo map. Với 12 map, p ≤ 0,05 là không bắt buộc, vì đây là thăm dò.

Quyết định:
- **Làm bước 2** (sửa lõi C++ sang kiểu anytime, nộp lại ở các mốc) nếu ít nhất một cấu hình có ích. Thiết kế anytime ưu tiên nút (`iterations` hay `rollout_iters`) cho lợi nhiều nhất trên mỗi giây thêm vào.
- **Dừng hướng này** nếu mọi cấu hình có ΔC3 trong khoảng ±0,3% hoặc nằm trong mức nhiễu tham chiếu, hoặc mọi cấu hình mạnh hơn mốc đều giảm C2 ở ít nhất một map (dấu hiệu "tìm kiếm mạnh hơn làm hỏng các ngày sau", như E010).
- **Không rõ** (nằm giữa hai trường hợp trên): chạy thêm seed 2 và 3 cho cấu hình tốt nhất cùng mốc, rồi áp lại đúng tiêu chí trên. Chỉ được làm một lần.

E040 **không** đổi mặc định của `cpp_planner`. Mọi đổi mặc định cần PROTOCOL riêng: so trên toàn bộ `dev` (400 instance, 3 seed) rồi mở holdout hình học một lần.

## 5. Hạn chế đã biết

- 12 map × 2 seed chỉ thấy được hiệu ứng cỡ ≥ 0,5% số phần. Hiệu ứng nhỏ hơn sẽ bị coi là không rõ.
- `cpp_planner` dừng theo đồng hồ và đa luồng, nên cùng seed vẫn có thể ra kết quả khác giữa các lần chạy. Mức nhiễu tham chiếu đo phần này cùng với nhiễu do seed.
- Kết quả offline với một đội và nhiễu giao thông cố định (`traffic.py`) chưa chắc giữ nguyên trong trận 46 đội thật.
- Thời gian đo trên Windows không AVX. Máy thi có thể nhanh hơn hoặc chậm hơn.
- Chạy offline không chấm được việc "nộp lại ở mốc": mỗi mức thời gian phải chạy riêng một trận, vì kế hoạch hôm nay ảnh hưởng tới ngày mai.

## Sửa đổi

- (Chưa có)
