# Benchmark HEXUDON — nhánh `benchmark-procon`

Nhánh này chỉ chứa dữ liệu benchmark, không có code solver. Mục đích: đồng đội lấy về, giải nén vào repo của mình và so các bản solver trên cùng bộ đề.

| File | Bộ | Số instance | Giải nén ra |
|---|---|---:|---|
| `case_field_v1.zip` | Field 84 | 84 | `data/instances/case_field_v1/` |
| `case_batch_v3_seed0.zip` | Batch 400 | 400 | `data/instances/case_batch/v3_seed0/` |
| `batch_v3_seed0_manifest.json` | manifest của Batch 400 | — | chép vào `experiments/E022_cases/results/` |
| `btc26_quick.zip` | BTC 2026 rút gọn | 250 bot + 250 nzcal | `data/instances/btc26_quick_bot/`, `data/instances/btc26_quick_nzcal/` |
| `SHA256SUMS.txt` | băm của các file trên | — | — |

Fingerprint mà `run_lab.py bench` in ra khi nạp đủ bộ (kiểm tra đã giải nén đúng):

| Bộ | Fingerprint |
|---|---|
| `case_batch_v3_seed0` | `d36d904f404db87c` |
| `case_field_v1` | `6a5faa49eb63c475` |
| `btc26_quick_bot` | `afe3f61dc3dd4afc` |
| `btc26_quick_nzcal` | `827b495cf4b7b2fe` |

Cả ba bộ đều theo định dạng JSON của server (`data.map`, `daySteps`, `fuelLimits`, `spots`, ngưỡng, `teams`) cộng khối `data.traffic` (tắc đường từ bên ngoài, đã quy đổi theo số đội) và khối `metadata` (cách sinh, tham số).

---

## 1. Cách dùng nhanh

Chạy trong thư mục gốc repo code của bạn (vd `D:\procon2026-v52`), sau khi đã chép các file của nhánh này vào một thư mục, ví dụ `D:\bench`:

```powershell
cd D:\procon2026-v52
python -m zipfile -e D:\bench\case_field_v1.zip       data\instances\
python -m zipfile -e D:\bench\case_batch_v3_seed0.zip data\instances\
python -m zipfile -e D:\bench\btc26_quick.zip         data\instances\
Copy-Item D:\bench\batch_v3_seed0_manifest.json experiments\E022_cases\results\ -Force
```

Kiểm tra băm nếu cần: `Get-FileHash D:\bench\*.zip -Algorithm SHA256`, so với `SHA256SUMS.txt`.

### 1.1 Đăng ký bộ (nếu code của bạn chưa có)

- **Batch 400** đã có sẵn trong `src/lab/instances.py` từ E022 (`BATCHES["case_batch_v3_seed0"]`); chỉ cần file JSON + manifest đúng chỗ. Bộ nạp kiểm sha256 từng file với manifest, sai một byte là báo `BatchError`.
- **Field 84** và **BTC quick** cần thêm vào dict `SETS` trong `src/lab/instances.py` (bản v5.2 chưa có):

```python
    "case_field_v1": ROOT / "data" / "instances" / "case_field_v1",
    "btc26_quick_bot": ROOT / "data" / "instances" / "btc26_quick_bot",
    "btc26_quick_nzcal": ROOT / "data" / "instances" / "btc26_quick_nzcal",
```

### 1.2 Lệnh chạy

```powershell
$env:HEX_ENGINE_LIB = "D:\procon2026-v52\src\solvers\cpp_core\libhex_engine.dll"   # dll của bản cần đo

# Batch 400
python scripts\run_lab.py bench --set case_batch_v3_seed0 -s cpp_planner --param threads=8 --param traffic_mode=multi --jobs 1 --out <thư mục kết quả>
# Field 84
python scripts\run_lab.py bench --set case_field_v1 -s cpp_planner --param threads=8 --param traffic_mode=multi --jobs 1 --out <thư mục kết quả>
# BTC quick (bộ chính) và bản nhiễu
python scripts\run_lab.py bench --set btc26_quick_bot   -s cpp_planner --param threads=8 --jobs 1 --out <thư mục kết quả>
python scripts\run_lab.py bench --set btc26_quick_nzcal -s cpp_planner --param threads=8 --jobs 1 --out <thư mục kết quả>

# so hai bản (cùng bộ, cùng máy)
python scripts\run_lab.py compare A.json B.json
```

