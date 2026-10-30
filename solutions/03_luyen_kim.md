# 03 — `anneal`: Dijkstra tham lam + luyện kim

**Code:** `AnnealTeam` trong `src/arena/teams/anneal.py`. Dùng chung bộ giải mã `execute_routes` và hàm chọn điểm `make_greedy_chooser` với Dijkstra (`src/arena/teams/routing.py`).

**Ý tưởng:** mỗi ngày, lấy lời giải của Dijkstra tham lam làm điểm xuất phát. Sau đó **thử sửa lộ trình của các xe tuần tra hàng nghìn lần**, chấm từng phương án bằng simulator thật, và giữ phương án tốt nhất. Đây là cách các đội mạnh bên Nhật làm (luyện kim + simulator).

Tham số chiến lược: `anneal:k=<auto|0|1|2>,prio=<types|servings>`.

## 1. Chọn loại xe (trước trận)

Với `k=auto`:

```text
với k = 0, 1, 2 (không quá số xe - 1):
    loại xe = k xe ở giữa nhất làm xe tiếp nhiên liệu
    CHẠY THỬ CẢ TRẬN 10 ngày bằng Dijkstra tham lam, giả định đường luôn thông thoáng
    điểm = (số loại cả trận, tổng loại theo ngày, số phần)
chọn k có điểm cao nhất (so theo thứ tự trên; hoà thì giữ k nhỏ hơn)
```

Trong `giai_dau_v1`, chế độ auto **luôn chọn k = 1** ở cả 8 đề. Nên `anneal:k=auto` và `anneal:k=1` thực chất là cùng một chiến lược.

## 2. Lộ trình là đối tượng được tối ưu

Luyện kim **không sửa từng lệnh đi** (mỗi xe có hàng trăm lệnh mỗi ngày). Nó sửa một thứ gọn hơn nhiều: **danh sách điểm udon mỗi xe tuần tra sẽ ghé, theo thứ tự**. Ví dụ:

```text
routes = [
  [ô 612, ô 85, ô 301, ...],   # xe 0
  [ô 44, ô 790, ...],          # xe 1
  ...
  [],                          # xe 4 (tiếp nhiên liệu): không có lộ trình riêng
]
```

Mỗi phương án được biến thành chuỗi lệnh bằng **bộ giải mã** `execute_routes` (`00_nen_tang_chung.md` mục 5):
- Xe tuần tra đi lần lượt các điểm trong danh sách, theo đường Dijkstra.
- Điểm nào không còn đáng đi (đã ghé, hết kho, không tới kịp) thì bỏ qua.
- Hết danh sách mà còn thời gian thì chọn tiếp bằng hàm chọn điểm tham lam như Dijkstra.
- Hết xăng thì gọi xe tiếp nhiên liệu; cuối ngày xe tiếp nhiên liệu tới cạnh xe ít xăng.

**Xe tiếp nhiên liệu không bị luyện kim sửa trực tiếp.** Chuỗi lệnh của nó luôn được suy ra từ lộ trình các xe tuần tra: khi nào xe nào gọi, cuối ngày xe nào cần. Luyện kim chỉ ảnh hưởng gián tiếp: đổi lộ trình xe tuần tra thì thời điểm và vị trí gọi xe tiếp nhiên liệu cũng đổi theo.

## 3. Chấm điểm một phương án

```text
kế hoạch = giải mã(routes)
kết quả  = simulate_day(kế hoạch)     # cùng luật với đấu trường và server
điểm = 10.000.000 × số loại cả trận sau hôm nay
     +    100.000 × số loại hôm nay
     +        100 × số phần hôm nay
     +       0,01 × tổng xăng còn lại của các xe tuần tra
kế hoạch sai -> điểm = âm vô cùng
```

