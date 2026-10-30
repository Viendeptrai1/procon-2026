# Phân tích giải đấu `giai_dau_v1`

Ngày phân tích: 30/10/2026. Nguồn: các file trong thư mục này (`matches/*.json`, `team_days.csv`, `agent_days.csv`, `anneal.csv`, `traffic.csv`).

## Tóm tắt

1. **Luyện kim (`anneal`) + 1 xe tiếp nhiên liệu là chiến lược tốt nhất.** Hơn Dijkstra cùng số xe **+38 phần/trận**, thắng ở cả 8/8 đề, chênh lệch lớn gấp ~10 lần sai số. Đứng top 2 ở 7/8 đề.
2. **Thắng thua nằm ở tiêu chí 2 rồi tới số phần.** Mọi đội đều lấy đủ loại trong cả trận (tiêu chí 1 hoà tuyệt đối). Các đội có xe tiếp nhiên liệu gần như kịch trần tiêu chí 2, nên số phần quyết định thứ hạng. Nhưng **mất 1 loại trong 1 ngày là tụt 3–4 hạng**, dù hơn 40 phần.
3. **Phải có đúng 1 xe tiếp nhiên liệu.** 0 xe: hết xăng ~85% số ngày, mất ~70% điểm. 2 xe: mất một xe tuần tra nên −166 phần/trận.
4. **Số phần bị giới hạn bởi quãng đường, không phải bởi kho.** Xe tuần tra di chuyển ~97% thời gian, tốn ~9 step cho mỗi phần udon. Gần như không bao giờ tới điểm mà hết kho.
5. **Đường tắc ăn mất ~7% thời gian chạy** của xe tuần tra (~10 step/xe/ngày, tương đương ~1 phần/xe/ngày).
6. **Luyện kim mới chạy được ~1.400 vòng/ngày** (1,5 giây) và chỉ hơn tham lam ~4 phần/ngày. Hơn nửa số ngày vẫn đang tốt lên lúc hết giờ, nên cho thêm thời gian hoặc chấm nhanh hơn sẽ có lợi.
7. **Ưu tiên phát triển:** (a) giữ đủ loại mỗi ngày, nhất là ngày ngắn, bằng cách tính trước vị trí cuối ngày; (b) rút quãng đường cho mỗi phần (lộ trình tốt hơn, né tắc); (c) tăng tốc luyện kim. Chi tiết ở mục 12.

## 1. Thiết lập giải

| Mục | Giá trị |
| --- | --- |
| Đề | 8 đề khác nhau: Q01, Q03, Q04, Q06, Q07, Q08, Q09, Q10 (Q02 trùng Q01 nên bỏ) |
| Số đội mỗi trận | Bằng `players` của đề: 20 đội (Q01, Q03, Q04) hoặc 19 đội (Q06–Q10) |
| Số lượt | 1 lượt mỗi đề |
| Chiến lược | 11 chiến lược, xoay vòng cho đủ số đội; mỗi chiến lược xuất hiện 13–15 lần |
| Thời gian luyện kim | 1,5 giây/ngày (khi thi thật được 30–45 giây) |
| Luật giao thông | Đếm theo xe, chia cho `players`, cửa sổ 2 ngày |
| Kế hoạch sai | 0 ngày, ở mọi đội |

Các đội giống hệt nhau (ví dụ `dijkstra:k=1` và `dijkstra:k=1#2`) cho kết quả y hệt, vì Dijkstra và greedy_bfs không có yếu tố ngẫu nhiên. Riêng luyện kim, hai bản sao khác nhau ở seed nên cho kết quả hơi khác.

## 2. Đặc điểm 8 đề