Field 84 cũng chạy được qua jpbench như trước: `python -m jpbench.run ... --files (Get-ChildItem data\instances\case_field_v1\*.json).FullName`.

### 1.3 Quy tắc so sánh

- So hai bản **trên cùng máy, cùng `threads`, cùng seed, một trận một lúc** (`--jobs 1`). Solver co giãn theo đồng hồ, máy bận làm kết quả sai lệch (lần T3 bị loại vì máy chậm 2–3 lần).
- Xếp hạng theo luật BTC: C1 (loại udon cả trận) → C2 (tổng loại theo ngày) → C3 (tổng suất) → thời gian phản hồi.
- Báo: W / L / T theo instance, kiểm định dấu, ΔC2, ΔC3, **danh sách map mất C1/C2**, ngày chậm nhất so với `daySeconds`, số ngày fallback.
- Nhiễu giữa các seed của cùng một bản là khoảng ±20 suất trên một map lớn. Chênh lệch C3 dưới khoảng 0,3% trên một bộ, một seed, không nên kết luận.

---

## 2. Batch 400 — `case_batch_v3_seed0`

**Fingerprint bộ:** `d36d904f404db87c` (in ra khi bench; dùng `--expect-fingerprint` với jpbench). **Nguồn:** E022 (`experiments/E022_cases/`, bộ sinh `src/lab/case_generator.py`).

### 2.1 Cấu tạo

Bộ phủ miền khảo sát 10 trục, thiết kế trước khi chạy solver:

| Trục | Ý nghĩa | Miền |
|---|---|---|
| `side` | cạnh map | 16–32 |
| `days` | số ngày | 4–10 |
| `agents` | số xe mỗi đội | 4–7 |
| `rho` | số loại / số spot | 0,5–0,9 |
| `sigma` | số spot / cạnh | 0,5–1,0 |
| `s` | bước trung bình mỗi ngày / (W+H) | 1,2–3,8 |
| `phi` | nhiên liệu / bước ngày 1 | 1,0–3,0 |
| `busy` | ngưỡng đông | 1–5 |
| `gap` | ngưỡng tắc − ngưỡng đông | 1–8 |
| `t` | địa hình, 0 = khuôn A, 1 = khuôn B | 0–1 |

148 case chia 4 lớp:

| Lớp | Số case | Là gì | Mức tắc | Instance |
|---|---:|---|---|---:|
| **L1** | 12 | map thật (practice, mock), giữ nguyên bản đồ, bước, nhiên liệu | quiet, light, mid, heavy | 48 |
| **L2** | 72 | lấy khuôn A hoặc B rồi đổi **một** trục sang mức khác | quiet, light, mid, heavy | 288 |
| **L3** | 48 | chọn để lấp đều miền 10 trục (Latin hypercube + chọn tham lam) | mid | 48 |
| **L4** | 16 | góc miền: cạnh {16, 32} × ngày {4, 10} × phi {1, 3} × s {1,2; 3,8} | mid | 16 |

Khuôn gốc: **A** = 30×30, 10 ngày, 5 xe, rho 0,5, sigma 1,0, s 2,5, phi 2,0, busy 3, gap 3, địa hình 34/20/25% đường/núi/ao. **B** = 25×25, 7 ngày, 4 xe, rho 0,8, sigma 0,8, s 2,0, phi 1,5, busy 3, gap 5, địa hình 24/15/15%.

Quy tắc dựng map tổng hợp (L2–L4): địa hình đếm đúng tỉ lệ, xáo trộn độc lập, mọi ô đi được liên thông; spot đặt trên đồng bằng kề ô đường; mỗi loại có ít nhất một spot; kho mỗi spot = số xe; xe xuất phát trên đồng bằng, cách nhau ≥ 9 hex khi đặt được; bước mỗi ngày rút độc lập rồi co về đúng trung bình `s`; nhiên liệu = round(phi × bước ngày 1).

**Tắc đường:** nhiễu ngoài cố định (E020, `src/lab/traffic.py`: cấu trúc đường đi + nhiễu + điểm nóng), mô phỏng **46 đội** (`players = 46`). Bốn mức: `quiet` (không tắc), `light` ~10%, `mid` ~30%, `heavy` ~60% ô đường bị đông.

### 2.2 Đặc điểm đo được