Các trọng số chênh nhau rất xa, nên việc so sánh đúng theo thứ tự tiêu chí của BTC: thêm 1 loại luôn hơn thêm bao nhiêu phần cũng được. Phần xăng còn lại rất nhỏ (1.000 xăng = 0,1 phần), chỉ dùng để phân xử khi mọi thứ khác hoà.

## 4. Các phép biến đổi lộ trình

Mỗi vòng chọn ngẫu nhiên một phép (mỗi phép xác suất 1/6) trên lộ trình hiện tại:

| Phép | Làm gì | Ví dụ |
| --- | --- | --- |
| Chèn | Thêm 1 điểm bất kỳ vào vị trí bất kỳ trong lộ trình 1 xe | xe 2: [A, B] → [A, X, B] |
| Bỏ | Bỏ 1 điểm khỏi lộ trình 1 xe | xe 0: [A, B, C] → [A, C] |
| Chuyển xe | Lấy 1 điểm của xe này đưa sang xe khác | xe 0 [A, B], xe 1 [C] → xe 0 [A], xe 1 [C, B] |
| Đổi chỗ | Đổi 2 điểm cho nhau (cùng xe hoặc khác xe) | xe 0 [A, B], xe 1 [C] → xe 0 [C, B], xe 1 [A] |
| Đảo đoạn | Đảo ngược một đoạn trong lộ trình 1 xe | [A, B, C, D] → [A, C, B, D] |
| Cùng loại | Thay 1 điểm bằng một điểm khác cùng loại udon | loại 7 ở ô 85 → loại 7 ở ô 640 |

Sau khi giải mã, lộ trình được thay bằng **danh sách điểm xe thực sự đã đi** (kể cả phần do hàm chọn điểm thêm vào). Nhờ vậy lộ trình luôn phản ánh đúng thực tế.

## 5. Vòng luyện kim

```text
thời gian được dùng = 85% thời gian được cho trong ngày
lộ_trình_hiện_tại = lộ trình của Dijkstra tham lam;  tốt_nhất = nó
lặp tới khi hết giờ:
    nhiệt độ T = 300 × (3/300)^(tỉ lệ thời gian đã dùng)      # giảm dần từ 300 xuống 3
    thử = biến đổi ngẫu nhiên(lộ_trình_hiện_tại)
    chênh = điểm(thử) - điểm(hiện tại)
    nếu chênh ≥ 0, hoặc ngẫu nhiên < e^(chênh / T): nhận phương án thử
    nếu điểm(thử) > điểm(tốt nhất): tốt nhất = thử
nộp kế hoạch của phương án tốt nhất
```

T = 300 nghĩa là lúc đầu chấp nhận khá thoải mái phương án kém hơn ~3 phần. Về cuối (T = 3), gần như chỉ nhận phương án không kém đi. Thêm hoặc mất 1 loại tương đương 100.000 điểm, nên phương án làm mất loại gần như không bao giờ được nhận.

## 6. Ví dụ thật: Q03, `anneal:k=1`

Xe 4 làm xe tiếp nhiên liệu. Đội xếp hạng 4/20 (hạng 1 ở bản sao kia), **580 phần** (Dijkstra cùng trận được 548).

**Ngày 1** (117 step): 20/20 loại, **54 phần** (Dijkstra được 50). Luyện kim chạy 1.250 vòng, hơn lời giải tham lam ban đầu 4 phần.

| Xe | Ô đầu → cuối | Xăng đầu → cuối | Phần | Loại theo thứ tự lấy |
| --- | --- | --- | --- | --- |
| 0 tuần tra | 480 → 184 | 161 → 37 | 15 | 1, 11, 7, 14, 10, 2, 6, 18, 12, 15, 15, 0, 5, 2, 3 |
| 1 tuần tra | 170 → 547 | 161 → 161 | 14 | 18, 12, 15, 15, 5, 0, 3, 2, 2, 6, 13, 18, 6, 1 |
| 2 tuần tra | 53 → 648 | 161 → 146 | 13 | 5, 15, 0, 3, 6, 13, 18, 6, 1, 17, 8, 11, 7 |
| 3 tuần tra | 191 → 418 | 161 → 43 | 12 | 15, 0, 3, 19, 16, 10, 0, 13, 9, 15, 4, 17 |
| 4 tiếp NL | 340 → 547 | — | 0 | Chạy 28 step, đổ xăng 3 lần |

