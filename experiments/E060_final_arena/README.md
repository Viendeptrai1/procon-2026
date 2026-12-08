# E060: arena giống trận chung kết (chạy trên MacBook Pro M5)

## Mục đích

Đo v5.2.1 trong điều kiện giống chung kết thật, rồi so với hai ứng viên trên **cùng** bản đồ:

- 10 đội cùng chạy. Các arena cũ để 6/10 đội đứng yên, nên đường thông hơn thực tế nhiều.
- Hai profile V3 của BTC: `V3_med` 24×24, 5 xe, 7 ngày; `V3_hard` 32×32, 7 xe, 8 ngày; 60 giây mỗi ngày.
- Tham số đề rút từ khoảng chính thức của bài gốc bên Nhật ([bằng chứng](../../docs/evidence/2026-12-08_kosen_source_rules.md)):
  - bình xăng bằng 1–3 lần số bước ngày 1;
  - ngưỡng đông đúc 1–5, ngưỡng tắc 2–10;
  - số bước mỗi ngày trong [W+H, 4(W+H)].
- 9 đối thủ: 4 engine v5.0 (`edd5b72`, ngân sách vừa phải), 2 planner E019 và 3 greedy.

## Chạy trên máy M5

Cài đặt lần đầu theo [docs/SETUP_CONTEST_MAC.md](../../docs/SETUP_CONTEST_MAC.md): cần Xcode Command Line Tools (`clang++`) và Python ≥ 3.10.

```bash
git clone -b docs-kb-and-traffic-fix https://github.com/Viendeptrai1/procon-2026.git   # hoặc, nếu đã có repo:
cd procon-2026 && git checkout docs-kb-and-traffic-fix && git pull --ff-only
python3 -m pip install -r requirements.txt
bash experiments/E060_final_arena/run_all.sh
```

- Lần đầu, script tự build hai thư viện C++: champion và đối thủ v5.0. Mỗi thư viện mất khoảng nửa phút.
- Script chạy một trận thử nhỏ trước. Nếu trận thử lỗi, script dừng ngay và in ra lỗi.
- Sau đó script chạy lần lượt 3 cấu hình, mỗi cấu hình 24 trận:

| Thứ tự | Nhãn | Khác v5.2.1 ở đâu |
|---|---|---|
| 1 | `v521` | Champion, quan trọng nhất |
| 2 | `v521_deep` | `adaptive_depth=true`: tìm sâu hơn, dùng nhiều hơn quỹ 60 giây mỗi ngày |
| 3 | `v521_sab` | `sabotage_mode="refuel_tail"`: xe xăng đỗ chờ trên đường mà đối thủ cần |

- Mỗi trận in một dòng, gồm hạng, tiêu chí phân thắng thua và thời gian chạy. Nhờ đó bạn tự ước được phần còn lại.
- Ước lượng thời gian:
  - Trên M2, một trận V3_med mất khoảng 47 giây; V3_hard chưa đo, dự đoán 2–4 phút.
  - M5 nhanh hơn, nên mỗi cấu hình mất khoảng 30–50 phút, cả 3 khoảng 1,5–2,5 giờ.
  - Chạy ít trận hơn: `REPS=6 bash experiments/E060_final_arena/run_all.sh`.
- Trong lúc chạy, đừng để máy ngủ (`caffeinate -dims bash experiments/E060_final_arena/run_all.sh`) và tắt ứng dụng nặng.

## Gửi kết quả về

Kết quả nằm trong `experiments/E060_final_arena/results/`, gồm `<nhãn>.json` và `<nhãn>.log`. Chọn một trong hai cách:

```bash
# Cách 1: máy M5 có quyền push lên GitHub
git add experiments/E060_final_arena/results && git commit -m "E060: arena results from M5" && git push
# Cách 2: không push được thì AirDrop hoặc copy cả thư mục results/ về máy bạn
```

Cấu hình nào đã xong thì kết quả của nó đã được lưu. Dừng giữa chừng (Ctrl+C) vẫn giữ được các cấu hình đã xong.

## Kết quả sơ bộ (M2, 7 trận V3_med, chạy 08/12, bị dừng giữa chừng)

| Trận | Mình (C1/C2/C3) | Đối thủ tốt nhất | Hạng của mình |
|---|---|---|---|
| FA_V3_med_01 | 18/126/479 | v5.0: 18/126/480 | 4 |
| FA_V3_med_02 | 18/126/432 | v5.0: 18/126/433 | 2 |
| FA_V3_med_03 | 18/126/399 | v5.0: 18/126/400 | 2 |
| FA_V3_med_04 | 18/126/406 | v5.0: 18/126/407 | 3 |
| FA_V3_med_05 | 18/126/521 | v5.0: 18/126/522 | 2 |
| FA_V3_med_06 | 18/126/496 | v5.0: 18/126/496 | 1 (hòa cả 3 tiêu chí) |
| FA_V3_med_07 | 18/126/529 | v5.0: 18/126/530 | 3 |

Đọc bảng:

- Ở V3_med, mọi engine mạnh đều chạm trần C1 và C2: 18 loại và 126 = 18 × 7 ngày.
- Thứ hạng giữa các đội mạnh vì vậy do C3 quyết định, với cách biệt chỉ 0–1 phần, nên gần như là may rủi. Khi hòa cả ba tiêu chí thì tới C4: tổng số giây tới lần nộp hợp lệ cuối cùng mỗi ngày.
- Bốn engine v5.0 chạy ngân sách nhỏ hơn mà vẫn có một engine nhỉnh hơn mình 1 phần. Vậy tìm kiếm mạnh hơn của v5.2.1 không mua thêm được phần udon nào ở profile này.
- Chưa có số liệu V3_hard. Đó là profile mà chung kết bên Nhật được phân thắng thua bằng C2, nên đây là phần cần xem nhất.
