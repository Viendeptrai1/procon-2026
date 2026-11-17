# E024 joint_day — chạy qua Git trên server

Nhánh: `codex/remote-benchmark-seed0`. Gói này bổ sung baseline joint_day; không thay đổi archive E013/E019 cũ ở thư mục cha. T4/CUDA không dùng, các solver chạy CPU. So sánh trên đúng400 DEV instance, seed0, jobs1; ba solver là1200 lượt cả trận. Không có holdout, final, fresh, .env hoặc credentials.

Nếu đã clone nhánh này trên server:

```bash
cd ~/procon-benchmark
git switch codex/remote-benchmark-seed0
git pull --ff-only origin codex/remote-benchmark-seed0
```

Nếu chưa clone hoặc không nhớ thư mục cũ, tạo checkout riêng:

```bash
cd ~
git clone --depth 1 --single-branch --branch codex/remote-benchmark-seed0 --filter=blob:none --sparse https://github.com/Viendeptrai1/procon-2026.git procon-e024
cd ~/procon-e024
git sparse-checkout set tools/remote_benchmark/e024
```

Repo private: dùng GitHub CLI đã đăng nhập trước đó; nếu Git chưa dùng credential của gh, chạy `gh auth setup-git` (nếu gh chưa có trong PATH: `export PATH="$HOME/.local/bin:$PATH"`). Không cần upload thủ công hay dùng mật khẩu GitHub.

Từ thư mục checkout có `tools/`:

```bash
cd tools/remote_benchmark/e024
sha256sum -c SHA256SUMS
mkdir -p ~/hexudon_joint_day_e024
```

Giải nén từ đường dẫn tuyệt đối của gói trong checkout (lúc này vẫn đang đứng ở tools/remote_benchmark/e024):

```bash
tar -xzf "$PWD/hexudon_joint_day_seed0.tar.gz" -C ~/hexudon_joint_day_e024
cd ~/hexudon_joint_day_e024/hexudon_joint_day
python -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python remote_bench.py --verify-only
PYTHONPATH=repo .venv/bin/python -m pytest repo/tests/test_joint_day_beam.py -q -p no:cacheprovider
```

Smoke 2 instance mỗi thuật (PARTIAL, không để xếp hạng):

```bash
.venv/bin/python -u remote_bench.py --profiles joint_day e013 e019 --jobs 1 --limit 2 --out results_smoke
```

Sau khi smoke qua, chạy đủ400 instance/solver:

```bash
nohup .venv/bin/python -u remote_bench.py --profiles joint_day e013 e019 --jobs 1 --out results_seed0 > run_seed0.log 2>&1 &
tail -f run_seed0.log
```

Mỗi thuật400 lượt, một seed0; cả ba1200 lượt. Có thể mất nhiều giờ. Ctrl+C khi xem tail không dừng nohup. Kết quả: `results_seed0/SUMMARY.md`, JSON từng thuật, STATUS/PLAN/checkpoint. So sánh đủ148 case và theo lớp; không coi các mức traffic cùng map là độc lập. Runtime/capped phải xem riêng; soft cap có thể ảnh hưởng điểm. Không phải lượt thăng hạng và chưa chứng minh baseline mạnh hơn.

Resume bằng cùng lệnh/code/Python/jobs/output sau khi tiến trình cũ đã dừng. Không ghi đè thư mục đang chạy hoặc thay code rồi resume. Nếu cập nhật bundle, dùng thư mục giải nén/output mới để giữ kết quả cũ.

Nếu đã giải nén/chạy theo hướng dẫn cũ thì không cần chạy lại chỉ vì chuyển sang Git: SHA256 trong file này xác định gói hiện tại.