| Đề | Bản đồ | Xe | Step/ngày | Xăng tối đa | Ngưỡng đông / tắc | Điểm / loại | Kho | Ô đường | Trần tiêu chí 2 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Q01 | 32×32 | 4 | 69–255 | 468 | 3 / 4 | 32 / 20 | 4 | 348 | 200 |
| Q03 | 30×32 | 5 | 72–227 | 161 | 2 / 4 | 32 / 20 | 5 | 326 | 200 |
| Q04 | 30×30 | 4 | 111–231 | 203 | 4 / 10 | 30 / 20 | 4 | 306 | 200 |
| Q06 | 30×30 | 6 | 62–198 | 208 | 5 / 7 | 30 / 15 | 5–6 | 306 | 150 |
| Q07 | 30×30 | 5 | 71–233 | 394 | 5 / 9 | 30 / 15 | 5 | 306 | 150 |
| Q08 | 30×30 | 5 | 61–237 | 453 | 2 / 4 | 30 / 15 | 5 | 306 | 150 |
| Q09 | 30×30 | 5 | 93–228 | 189 | 3 / 5 | 30 / 15 | 5 | 306 | 150 |
| Q10 | 30×30 | 5 | 61–228 | 335 | 2 / 3 | 30 / 15 | 5 | 306 | 150 |

Mọi đề đều 10 ngày. Số step mỗi ngày dao động mạnh, **ngày ngắn nhất chỉ 61–111 step**. Kho mỗi điểm bằng số xe của đội, nên kho gần như không bao giờ hết.

## 3. Bảng xếp hạng tổng

"Vị trí TB" = (hạng − 1) / (số đội − 1): 0% là luôn nhất, 100% là luôn bét. "Tiêu chí 2 / trần" là tỉ lệ so với mức tối đa (số loại × 10 ngày).

| Chiến lược | Số lần | Hạng TB | Vị trí TB | Nhất | Top 3 | Tiêu chí 2 / trần | Số phần TB |
| --- | --- | --- | --- | --- | --- | --- | --- |
| anneal:k=auto | 14 | 2,1 | 6% | 36% | 86% | 99,9% | 630 |
| anneal:k=1 | 14 | 2,7 | 9% | 21% | 71% | 99,9% | 628 |
| dijkstra:k=1,prio=types | 14 | 4,6 | 20% | 0% | 14% | 99,8% | 599 |
| greedy_bfs:k=1 | 14 | 7,4 | 35% | 0% | 0% | 97,0% | 409 |
| dijkstra:k=2,prio=types | 14 | 7,7 | 37% | 0% | 0% | 98,6% | 435 |
| dijkstra:k=1,prio=servings | 14 | 11,1 | 55% | 0% | 0% | 85,3% | **674** |
| greedy_bfs:k=auto | 15 | 11,9 | 59% | 0% | 0% | 69,6% | 265 |
| greedy_bfs:k=0 | 14 | 14,6 | 74% | 0% | 0% | 32,0% | 175 |
| anneal:k=0 | 13 | 16,0 | 82% | 0% | 0% | 29,0% | 176 |
| dijkstra:k=0,prio=types | 15 | 16,4 | 84% | 0% | 0% | 28,2% | 165 |
| dijkstra:k=0,prio=servings | 14 | 17,4 | 89% | 0% | 0% | 28,1% | 206 |

Mọi đội đều lấy đủ loại trong cả trận (tiêu chí 1), nên bảng này thực chất xếp theo tiêu chí 2 rồi số phần.

**`anneal:k=auto` và `anneal:k=1` là cùng một chiến lược.** Chế độ "auto" chạy thử cả trận với 0/1/2 xe tiếp nhiên liệu và **luôn chọn 1 xe**, ở cả 8 đề. Chênh lệch giữa hai dòng này (+3,9 phần) chỉ là nhiễu (mục 7).

`greedy_bfs:k=auto` dùng luật có sẵn của repo: 1 xe tiếp nhiên liệu nếu xăng tối đa < 250, ngược lại 0 xe. Vì vậy nó bằng `greedy_bfs:k=1` ở Q03, Q04, Q06, Q09 và bằng `greedy_bfs:k=0` ở các đề còn lại.

## 4. Kết quả từng đề

### Hạng tốt nhất của mỗi chiến lược

