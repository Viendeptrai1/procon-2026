# Benchmark `jpbench`: so sánh các solver HEXUDON theo luật Việt Nam

Thư mục này là bộ công cụ benchmark dùng cho các thí nghiệm E027–E035. Nó làm ba việc:

1. Chạy **solver của repo** (`RoutePlannerSolver`, champion E019 và các biến thể) trên các bộ đề, có log tiến độ, chạy
   tiếp được khi bị ngắt, và chấm theo đúng tiêu chí của PROTOCOL.
2. Chạy **solver gốc của hai đội Nhật** (Procon 37: Akashi hạng 2, Sendai hạng 3) trên simulator và luật Việt Nam.
3. Đo các thứ khó thấy từ điểm số, ví dụ rollout chọn phương án đúng bao nhiêu lần (`rollout_probe`).

Mọi số liệu trong trang này đều chạy trên server khoa-gpu (64 nhân), mỗi lần một nhánh, 30 trận song song.

Đọc thêm: [quy trình thí nghiệm](../../context/solution_process.md), [workflow của E019](../../context/e019_workflow.md),
[nhật ký thí nghiệm](../../experiments/README.md).

---

## 1. Cấu trúc

| Đường dẫn | Vai trò |
|---|---|
| `run_arms.sh` | Chạy E019 (mốc) và các nhánh E032–E035 trên `dev` + `lowtune`, rồi `jpbench.arms` chấm |
| `jpbench/run.py` | Bộ chạy chung: một trận một tiến trình, log mỗi 30 s, dòng `DONE` so với E019, chạy tiếp từ file `.jsonl` |
| `jpbench/repo.py` | Chạy một solver của repo (`--team repo --solver planner --param ...`) |
| `jpbench/arms.py` | Chấm nhánh so với mốc: thắng/thua theo map, sign test, C1, C2 theo tầng, thời gian |
| `jpbench/compare.py` | So nhiều file kết quả trên `case_batch` (thắng/thua theo thứ tự từ điển + sign test) |
| `jpbench/rollout_probe.py` | Bước 0 của E035: rollout chọn trùng "trọng tài" bao nhiêu phần trăm số ngày |
| `jpbench/akashi.py`, `jpbench/sendai.py`, `jpbench/common.py` | Nối solver gốc của Akashi (JSON Lines) và Sendai (server HTTP giả) vào simulator VN |
| `setup.sh`, `run_server.sh` | Clone + build hai repo Nhật ở commit đã ghim; chạy chúng trên 400 instance |
| `run_e027.sh` | Chạy bản viết lại bằng Python của hai đội (E027) trên 400 instance |
| `refs/` | Kết quả E013, E019 trên `case_batch_v3_seed0` để so sánh nhanh |
| `tests/` | Kiểm tra phần sửa kế hoạch thiếu xăng và giao thức Akashi (solver giả) |

Code của hai đội Nhật **không** nằm trong repo (repo gốc không có license). `setup.sh` clone chúng vào `ext/`
(gitignored) và build ngay trên máy chạy.

---

## 2. Benchmark hoạt động thế nào

### Điểm và cách so sánh

- Mỗi trận cho 3 số, xét theo thứ tự của luật xếp hạng: **C1** số loại khác nhau trong cả trận, **C2** tổng số loại theo
  từng ngày, **C3** tổng số phần. So C1 trước, bằng thì so C2, bằng nữa thì so C3.
- **Thắng / thua / hoà theo trận:** so một map với một seed.
- **Thắng / thua / hoà theo map:** cộng (C1, C2, C3) của mọi seed của một map rồi mới so. PROTOCOL dùng cách này để
  quyết định, vì các seed của cùng một map không độc lập với nhau. Kèm sign test hai phía.
- **Số phần / cận** (`servings_bound`): số phần chia cho cận trên chặt của map (E004), để so được giữa các map.

### Bộ đề