So với Dijkstra cùng ngày, cách chia việc khác hẳn. Dijkstra cho xe 0 lấy loại 8 đầu tiên; luyện kim bỏ điểm đó khỏi lộ trình xe 0, và loại 8 được xe 2 lấy ở cuối lộ trình. Xe 0 lấy 15 phần thay vì 14, cả đội 54 phần thay vì 50. Đây là kiểu sắp xếp lại giữa các xe ("bỏ điểm", "chuyển xe") mà tham lam từng bước không tự làm được.

**Ngày 3** (181 step): 20/20 loại, 64 phần (Dijkstra được 67). Mỗi đội bắt đầu ngày 3 ở vị trí và mức xăng khác nhau, nên không thể so từng ngày. Tổng cả trận luyện kim vẫn hơn 32 phần.

Số vòng và số phần tăng thêm so với tham lam trong 4 ngày đầu của Q03: ngày 1 = 1.250 vòng / +4; ngày 2 = 1.138 / +0; ngày 3 = 728 / +1; ngày 4 = 840 / +8.

## 7. Số liệu trong `giai_dau_v1` (1,5 giây/ngày)

| Chỉ số | Giá trị |
| --- | --- |
| Hạng trung bình | 2,1 (auto) / 2,7 (k=1) |
| Số phần / trận | ~630 |
| Hơn Dijkstra cùng số xe | +38 ± 3,6 phần/trận, hơn ở 8/8 đề |
| Số vòng mỗi ngày | ~1.400 (~0,9 ms mỗi vòng) |
| Hơn lời giải tham lam ban đầu | +4 phần/ngày; 26% số ngày không cải thiện được |
| Ngày vẫn đang tốt lên ở 20% thời gian cuối | 54–59% |

Hiệu quả các phép (số lần tạo ra kỷ lục mới trên 1.000 lần thử): **đảo đoạn 9,3, bỏ điểm 9,2**, chuyển xe 6,2, đổi chỗ 4,3, cùng loại 4,1, chèn 4,0.

## 8. Điểm yếu và hướng cải tiến

| Điểm yếu | Ảnh hưởng | Hướng sửa |
| --- | --- | --- |
| Chỉ tối ưu từng ngày | Q01 ngày 6 (69 step) bỏ lỡ 1–2 loại, nên tụt từ hạng 1 xuống hạng 4–5 | Cộng vào điểm một khoản thưởng cho vị trí cuối ngày phù hợp với ngày mai (biết trước `daySteps`) |
| Không tính tắc đường ngày sau | ~10 step/xe/ngày mất vì tắc | Phạt đường đi qua ô sẽ tắc ngày mai |
| Mỗi vòng giải mã + mô phỏng cả đội | Chỉ ~1.400 vòng/1,5 giây | Chỉ mô phỏng lại xe bị đổi; chạy nhiều seed song song |
| Chọn phép đều nhau | Đảo đoạn / bỏ điểm hiệu quả gấp đôi các phép khác | Tăng tỉ lệ 2 phép này, hoặc ALNS tự điều chỉnh |
| Xe tiếp nhiên liệu chỉ phản ứng | Rảnh ~67% thời gian | Thêm phép biến đổi cho xe tiếp nhiên liệu (điểm hẹn trước) |
| Chọn loại xe giả định đường luôn thông thoáng | Có thể chọn sai số xe tiếp NL khi đường tắc nhiều | Chạy thử thêm kịch bản "từ ngày 2 đường đông" |

Thứ tự nên làm: xem `results/giai_dau_v1/PHAN_TICH.md` mục 13.