| Chiến lược | Q01 | Q03 | Q04 | Q06 | Q07 | Q08 | Q09 | Q10 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| anneal:k=auto | **1** | 2 | 2 | **1** | **1** | 2 | **1** | **1** |
| anneal:k=1 | 5 | **1** | **1** | 2 | 3 | **1** | 2 | 2 |
| dijkstra:k=1,prio=types | 2 | 5 | 5 | 4 | 4 | 5 | 5 | 4 |
| greedy_bfs:k=1 | 6 | 9 | 7 | 8 | 6 | 7 | 7 | 6 |
| dijkstra:k=2,prio=types | 8 | 7 | 6 | 6 | 8 | 8 | 6 | 8 |
| dijkstra:k=1,prio=servings | 10 | 12 | 11 | 12 | 10 | 10 | 11 | 10 |
| greedy_bfs:k=auto | 13 | 10 | 8 | 10 | 18 | 12 | 8 | 13 |
| greedy_bfs:k=0 | 12 | 16 | 17 | 13 | 16 | 13 | 14 | 12 |
| anneal:k=0 | 18 | 17 | 13 | 17 | 19 | 16 | 13 | 11 |
| dijkstra:k=0,prio=types | 19 | 14 | 15 | 15 | 14 | 15 | 17 | 18 |
| dijkstra:k=0,prio=servings | 16 | 19 | 19 | 18 | 12 | 18 | 19 | 16 |

### Số phần (trung bình các bản sao)

| Chiến lược | Q01 | Q03 | Q04 | Q06 | Q07 | Q08 | Q09 | Q10 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| dijkstra:k=1,prio=servings | 590 | 592 | 660 | 736 | 784 | 672 | 691 | 717 |
| anneal:k=auto | 544 | 584 | 589 | 674 | 777 | 607 | 648 | 653 |
| anneal:k=1 | 539 | 584 | 587 | 669 | 765 | 611 | 644 | 647 |
| dijkstra:k=1,prio=types | 499 | 548 | 557 | 622 | 755 | 578 | 607 | 606 |
| greedy_bfs:k=1 | 447 | 249 | 333 | 299 | 613 | 528 | 279 | 500 |
| dijkstra:k=2,prio=types | 324 | 411 | 346 | 489 | 553 | 423 | 451 | 447 |

Q07 cho nhiều phần nhất (xăng nhiều, ngưỡng tắc cao 5/9). Q03 có xăng thấp nhất (161) nhưng luyện kim vẫn đạt 584, vì đã có xe tiếp nhiên liệu.

## 5. Tiêu chí nào quyết định thắng thua

- **Tiêu chí 1 hoà ở mọi đội**, kể cả đội 0 xe tiếp nhiên liệu: 10 ngày là đủ để lấy hết mọi loại ít nhất một lần.
- **Tiêu chí 2 tách các đội có / không có xe tiếp nhiên liệu.** Đội có 1 xe đạt 97–100% trần; đội 0 xe chỉ đạt 28–32%.
- **Trong nhóm mạnh, tiêu chí 2 gần như hoà, số phần quyết định.** Luyện kim và Dijkstra types cùng đạt ~99,9%, nên luyện kim thắng nhờ hơn 38 phần.
- **Một loại bỏ lỡ vẫn đủ để mất hạng.** Ở Q01, `anneal:k=1` hơn `dijkstra:k=1` 40 phần nhưng thua 198 so với 199 ở tiêu chí 2, nên chỉ đứng hạng 5 (xem mục 11).
- **Ưu tiên số phần thì được phần nhưng mất hạng.** `dijkstra:k=1,prio=servings` có nhiều phần nhất (674, hơn bản `prio=types` 84 phần) nhưng mất ~26 điểm tiêu chí 2, nên tụt từ hạng ~4,6 xuống ~11.

**Hệ quả cho thiết kế:** hàm đánh giá phải giữ đúng thứ tự từ điển, **không bao giờ đổi một loại lấy thêm phần**.