| Bộ | Số map | Dùng để | Ghi chú |
|---|---|---|---|
| `tune` | 30 | Thử nhanh, chẩn đoán | Không bao giờ dùng để quyết định |
| `dev` | 60 | **Quyết định** | Tầng A (30–32 ô, 10 ngày), B (25 ô, 7 ngày), S (thử giới hạn luật) |
| `lowtune` | 30 | **Quyết định** cho thay đổi nhắm vào ít xăng | Tầng B, xăng 60–149 |
| `lowho`, `holdout` | 30, 72 | **Xác nhận** một lần trước khi thăng hạng | Mở bằng `run_lab.py bench --reason`, ghi vào `experiments/HOLDOUT_LOG.md` |
| `final` | 72 | Niêm phong tới sát ngày thi | |
| `case_batch_v3_seed0` | 400 | So với đội Nhật, chẩn đoán | 148 map × nhiều mức giao thông, fingerprint `d36d904f404db87c` |

### Quy tắc để so sánh công bằng (rút ra từ E029–E035)

1. **Mỗi lần chỉ chạy một nhánh**, cùng số trận song song với mốc (`JOBS=30`). Solver bị giới hạn thời gian, nên máy
   bận hơn thì điểm thấp hơn. E029–E032 từng thua ở các map nặng chỉ vì hai nhánh chạy chung máy.
2. **6 seed** (0–5). Chỉ đổi seed, E019 đã khác kết quả ở 233/270 trận (lệch trung bình 0,93% số phần). Phần lợi của các
   thí nghiệm thường chỉ 0,1–0,5%.
3. **Tách trận có kích hoạt tính năng và trận không.** Trận không kích hoạt phải trùng mốc từng con số; nếu không thì
   có lỗi đo.
4. **Không nới tiêu chí sau khi thấy kết quả.** Tiêu chí ghi trong `PROTOCOL.md` của từng thí nghiệm, trước khi chạy.
5. Thời gian ngày chậm nhất đo **trên laptop** (`--jobs 1`), vì trên server chính E019 cũng có ngày tới 70–80%.

---

## 3. Lệnh

Mọi lệnh chạy trong `tools/jpbench`. Gọi script bằng `bash ...` (sau `git pull`, git có thể làm mất quyền chạy file).

```bash
cd ~/procon-benchmark && git pull && cd tools/jpbench

# Mốc E019 trên dev + lowtune, seed 0–5 (đã có thì bỏ qua)
nohup bash run_arms.sh base > results/base.log 2>&1 &

# Một nhánh, ví dụ E033 (hẹn đổ xăng). Mỗi lần một nhánh.
nohup bash run_arms.sh e033 > results/e033.log 2>&1 &
tail -F results/e033.log                       # Ctrl+C chỉ thoát xem, không dừng

# Chấm: mọi nhánh so với E019, hoặc so với một nhánh khác
PYTHONPATH=~/procon-benchmark:. python3 -m jpbench.arms results/arms
PYTHONPATH=~/procon-benchmark:. python3 -m jpbench.arms results/arms --base-arm e033 --only e035b

# Bước 0 của E035: rollout so với trọng tài (tune, khoảng 20 phút)
nohup bash run_arms.sh probe > results/rollout_probe.log 2>&1 &
```

Thêm một nhánh mới: thêm tham số của solver vào `src/solvers/route_planner.py` (mặc định tắt), thêm một dòng vào
`arm_params` trong `run_arms.sh`, viết `PROTOCOL.md` trước khi chạy.

**Xác nhận trên `lowho` / `holdout`** (chỉ khi một nhánh qua vòng `dev`; mỗi bộ mở một lần):

