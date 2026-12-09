# E067: v5.3-A (kho trạng thái cuối ngày) ghép lên v5.2.1

Ngày viết: 2026-12-09, trước khi chạy. Máy: M5. Người dùng yêu cầu kiểm tra nhánh `origin/v5.3A-archive` (Hoangha0710, commit `aa2f080`).

## Ứng viên

- **v5.3-A:** thêm vào pool rollout các phương án có cùng C1/C2 hôm nay, nhưng tập ô cuối ngày của xe tuần tra khác (`arch_k`, `arch_cap`, `arch_slack`). Mô tả và số đo gốc: README trên nhánh đó (`experiments/E062_v53A_archive/README.md`).
- **Số đo gốc:** máy 2 nhân, `threads=2`, một seed, bảng giao thông cố định. Ứng viên gốc còn bật `adaptive_depth`.
  - So với v5.2.1: 21 thắng / 2 thua / 11 hòa trên 34 map, +0,24% C3.
  - Tự kiểm nhiều seed: thay đổi C2 là nhiễu.
- **Ở đây chỉ đo riêng A:** `CHAMPION` (v5.2.1) cộng `arch_k=2, arch_cap=6, arch_slack=3`. **Không** bật `adaptive_depth`, vì E061 đã bác `adaptive_depth`: nó thua 1–9 trước đối thủ yếu.
- **Code:** nhánh `e067-arch-on-v521`, commit `ded13c4`. Bản ghép chuyển các tham số `arch` sang một khối có nhãn `ARCH` sau cờ turbo; bản ghép tự động sẽ đọc nhầm cờ turbo thành `arch_k`. Khi `arch_k=0`, request giống hệt v5.2.1 (test `test_arch_block_follows_turbo_flag_and_is_absent_when_off`). Chạy từ worktree của nhánh đó.

## Cổng (như E063, chốt trước)

Map và nhánh champion: G1 và G3 dùng chung với E065, đọc ở `../E063_short_day_boost/results/g{1,3}_champ.json`.

| Khối | Map | Đội | Cặp |
|---|---|---|---|
| G1 | `base` + `steps_swing`, rep 101–108, 4 profile V1 | N4, 3 × v5.0 | 64 |
| G2 (không gây hại) | `base` + `steps_swing`, rep 201–208, V1_easy + V1_vhard | N4, weak | 32 |
| G3 | `base`, rep 101–104, V3_med + V3_hard | N10, default | 8 |

**Chấp nhận** khi:
- **G1:** tổng ΔC1 ≥ 0, tổng ΔC2 ≥ 0, thắng > thua với p ≤ 0,10, số #1 không giảm.
- **G2:** tổng ΔC1 ≥ 0, tổng ΔC2 ≥ 0, thắng ≥ thua.
- **G3:** tổng ΔC1 ≥ 0 và tổng ΔC2 ≥ 0.
- **An toàn:** 100% hợp lệ, không fallback, ngày dài nhất ≤ 0,5 × giây/ngày.

**Thứ tự (lọc trước):**
1. Chạy G1 trước.
2. Chỉ khi G1 đạt mới chạy G2 (cả hai nhánh) và G3.
3. G1 trượt thì dừng, giữ v5.2.1.

`CHAMPION` chỉ đổi khi mọi khối đạt và người dùng đồng ý.

Ghi chú (trước khi chạy): nhánh A chạy với `threads=10`, giống máy thi (champion khi thi dùng `cpu_count` = 10). Nhánh champion của E065 chạy với `threads=8`. Kết quả của engine không phụ thuộc số luồng: hai lượt giải với 8 và 10 luồng cho kế hoạch giống hệt nhau trên V1_med và V1_vhard (chọn loại xe và 2 ngày đầu). Vì vậy cặp so sánh vẫn công bằng.

## Chạy trên Modal (2026-12-09 11:35, trước khi có kết quả nhánh A)

Theo yêu cầu "nhanh hơn" và sự đồng ý dùng Modal của người dùng, **cổng E067 được quyết định bằng hai nhánh cùng chạy trên Modal**: `g1_champ_modal` (main) và `g1_arch_modal` (worktree), cùng map, cùng image. Không ghép hàng Modal với hàng local. Nhánh champion local (`../E063_short_day_boost/results/g1_champ.json`) để dành cho E065. Điều kiện cổng không đổi.