## 6. So sánh theo cặp (cùng đề, cùng trận)

Hiệu số = chiến lược A − chiến lược B, tính trên trung bình mỗi đề. SE = sai số chuẩn của trung bình qua 8 đề.

| A | B | Hiệu số phần/trận | SE | Số đề A hơn | Hiệu tiêu chí 2 | Kết luận |
| --- | --- | --- | --- | --- | --- | --- |
| anneal:k=auto | dijkstra:k=1,types | **+38,1** | 3,6 | 8/8 | +0,1 | Luyện kim hơn thật |
| anneal:k=1 | dijkstra:k=1,types | **+34,2** | 3,9 | 8/8 | 0 | Luyện kim hơn thật |
| anneal:k=auto | anneal:k=1 | +3,9 | 1,6 | 7/8 | +0,1 | Cùng chiến lược, là nhiễu |
| dijkstra:k=1,types | greedy_bfs:k=1 | **+190,5** | 41,8 | 8/8 | +6,6 | Dijkstra hơn hẳn greedy_bfs của repo |
| dijkstra:k=1,servings | dijkstra:k=1,types | +83,8 | 11,0 | 8/8 | **−25,6** | Thêm phần nhưng mất loại, thua |
| dijkstra:k=1,types | dijkstra:k=2,types | **+166,0** | 10,0 | 8/8 | +2,0 | 1 xe tiếp NL tốt hơn 2 xe |

Hiệu số từng đề, luyện kim (auto) so với Dijkstra types: Q01 +46, Q03 +37, Q04 +32, Q06 +52, Q07 +22, Q08 +29, Q09 +41, Q10 +47.

## 7. Mức nhiễu

- Hai bản sao luyện kim trong cùng một trận (chỉ khác seed) chênh nhau **0–16 phần**, trung bình ~7 phần.
- `anneal:k=auto` và `anneal:k=1` là cùng chiến lược nhưng chênh +3,9 phần.

**Quy tắc đọc kết quả:** với 1 lượt, chênh lệch dưới ~10 phần/trận coi như chưa phân biệt được. Muốn đo cải tiến nhỏ (vài phần), cần chạy nhiều lượt (đổi seed) rồi so theo cặp.

## 8. Phân tích theo yếu tố

### Số xe tiếp nhiên liệu

| Số xe tiếp NL | Ảnh hưởng chính |
| --- | --- |
| 0 | Hết xăng ở 81–86% số ngày; xe tuần tra đứng yên cuối ngày 74–80% thời gian; mỗi ngày bỏ lỡ ~12 loại tới kịp được; chỉ đạt 11–14% mức trần số phần |
| 1 | Hết xăng 0–3% số ngày (riêng greedy_bfs là 34%); xe tuần tra di chuyển 94–97% thời gian |
| 2 | Không hết xăng, nhưng mất 1 xe tuần tra: −166 phần/trận so với 1 xe |

Xe tiếp nhiên liệu vẫn **rảnh 61–72% thời gian** ở các đội mạnh, và trung bình chỉ đổ xăng ~5–7 lần/ngày. Một xe là đủ; xe thứ hai lãng phí.

### Ưu tiên khi chọn điểm (`prio`)

- `types` (loại mới trước): giữ tiêu chí 2 gần trần.
- `servings` (điểm gần nhất trước): tốn ít step hơn cho mỗi phần (8,1 so với 9,2) nhưng bỏ lỡ ~2,6 loại/ngày.

Cách tốt nhất là gộp cả hai: **giữ đủ loại trước, rồi trong phần thời gian còn lại đi theo kiểu gần nhất**. Luyện kim đang làm gần như vậy nhờ hàm điểm từ điển.

### Thuật toán (cùng 1 xe tiếp NL)

| Thuật toán | Phần/xe tuần tra/ngày | Step di chuyển cho mỗi phần | % thời gian di chuyển | % đứng cuối ngày |
| --- | --- | --- | --- | --- |
| anneal | 16,0–16,7 | 8,9 | 97% | 2,5% |
| dijkstra types | 15,2 | 9,2 | 94% | 4,9% |
| greedy_bfs | 10,6 | 11,0 | 79% | 20,5% |