```bash
cd ~/procon-benchmark
CH='--param iterations=200 --param depot=true --param rescue=true --param guard=true --param depot_lam=true --param beam=200 --param starts="0:0,0.5:0,0:1,0:0m" --param rollout=40 --param admit=1.25 --param mobile_gate=1.3 --param complete=8'
OUT=experiments/<thí nghiệm>/results; mkdir -p $OUT
python3 scripts/run_lab.py bench --set holdout -s planner --label e019 $CH --seeds 0,1,2 --jobs 30 --out $OUT --reason "..."
python3 scripts/run_lab.py bench --set holdout -s planner --label cand $CH --param ... --seeds 0,1,2 --jobs 30 --out $OUT --reason "..."
python3 scripts/run_lab.py compare $OUT/holdout__e019.json $OUT/holdout__cand.json
```

**Hai đội Nhật trên 400 instance** (chạy từng đội; mỗi đội khoảng 3 giờ trên máy 32 nhân):

```bash
bash setup.sh                                            # clone + build vào ext/
bash run_server.sh sendai --workers 2 --jobs 16          # --jobs × --workers ≈ số nhân
bash run_server.sh akashi --workers 2 --jobs 16
PYTHONPATH=~/procon-benchmark:. python3 -m jpbench.compare refs/e019_v3_seed0.json results/sendai_v3_seed0.json
bash run_e027.sh                                         # bản viết lại bằng Python (E027)
```

**Tải kết quả về máy** (khoa-gpu là máy nhảy; trong container `~` = `/data/hoangha` trên host):

```bash
tar czf results/out.tgz --exclude='*.work' results/arms results/e019     # trên server
sftp -J khoa-gpu hoangha@172.16.64.22                                    # trên máy mình
# sftp> cd /data/hoangha/procon-benchmark/tools/jpbench/results ; get out.tgz ; bye
```

---

## 4. Các thuật toán

### Solver của repo (`RoutePlannerSolver`, `src/solvers/route_planner.py`)

| Thuật toán | Ý tưởng | Ưu điểm | Nhược điểm |
|---|---|---|---|
| **E019** (champion) | Mỗi ngày dựng 4 phương án (gốc, né đường, đổi seed, xe tiếp nhiên liệu đổi trạm). Mỗi phương án: chèn rẻ nhất theo 3 lượt (loại mới của trận → loại mới hôm nay → số phần), beam search, 200 vòng ruin-and-recreate; xe tiếp nhiên liệu đứng ở trạm. Chọn phương án bằng rollout "hôm nay + ngày mai" (planner nhanh 40 vòng). Thiếu loại thì thêm tối đa 8 seed `complete`. Chi tiết: [e019_workflow.md](../../context/e019_workflow.md) | Ổn định; đủ C1 ở mọi trận, đủ C2 ở 526/540; nhanh (≈ 48 s/trận) | Xe tuần tra phải tự đi về trạm; rollout chọn sai khoảng 1/4 số ngày (mất ≈ 0,35 phần/ngày); tầng A chỉ đạt 0,763 cận |
| **E032** `multi_stop=3` | Thêm lịch 3 trạm cho xe tiếp nhiên liệu ở ngày dài hơn 1,3 bình | Chỉ tác động đúng ngày dài, xăng ít; không làm mất loại | Phần lợi nhỏ, chưa đủ ý nghĩa thống kê (p = 0,057) |
| **E033** `meet=true` | Thêm một phương án trong đó xe tiếp nhiên liệu **tới gặp** xe tuần tra tại một spot trên tuyến của nó (mỗi xe 1 lần/ngày); phương án này được rollout chấm như các phương án khác | Thắng rõ, nhất là map ít xăng (LOW +0,79%, B +0,57%); C2 trên `dev` không giảm ở trận nào; xác nhận `lowho` 24/0, `holdout` 33/5 | Chậm hơn ×1,39; trên map nặng, phương án hẹn gặp lấy thời gian của seed `complete` → HO_S10 mất loại |
| **E035a** `rollout_meet` | Planner chơi thử ngày mai trong rollout cũng được hẹn gặp | Rollout chọn trùng trọng tài 81% (so với 77%) | Lợi nhỏ, không có ý nghĩa thống kê |
| **E035b** `+ rollout=100, rollout_beam=50` | Planner chơi thử mạnh hơn: hẹn gặp, 100 vòng, beam 50 | Rollout chọn trùng trọng tài 88%; nhiều số phần nhất (+0,42% so với E019) | Chậm ×2,1 so với E019; thiếu thời gian cho seed `complete` → mất loại ở ngày ngắn (LT_B02) và thua ở tầng S |

