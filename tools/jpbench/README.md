# jpbench: chạy solver của Akashi và Sendai (Procon 37 Nhật) trên luật Việt Nam

**Chỉ dùng để benchmark so sánh.** Hai repo gốc không có license, nên không đưa code của họ vào repo
`procon-2026`. `setup.sh` clone hai repo ở commit đã ghim và build ngay trên máy chạy.

| Đội | Repo (commit đã ghim) | Cách nối vào simulator VN |
|---|---|---|
| Akashi (hạng 2, Rust) | `Kyopronitac/procon37-public` @ `0ed07b4` | `jpbench/akashi.py` đóng vai server và nói giao thức JSON Lines v1 với binary `solver` qua stdin/stdout. |
| Sendai (hạng 3, C++20 + Python) | `nitsc-proclub/procon37_kyogi_public` @ `387e5a5` | Chạy `client.py` gốc, không sửa dòng nào, trỏ vào một **server HTTP giả** (`jpbench/sendai.py`). Server này giữ nguyên API và đồng hồ của Procon 37 (`/setting`, `/`, `/agent`, `startsAt`/`endsAt`, 403 `AccessTimeError`), nhưng mỗi ngày được chơi bằng `HexudonSimulator` của mình. |

## "Theo luật Việt Nam" nghĩa là gì ở đây

- **Bản đồ, giao thông, chấm điểm** lấy từ simulator và instance của mình, gồm 400 instance `case_batch_v3_seed0` và giao thông `ExtTraffic` của từng instance. Đây cùng là dữ liệu E013/E019 đã chạy, có fingerprint `d36d904f404db87c`.
- **Thời gian** lấy theo đề VN:
  - Chọn loại xe: `agent_selection_time_limit` (60 s).
  - Mỗi ngày: `daySeconds` của bản đồ (30 hoặc 45 s), không phải 60 s như bên Nhật.
  - Akashi nhận `timeLimitMs` đúng bằng các giới hạn này. Trả lời muộn quá 1 s thì ngày đó coi như mọi xe đứng yên.
  - Sendai: client của họ gửi bài ở `min(đầu ngày + dayBudgetSeconds, endsAt − 4)` và bỏ ngày nếu mốc đó đã chạm hạn chót. Vì vậy đặt `dayBudgetSeconds = min(daySeconds) − 5`, tức 25 s trên bản đồ có ngày 30 s.
- **Khác biệt luật duy nhất đã biết (Q5):** simulator VN coi kế hoạch là sai nếu xe bắt đầu một nước đi khi không đủ xăng, kể cả khi xe tiếp xăng tới đúng bước đó. Server Nhật chấp nhận trường hợp này. Khi simulator VN từ chối một kế hoạch, adapter **sửa tối thiểu**:
  - Với từng xe bị lỗi, giữ phần đầu dài nhất mà simulator VN còn chấp nhận, rồi cho xe đứng chờ hết ngày.
  - Các xe khác giữ nguyên.
  - Nếu vẫn không sửa được thì cả đội đứng yên ngày đó.
  - Số ngày phải sửa ghi ở `repaired_days`, số ngày bị thay bằng đứng yên ghi ở `invalid_days` và `late_days`, cách xử lý từng ngày ghi ở `repair_log`. Nhờ vậy biết được điểm mất do luật khác hay do thuật toán.
- Tự chơi một mình: `others = []`. `players` lấy theo số đội trong khối giao thông của instance, đúng con số simulator dùng để chia lượng xe.

## Kết quả ghi ra

`results/<team>_v3_seed0.json` có cùng dạng với `run_lab.py bench --out`: `distinct`, `cumulative`, `servings`, `*_bound`, `runtime_*`, `congested_next`…. Ngoài ra có các trường riêng: `kinds`, `repaired_days`, `invalid_days`, `late_days`, `repair_log`, `wall_seconds`, `daily_diagnostics` (xăng cuối ngày của từng xe).

Kết quả ghi dần vào `results/<team>_v3_seed0.jsonl`. Nếu máy dừng giữa chừng, chạy lại đúng lệnh cũ để chạy tiếp từ chỗ dừng. Log của từng trận nằm trong `results/<team>_v3_seed0.json.work/<instance>/`.

## Thời gian chạy