greedy_bfs kém vì tìm đường theo số ô (BFS) chứ không theo thời gian thật, và xe tiếp nhiên liệu của nó không đến kịp: 34% số ngày có xe hết xăng.

## 9. Điểm bị mất ở đâu

Trung bình mỗi đội-ngày, chỉ các chiến lược có 1 xe tiếp nhiên liệu:

| Chiến lược | Phần/ngày | % di chuyển | % mất vì tắc | % chờ giữa ngày | % đứng cuối ngày | Ngày có xe hết xăng | Lần đổ xăng/ngày | Xe tiếp NL rảnh |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| anneal:k=auto | 63,0 | 97,2% | 6,4% | 0,4% | 2,5% | 1,4% | 7,0 | 67% |
| anneal:k=1 | 62,8 | 96,9% | 6,9% | 0,3% | 2,7% | 2,1% | 7,5 | 67% |
| dijkstra:k=1,types | 59,9 | 94,4% | 7,0% | 0,8% | 4,9% | 2,9% | 4,6 | 62% |
| dijkstra:k=1,servings | 67,4 | 95,2% | 7,5% | 0,3% | 4,6% | 0% | 6,7 | 71% |
| greedy_bfs:k=1 | 40,9 | 79,5% | 9,4% | 0% | 20,5% | 34,3% | 2,6 | 76% |

Ý nghĩa:
- **Thời gian chết gần như bằng 0** ở luyện kim (chờ + đứng cuối ≈ 3%). Không còn nhiều để lấy từ việc "chạy nhiều hơn".
- **Muốn thêm phần, phải giảm số step cho mỗi phần.** Hiện ~8,9 step/phần. Mỗi lần đi từ điểm này sang điểm kia mất ~9 step, tức khoảng 4–5 ô đồng bằng.
- **Tắc đường ăn ~10 step/xe/ngày**, tương đương ~1 phần/xe/ngày, hay ~40–50 phần/trận với 4–5 xe tuần tra. Đây là phần lớn nhất có thể lấy lại bằng một thay đổi.
- **Kho không phải giới hạn.** Số lần tới điểm mà không lấy được chỉ 0,2–0,3 lần/xe/ngày. Cột "mức trần số phần" trong `team_days.csv` (mọi xe ghé mọi điểm mỗi ngày) là trần lý thuyết, không đạt được; đừng dùng nó để đo mức "còn thiếu".

## 10. Diễn biến theo ngày và giao thông

Số ô đường đông / tắc, trung bình 8 đề (mỗi đề có 306–348 ô đường):

| Ngày | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Đông | 0 | 11,8 | 27,9 | 18,4 | 14,0 | 11,4 | 6,1 | 8,9 | 10,2 | 12,4 |
| Tắc | 0 | 7,2 | 21,4 | 20,8 | 25,8 | 23,4 | 19,0 | 20,2 | 20,0 | 21,2 |

- Ngày 1 thông thoáng hoàn toàn. Từ ngày 3 trở đi luôn có ~20–26 ô tắc (~7% số ô đường).
- Tắc nặng nhất ở Q10 (ngưỡng 2/3, trung bình 26,7 ô tắc/ngày) và Q03 (23,8). Nhẹ nhất ở Q07 và Q04 (ngưỡng cao).
- Số phần mỗi ngày phụ thuộc chủ yếu vào độ dài ngày. Với luyện kim, số phần mỗi xe tuần tra mỗi ngày tương quan **0,92** với số step của ngày, và chỉ **−0,28** với % step mất vì tắc. Ngày 5 thấp nhất vì trung bình ngắn nhất (117 step); ngày 9 cao nhất vì dài nhất (182 step).

Số phần mỗi ngày (trung bình 8 đề) của luyện kim so với Dijkstra types:

| Ngày | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| anneal:k=auto | 71,0 | 59,5 | 60,1 | 70,1 | 48,7 | 57,9 | 65,2 | 64,9 | 72,6 | 60,4 |
| dijkstra:k=1,types | 72,8 | 53,6 | 51,6 | 69,7 | 46,1 | 50,1 | 65,1 | 59,1 | 71,4 | 58,9 |

Ngày 1 Dijkstra còn nhỉnh hơn. Luyện kim hơn rõ nhất ở ngày 2, 3 và 6, là những ngày đường bắt đầu tắc và ngày ngắn.

## 11. Trường hợp đáng chú ý: Q01 ngày 6

Q01 ngày 6 chỉ có **69 step** (ngày ngắn nhất của đề, trong khi ngày 7 có 219 step).

| Đội | Loại lấy ngày 6 | Loại bỏ lỡ dù tới kịp |
| --- | --- | --- |
| anneal:k=auto | 18 / 20 | #8, #18 |
| anneal:k=auto#2 | 19 / 20 | #18 |
| anneal:k=1 | 18 / 20 | #6, #18 |
| dijkstra:k=1,types | 19 / 20 | #8 |

Đây là ngày duy nhất luyện kim thua tiêu chí 2, và nó đủ khiến `anneal:k=1` tụt xuống hạng 5 ở Q01. Ngoài ra chỉ có Dijkstra bỏ lỡ 1 loại ở Q10 ngày 3.

**Nguyên nhân:** cả hai thuật toán đều chỉ tối ưu từng ngày. Vị trí cuối ngày 5 không được chọn để chuẩn bị cho ngày 6 (rất ngắn). Mà `daySteps` của cả 10 ngày đã biết ngay từ đầu trận, nên **hoàn toàn có thể lên kế hoạch trước**: cuối ngày trước một ngày ngắn, các xe phải dàn ra đứng gần các loại khác nhau.

## 12. Bên trong luyện kim

| Chỉ số | anneal:k=1 / auto | anneal:k=0 |
| --- | --- | --- |
| Số vòng mỗi ngày (1,5 giây) | ~1.400 | ~15.900 (xe hết xăng nên giải mã rất nhanh) |
| Hơn tham lam ban đầu | +4,0 phần/ngày (~+40/trận) | +1,2 phần/ngày |
| Ngày không cải thiện được | 26–27% | 82% |
| Ngày tìm ra lời giải tốt nhất trong 20% thời gian cuối | 54–59% | 14% |

- **Luyện kim còn đói thời gian:** hơn nửa số ngày vẫn đang tốt lên khi hết giờ. Khi thi có 20–30 lần thời gian, nên kỳ vọng tốt hơn, nhưng phải đo (mục 13).
- **Mỗi vòng tốn ~1 ms** (giải mã lộ trình + mô phỏng cả ngày). Đây là chỗ cần tăng tốc: chỉ mô phỏng lại xe bị đổi.
- **Luyện kim không cứu được đội thiếu xăng** (`anneal:k=0`): khi xe hết xăng, đổi thứ tự điểm không giúp gì. Cần nhìn sang ngày sau để dành xăng, hoặc có xe tiếp nhiên liệu.

Hiệu quả từng phép biến đổi (gộp mọi ngày của `anneal:k=1` và `auto`):

| Phép biến đổi | Số lần thử | Tỉ lệ chấp nhận | Lần làm tốt nhất mới / 1.000 lần thử | Tổng lần làm tốt nhất mới |
| --- | --- | --- | --- | --- |
| Đảo đoạn | 66.612 | 26% | **9,3** | 622 |
| Bỏ điểm | 66.577 | 43% | **9,2** | 610 |
| Chuyển sang xe khác | 66.083 | 30% | 6,2 | 412 |
| Đổi chỗ 2 điểm | 66.274 | 23% | 4,3 | 284 |
| Thay bằng điểm cùng loại | 66.442 | 55% | 4,1 | 272 |
| Chèn điểm | 66.547 | 60% | 4,0 | 268 |