### Solver của hai đội Nhật

| Thuật toán | Ý tưởng | Ưu điểm | Nhược điểm (trên luật VN) |
|---|---|---|---|
| **Sendai gốc** (C++20 + Python, chạy qua server giả) | Lịch đổ xăng là các **điểm hẹn** chung giữa xe tiếp nhiên liệu và xe tuần tra; sửa tuyến khi thiếu xăng; 3 kiểu đường (thời gian, xăng, cân bằng); chơi thử tới hết trận với nhiều kịch bản giao thông; dùng nhiều nhân | Gần như luôn đủ C2 (396/400 so với 375 của E019); biết chọn 0 xe tiếp nhiên liệu (thắng 13/13 trận đó) | Số phần thấp hơn E019 (0,831 so với 0,842 cận); thua E019 155 W / 224 L / 21 T trên 400 instance. Thêm nhân (8 so với 2) không cho khác biệt rõ |
| **Akashi gốc** (Rust, JSON Lines) | Tìm kiếm định tuyến của đội hạng 2 | — | Chưa build được trên server (thiếu thông tin `Cargo.toml`), chưa có số liệu |
| **E027 `jp_sendai`, `jp_akashi`** (viết lại bằng Python trong `src/solvers/`) | Lấy ý tưởng và workflow của hai đội, viết theo luật VN | Dùng chung hạ tầng, đọc và sửa được | Bản v0 còn 6 lỗi đã biết (chọn đội hình bằng rollout chưa tới cuối trận, vượt thời gian, cắt ứng viên trạm theo chỉ số ô…); kém xa E019: số phần/cận 0,775 (akashi), 0,736 (sendai) |

Từ Sendai, repo đã học được: hẹn đổ xăng (E033) và chơi thử bằng planner giống planner thật (E035). Chưa làm: hẹn ở ô
bất kỳ, nhiều lần hẹn mỗi ngày, chơi thử tới hết trận, chọn 0 xe tiếp nhiên liệu đúng lúc (E028b).

---

## 5. Kết quả so sánh

### E019, E033, E035a, E035b trên `dev` + `lowtune` (90 map × 6 seed = 540 trận mỗi solver)

| Chỉ số | E019 | E033 | E035a | E035b |
|---|---|---|---|---|
| Hợp lệ | 540/540 | 540/540 | 540/540 | 540/540 |
| Trận đủ C1 | 540 | 540 | 540 | 540 |
| Trận đủ C2 | 526 | **529** | 526 | 525 |
| Tổng số phần | 288.908 | 289.747 | 289.949 | **290.119** |
| Số phần / cận | 0,8148 | 0,8182 | 0,8190 | **0,8194** |
| ↳ tầng A | 0,7631 | 0,7639 | 0,7643 | **0,7655** |
| ↳ tầng B | 0,8534 | **0,8583** | 0,8575 | 0,8579 |
| ↳ tầng S | 0,8311 | **0,8318** | **0,8318** | 0,8298 |
| ↳ tầng LOW | 0,8549 | 0,8617 | 0,8640 | **0,8644** |
| Thời gian TB / trận | **48 s** | 67 s | 80 s | 102 s |
| Ngày chậm nhất TB | **7,4 s** | 10,0 s | 11,8 s | 14,9 s |
| Trận có ngày > 50% `daySeconds` | **25** | 74 | 95 | 214 |

