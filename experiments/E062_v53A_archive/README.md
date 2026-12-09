# E062 — cpp_planner v5.3-A: kho trạng thái cuối ngày cho rollout

- **Nhánh:** `v5.3A-archive`, tách từ `924bd3c` (v5.2). Chưa merge vào `main` (v5.2.1).
- **Thay đổi:** chỉ `src/solvers/cpp_core/hex_engine.cpp` (+103 dòng), `src/solvers/cpp_planner.py` (3 tham số) và 1 test mới. Không đổi `CHAMPION`.
- **Mặc định tắt:** `arch_k=0` cho kết quả trùng hoàn toàn v5.2 (đã kiểm trên K013, K049).

## 1. Ý tưởng

Học từ hai repo công khai VietHau1010/Procon (terminal archive) và HoangLong08/Dau_procon_2 (R4). Chỉ lấy ý tưởng, tự viết lại; hai repo không có license.

v5.2 chọn kế hoạch mỗi ngày bằng rollout nhiều ngày, nhưng rollout chỉ chọn được trong pool ứng viên. Pool gồm khoảng 20 kết quả cuối của các cấu hình tìm kiếm, nên các xe thường kết thúc ngày ở gần cùng chỗ. v5.3-A thêm vào pool những phương án:

- bằng C1/C2 hôm nay với phương án tốt nhất của cấu hình đó,
- có **tập ô cuối ngày của xe tuần tra khác** (chữ ký = ô cuối của từng xe),
- suất hôm nay không kém quá `arch_slack`.

Rollout chấm các phương án này cùng các ứng viên cũ theo hôm nay cộng các ngày sau, nên nó chọn được cả **nơi kết thúc ngày**, không chỉ phương án nhiều suất nhất hôm nay.

Cài đặt:

- Trong ruin-recreate (`run_single_plan`), mỗi lần nhận một nghiệm không kém C1/C2 tốt nhất, lưu vào bảng băm theo chữ ký (tối đa `8 × arch_k` mục, bỏ mục yếu nhất).
- Cuối mỗi cấu hình, dựng lệnh cho tối đa `arch_k` mục tốt nhất (khác chữ ký của nghiệm chính, cùng C1/C2 sau khi mô phỏng).
- Trong `solve_day_mt`, gộp các mục này, bỏ chữ ký đã có trong pool, và thêm tối đa `arch_cap` mục (suất cao trước).
- Ngày cuối không dùng (không còn ngày mai để chọn).

## 2. Tham số

| Tham số | Ý nghĩa | Giá trị đã đo |
|---|---|---|
| `arch_k` | số phương án lưu thêm mỗi cấu hình tìm kiếm | 2 |
| `arch_cap` | số phương án tối đa thêm vào pool mỗi ngày | 6 |
| `arch_slack` | chấp nhận suất kém phương án tốt nhất tối đa bấy nhiêu | 3 |

Cấu hình đã đo (v5.3-A) = CHAMPION v5.2 + 3 tham số trên:

```
--param adaptive_depth=true --param val_mode=4 --param val_alpha=1.5 --param val_root=0.15 --param arch_k=2 --param arch_cap=6 --param arch_slack=3
```

## 3. Kết quả

Máy: container Linux 2 nhân, `threads=2`, seed 0, một trận một lúc, mọi bản cùng máy. File đề có bảng tắc ngoài nên chạy `traffic_mode=multi`.

### 84 field (`case_field_v1`, 46 đội)

| So sánh | n | Thắng / thua / hòa | ΔC1 | ΔC2 | ΔC3 | Ngày chậm nhất |
|---|---:|---|---:|---:|---:|---|
| v5.3-A vs v5.2 | 84 | **44 / 22 / 18** (p ≈ 0,009) | 0 | −1 (K058) | **+67 (+0,15%)** | 13,0 → 13,7 s |
| v5.3-A vs v5.1 | 84 | **49 / 10 / 25** (p < 0,001) | 0 | −1 | +109 (+0,24%) | 6,9 → 13,7 s |
| v5.3-A vs v5.2.1 | 34 | **21 / 2 / 11** (p < 0,001) | 0 | 0 | +55 (+0,24%) | 6,9 → 13,7 s |

v5.2.1 (CHAMPION `main`) chỉ chạy được 34/84 map; trên trận nhiều đội nó trùng v5.1 ở 33/34 map.

### 250 BTC quick (`btc26_quick_bot`, 4–10 đội)