Đảo đoạn và bỏ điểm hiệu quả gấp đôi các phép khác, nghĩa là lời giải tham lam ban đầu thường đi vòng và ghé thừa điểm. Nên tăng tỉ lệ chọn hai phép này, hoặc dùng ALNS tự điều chỉnh tỉ lệ.

## 13. Kết luận: nên tập trung phát triển gì

**Chọn luyện kim + 1 xe tiếp nhiên liệu làm nền.** Bỏ greedy_bfs. Giữ Dijkstra types làm mốc so sánh.

Các cải tiến, xếp theo lợi ích ước tính:

| # | Cải tiến | Vì sao | Lợi ích ước tính |
| --- | --- | --- | --- |
| 1 | **Nhìn trước ngày sau**: chọn vị trí cuối ngày theo `daySteps` của ngày mai (nhất là trước ngày ngắn); cộng vào điểm của ngày một khoản thưởng cho vị trí tốt | Q01 ngày 6 cho thấy mất 1 loại = mất 3–4 hạng | Giữ tiêu chí 2 ở 100%; quan trọng nhất cho thứ hạng |
| 2 | **Né đường tắc**: dự báo tắc ngày mai từ lưu lượng của chính mình + vị trí đối thủ (`others`); không đi qua ô sắp tắc trên đường lặp lại nhiều ngày | Tắc ăn ~10 step/xe/ngày | Tới ~40–50 phần/trận |
| 3 | **Lộ trình ngắn hơn**: tăng tỉ lệ đảo đoạn / bỏ điểm, thêm 2-opt và or-opt, khởi tạo bằng lời giải ưu tiên gần nhất nhưng vẫn giữ đủ loại | ~8,9 step/phần; bản `prio=servings` cho thấy có thể xuống ~8,1 | ~+5–10% số phần (~30–60 phần/trận) |
| 4 | **Tăng tốc luyện kim**: chỉ mô phỏng lại xe bị đổi; cache đường đi; chạy nhiều seed song song | 54–59% số ngày còn đang tốt lên lúc hết giờ | Chưa biết: cần đo |
| 5 | **Xe tiếp nhiên liệu chủ động**: đi theo hoặc hẹn trước với xe sắp hết xăng; đứng ở nơi nhiều đội đi qua khi rảnh | Xe tiếp NL rảnh 67%; xe tuần tra vẫn phải đi tìm xe tiếp NL | Nhỏ; ưu tiên thấp |

## 14. Giới hạn của dữ liệu này

- **Chỉ 1 lượt mỗi đề.** Chênh lệch < ~10 phần chưa có ý nghĩa (mục 7).
- **Luyện kim chỉ được 1,5 giây/ngày**, trong khi thi thật là 30–45 giây. Thứ hạng giữa luyện kim và Dijkstra có thể còn giãn ra.
- **Chỉ 8 đề.** Dễ chỉnh thuật toán "vừa khít" 8 đề này. Cần bộ sinh đề theo cùng phân bố để kiểm tra trên nhiều đề hơn.
- **Đối thủ là các thuật toán của mình.** Mức tắc khi thi thật có thể khác. Nên thử thêm các kiểu "đám đông" khác.
- **Luật đếm giao thông theo xe chưa kiểm chứng trên server BTC.** Có thể chạy lại với `--count per_cell` để xem thứ hạng có đổi không.

## Phụ lục: tái tạo

```bash
# Chạy lại giải này (kết quả luyện kim sẽ hơi khác do yếu tố ngẫu nhiên)
python scripts/run_arena.py tournament --cap 1.5 --jobs 2 --out giai_dau_v1

# Xem lại từng trận trên giao diện web
python scripts/web_server.py 8000    # chọn Chế độ -> "Xem lại trận đấu trường"
```

Đề xuất cho lần đo tiếp theo (`giai_dau_v2`): 3 lượt mỗi đề, và đo riêng luyện kim ở 1,5 / 5 / 15 / 30 giây mỗi ngày.
