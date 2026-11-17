# E025 — joint_day_pw32, tách riêng baseline đang chạy

Chỉ thay partial_width16→32. Beam cuối16, cùng heuristic và ngân sách0.8*daySeconds. Chưa có ruin/recreate hay rollout ngày mai. Thêm chẩn đoán có overhead; đây là thí nghiệm, chưa khẳng định mạnh hơn. Pilot nhỏ chưa tăng điểm, chậm hơn; giữ đầy đủ kết quả để phân tích, không chỉnh tham số theo pilot.

## Lấy code qua Git (không upload thủ công)

Trong repo đã clone trên server (`~/procon-benchmark` hoặc `~/procon-e024`):

```bash
git pull --ff-only origin codex/remote-benchmark-seed0
git sparse-checkout set tools/remote_benchmark/e024 tools/remote_benchmark/e025
cd tools/remote_benchmark/e025
sha256sum -c SHA256SUMS
mkdir -p ~/hexudon_joint_day_e025
tar -xzf "$PWD/hexudon_joint_day_pw32_seed0.tar.gz" -C ~/hexudon_joint_day_e025
cd ~/hexudon_joint_day_e025/hexudon_joint_day_pw32
python -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python remote_bench.py --verify-only
PYTHONPATH=repo .venv/bin/python -m pytest repo/tests/test_joint_day_beam.py repo/tests/test_joint_day_pw32.py test_queue_bench.py -q -p no:cacheprovider
```

Không giải nén vào thư mục E024 và không thay code của tiến trình baseline. Các archive cũ E024 được giữ nguyên.

## Chạy chờ rồi tự bắt đầu, không tranh CPU với baseline

Baseline hiện tại phải có `~/hexudon_joint_day_e024/hexudon_joint_day/results_joint_day/STATUS.json`. Nếu bạn dùng `results_seed0`, thay đúng tên đó trong lệnh dưới.

```bash
nohup .venv/bin/python -u queue_bench.py --wait-for ~/hexudon_joint_day_e024/hexudon_joint_day/results_joint_day --compare-baseline --profiles joint_day_pw32 --jobs 1 --out results_pw32 > run_pw32.log 2>&1 &
tail -f run_pw32.log
```

Lúc đầu log `WAIT baseline ...`. Chỉ khi STATUS baseline là complete với đủ record thì tiến trình mới chạy candidate. Nếu baseline failed/interrupted, queue dừng để bạn xử lý, không coi là hoàn tất. Ctrl+C ở tail chỉ thoát xem log, không dừng nohup. Chỉ một candidate400 instance ×seed0, CPU/jobs1; KHÔNG chạy lại E013/E019 hoặc baseline.

Sau khi candidate chạy xong, queue tự tạo so sánh với baseline đã lưu:

```text
results_pw32/joint_day_pw32.json
results_pw32/comparison/REPORT.md
results_pw32/comparison/INSTANCES.csv
results_pw32/comparison/DAYS.csv
```

Report so đủ400 instance theo148 case và từng lớp. DAYS.csv cho biết bao nhiêu ngày beam thực sự cải thiện so greedy, nguồn kế hoạch thắng, prefix, expansions/caps/time. JSON candidate giữ input/action từng ngày để tái hiện đúng timeline sau này. Không có traffic tương lai bị lộ cho solver.

## Nếu baseline đã xong, có thể chạy trực tiếp

```bash
nohup .venv/bin/python -u remote_bench.py --profiles joint_day_pw32 --jobs 1 --out results_pw32 > run_pw32.log 2>&1 &
```

Rồi so kết quả đã có bằng:

```bash
.venv/bin/python compare_saved.py --baseline ~/hexudon_joint_day_e024/hexudon_joint_day/results_joint_day/joint_day.json --candidate results_pw32/joint_day_pw32.json --out results_pw32/comparison
```

Chưa đo thời gian cả400 map; có thể nhiều giờ. Không cần chạy cùng lúc để tiết kiệm thời gian: việc đó làm nhiễu cap và so sánh. Khóa hash/PLAN/resume như E024; không đổi config rồi ghi chung output. Giữ kết quả kể cả xấu. Không dùng lượt này để thăng hạng/đánh giá holdout. Trần goal_bound là trần kho/đội xe, không khẳng định đạt được trong step/fuel. T4/CUDA không được dùng.