| Chỉ số | Min | Trung vị | Max |
|---|---:|---:|---:|
| Cạnh map | 16 | 26 | 32 |
| Số ngày | 4 | 8 | 10 |
| Bước trung bình mỗi ngày | 38 | 125 | 243 |
| Nhiên liệu | 41 | 233 | 1035 |
| phi | 1,0 | 2,0 | 3,0 |
| Spot | 10 | 24 | 32 |
| Loại udon | 6 | 15 | 27 |
| Xe mỗi đội | 4 | 5 | 7 |
| Giây mỗi ngày | 30 | 45 | 45 |
| Ngưỡng đông / tắc | 1 / 3 | 3 / 6 | 5 / 10 |

Theo mức tắc: 84 quiet, 84 light, 148 mid, 84 heavy. Tên file: `K<case>__<mức>.json`; `map_seed_null/` là 12 map thật (L1), `map_seed_0/` là 136 map tổng hợp.

### 2.3 Lưu ý

- 400 instance chỉ có **148 bản đồ độc lập**; bốn mức tắc của một case dùng chung bản đồ. Khi cần kiểm định, gộp theo case (`compare --unit case`).
- Mức `light` gần như không đổi điểm so với `quiet` (−1,5% suất), nên ít phân biệt được solver. `heavy` làm giảm ~9,6% suất.
- L3 và L4 cố ý nằm xa map thật để thử độ bền; chúng **không đại diện** cho trận thật.
- Tắc đường là bảng cố định, không phản ứng với tuyến của đội mình hay đội khác.

---

## 3. Field 84 — `case_field_v1`

**Nguồn:** E048 (`experiments/E048_field_traffic/`, bộ sinh `tools/jpbench/gen_field_traffic.py`, profile `mixed`).

### 3.1 Cấu tạo

- **Bản đồ:** 84 case của Batch 400 có đủ 4 mức tắc (12 map thật L1 + 72 map L2), lấy bản `mid`. Bản đồ, ô xuất phát, nhiên liệu, ngưỡng giữ nguyên.
- **Tắc đường do đội khác thật sự chạy:** K = 6 bot chơi chung trận, cùng ô xuất phát, dùng chung đường:
  - 3 `cpp_planner` v5.1 (seed 1001–1003, 1 giây mỗi ngày, chọn loại xe theo `need`, `traffic_mode=multi`);
  - 3 greedy: `need + steps_fuel`, `need + hops`, `threshold + hops`.
- **Quy đổi:** `ext[d][c] = (45 / K) × (tổng lượt xe của K bot trên ô c ngày d) / 46`. K bot đại diện cho 45 đội còn lại; simulator tự cộng tải của đội mình chia 46 (`players = 46`).
- Tên file: `K<case>__field_mixed.json`.

### 3.2 Đặc điểm đo được

| Chỉ số | Min | Trung vị | Max |
|---|---:|---:|---:|
| Cạnh map | 16 | 30 | 32 |
| Số ngày | 4 | 10 | 10 |
| Bước trung bình mỗi ngày | 60 | 129 | 228 |
| Nhiên liệu | 68 | 239 | 640 |
| phi | 1,0 | 1,97 | 3,0 |
| Spot | 13 | 25 | 32 |
| Loại udon | 8 | 15 | 27 |
| Xe mỗi đội | 4 | 5 | 7 |
| Giây mỗi ngày | 30 | 45 | 45 |
| Ngưỡng đông / tắc | 1 / 3 | 3 / 6,5 | 5 / 10 |

### 3.3 Lưu ý

- Tắc đường nằm trên **tuyến mà solver thật sẽ đi**, khác với nhiễu đặt tay của Batch 400. Đây là bộ gần trận thật nhất trong số các bộ dùng N = 46.
- Bảng tắc vẫn cố định: bot không phản ứng lại tuyến của đội mình.
- 84 map, 1 seed: dùng để kiểm có mất C1/C2 không, không dùng để tinh chỉnh tham số.

---

## 4. BTC 2026 rút gọn — `btc26_quick_bot` và `btc26_quick_nzcal`

**Nguồn:** E056 (`experiments/E056_btc_bench/`, bộ sinh `src/lab/btc_bench.py`, `scripts/gen_btc_bench.py`, chọn bằng `scripts/select_btc_quick.py --target 250`).

### 4.1 Sáu cấu hình theo thông báo BTC

