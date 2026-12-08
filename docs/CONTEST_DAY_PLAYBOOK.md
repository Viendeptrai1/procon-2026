# Sổ Tay Ngày Thi Procon 2026 (Không Có Internet — Mạng LAN Nội Bộ)

Mở file này ngay trên máy khi vào phòng thi. **Không cần Internet, mọi thứ chạy 100% offline trên máy bạn.**

---

## Phần 1: Chuẩn bị TỐI HÔM TRƯỚC KHI THI (lúc ở nhà)

### 1. Phần cứng bắt buộc phải mang
- [ ] **Laptop + sạc** (cắm sạc suốt buổi thi, bật tản nhiệt, tắt chế độ tiết kiệm pin / Low Power Mode).
- [ ] **Adapter chuyển đổi Type-C → cổng mạng LAN (RJ45)** (MacBook không có cổng LAN, BTC sẽ phát dây cáp mạng LAN tại bàn!).
- [ ] **Dây LAN dự phòng** (nếu có) + **ổ cắm điện chia cổng** nếu team dùng nhiều máy.
- [ ] **Cài sẵn & kiểm tra offline trước ở nhà:**
  - `libhex_engine.dylib` đã biên dịch sạch (`0` warning), `git status` sạch.
  - Chạy `python3 -m pytest tests/test_cpp_planner.py tests/test_live.py tests/test_live_faults.py -q` → `26 passed`.
  - Chạy thử `python3 scripts/run_lab.py play -q Q06 --set mock --fake --day-seconds 10` → mọi ngày `final=main`.
  - **Tắt sẵn:** VPN (WARP, Tailscale, Clash, Proxifier), Docker/VM, các tab Chrome nặng, auto-sleep (System Settings → Battery/Energy → Prevent automatic sleeping when display is off).

---

## Phần 2: Vào phòng thi — 5 Bước Kết Nối Mạng LAN & Server BTC (30 phút trước giờ G)

### Bước 1: Cắm dây LAN & tắt Wi-Fi / VPN
1. **Tắt Wi-Fi** trên MacBook (tránh Mac định tuyến nhầm sang Wi-Fi không có mạng).
2. **Tắt mọi VPN / Proxy** (kiểm tra biểu tượng thanh menu trên cùng).
3. Cắm dây mạng LAN của BTC vào adapter Type-C → RJ45.
4. Nếu BTC yêu cầu đặt **IP tĩnh** (ghi trên giấy/màn chiếu):
   - Vào **System Settings → Network → USB/Thunderbolt Ethernet → Details → TCP/IP**
   - Chọn **Configure IPv4: Manually**, điền đúng `IP address`, `Subnet mask`, `Router` theo hướng dẫn BTC.
   - *(Nếu BTC dùng DHCP tự động thì để mặc định `Using DHCP`.)*
5. Kiểm tra thông mạng tới IP server BTC (ví dụ BTC cho IP `192.168.1.100`, port `8080`):
   ```bash
   ping -c 3 192.168.1.100
   ```
   Nếu thấy trả về `64 bytes from ... time=... ms` là **đã thông LAN**.

---

### Bước 2: Cập nhật file `.env` theo thông tin BTC phát
Mở file `/Users/kotori/Documents/procon/.env` và sửa đúng **3 dòng duy nhất**:

```env
PROCON_BASE_URL=http://<IP_SERVER_BTC>:<PORT>
PROCON_ACCOUNT=<TAI_KHOAN_DOI_MINH>
PROCON_PASSWORD=<MAT_KHAU_DOI_MINH>
```

> **QUAN TRỌNG:**
> - **XÓA hoặc comment `#`** 2 dòng `PROCON_TOKEN=...` và `PROCON_TEAM_ID=...` (nếu có) để tool tự đăng nhập mới, lấy đúng `team_id` và JWT token mới trên server LAN!
> - **Không để dấu `/` thừa ở cuối** `PROCON_BASE_URL` (ví dụ `http://192.168.1.100:8000` hoặc `http://10.0.0.5`).
> - Nếu BTC dùng HTTPS có tên miền nội bộ thì ghi `https://...`.

---

### Bước 3: Kiểm tra đăng nhập & lấy `Match ID`
Mở Terminal tại `/Users/kotori/Documents/procon`, chạy:

```bash
python3 scripts/run_lab.py test-conn
```

Kết quả thành công sẽ in ra:
```text
Successfully connected!
Team ID:    <số id đội mình>
Team Role:  member
Token:      eyJ... (valid)

Active Matches (...):
 - #<MATCH_ID> <Tên trận thi chính thức> | Practice: False | Active: True
```

Ghi nhớ **`<MATCH_ID>`** của trận thi chính thức!

Kiểm tra danh sách câu hỏi trong trận đó (chỉ đọc, không ảnh hưởng gì):
```bash
python3 scripts/run_lab.py games --match <MATCH_ID>
```

---

### Bước 4: Bật chế độ Tự Lái (`Autopilot`) trước khi mở trận
Chạy **1 lệnh duy nhất** trước khi BTC bấm mở cửa sổ chọn xe (`selecting_agents`):

```bash
python3 -u scripts/run_lab.py play --match <MATCH_ID>
```

