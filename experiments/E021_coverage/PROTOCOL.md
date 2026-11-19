# E021 — Độ phủ của bộ đề so với map thật (bước 1)

- Viết ngày 2026-11-14. Thí nghiệm đo lường, không dùng solver, không đụng server, không mở `holdout`, `lowho`, `final`.
- Nguồn kế hoạch: trao đổi với người dùng ngày 2026-11-14, tài liệu tham khảo ở `REPORT.md`.
- Lưu ý quy trình: `TASK.md` đang giữ E020 (`IN_REVIEW`), nên E021 chưa được ghi thành task ở đó. Người dùng quyết định khi nào mở E021 thành task.

## 1. Câu hỏi

Bộ `dev` (và `dev_tr`, dùng cùng 48 map của `dev`) có phủ các map thật của ban tổ chức không? Map thật nằm ở đâu so với map tự sinh, và chỗ nào còn trống?

## 2. Dữ liệu

- Map thật: `data/questions` (practice, 9 file) và `data/mock` (Mock Contest #14, 8 file). Trùng map thì chỉ giữ một bản (so băm của `map` và `spots`).
- Map tự sinh: `data/instances/dev` (A: 36, B: 12, S: 12). `dev_tr` không thêm map mới.

## 3. Đặc trưng

Mỗi đặc trưng tính được chỉ từ file đề, không cần lời giải: số ngày, số xe, số loại udon, số điểm bán, tỉ lệ bốn loại địa hình, giây và bước mỗi ngày, nhiên liệu, hai ngưỡng giao thông, khoảng cách giữa các điểm bán và từ điểm xuất phát (đường ngắn nhất, mọi đường thông thoáng), số chặng nhiên liệu và số chặng mỗi ngày, độ vón cục của địa hình, kết nối của đường, vị trí điểm bán và điểm xuất phát. Danh sách đầy đủ: `coverage.py`, biến `FEATURES`.

## 4. Phép đo

1. Với mỗi map thật, tìm map `dev` gần nhất **cùng khuôn** (A: 10 ngày; B: 7 ngày) trong không gian đặc trưng chuẩn hoá (chia cho độ lệch chuẩn trên map thật và dev A/B; bỏ đặc trưng hằng).
2. Gốc so sánh: khoảng cách láng giềng gần nhất giữa các map `dev` cùng khuôn (bỏ chính nó). Map thật "được phủ" nếu khoảng cách ≤ phân vị 90 của gốc này.
3. Liệt kê đặc trưng của map thật nằm ngoài khoảng [min, max] của `dev` cùng khuôn.
4. Biểu đồ chiếu 2 chiều (PCA khớp trên map thật và dev A/B; map stress chiếu lên cùng trục).

Ngưỡng phân vị 90 và cách chuẩn hoá đặt trước khi xem kết quả. Đây là thước đo thô: chưa kiểm đặc trưng nào liên quan đến độ khó thật.

## 5. Giới hạn đã biết

- Chỉ có 12 map thật khác nhau (10 khuôn A, 2 khuôn B).
- Đặc trưng do mình chọn, chưa chứng minh chúng quyết định kết quả của thuật toán.
- Không so được vị trí chi tiết của điểm bán trên bản đồ, chỉ so các thống kê.