| Mã | Cấu hình | Vòng | Map | Ngày | Giây/ngày | Spot | Loại | Kho tối đa | Xe | Giây chọn xe |
|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| EZ | easy | V1–V2 | 32×32 | 6 | 30 | 32 | 15/20/25/32 (quét) | quét | 7 | 30 |
| MD | medium | V1–V2 | 20×20 | 7 | 45 | 20 | 16 | 4 | 4 | 45 |
| HD | hard | V1–V2 | 26×26 | 8 | 45 | 26 | 24 | 5 | 5 | 45 |
| VH | very_hard | V1–V2 | 32×32 | 10 | 45 | 32 | 32 | 5 | 5 | 45 |
| M3 | medium | Chung kết | 24×24 | 7 | 60 | 24 | 18 | 5 | 5 | 90 |
| H3 | hard | Chung kết | 32×32 | 8 | 60 | 32 | 26 | 7 | 7 | 120 |

Số đội mỗi trận N theo vòng: **Vòng 1: 4**, **Vớt: 6**, **Vòng 2: 8**, **Chung kết: 10**.

### 4.2 Các yếu tố được quét (BTC không cho hoặc chỉ cho khoảng)

| Yếu tố | Giá trị |
|---|---|
| Địa hình | A (34/20/25% đường/núi/ao, như map VN 30–32 ô), B (24/15/15%, như map VN 25 ô), M (giữa hai) |
| Bước mỗi ngày | `full` U[W+H, 4(W+H)]; `short` U[W+H, 1,75(W+H)]; `long` U[2(W+H), 4(W+H)]; `swing` ngày ngắn xen ngày dài |
| Nhiên liệu | phi = fuel / bước ngày 1: F1 1,0–1,25; F2 1,25–1,75; F3 1,75–2,25; F4 2,25–3,0 |
| Ngưỡng đông/tắc | T1 (1, 2–3); T2 (2–3, +1–2); T3 (3–4, +3–6); T4 (5, 9–10) |
| Kho | `const` (= kho tối đa, như map VN), `mixed` (tối đa hoặc tối đa−1), `low` (1..tối đa) |

Map thường (**CA**) lấy từ mảng phủ mọi cặp giá trị yếu tố. Ngoài ra mỗi cấu hình có đủ **14 trường hợp biên (ED)**:

| Mã | Trường hợp biên |
|---|---|
| ED01 | nhiên liệu chặt nhất: mọi ngày W+H bước, phi = 1,0 |
| ED02 | thoải mái nhất: mọi ngày 4(W+H), phi = 3,0, ngưỡng (5, 10) |
| ED03 | ngày 1 ngắn rồi các ngày dài (nhiên liệu tính theo ngày 1) |
| ED04 | ngày 1 dài rồi các ngày ngắn |
| ED05 | tắc cực đại: ngưỡng (1, 2), nhiều đường, bot mạnh |
| ED06 | ngưỡng (1, 2) trên địa hình A |
| ED07 | kho khan hiếm: mọi spot kho 1 |
| ED08 | kho dư: mọi spot kho = tối đa |
| ED09 | spot dồn một cụm |
| ED10 | spot xa ô xuất phát |
| ED11 | ô xuất phát dồn sát nhau |
| ED12 | nhiều ao, ít đường (35% ao, 15% đường) |
| ED13 | nửa số đối thủ đứng yên (vẫn tính vào số đội) |
| ED14 | ít nhiên liệu và ngày dao động mạnh |

Luật map theo đề VN: spot trên đồng bằng và kề ô đường, ô không phải ao liên thông, mỗi loại ≥ 1 spot, kho 1..số xe, ô xuất phát cách nhau ≥ 9 khi đặt được, bước mỗi ngày trong [W+H, 4(W+H)].

### 4.3 Tắc đường: hai bản của cùng (map, N)

| Bộ | Tắc đường | Dùng để |
|---|---|---|
| `btc26_quick_bot` | **N−1 đội bot cùng chơi** trên map (chung ô xuất phát, chung đường). `ext = Σ bước dừng bot / N`; simulator cộng bước dừng đội mình / N | **bộ chính**, gần trận thật nhất |
| `btc26_quick_nzcal` | nhiễu E020, mức chỉnh để tỉ lệ ô đông khớp với bản bot cùng (map, N) | so nhiễu với bot; chạy nhanh hơn, nhưng thiếu ô tắc (T1: 2–5% so với 12–17% của bot) |