**Chế độ này tự động làm mọi thứ cho bạn:**
- Canh liên tục mọi câu hỏi thuộc `<MATCH_ID>`.
- Ngay khi câu nào mở `selecting_agents` → tự động chạy `rollout_v3` chọn đội hình xe tối ưu (`[0, 1, 0, ...]`) và nộp trước hạn.
- Khi các câu chạy chồng lên nhau (multi-game song song) → tự mở luồng riêng cho từng câu.
- Mỗi ngày thi:
  1. Gửi trước phương án dự phòng cực nhanh `safe` (`greedy_sf`) để đảm bảo **không bao giờ bị 0 điểm/miss ngày**.
  2. Chạy song song champion **`cpp_planner` v5.2.1** (C++17 đa luồng, lõi Multi-team `v5.1` + E050 SOLO Value Head + E057 Final-Day Turbo, chỉ tốn `~1–3s/ngày` trên M2 / `~1s/ngày` trên M5), tự kiểm chứng hợp lệ bằng simulator nội bộ rồi ghi đè lên server (`final=main`).
  3. Tự động phát hiện trận nhiều đội (`traffic_mode="auto"`) để không tự tránh tắc nhầm.
- Tự lưu toàn bộ log + request/response của từng câu vào `runs/<thời_điểm>_<game_id>/events.jsonl` làm bằng chứng nếu cần khiếu nại BTC.

*(Nếu chỉ muốn chạy riêng 1 câu cụ thể bằng `game_id` lấy từ lệnh `games --match <id>`:)*
```bash
python3 -u scripts/run_lab.py play -g <GAME_ID>
```

---

### Bước 5: Cách đọc log trong lúc thi & Xử lý sự cố nhanh

| Dòng log bạn thấy | Ý nghĩa | Hành động |
|---|---|---|
| `[live] agent types [0, 1, 0, 0] accepted` | Đã chọn đội hình thành công | Không cần làm gì, ngồi xem |
| `[live] day d/N: final=main score=(...) (1.5s) left 38.5s` | **Tuyệt vời!** Bản `cpp_planner` v5.2.1 đã nộp thành công và còn dư rất nhiều giây | Tiếp tục theo dõi |
| `final=safe` xuất hiện **1 ngày** | Ngày đó solver chính không thắng `safe` hoặc lỗi nhẹ; bản `safe` vẫn đã nộp hợp lệ | Không tắt chương trình, xem tiếp ngày sau |
| `final=safe` xuất hiện **nhiều ngày liên tiếp** | Có thể máy đang quá tải CPU hoặc lỗi `libhex_engine.dylib` | Tắt bớt app khác; kiểm tra `runs/.../events.jsonl` |
| `REJECTED` | Server từ chối gói tin | **Chụp màn hình + giữ nguyên file `runs/.../events.jsonl`** để báo BTC |
| Terminal bị tắt / đứng / rớt mạng LAN | Mất kết nối tạm thời | **Cắm lại LAN và chạy lại ĐÚNG lệnh `play --match <MATCH_ID>`** — tool tự đọc lại trạng thái ngày đang mở từ server và nộp tiếp! |

---

## Phần 3: Cấp cứu 5 lỗi kết nối LAN hay gặp nhất của các đội Procon trước đây

1. **`ConnectionError` / `Connection refused`:**
   - Kiểm tra lại dây LAN đã cắm chặt chưa, đã tắt Wi-Fi chưa, đúng IP + Port trong `.env` chưa.
   - Thử `curl -i http://<IP>:<PORT>/manager/api/match` xem server có phản hồi không.
2. **`ProxyError` (dính proxy/VPN cũ của macOS):**
   - Thêm dòng `PROCON_NO_PROXY=1` vào file `.env`, hoặc chạy kèm biến xóa proxy ngay trên terminal:
     ```bash
     HTTP_PROXY= HTTPS_PROXY= ALL_PROXY= NO_PROXY="*" python3 -u scripts/run_lab.py play --match <MATCH_ID>
     ```
3. **`SSLError: certificate verify failed` (nếu server LAN dùng `https://` chứng chỉ tự ký):**
   - Thử đổi `https://` thành `http://` trước; nếu server bắt buộc HTTPS tự ký thì chỉ cần thêm 1 dòng vào `.env`:
     ```env
     PROCON_VERIFY_SSL=0
     ```
4. **`401 Unauthorized` khi `test-conn`:**
   - Sai `PROCON_ACCOUNT` hoặc `PROCON_PASSWORD` trong `.env` (kiểm tra khoảng trắng thừa cuối dòng), hoặc quên xóa `PROCON_TOKEN` cũ.
5. **Lỗi `cannot load libhex_engine.dylib`:**
   - Biên dịch lại offline tại chỗ (không cần Internet, mất 3 giây):
     ```bash
     clang++ -O3 -march=native -std=c++17 -pthread -shared -fPIC src/solvers/cpp_core/hex_engine.cpp -o src/solvers/cpp_core/libhex_engine.dylib
     ```

---

## Phần 4: Phân công trong phòng thi (nếu team 2–3 người)
- **Người 1 (Vận hành máy chính):** Cắm LAN, chạy `test-conn` → `play --match <ID>`, theo dõi log từng ngày (`final=main`, `left Xs`). **Tuyệt đối không chạy benchmark hay mở app nặng trên máy chính khi đang thi!**
- **Người 2 (Giám sát bảng điểm & dự phòng):** Theo dõi màn hình chiếu/scoreboard của BTC, đối chiếu điểm từng câu với log `score=(...)`, ghi chú lại ngay nếu có câu nào bị `REJECTED` hoặc trễ mạng.
