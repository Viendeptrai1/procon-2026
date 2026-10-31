# Đề sinh có giống đề thật không? Hiệu chỉnh generator theo 8 bản đồ luyện tập

- Ngày: 2026-10-31. Dữ liệu: 8 bản đồ luyện tập khác nhau của trận #11 (Q02 trùng hệt Q01 nên bị bỏ).
- Công cụ: [src/lab/realism.py](../../src/lab/realism.py), [scripts/check_instances.py](../../scripts/check_instances.py). Các hình nằm trong thư mục [2026-10-31_instance_realism/](2026-10-31_instance_realism/).
- Kết quả: generator v1 lệch đề thật ở 6 điểm. Generator v2 thoả cả 6 ràng buộc cứng và không lệch ở thống kê nào.

## Câu hỏi

Bộ `dev` và `holdout` chỉ có ích nếu solver giỏi trên chúng thì cũng giỏi trên đề thật. Vì vậy cần so từng đặc điểm của đề sinh với đề thật, và chỉ tin những đặc điểm đã được đo.

Spec công khai của server ([openapi.json](https://hexudon.hairbui76.id.vn/openapi.json)) cho biết đề thật được sinh bởi `map_gen.py` (`MapGenerator`) của BTC:
- Có kiểm tra tính liên thông.
- Có các mức độ khó (difficulty tier), và mỗi mức dùng "một giá trị cố định".
- Endpoint `/api/game/generate` và `/api/game/difficulties` chỉ dành cho admin, nên đội không đọc được thông số trực tiếp và phải suy ra từ bản đồ.

## Phương pháp

Mỗi đặc điểm được so với một **mô hình ngẫu nhiên trên chính bản đồ đó**:
- **Địa hình:** xáo trộn các ô nhưng giữ nguyên số lượng mỗi loại.
- **Spot và xe:** chọn ngẫu nhiên cùng số ô đồng bằng, với cùng các ô bị loại trừ.

Mỗi bản đồ cho một giá trị z: z ≈ 0 nghĩa là không khác ngẫu nhiên, |z| lớn nghĩa là BTC cố ý cấu trúc. Sau đó so phân phối z giữa đề thật và đề sinh bằng Mann–Whitney, có hiệu chỉnh Bonferroni vì làm nhiều kiểm định cùng lúc. Các ràng buộc cứng thì kiểm tra trên từng bản đồ.

## Phát hiện về generator của BTC

| Đặc điểm | Đề thật | Bằng chứng |
|---|---|---|
| Số ô mỗi loại địa hình | **Chính xác** `floor(0,34n)` đường, `floor(0,20n)` núi, `floor(0,25n)` ao, còn lại đồng bằng | Cả 8 bản đồ |
| Địa hình kết cụm | **Không**: các ô được xáo độc lập | z trung bình 0,54, t-test so với 0: p = 0,085 |
| Liên thông | Luôn liên thông; BTC sinh lại cho tới khi liên thông, không sửa bằng cách lấp ao (số ô vẫn chính xác) | Với địa hình xáo ngẫu nhiên, chỉ khoảng 30–37% bản đồ liên thông |
| **Spot cạnh đường** | **Ràng buộc cứng**: 244/244 spot có ≥ 1 ô đường kề | Với ô đồng bằng ngẫu nhiên, 11,5% không có ô đường kề, nên xác suất tình cờ cả 244 spot đều kề đường là 0,885²⁴⁴ ≈ 10⁻¹³ |
| Khoảng cách giữa các spot, khoảng cách tới mép, chuỗi của spot | Ngẫu nhiên | z ≈ 0 |
| Số spot mỗi chuỗi | Mỗi chuỗi ≥ 1 spot, phần còn lại chia ngẫu nhiên đều | Quantile phương sai nằm rải đều (0,04–0,94) |
| **Khoảng cách giữa các xe lúc xuất phát** | **Ràng buộc cứng: ≥ 9 ô hex.** Khoảng cách nhỏ nhất ở 8 đề là 9, 9, 9, 9, 11, 11, 15, 15 | So với đặt ngẫu nhiên, mô hình "loại bỏ nếu < 9" hợp lý hơn khoảng e¹⁵ lần; ngưỡng 8 hay 10 đều khớp kém hơn hẳn |
| `daySteps` | Phân phối đều trên [61, 255] | KS test: p = 0,47 |
| Kho mỗi spot | Bằng số xe (riêng Q06 trộn 5 và 6) | — |

Hai ràng buộc in đậm thay đổi bài toán định tuyến:
- **Spot luôn cạnh đường**, nên luôn có lối đi nhanh tới spot.
- **Các xe xuất phát rải xa nhau**, nên mỗi xe khởi đầu ở một vùng riêng của bản đồ.

## Generator v1 sai ở đâu, v2 sửa thế nào

| Thống kê | Đề thật | v1 (DEV_P, 12) | v2 (DEV_O, 36) |
|---|---|---|---|
| Số ô địa hình chính xác | 8/8 | 3/12 | 36/36 |
| Spot cạnh đường | 8/8 | 0/12 | 36/36 |
| Các xe cách nhau ≥ 9 | 8/8 | 3/12 | 36/36 |
| z: spot cạnh nhiều ô đường | 1,01 | 0,27 (p = 0,039) | 1,14 (p = 0,85) |
| z: các xe cách xa nhau | 1,66 | −0,28 (p < 0,001) | 1,40 (p = 0,45) |
| z: xe gần mép | −0,83 | 0,43 (p = 0,010) | −0,35 (p = 0,16) |
| Các thống kê còn lại | — | không lệch | không lệch |

`check_instances.py --set holdout --prefix HO_O` (18 đề) báo WATCH ở "địa hình kết cụm" với p = 0,035, cao hơn ngưỡng Bonferroni 0,005. Gộp cả 54 đề sinh so với đề thật thì p = 0,166, và bản thân đề thật cũng không khác 0 (p = 0,085). Kết luận: đây là dương tính giả do làm nhiều kiểm định.

![So sánh z](2026-10-31_instance_realism/realism_zscores.png)
![Khoảng cách giữa các xe](2026-10-31_instance_realism/agent_spacing.png)
![Bản đồ thật và bản đồ sinh](2026-10-31_instance_realism/maps_real_vs_generated.png)

## Yếu tố nào quyết định điểm

Chạy greedy (champion của E000) trên đề thật và DEV_O cho thấy điểm loại theo ngày tách thành **hai cụm** theo quyết định chọn xe của solver, chứ không theo độ khó của bản đồ:
- **Có xe tiếp nhiên liệu:** đạt 0,94 trần (greedy chỉ dùng loại xe này khi `fuel < 250`).
- **Không có:** 0,37 trần. Các xe tuần tra cạn nhiên liệu sau 2–3 ngày, và những ngày còn lại gần như được 0 điểm. Ví dụ DEV_P04 cũ: được 15/15 loại trong 3 ngày đầu, rồi 0 trong 7 ngày còn lại.

![Yếu tố quyết định điểm](2026-10-31_instance_realism/score_drivers.png)

Hệ quả cho cách đánh giá:
1. **Phân tầng theo nhiên liệu.** Bộ dev phải có đủ các khoảng `fuelLimits`, nếu không kết luận sẽ bị chi phối bởi khoảng nào chiếm đa số. Bộ đề v2 được phân tầng đều theo nhiên liệu (3 khoảng) × số xe (4/5/6) × số chuỗi (15/20).
2. **Tiêu chí 1 và 2 sẽ bão hoà.** Với xe tiếp nhiên liệu, greedy đã đạt khoảng 94% trần loại theo ngày. Các đội mạnh sẽ cùng gần trần, nên thắng thua thật sự sẽ nằm ở **tiêu chí 3 (số phần)**, nơi greedy mới đạt khoảng 17% trần. Khi đọc `compare`, cột "Decided by" cho biết đang thắng ở tiêu chí nào.
3. **Bộ `stress`** (trải hết phạm vi luật) không đối chiếu được với đề thật nào, nên chỉ dùng để kiểm tra độ bền: hợp lệ và không sụp. Không dùng nó để quyết định thăng hạng. Bộ v1 có 8/12 đề `R` đạt trần 1,000 ngay với greedy, nên không phân biệt được solver nào.

## Giới hạn

- **Chỉ có 8 bản đồ thật.** "Không lệch" nghĩa là chưa phát hiện được khác biệt, không có nghĩa là giống hệt. Một khác biệt nhỏ vẫn có thể bị bỏ sót.
- **Tất cả đều là đề luyện tập** (30–32 ô, 10 ngày). Đề thi thật có thể thuộc mức độ khó khác. Khi có thêm đề chính thức (ví dụ Mock Contest #14), chạy lại `check_instances.py` để hiệu chỉnh.
- **Ngưỡng 9 giữa các xe** đo được trên bản đồ 30–32. Trên bản đồ nhỏ, có thể BTC dùng ngưỡng khác.