Tổ hợp bot (`bot_mix`): `weak`, `nominal`, `strong`, `idle_half` (nửa số đội không nộp bài, đứng yên). Bot gồm `cpp_planner` (0,5 giây mỗi ngày), 3 kiểu greedy và đội đứng yên.

### 4.4 Thành phần 250 instance

| Vòng | N | Instance | Thời gian ước tính, 1 solver |
|---|---:|---:|---|
| Vòng 1 | 4 | 102 | ~26 phút |
| Vớt | 6 | 36 | ~9 phút |
| Vòng 2 | 8 | 37 | ~10 phút |
| Chung kết | 10 | 75 | ~19 phút |

Theo cấu hình × N:

| | N=4 | N=6 | N=8 | N=10 | Tổng | trong đó biên ED |
|---|---:|---:|---:|---:|---:|---:|
| EZ | 27 | 9 | 10 | — | 46 | 14 |
| MD | 25 | 9 | 9 | — | 43 | 14 |
| HD | 25 | 9 | 9 | — | 43 | 14 |
| VH | 25 | 9 | 9 | — | 43 | 14 |
| M3 | — | — | — | 37 | 37 | 14 |
| H3 | — | — | — | 38 | 38 | 14 |

Bot mix: strong 88, nominal 81, weak 75, idle_half 6. Tên file: `BTC_<cấu hình>_<CAxx|EDxx>__N<số đội>__<bot_xxx|noise_cal>.json`.

Cách chọn 250 từ bộ đầy đủ: (1) phủ tập nhỏ nhất (176) vẫn giữ mọi cặp giá trị yếu tố trong từng cấu hình, mọi (cấu hình, N) × mọi giá trị yếu tố và tổ hợp bot, mọi (N, ngưỡng, bot), 6 biên chính; (2) thêm đủ 14 biên mỗi cấu hình và cân số instance mỗi ô (cấu hình, N), ưu tiên N = 4 > 8 > 6 > 10.

### 4.5 Đặc điểm đo được (bot)

| Chỉ số | Min | Trung vị | Max |
|---|---:|---:|---:|
| Cạnh map | 20 | 32 | 32 |
| Số ngày | 6 | 7 | 10 |
| Bước trung bình mỗi ngày | 40 | 131 | 256 |
| Nhiên liệu | 40 | 197 | 768 |
| phi | 1,0 | 1,57 | 3,0 |
| Spot | 20 | 32 | 32 |
| Loại udon | 15 | 24 | 32 |
| Xe mỗi đội | 4 | 5 | 7 |
| Số đội | 4 | 6 | 10 |
| Giây mỗi ngày | 30 | 45 | 60 |
| Ngưỡng đông / tắc | 1 / 2 | 3 / 5 | 5 / 10 |

### 4.6 Lưu ý

- Một map dùng chung cho mọi N của vòng, để so ghép cặp theo N.
- Bot không phản ứng với đội mình: bảng tắc ghi từ trận có ghế tham chiếu `greedy_sf` ở vị trí đội mình.
- Các bot cùng loại cho tuyến gần giống nhau, nên tắc dồn vào ít tuyến hơn trận thật có thể có.
- Map 20/24/26 ô chưa có map VN thật để so địa hình, nên quét cả A, B và M.
- Ngưỡng thật, nhiên liệu "recommended" và cách BTC đếm bước dừng chưa được xác minh; bộ có thể phải sinh lại sau buổi thử 9/12.

---

## 5. Kết quả tham khảo (v5.1 so với v5.2)

Container Linux 2 nhân, `threads=2`, seed 0, cùng máy, xen kẽ từng instance. Chỉ để tham khảo; nên chạy lại trên máy 8 luồng.

| Bộ | n | W / L / T | ΔC1 | ΔC2 | ΔC3 | Ngày chậm nhất v5.1 → v5.2 |
|---|---:|---|---:|---:|---:|---|
| Field 84 | 84 | 34 / 22 / 28 (p ≈ 0,14) | 0 | 0 | +42 (+0,09%) | 7,2 → 13,0 s |
| BTC quick bot (80 instance đầu, thứ tự xáo trộn) | 80 | 39 / 22 / 19 (p ≈ 0,04) | 0 | 0 | +93 (+0,20%) | 10,5 → 19,8 s |

Trên BTC quick, v5.2 nhỉnh nhất ở VH, HD, H3 và N = 10; kém nhẹ ở EZ (30 giây/ngày, −0,29%).