Cả hai đội dùng gần hết thời gian mỗi ngày, nên một trận mất khoảng 60 s + tổng `daySeconds`, trung bình khoảng 6–7 phút. Chạy tuần tự cả 400 trận mất khoảng **44 giờ cho mỗi đội**. Song song `--jobs J` trận, mỗi trận `--workers W` luồng, với `J × W ≈ số nhân`. Ví dụ máy 32 nhân, `--workers 2 --jobs 16` thì khoảng 3 giờ một đội. Không nên chạy hai đội cùng lúc trên một máy, vì hai bên sẽ giành CPU của nhau.

`--time-scale 0.5` rút mọi giới hạn thời gian còn một nửa, **chỉ dùng để chạy thử**. Không dùng số liệu đó để so sánh.

## Lệnh chạy trên khoa-gpu

```bash
# 1) Vào máy tính toán, lấy code mới nhất (nhánh codex/remote-benchmark-seed0)
ssh -J khoa-gpu hoangha@172.16.64.22
cd ~/procon-benchmark && git checkout codex/remote-benchmark-seed0 && git pull
cd tools/jpbench
nproc                                   # số nhân → chọn --jobs × --workers ≈ nproc

# 2) Clone + build hai đội (cần mạng tới github.com, crates.io, sh.rustup.rs)
./setup.sh

# 3) Chạy thử 1 trận mỗi đội với thời gian thật (~6 phút), xem có lỗi không
export REPO=/data/hoangha/hexudon_mcts_e026/hexudon_mcts_e026/repo   # bản repo có case_batch v3_seed0
PY=$(ls $REPO/../.venv/bin/python 2>/dev/null || echo python3)
PYTHONPATH=$REPO:. $PY -m jpbench.run --team sendai --only CASE_K049_quiet --workers 2 --jobs 1 --out results/smoke_sendai.json
PYTHONPATH=$REPO:. $PY -m jpbench.run --team akashi --only CASE_K049_quiet --workers 2 --jobs 1 --out results/smoke_akashi.json
#    → so với E019 trên cùng trận: 10/10, 70/70, 222 suất
#    → Akashi lỗi giao thức thì xem results/smoke_akashi.json.work/CASE_K049_quiet/solver.stderr.log

# 4) Chạy đủ 400 instance, chạy nền, từng đội một (ví dụ máy 32 nhân)
./run_server.sh sendai --workers 2 --jobs 16
tail -f results/sendai.log              # Ctrl-C chỉ thoát tail; tiến trình vẫn chạy
# xong Sendai (dòng "[jpbench] wrote ...") thì:
./run_server.sh akashi --workers 2 --jobs 16
# mất mạng / máy khởi động lại: chạy lại đúng lệnh, nó chạy tiếp từ file .jsonl

# 5) So với E019/E013 (thắng/thua/hoà theo thứ tự từ điển + sign test)
PYTHONPATH=$REPO:. $PY -m jpbench.compare refs/e019_v3_seed0.json refs/e013_v3_seed0.json \
    results/akashi_v3_seed0.json results/sendai_v3_seed0.json

# 6) Tải kết quả về máy bạn
scp -J khoa-gpu 'hoangha@172.16.64.22:~/procon-benchmark/tools/jpbench/results/*_v3_seed0.json*' .
```

Nếu máy tính toán không ra được internet, chạy `./setup.sh` ở một máy có mạng, nén `ext/` lại và chép sang
(Akashi cần build lại trên máy đích, hoặc chép kèm `~/.cargo/registry` rồi chạy `cargo build --offline`).

## Đã kiểm tra trên máy dev
- Sendai: chạy trọn vẹn trên K049_quiet, K012_heavy và K069_heavy với `--time-scale 0.5–0.6`. 7/7 ngày được nhận; trạng thái giao thông 1/2 đi tới client; không ngày nào phải sửa.
- Akashi: chưa build được trên máy dev vì không có mạng để tải crates. Driver đã thử với một solver giả nói cùng giao thức (`tests/mock_akashi.py`), gồm cả đường sửa kế hoạch thiếu xăng (`tests/test_repair.py`). Lần chạy thật đầu tiên ở bước 3 là lần kiểm tra giao thức với binary thật.

## Đo lợi ích phần cứng của Sendai (8 worker so với 2)

`./run_workers_ab.sh` chạy cùng 20 instance trong `sets/l12_lost_20.txt` hai lần: lần đầu `--workers 8`, lần
sau `--workers 2` làm đối chứng. Cả hai lần đều chạy 7 trận song song. Script in bảng so sánh giữa hai lần,
kèm E019. Có thể chạy lại một phần bằng `--names a,b` hoặc `--names @file`.