| So với E019 | E033 | E035a | E035b |
|---|---|---|---|
| Theo map W / L / T | **62 / 3 / 25** | 61 / 21 / 8 | 70 / 16 / 4 |
| Theo trận W / L / T | 188 / 21 / 331 | 288 / 102 / 150 | 314 / 134 / 92 |
| C2 theo tầng (A, B, S, LOW) | **+4, 0, 0, +1** | +2, 0, 0, −2 | +2, 0, 0, −2 |
| Trận giảm C2 | **0** | 4 | 5 |
| Số phần thêm | +0,29% | +0,36% | **+0,42%** |
| Thời gian | ×1,39 | ×1,65 | ×2,10 |

So với E033: E035a 47 W / 34 L (p = 0,18), E035b 58 W / 26 L (p = 0,0006) nhưng C2 A −2, LOW −3.

### Xác nhận E033 trên bộ chưa mở (3 seed, so với E019)

| | `lowho` (30 map) | `holdout` (72 map) |
|---|---|---|
| Theo map W / L / T | **24 / 0 / 6** | **33 / 5 / 34** |
| C2 | +2 | giảm ở HO_S10 (−4), các map khác không đổi |
| Số phần | B +0,99% | A +0,15%, B +0,31%, S +0,16% |

### Rollout chọn đúng bao nhiêu (bước 0 của E035, `tune`, 468 ngày có ≥ 2 phương án)

| Planner chơi thử | Trùng trọng tài | Phần mất / ngày | Giây / lần chấm |
|---|---|---|---|
| E019 (40 vòng) | 77,4% | 0,35 | 0,43 |
| + hẹn gặp | 80,6% | 0,26 | 0,90 |
| + hẹn gặp, 100 vòng, beam 50 | 87,8% | 0,15 | 1,79 |

Không lần chọn sai nào làm mất loại; chọn sai chỉ mất số phần.

### Đội Nhật và E027 trên `case_batch_v3_seed0` (400 instance, 1 seed)

| Solver | Số phần / cận | So với E019 (W / L / T) |
|---|---|---|
| E019 | 0,842 | — |
| Sendai gốc | 0,831 | 155 / 224 / 21 |
| E027 `jp_akashi` v0 | 0,775 | 28 / 367 / 5 |
| E027 `jp_sendai` v0 | 0,736 | 15 / 383 / 2 (7 trận sụp) |

---

## 6. Kết luận và việc tiếp theo

- **Champion vẫn là E019.** E033 qua vòng `dev` và thắng rõ trên `lowho`, `holdout`, nhưng vướng một map (HO_S10) giảm
  C2, nên theo PROTOCOL chưa thăng hạng.
- Bài học chung: **thêm ứng viên tốt cho rollout chọn thì có lợi** (E033); **làm cho việc chọn khắt khe hơn thì có hại**
  (E034); **thời gian trong ngày là tài nguyên chung**: mọi thứ thêm vào phía trước đều có thể lấy thời gian của seed
  `complete` và làm mất loại ở ngày ngắn (HO_S10, LT_B02).
- Các thí nghiệm bị bác (E028, E029, E030, E031, E034) đã gỡ code khỏi nhánh; muốn chạy lại thì `git checkout 0591f68`.
  Lý do bác bỏ ở [experiments/README.md](../../experiments/README.md#rejected).

| Tiếp theo | Nội dung |
|---|---|
| **E036** | Sắp lại thời gian trong ngày: seed `complete` trước phương án hẹn gặp; rollout nhẹ cho mọi phương án, rollout mạnh (E035b) chỉ cho 2 phương án đứng đầu khi còn thời gian. Mục tiêu: C2 sạch như E033, số phần như E035b |
| E032b | Lặp lại E032 độc lập trên seed 3–5 |
| E028b | Chọn giữa đội hình `need` và 0 xe tiếp nhiên liệu bằng chơi thử cả trận |
| Bộ `holdout` mới | Bộ hiện tại đã mở cho E033; cần bộ mới (seed khác) để xác nhận E036 |