| So sánh | n | Thắng / thua / hòa | ΔC1 | ΔC2 | ΔC3 |
|---|---:|---|---:|---:|---:|
| v5.3-A vs v5.2 | 239 | 104 / 83 / 52 (p ≈ 0,14) | 0 | +10 | +23 (+0,02%) |

Theo cấu hình (ΔC3): EZ +0,03%, MD +0,18%, HD +0,12%, VH −0,07%, M3 +0,07%, H3 −0,07%.

### Kiểm tra nhiều seed (laptop 8 luồng, 7 map có thay đổi C2, seed 1 và 2)

Thắng 6 / thua 6 / hòa 2, ΔC2 −6, ΔC3 −22. Các thay đổi C2 ở seed 0 **không lặp lại**. Ví dụ `VH_ED01`: +8 ở seed 0, 0 ở seed 1, −7 ở seed 2, trong khi chính v5.2 cho C2 từ 293 đến 303 tùy seed. Kết luận: C2 trên BTC là nhiễu seed, không phải tác dụng của A.

## 4. Đánh giá

- **Có tác dụng thật:** C3 trên 84 field (+0,15% so với v5.2, +0,24% so với v5.1/v5.2.1), có ý nghĩa thống kê, không mất C1.
- **Không có tác dụng:** C2 (nhiễu seed) và C3 trên BTC bot (+0,02%, trong nhiễu).
- **Chi phí:** thời gian +5% so với v5.2, tức gần gấp đôi v5.2.1. Phần lớn chi phí này đến từ `adaptive_depth`, không phải từ A.
- **Điểm yếu thừa hưởng từ `adaptive_depth`:** ở cấu hình EZ (32×32, 7 xe, 30 giây), v5.2 kém v5.1 khoảng −0,37% C3 (5 thắng / 8 thua trên 14 map). Nhiều khả năng v5.3-A cũng vậy.
- **Mức lợi:** +0,24% chưa tới 1 suất mỗi map. Chỉ quyết định thứ hạng khi đã hòa C1 và C2.

## 5. Gợi ý khi merge vào `main`

1. `main` đã đổi công thức `adaptive_depth` (E052) và tắt nó trong CHAMPION. Ghép A vào `main` thì phải đo lại; kết quả trên đây là của v5.2 + A.
2. Phương án nên thử: v5.2.1 + A + `adaptive_depth` chỉ khi `daySeconds ≥ 45` (EZ giữ như v5.2.1). Lưu ý `adaptive_depth_min_cells=1024` (E061) vẫn bật độ sâu ở EZ, vì EZ cũng là 32×32.
3. Phải chạy lại trên laptop 8 luồng trước khi đổi CHAMPION: kết quả trên là máy 2 nhân, một seed.

## 6. File kết quả (`results/`)

| File | Nội dung |
|---|---|
| `field84__v51.jsonl`, `field84__v52.jsonl` | v5.1 và v5.2 trên 84 field |
| `field34__v521.jsonl` | v5.2.1 (CHAMPION `main`) trên 34/84 field |
| `field84_btc250__v53A.jsonl` | v5.3-A trên 84 field + 240 BTC |
| `btc250__v52.jsonl`, `btc80__v51.jsonl` | v5.2 và v5.1 trên BTC quick bot |
| `seeds12_7maps__laptop.jsonl` | seed 1–2 trên laptop, 7 map có thay đổi C2 |

Mỗi dòng: `instance, arm, c1, c2, c3, wall` (giây), `days` = [(C2, C3, ms engine) mỗi ngày], `fallback`.

## 7. Tái tạo

```powershell
& "C:\mingw64\bin\g++.exe" -O3 -msse4.2 -mpopcnt -mtune=native -std=c++17 -pthread -shared -static -static-libgcc -static-libstdc++ src\solvers\cpp_core\hex_engine.cpp -o src\solvers\cpp_core\libhex_engine.dll
python -m pytest tests\test_cpp_planner.py -q
python scripts\run_lab.py bench --set case_field_v1 -s cpp_planner --param threads=8 --param traffic_mode=multi --param adaptive_depth=true --param val_mode=4 --param val_alpha=1.5 --param val_root=0.15 --param arch_k=2 --param arch_cap=6 --param arch_slack=3 --label v53A --out experiments\E062_v53A_archive\results
```

`case_field_v1` và `btc26_quick_bot` lấy từ nhánh `benchmark-procon`; cách đăng ký bộ có trong README của nhánh đó.
