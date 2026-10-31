# Đề sinh có giống đề thật không? Hiệu chỉnh generator theo các bản đồ chính thức

- Ngày: 2026-10-31.
- Dữ liệu: **12 bản đồ chính thức khác nhau**:
  - 8 bản đồ luyện tập của trận #11 (Q02 trùng hệt Q01).
  - 4 bản đồ mới của Mock Contest #14 (`data/mock/`, bộ `mock`): Q02, Q05, Q11, Q18. Các đề mock Q01, Q03, Q04, Q06 trùng bản đồ luyện tập.
- Công cụ: [src/lab/realism.py](../../src/lab/realism.py), [scripts/check_instances.py](../../scripts/check_instances.py). Các hình nằm trong thư mục [2026-10-31_instance_realism/](2026-10-31_instance_realism/).
- Kết quả:
  - BTC có **ít nhất hai mức độ khó** (A và B) dùng chung một thuật toán sinh đề.
  - Generator v1 lệch đề thật ở 6 điểm.
  - Generator v3 tái tạo cả hai mức: thoả mọi ràng buộc cứng, và ở mức A không lệch thống kê nào sau hiệu chỉnh Bonferroni.

## Câu hỏi

Bộ `dev` và `holdout` chỉ có ích nếu solver giỏi trên chúng thì cũng giỏi trên đề thật. Vì vậy cần so từng đặc điểm của đề sinh với đề thật, và chỉ tin những đặc điểm đã được đo.

