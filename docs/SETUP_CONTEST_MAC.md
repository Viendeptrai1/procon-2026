# Hướng dẫn chuyển sang máy thi mới (MacBook Pro M5 — Procon Vietnam 2026)

Tài liệu này dùng để cài đặt nhanh toàn bộ hệ thống **`cpp_planner` v5.2.1** (đội **`HCMUTE.AlwaysYou`**) trên một máy Mac mới (ví dụ MacBook Pro M5 32GB/1TB) chỉ cần `git pull` từ GitHub, bảo đảm chạy tối đa tốc độ chip mới và an toàn tuyệt đối ngày thi.

---

## Bước 1 — Cài công cụ biên dịch C++ (`clang++`) & kiểm tra Python

Mở Terminal trên máy Mac mới và chạy:

```bash
xcode-select --install   # Nếu máy báo đã cài rồi thì bỏ qua
clang++ --version
python3 --version        # Yêu cầu Python >= 3.10
```

---

## Bước 2 — Clone (hoặc Pull) đúng nhánh từ GitHub

```bash
git clone -b docs-kb-and-traffic-fix https://github.com/Viendeptrai1/procon-2026.git
cd procon-2026
```

*(Nếu đã clone sẵn trước đó thì chỉ cần chạy:)*

```bash
cd procon-2026
git fetch origin
git checkout docs-kb-and-traffic-fix
git pull --ff-only origin docs-kb-and-traffic-fix
```

---

## Bước 3 — Tạo môi trường ảo Python & cài thư viện

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -U pip
pip install -r requirements.txt
```

---

## Bước 4 — Tạo file `.env` (Tài khoản BTC)

File `.env` bị gitignore (không nằm trên GitHub) để bảo mật. Tạo từ mẫu `.env.example`:

```bash
cp .env.example .env
nano .env
```

Điền đúng thông tin thi thật do BTC cấp (bắt buộc có `PROCON_ACCOUNT` và `PROCON_PASSWORD` để client tự đăng nhập lại khi token 401 hết hạn giữa trận):

```env
PROCON_BASE_URL=https://hexudon.hairbui76.id.vn
PROCON_ACCOUNT=<tai_khoan_doi_HCMUTE_AlwaysYou>
PROCON_PASSWORD=<mat_khau_doi>
```

> ⚠️ **Lưu ý bảo mật:** Không bao giờ commit hoặc gửi file `.env` lên GitHub. Nếu ngày thi BTC đổi URL server, chỉ cần cập nhật `PROCON_BASE_URL` trong `.env`.

---

## Bước 5 — BẮT BUỘC biên dịch lại lõi C++17 tối ưu cho chip M5

**Không dùng file `.dylib` chép từ máy cũ.** Chạy lệnh sau để `clang++` biên dịch lại `src/solvers/cpp_core/hex_engine.cpp` với cờ `-O3 -march=native` tối ưu trực tiếp cho nhân CPU M5 (tự động tận dụng tối đa tới 16 luồng):

```bash
source .venv/bin/activate
python -c "from src.solvers.cpp_planner import build_and_load_lib; build_and_load_lib(force=True); print('BUILD OK!')"
```

---

## Bước 6 — Kiểm tra 4 bước bắt buộc trước giờ thi (mất ~2 phút)

### 6.1. Chạy bộ test solver & an toàn live client (phải PASS 26/26)
```bash
pytest -q tests/test_cpp_planner.py tests/test_live.py tests/test_live_faults.py
```

### 6.2. Đo tốc độ thực tế `v5.2.1` trên máy M5 (kiểm tra `fb=0`, `cap=0`)
```bash
python - << 'EOF'
import time
from scripts.run_lab import CHAMPION
from src.lab.instances import load_set
from src.lab.runner import LabRunner
from src.solvers import make_solver

items, _, _ = load_set("practice_m28")
for qn in ("Q2", "Q4"):
    _, b, t = next(x for x in items if x[0] == qn)
    s = make_solver(CHAMPION[0], **CHAMPION[1], seed=0)
    t0 = time.time()
    r = LabRunner.run_offline(s, b, t)
    maxd = max(d.day_duration_sec for d in r.day_results)
    print(f"{qn}: valid={r.valid} C1={r.score.distinct_types} C2={r.score.cumulative_daily_types} "
          f"C3={r.score.total_servings} maxDay={maxd:.2f}s tot={time.time()-t0:.1f}s fb={s.fallback_days} cap={s.capped_days}")
