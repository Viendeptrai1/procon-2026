# E021 — Báo cáo: độ phủ của bộ đề so với map thật

Chạy: `python experiments/E021_coverage/coverage.py` rồi `python experiments/E021_coverage/analyze.py` (khoảng 10 giây, kết quả tái lập: chạy lại cho file `features.json` giống hệt). Kết quả: `results/features.json`, `results/coverage.json`, `figures/pca.png`.

## Kết quả chính

1. **Chỉ có 12 map thật khác nhau.** `data/questions` có 9 file nhưng Q01 và Q02 là cùng một map; `data/mock` có 8 file, trong đó Q01, Q03, Q04, Q06 trùng map practice. Còn lại 8 map practice và 4 map mock mới (Q02, Q05, Q11, Q18).
2. **Map thật chỉ có hai khuôn, và `dev` mô phỏng đúng hai khuôn đó.**
   - Khuôn A (10 map thật): 10 ngày, cạnh 30 đến 32, 30 đến 32 điểm bán, 15 hoặc 20 loại udon, địa hình luôn 21% đồng bằng, 34% đường, 20% núi, 25% ao.
   - Khuôn B (2 map thật, mock Q11 và Q18): 7 ngày, bản đồ 25×25 hoặc 25×30, 20 điểm bán, 16 loại udon, địa hình 46%, 24%, 15%, 15%.
   - Bộ `dev` có đúng tỉ lệ địa hình này. Đường rời rạc giống thật: 61 đến 91 mảng đường rời nhau (thật: 61 đến 87), mảng lớn nhất chỉ chiếm khoảng 4% đến 24% số ô đường ở `dev` (thật: 6% đến 14%). Không có điểm bán hay điểm xuất phát nào nằm trên đường, ở cả map thật lẫn map `dev`.
3. **9 trong 12 map thật nằm trong vùng phủ** (khoảng cách tới map `dev` gần nhất ≤ phân vị 90 của khoảng cách giữa các map `dev`). Phân vị 90 là 3,59 cho khuôn A và 3,46 cho khuôn B.
4. **3 map thật nằm ngoài vùng phủ, nhưng chỉ ngoài một chút:**

   | Map | Khoảng cách / ngưỡng | Đặc trưng nằm ngoài khoảng của `dev` |
   |---|---|---|
   | practice Q01 | 3,77 / 3,59 | không có đặc trưng đơn lẻ nào ngoài khoảng |
   | mock Q02 | 3,91 / 3,59 | nhiên liệu 526 (dev tối đa 521) |
   | mock Q11 (khuôn B) | 3,62 / 3,46 | nhiên liệu 233 (dev tối đa 232), ngưỡng tắc 10 (dev tối đa 8), khoảng cách điểm bán, số chặng nhiên liệu |

   Ngoài ra, practice Q03 có nhiên liệu 161 (dev tối thiểu 173) và mock Q18 có độ biến thiên bước mỗi ngày 0,48 (dev tối đa 0,46) nhưng vẫn trong vùng phủ.
5. **Map thật có 46 đến 47 đội, mỗi đội 4 đến 6 xe, nhưng trong mỗi file mọi đội dùng chung một danh sách ô xuất phát** (kiểm cả 17 file practice và mock: 1 danh sách phân biệt mỗi file; sửa theo review R-029, bản trước ghi sai là "vị trí xuất phát riêng"). Bộ `dev` và `dev_tr` chỉ có 1 đội; khác biệt còn lại là số đội (mẫu số chia lưu lượng, đề VN dòng 55) chứ không phải vị trí xuất phát.

## Hệ quả

- **Phần tự sinh bám sát map thật ở hai khuôn đã biết.** Lo ngại "benchmark chỉ dựa trên suy luận" được xoa dịu một phần: các thống kê của map thật nằm trong phạm vi của `dev`. Chưa có nghĩa là thuật toán chạy trên hai bộ cho cùng kết quả, vì đặc trưng chưa được chứng minh là quyết định độ khó.
- **Rủi ro lớn nhất không nằm ở khoảng phủ trong hai khuôn, mà ở khuôn thứ ba:** nếu ban tổ chức ra map có số ngày, kích thước hoặc tỉ lệ địa hình khác hai khuôn này thì `dev` không phủ (bộ stress `dev_S` có các hình dạng khác nhưng chỉ dùng kiểm tính hợp lệ). Luật đề cho phép 4 đến 10 ngày; map thật đã thấy mới có 7 và 10 ngày.
- **Mép của khoảng nhiên liệu và ngưỡng tắc nên mở rộng một chút** (khuôn A xuống dưới 173 và lên trên 521; khuôn B ngưỡng tắc tới 10 và nhiên liệu trên 232), vì map thật nằm sát hoặc vượt các mép đó.
- **Khuôn B chỉ có 2 map thật làm điểm neo**, nên phần B của benchmark là phần ít được kiểm chứng nhất.
- **Đề xuất cũ "dùng vị trí xuất phát của cả 46 đội để tính phần cấu trúc `S` của nhiễu E020" bị bỏ**: các đội dùng chung một danh sách xuất phát nên không có thêm thông tin. `S` vẫn tính từ danh sách xuất phát duy nhất của file.

## Việc đề xuất tiếp (chưa làm)

1. Mở rộng khoảng nhiên liệu và ngưỡng tắc của bộ sinh, thêm map khuôn B (bước 2 của kế hoạch).
2. Thử thêm khuôn thứ ba (ví dụ 4 ngày, 8 ngày; kích thước nhỏ hơn) và kiểm tra thuật toán không hỏng.
3. Gắn nhãn hiệu năng cho đặc trưng: xem đặc trưng nào dự đoán được chênh lệch giữa E013 và E019 hoặc khoảng cách tới cận của `greedy_sf`. Đây mới là bước biến thước đo độ phủ thành thước đo độ khó.

## Giới hạn

- 12 map thật; phân vị 90 tính trên 36 map (A) và 12 map (B).
- Đặc trưng do mình chọn; PCA 2 chiều chỉ giữ 60% phương sai.
- Chưa kiểm vị trí chi tiết của điểm bán, chỉ các thống kê.
- Tài liệu phương pháp (Instance Space Analysis) đòi hỏi đặc trưng đã được kiểm chứng bằng hiệu năng thuật toán; thí nghiệm này mới làm nửa đầu.
