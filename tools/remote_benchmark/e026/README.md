# E026 — ba solver MCTS, CPU, DEV seed 0

Gói tự chứa 400 instance, seed map 0, không chứa secrets hay tập niêm phong. T4/CUDA không được sử dụng. Ba profile mới; không chạy lại E013/E019 hay E024. Mỗi profile 400 lượt, tổng 1200 lượt, mỗi lượt gồm mọi ngày của map. Ngân sách mềm tối đa 3 giây/ngày, tối đa128 vòng; không phải 3 giây/map. Beam rollout là beam nông rồi greedy, polish là tìm lại suffix. Xem PROTOCOL.md để biết giới hạn tiếp tế cố định.

## Server: lấy qua Git

Trong repo đã clone, không ở thư mục kết quả:

```bash
cd ~/procon-benchmark
git pull --ff-only origin codex/remote-benchmark-seed0
git sparse-checkout add tools/remote_benchmark/e026
cd tools/remote_benchmark/e026
sha256sum -c SHA256SUMS
mkdir -p ~/hexudon_mcts_e026
tar -xzf "$PWD/hexudon_mcts_e026_seed0.tar.gz" -C ~/hexudon_mcts_e026
cd ~/hexudon_mcts_e026/hexudon_mcts_e026
python -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python remote_bench.py --verify-only
PYTHONPATH=repo .venv/bin/python -m pytest repo/tests/test_event_mcts.py repo/tests/test_joint_day_beam.py -q -p no:cacheprovider
```

Nếu repo clone trước nằm ở ~/procon-e024, thay dòng cd đầu bằng đường dẫn đó. Không clone thêm nếu đã có repo. Nếu dùng sparse-checkout quá cũ không hỗ trợ add, dùng set cùng các thư mục cũ đang cần giữ và e026.

## Chạy ba solver tuần tự, jobs=1

```bash
nohup .venv/bin/python -u remote_bench.py --profiles mcts_greedy mcts_beam_rollout mcts_beam_polish --jobs 1 --out results_mcts_seed0 > run_mcts_seed0.log 2>&1 &
tail -f run_mcts_seed0.log
```

Ctrl+C chỉ thoát tail. Không chạy pw32 hoặc job CPU nặng đồng thời nếu muốn so thời gian. Resume bằng cùng lệnh/code/môi trường/jobs/out. Nếu crash để lại RUNNING.lock, kiểm PID đã dừng trước khi xóa đúng lock đó. Không đổi code rồi resume.

Kết quả: mcts_greedy.json, mcts_beam_rollout.json, mcts_beam_polish.json, từng PLAN/checkpoint; STATUS.json; SUMMARY.md/json so sánh theo case. Diagnostics nằm trong từng record. Log có score/goal_bound/remaining/ETA như E024. Goal_bound là cận trên, không phải nghiệm tối ưu chắc đạt.

## Tải về dự án chính

PowerShell local:

```powershell
New-Item -ItemType Directory -Force D:/NguyenHoangHa_nam4/procon/procon-2026/data/results/server_e026_seed0
sftp -J khoa-gpu hoangha@172.16.64.22
```

Trong sftp:

```text
lcd D:/NguyenHoangHa_nam4/procon/procon-2026/data/results/server_e026_seed0
cd /data/hoangha/hexudon_mcts_e026/hexudon_mcts_e026/results_mcts_seed0
get *
bye
```