EOF
```
*(Kỳ vọng trên M5: `valid=True`, `C2=320`, `fb=0`, `cap=0`, `maxDay ~ 1.0–1.8s`.)*

### 6.3. Tập dượt đồng hồ thật offline (không gửi lên server BTC)
```bash
python scripts/run_lab.py play -q Q06 --set mock --fake --day-seconds 15
```
Mỗi ngày phải in `final=main` và còn dư nhiều giây trước hạn.

### 6.4. Kiểm tra kết nối tới server BTC (chỉ đọc)
```bash
python scripts/run_lab.py test-conn
```
Phải hiện `Successfully connected!`, `Team ID`, và danh sách các trận đang mở (`Active Matches`).

---

## Bước 7 — Thiết lập phần cứng & mạng ngày thi

1. **Cắm dây mạng LAN qua đầu chuyển Type-C to RJ45 (`AX88179B`):**
   - Vào **System Settings → Network → dấu `⋯` (góc dưới) → Set Service Order...**
   - Kéo **`AX88179B` (Ethernet)** lên **trên `Wi-Fi`** rồi bấm OK → máy luôn ưu tiên đi dây LAN 100%, nếu đứt dây tự rơi về Wi-Fi/4G dự phòng.
2. **Đồng bộ đồng hồ hệ thống (NTP):**
   - Vào **System Settings → General → Date & Time**, bật **"Set time and date automatically"** để `endsAt` khớp tuyệt đối với server BTC.
3. **Chống máy ngủ & tắt app nặng:**
   - Cắm sạc nguồn, tắt Docker / trình duyệt nặng / backup nền.
   - Mở 1 tab Terminal phụ chạy giữ máy luôn thức trong suốt buổi thi:
     ```bash
     caffeinate -dims
     ```

---

## Bước 8 — Lệnh chạy thi thật

Có **2 cách** (đều tự dùng `CHAMPION` = **`cpp_planner` v5.2.1** và tự nộp phương án `safe` dự phòng ngay đầu ngày trước khi chạy `main`):

### Cách 1 (Khuyên dùng — Có giao diện Web theo dõi trực quan & tự chia thread khi nhiều câu chạy song song)
```bash
source .venv/bin/activate
python scripts/contest_server.py --port 8765
```
Sau đó mở trình duyệt vào **`http://127.0.0.1:8765`**, chọn đúng trận (`match`) rồi bật theo dõi/tự lái.

### Cách 2 (CLI thuần — Tự lái cả trận)
1. Xem danh sách trận & trạng thái câu (chỉ đọc):
   ```bash
   python scripts/run_lab.py test-conn
   python scripts/run_lab.py games --match <MATCH_ID>
   ```
2. Bật chế độ tự lái (tự động vào mọi câu vừa chuyển `selecting_agents` / `in_progress`, tự pre-build C++, tự chia threads, tự bỏ qua câu đã `finished`):
   ```bash
   python scripts/run_lab.py play --match <MATCH_ID>
   ```
3. Hoặc đánh riêng từng câu cụ thể:
   ```bash
   python scripts/run_lab.py play -g <GAME_ID>
   ```

---

## Xử lý nhanh nếu có sự cố giữa trận

- **Tắt nhầm Terminal / rớt mạng / treo máy:** Chạy lại đúng lệnh cũ. Chương trình tự đọc lại trạng thái từ server, tự nhận `types_selected`, đồng bộ lại danh sách brand `distinct_types`, và đánh tiếp ngày đang mở.
- **Thấy nhiều dòng `final=safe` liên tiếp:** Kiểm tra log trong `runs/<thời_điểm>_<câu>/events.jsonl` (tìm `main_failed` hoặc `main_late`). Kế hoạch `safe` vẫn hợp lệ 100%, không bao giờ bị 0 điểm.
- **Tra cứu cấu hình đề & bảng đấu chính thức 2026:** xem [context/contest_2026_config.md](../context/contest_2026_config.md) và [context/match_day.md](../context/match_day.md).
