# E042: Mid-Edge Meet (hẹn tiếp xăng trên ô trung gian dọc tuyến), báo cáo

- **Trạng thái:** **rejected** (không mở `holdout`, code đã gỡ sạch về `cpp_v5.0` `E040`)
- **Commit gốc:** `61e6072` (giao thức trước thực nghiệm)

## Kết quả

### Nhánh `E042a`: Mid-Edge Meet ngay trong vòng R&R (`compile_meet()` mọi vòng lặp)
- `practice_m28` (5 đề × 3 seed vs `E040` `cpp_v52`): **`2 W / 3 L / 0 T`** — tổng `C3` tăng `+70` (`Q4: 407.3→424.7`, `Q5: 445→454`), nhưng `Q4` tụt `-1 C2` ở cả 3 seed do rollout đánh giá quá lạc quan nhánh `C3` và bỏ qua nhánh phòng thủ `spread_mode=1`.
- `tight_dev` (20 đề): **`11 W / 9 L / 0 T`** (`p = 0.82`, `dC2 = -1`, `dC3 = +12`).
- `dev` (60 đề): **`11 W / 13 L / 36 T`** (`p = 0.84`, `dC3 = -29`), tốc độ chậm gấp `3–7×` (`DEV_B` từ `1.09s → 7.65s`, `DEV_A30` chạm chốt `15.65s`) do vòng `O(|pts|^2)` ở nhánh 2-refill + cache miss Dijkstra trên ô trung gian.

### Nhánh `E042b`: Post-R&R Mid-Edge Meet (chỉ chạy 1 lần sau R&R, giữ nguyên R&R & rollout sạch)
- `pytest`: **`21/21` pass (`45.40s`)** trên CPU sạch.
- `practice_m28` (5 đề × 3 seed): **`3 W / 1 L / 1 T`** (`p = 0.625`, giữ trọn `Q4 C2 = 319.67` và tăng `C3: 407.3→414.3`, `Q5: 445→450.3`).
- `tight_dev` (20 đề): **`10 W / 8 L / 2 T`** (`p = 0.8145`).
- `dev` (60 đề, chạy trên CPU sạch): **`5 W / 3 L / 52 T`** (`p = 0.7266`, `dC2 = 0`, `dC3 = +6`, tức **`+0.10 C3/đề`**), nhưng `avg_max_day` vẫn tăng `+24–37%` (`DEV_A: 2.61s → 3.25s`, `DEV_B: 1.09s → 1.49s`, `DEV_S: 2.07s → 2.72s`).

## Chẩn đoán & Kết luận

- Vì `cpp_v5.0` đã có `k = -1` (nạp tại chỗ đầu ngày), nạp 2 lần, và `build_proactive_refuel` (vốn đã cắt mặt tiếp xăng trên mọi ô đồng bằng/núi giữa tuyến), mật độ spot trên bản đồ đủ dày nên cửa sổ Mid-Edge Meet chỉ kích hoạt khác biệt trên `8/60` đề `dev` (`+0.10 C3/đề`), không đủ bù cho `~180` dòng code phức tạp và `+24–37%` thời gian.
- **Quyết định:** **Bác bỏ sạch `E042`**, không mở `holdout`, giữ nguyên champion `E040` (`cpp_v5.0`) gọn và nhanh. Chuyển sang **Chặng 3 (`E043`: Adaptive Compute Scaling + Multi-Team Rollout Robustness + End-of-Day Density Positioning)**.