Spec công khai của server ([openapi.json](https://hexudon.hairbui76.id.vn/openapi.json)) cho biết đề thật được sinh bởi `map_gen.py` (`MapGenerator`) của BTC:
- Có kiểm tra tính liên thông.
- Có các mức độ khó, và mỗi mức dùng "một giá trị cố định".
- Endpoint sinh đề chỉ dành cho admin, nên đội không đọc được thông số trực tiếp và phải suy ra từ bản đồ.

## Phương pháp

Mỗi đặc điểm được so với một **mô hình ngẫu nhiên trên chính bản đồ đó**:
- **Địa hình:** xáo trộn các ô nhưng giữ nguyên số lượng mỗi loại.
- **Spot và xe:** chọn ngẫu nhiên cùng số ô đồng bằng, với cùng các ô bị loại trừ.

Mỗi bản đồ cho một giá trị z: z ≈ 0 nghĩa là không khác ngẫu nhiên, |z| lớn nghĩa là BTC cố ý cấu trúc. Sau đó so phân phối z giữa đề thật và đề sinh bằng Mann–Whitney, có hiệu chỉnh Bonferroni vì làm nhiều kiểm định cùng lúc. Kết quả được đánh dấu:
- `MISMATCH` khi p dưới ngưỡng Bonferroni;
- `WATCH` khi p < 0,05 nhưng vẫn trên ngưỡng đó.

Các ràng buộc cứng được kiểm tra trên từng bản đồ. Khi một mức có dưới 5 bản đồ thật, chỉ ràng buộc cứng được đánh giá.

## Hai mức độ khó

| | Mức A: luyện tập, mock Q01–Q06 (10 bản đồ) | Mức B: mock Q11, Q18 (2 bản đồ) |
|---|---|---|
| Kích thước | 32×32, 32×30, 30×30 | 25×25, 25×30 |
| Số ngày | 10 | 7 |
| Đường / núi / ao | **chính xác** `floor` 34% / 20% / 25% | **chính xác** `floor` 24% / 15% / 15% (đồng bằng khoảng 46%) |
| Spot / chuỗi | spot = chiều rộng; 15 hoặc 20 chuỗi | 20 spot; 16 chuỗi |
| Số xe | 4–6 | 4 |
| Nhiên liệu | 161–526 | 68, 233 |
| `daySteps` / `daySeconds` | 61–255 / 30 hoặc 45 | 59–206 / 45 |
| Ngưỡng tắc đường | 2–5 / 3–10 | 1–4 / 6–10 |

Số thứ tự đề trong Mock Contest đi tới 17 (Q18), nên BTC có thể có thêm những mức khác chưa thấy.

## Ràng buộc chung cho cả hai mức

| Đặc điểm | Đề thật | Bằng chứng |
|---|---|---|
| Số ô mỗi loại địa hình | Chính xác `floor(tỉ lệ × n)` | 12/12 bản đồ |
| Liên thông | Luôn liên thông; số ô vẫn chính xác nên BTC sinh lại tới khi liên thông, không lấp ao | Với địa hình xáo ngẫu nhiên ở mức A, chỉ khoảng 30–37% bản đồ liên thông |
| **Spot cạnh đường** | **Ràng buộc cứng**: 346/346 spot (12 bản đồ) có ≥ 1 ô đường kề | Với ô đồng bằng ngẫu nhiên ở mức A, 11,5% không có ô đường kề, nên xác suất tình cờ cả 244 spot mức A đều kề đường là khoảng 10⁻¹³ |
| **Khoảng cách giữa các xe lúc xuất phát** | **Ràng buộc cứng: ≥ 9 ô hex.** Khoảng cách nhỏ nhất ở mức A: 9, 9, 9, 9, 9, 11, 11, 15, 15, 15; mức B: 11, 11 | Trên 8 bản đồ luyện tập, mô hình "loại bỏ nếu < 9" hợp lý hơn đặt ngẫu nhiên khoảng e¹⁵ lần; ngưỡng 8 hay 10 khớp kém hơn hẳn |
| Khoảng cách giữa các spot, khoảng cách tới mép, chuỗi của spot | Ngẫu nhiên | z ≈ 0 |
| Số spot mỗi chuỗi | Mỗi chuỗi ≥ 1 spot, phần còn lại chia ngẫu nhiên đều | Quantile phương sai nằm rải đều |
| `daySteps` | Đều trên khoảng của mức | KS test trên mức A: p = 0,47 |
| Kho mỗi spot | Bằng số xe (riêng một bản đồ trộn 5 và 6) | — |
| Địa hình kết cụm | **Rất yếu**: tỉ lệ cặp ô kề cùng loại cao hơn ngẫu nhiên 0,005 (26,5% lên 27,0%) | Trên 12 bản đồ, z trung bình 0,57, t-test so với 0: p = 0,033 |

Về dòng cuối: có thể BTC xử lý tính liên thông bằng một cách hơi khác (ví dụ đổi chỗ vài ô). Hiệu ứng quá nhỏ để ảnh hưởng tới việc tìm đường, nên **không mô hình hoá**. Vì vậy `check_instances.py` đôi khi báo `WATCH` ở dòng này (ví dụ holdout mức A: p = 0,033). Đây là sai khác đã biết và đã chấp nhận.

## Generator v1 và v3

| Thống kê | Đề thật mức A | v1 (DEV_P, 12) | v3 (DEV_A, 36) |
|---|---|---|---|
| Số ô địa hình chính xác | 10/10 | 3/12 | 36/36 |
| Spot cạnh đường | 10/10 | 0/12 | 36/36 |
| Các xe cách nhau ≥ 9 | 10/10 | 3/12 | 36/36 |
| z: spot cạnh nhiều ô đường | 1,05 | 0,27 | 0,94 (p = 0,18) |
| z: các xe cách xa nhau | 1,62 | −0,28 | 1,59 (p = 0,80) |
| z: xe gần mép | −0,71 | 0,43 | −0,39 (p = 0,11) |
| Các thống kê còn lại | — | không lệch | không lệch |
| Mức B | — | không có | 12 đề dev, 6 đề holdout; thoả mọi ràng buộc cứng |

![So sánh z, mức A](2026-10-31_instance_realism/realism_zscores.png)
![Khoảng cách giữa các xe](2026-10-31_instance_realism/agent_spacing.png)
![Bản đồ thật và sinh, mức A](2026-10-31_instance_realism/maps_real_vs_generated.png)
![Bản đồ thật và sinh, mức B](2026-10-31_instance_realism/tier_b/maps_real_vs_generated.png)

## Yếu tố nào quyết định điểm

Chạy greedy (champion của E000) trên 12 bản đồ thật cùng DEV_A và DEV_B cho thấy điểm loại theo ngày tách thành hai cụm theo **quyết định chọn xe của solver**, chứ không theo độ khó bản đồ:
- **Có xe tiếp nhiên liệu** (greedy chỉ dùng khi `fuel < 250`): trung bình 0,92 trần.
- **Không có:** 0,40 trần. Các xe tuần tra cạn nhiên liệu sau 2–3 ngày, và những ngày còn lại gần như được 0 điểm.
- **Nghịch lý:** đề nhiều nhiên liệu nhất (mock Q02, 526) chỉ đạt 0,40, trong khi mock Q11 (233) đạt 0,99.
- **Mock Q18** (nhiên liệu 68) chỉ đạt 0,69 dù có xe tiếp nhiên liệu. Một xe tiếp nhiên liệu không đủ phục vụ ba xe tuần tra cạn bình rất nhanh.

![Yếu tố quyết định điểm](2026-10-31_instance_realism/score_drivers.png)

Hệ quả cho cách đánh giá:
1. **Phân tầng theo nhiên liệu trong từng mức.** Mức A chia 3 khoảng × số xe (4/5/6) × số chuỗi (15/20); mức B chia 2 khoảng. Nếu không phân tầng, kết luận sẽ bị chi phối bởi khoảng nhiên liệu nào chiếm đa số.
2. **Tiêu chí 1 và 2 sẽ bão hoà** với solver tốt. Thắng thua giữa các đội mạnh sẽ nằm ở **tiêu chí 3 (số phần)**, nơi greedy mới đạt khoảng 18% trần.
3. **Bộ `stress`** (trải hết phạm vi luật) không đối chiếu được với đề thật nào, nên chỉ dùng để kiểm tra độ bền.

## Giới hạn

- **Mức B mới có 2 bản đồ.** Kích thước, số xe, số chuỗi và khoảng nhiên liệu của mức B trong generator là phỏng đoán từ 2 mẫu; mới chỉ kiểm được các ràng buộc cứng.
- **Mức A có 10 bản đồ.** "Không lệch" nghĩa là chưa phát hiện được khác biệt, không có nghĩa là giống hệt.
- **Đề thi thật có thể có những mức chưa thấy.** Khi có thêm đề chính thức, chạy lại `check_instances.py --tier A|B`. Nếu xuất hiện tỉ lệ địa hình mới thì thêm một mức vào `TIERS`.
