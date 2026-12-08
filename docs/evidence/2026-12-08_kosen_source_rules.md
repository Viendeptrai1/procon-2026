# Nguồn gốc của đề: 高専プロコン lần 37 (Nhật, 10/2026), bộ hỏi đáp chính thức

- Ngày: 2026-12-08. Chỉ đọc web, không gửi gì lên server.
- Nguồn: trang chính thức https://www.procon.gr.jp/ (競技部門「ヘキサうどん」): 質問回答集 その1 (Q1–Q21), その2 (Q22–Q61), その3 (Q62), 本選実施要項 mục 3, 本選マップに関するお知らせ, 付録7 (組合せ), 本選結果. Bài báo BCN+R ngày 2026-10-26 về trận chung kết.
- HEXUDON của Procon Vietnam là bài "ヘキサうどん" của Nhật: cùng luật, cùng định dạng JSON, cùng tiêu chí xếp hạng. Các câu trả lời dưới đây là của BTC Nhật; BTC Việt Nam chưa xác nhận lại, nên chúng là căn cứ mạnh nhưng chưa phải `[Server]`.

## Luật được làm rõ

| Câu | Nội dung | Ảnh hưởng tới repo |
|---|---|---|
| A6 | Kiểm tra hợp lệ lúc nhận bài: tổng số bước phải **bằng đúng** số bước của ngày, không được thiếu hay thừa; đi vào ao hay thiếu nhiên liệu thì **cả bài bị từ chối**. Mỗi bước: trừ nhiên liệu → di chuyển → thu udon → tiếp nhiên liệu → cộng lưu lượng. Bước 0 chỉ có pha nhận lệnh; bước cuối chỉ có pha cập nhật | Giải quyết OPEN_QUESTIONS Q6 (phải bằng đúng) và Q5 (thiếu nhiên liệu lúc bắt đầu đi là không hợp lệ, như simulator) |
| A7, A8, A17 | Xe đậu trên spot từ hôm trước thu udon từ bước 1 | Như rules.md |
| A12 | Server chỉ cho **trạng thái** đường (0/1/2), không cho lưu lượng số | Như API |
| A13 | Ngưỡng đông đúc 1–5, ngưỡng tắc 2–10, số nguyên dương (A30) | Bộ sinh đề phải phủ cả ngưỡng 1 |
| A14, A60, A62 | Bình xăng tối đa = **1–3 lần số bước của ngày 1**, giá trị bất kỳ trong khoảng (không phải bội số nguyên) | Bộ sinh đề |
| A15 | Số spot từ số xe đến max(W, H) | |
| A20 | Số bước mỗi ngày trong [W+H, 4(W+H)] | |
| A22, A48 | Tiếp nhiên liệu xét sau khi di chuyển; xe tuần tra và xe xăng đi cùng nhau thì cuối bước không bị hụt nhiên liệu; nhiên liệu vừa được nạp chỉ dùng được từ bước sau | Như simulator |
| A26 | Nhiều xe cùng đội tới một spot vượt quá kho: xe có chỉ số nhỏ hơn trong danh sách được trước | |
| A27 | Lưu lượng đếm số bước **sau khi di chuyển**; bước 0 **không** đếm, bước cuối có đếm | Giải quyết OPEN_QUESTIONS Q3: không có `t = 0` |
| A32 | Đơn vị nhỏ nhất của thời gian phản hồi là **giây** | Tiêu chí 4 tính theo giây |
| A37, A38 | Các xe xuất phát ở các ô khác nhau; mọi đội xuất phát ở cùng các ô | Như rules.md |
| A39 | Mỗi ngày biết được vị trí và nhiên liệu cuối ngày của xe mọi đội | `others` |
| A42 | Không quá khoảng 5 request mỗi giây | `LiveMatch` |
| A53 | Không chọn loại xe kịp thì mọi xe là xe tuần tra | |
| A54 | Hết giờ một ngày là ngày sau mở ngay, không nghỉ | |
| A55 | Không có bài hợp lệ trong ngày thì mọi xe đứng yên cả ngày | |
| A56 | Tiêu chí 4 = **tổng theo ngày** của thời gian tới **bài hợp lệ cuối cùng** của ngày đó | Nộp đè làm tăng tiêu chí 4 |

## Thể thức bên Nhật và kết quả

- Mỗi vòng là **một trận**, khoảng 9–10 đội cùng chơi một bản đồ: vòng 1 có 6 trận (top 5 mỗi trận vào bán kết), vớt 3 trận (top 2), bán kết 4 trận (top 2, cộng 2 suất theo cách khác), chung kết 1 trận 10 đội.
- Bản đồ theo vòng: vòng 1 và vớt 16×16, 4 xe, 16 spot, 10–14 chuỗi; bán kết 24×24, 5 xe, 24 spot, 14–20 chuỗi; chung kết 32×32, 7 xe, 32 spot, 20–28 chuỗi. Chọn loại xe 60/90/120 giây, mỗi ngày 60 giây. Số ngày, số bước, kho, bình xăng và ngưỡng chỉ công bố khi trận bắt đầu.
- Profile V3 của BTC Việt Nam (24×24 với 5 xe, 32×32 với 7 xe, 90/120 giây chọn xe, 60 giây mỗi ngày) giống hệt bán kết và chung kết của Nhật.
- **Chung kết Nhật do tiêu chí 2 quyết định:** đội vô địch (Tokyo) có tổng loại theo ngày 159, hơn hạng 2 (Akashi) 3 đơn vị, dù Akashi nhiều hơn 1 phần udon (172 so với khoảng 171). Ở trận 10 đội, tiêu chí 2 không chạm trần, và số phần udon thấp (khoảng 170 cho 7 xe cả trận).
- Một trận bán kết hòa ở **mọi** tiêu chí, phải tung xúc xắc.

## Hệ quả cho chiến lược

1. Ở trận nhiều đội thật, thứ tự ưu tiên là tiêu chí 2 (loại theo ngày) trước số phần. Trên server luyện tập Việt Nam, đường không tắc vì mẫu số là 46–61 đội đăng ký mà không ai chơi cùng lúc, nên tiêu chí 1–2 chạm trần và số phần quyết định. Trận thật khác: mẫu số là số đội trong trận và cả 10 đội đều chạy.
2. Thời gian BTC cho (60 giây) chỉ ảnh hưởng tới tiêu chí 4, mà tiêu chí 4 chỉ được xét khi hòa cả 3 tiêu chí đầu. Thời gian tính tới bài hợp lệ **cuối cùng** của mỗi ngày.
