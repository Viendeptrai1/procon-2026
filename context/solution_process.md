# Quy trình phát triển solution

Áp dụng cho mọi thay đổi có thể làm đổi điểm: solver mới, heuristic mới, tham số mới, cách chọn loại xe.
Lập ngày 30/10/2026. Công cụ: `run_lab.py bench` / `compare`, bộ đề ở `data/instances/`, hồ sơ ở [`experiments/`](../experiments/README.md).

## Nguyên tắc

1. **Tái lập được.** Mỗi kết quả phải ghi git sha (và cờ `+dirty` nếu code chưa commit), fingerprint của bộ đề, tham số và seed. `bench --out` tự ghi các thông tin này. Chỉ kết quả chạy trên commit sạch mới được dùng để quyết định.
2. **Bác bỏ được.** Trước khi chạy, viết vào `PROTOCOL.md`:
   - giả thuyết;
   - cơ chế: vì sao thay đổi này tăng điểm, ở tiêu chí nào, trên loại đề nào;
   - dự đoán;
   - tiêu chí chấp nhận và tiêu chí bác bỏ.
   
   Kết quả sai với dự đoán thì ghi nhận, không vá cho đẹp.
3. **Đo theo đúng luật xếp hạng.** Hai solver được so cặp trên từng đề, theo đúng thứ tự xếp hạng của BTC: hợp lệ → số loại → loại theo ngày → số phần. Không gộp thành một điểm tổng tự chế. Báo cáo luôn ghi tiêu chí nào quyết định từng cặp.
4. **Một ý tưởng mỗi lần.** Mỗi experiment chỉ khác champion ở một ý. Gộp nhiều ý thì không biết ý nào có tác dụng.
5. **Không học thuộc đề.** Chỉ có 8 đề luyện tập khác nhau (Q02 trùng Q01), và chúng gần như cùng một kiểu, trong khi đề thật có thể rất khác. Vì vậy:
   - Phát triển trên `dev`.
   - Chỉ mở `holdout` để xác nhận trước khi thăng hạng. Mỗi lần mở đều được ghi vào [HOLDOUT_LOG.md](../experiments/HOLDOUT_LOG.md).
6. **Hợp lệ là tuyệt đối.** Một ngày không hợp lệ là mất điểm cả ngày đó. Ứng viên phải hợp lệ 100% trên mọi đề và mọi seed.
7. **Thời gian là ràng buộc.** Thời gian giải một ngày tối đa ≤ 50% `daySeconds`, phần còn lại để dành cho mạng và độ trễ.
   - Solver tìm kiếm phải nhận tham số `time_limit`.
   - Trên dev được phép chạy với ngân sách rút gọn, nhưng lần chạy để thăng hạng phải dùng ngân sách thật.
8. **Hiểu tại sao.** Sau khi có số liệu, mở ít nhất một đề thắng và một đề thua trên visualizer (`web_server.py`) để giải thích cơ chế. Một con số mà không có lời giải thích thì không tính là kết luận.
9. **Ghi cả thất bại.** Mọi experiment đều có một dòng trong [nhật ký](../experiments/README.md), kể cả khi bị bác bỏ. Ý tưởng đã bác bỏ nằm trong danh sách REJECTED, để không ai thử lại mà không có lý do mới.
10. **Simulator phải khớp server.** Nếu điểm online lệch điểm offline, dừng mọi tối ưu và mở một câu hỏi trong [OPEN_QUESTIONS.md](OPEN_QUESTIONS.md).

## Chống overfit

Có bốn cách một solver tốt offline lại thua khi thi thật. Mỗi cách có biện pháp riêng:

| Rủi ro | Biện pháp |
|---|---|
| **Khớp quá mức với bộ dev** do thử nhiều lần trên cùng một tập | Mở holdout đúng một lần mỗi lần thăng hạng, có log; lưới tham số khoá trước; chọn vùng ổn định. Mỗi REPORT ghi **khoảng cách tổng quát hoá**: điểm của ứng viên trên dev, holdout, đề mới tinh (`fresh`) và đề chính thức (practice + mock), theo từng mức. Khoảng cách lớn là cờ đỏ, kể cả khi đã qua cổng |
| **Đề thi khác đề đã biết** (mức độ khó chưa thấy; Mock Contest có số thứ tự tới Q18 nhưng mới thấy 2 mức) | **Ra quyết định từ dữ liệu bản đồ**, không dùng hằng số chỉ đúng với một mức (như ngưỡng `fuel < 250` cũ). Hằng số nào cũng phải có lý do ghi trong PROTOCOL và được kiểm tra trên bộ stress. Thua trên stress phải được giải thích trong REPORT. Khi có đề chính thức mới, chạy lại `check_instances.py` và hiệu chỉnh generator |
| **Simulator khác trận thật** (tắc đường do nhiều đội, độ trễ mạng) | Kiểm tra độ bền dưới nhiễu: tắc đường từ bên ngoài, ngân sách thời gian rút gọn (E007). Mọi lần thăng hạng đều kiểm tra trên server: điểm online phải bằng offline. Tham gia Mock Contest khi có lịch để có dữ liệu ngoài mẫu thật |
| **Holdout cũ dần** sau nhiều lần mở | Thay holdout sau khoảng 5 lần thăng hạng. Trước khi thi, chạy đúng một lần bộ **final** sinh bằng seed mới hoàn toàn, chỉ để so champion cuối với champion trước đó |

Đề mới tinh (`fresh`) rẻ vì generator tạo được bao nhiêu đề cũng được. Ví dụ ngày 31/10: champion E001 đạt loại theo ngày / trần là 0,983 trên dev A, 0,968 trên holdout A, và 0,980 trên 18 đề mức A sinh bằng seed 5000+ chưa ai thấy. Không có dấu hiệu khớp quá mức với bộ đề.

## Bộ đề

| Bộ | Nơi | Dùng để |
|---|---|---|
| `practice` | `data/questions/` (8 đề khác nhau) | Kiểm tra trên đề thật của server. Chỉ là một lát cắt hẹp của luật |
| `mock` | `data/mock/`: 8 đề của Mock Contest #14; 4 đề trùng bản đồ luyện tập | Đề chính thức của mức A và B, dùng làm mốc so độ giống thật. Có thể bench, nhưng ít đề |
| `dev` | `data/instances/dev/`: 36 đề mức A (`DEV_A*`, phân tầng nhiên liệu 3 khoảng × số xe 4/5/6 × số chuỗi 15/20, 2 đề mỗi ô), 12 đề mức B (`DEV_B*`, 2 khoảng nhiên liệu), 12 đề stress (`DEV_S*`) | Phát triển, xem thoải mái |
| `dev_tr` | `data/instances/dev_tr/`: 48 map `DEV_A*`, `DEV_B*`, mỗi map 4 kịch bản nhiễu giao thông (`quiet`, `light`, `mid`, `heavy`), sinh bởi [traffic.py](../src/lab/traffic.py) (E020) | Phát triển và đo: solver có còn tốt khi tắc đường không do mình gây ra (xe mình chia cho 46 đội, cộng một bảng tải ngoài cố định). So với `dev` (tự tắc, chia cho 1). `compare --by scenario`. Chưa là cổng thăng hạng |
| `holdout` | `data/instances/holdout/`: 18 đề `HO_A*`, 6 đề `HO_B*`, 12 đề `HO_S*`, seed khác dev | Chỉ dùng để xác nhận thăng hạng. Phải có `--reason`, mỗi lần mở đều được ghi log |

Bộ đề do [generator.py](../src/lab/generator.py) sinh ra và được commit vào git.
- **`A` và `B`** là hai mức độ khó của BTC đã thấy trên đề thật (mức A: 30–32 ô, 10 ngày; mức B: 25 ô, 7 ngày). Generator tái tạo cả hai như đã đo ([bằng chứng](../docs/evidence/2026-10-31_instance_realism.md)): số ô địa hình chính xác, spot luôn cạnh đường, các xe xuất phát cách nhau ≥ 9 ô. Đây là phần **quyết định thăng hạng**. Mức B mới có 2 bản đồ thật, nên tham số của nó là phỏng đoán.
- **`S` (stress)** trải hết phạm vi luật cho phép, nhưng không đối chiếu được với đề thật nào. Chỉ dùng để kiểm tra độ bền: hợp lệ 100% và không sụp.
- **Kiểm tra độ giống thật.** `python scripts/check_instances.py --set dev --prefix DEV_A --tier A` (và `--prefix DEV_B --tier B`) so từng đặc điểm với đề thật cùng mức. `WATCH` ở "địa hình kết cụm" là sai khác đã biết, nhỏ, đã chấp nhận. Phải chạy lại khi sửa generator, và khi có đề chính thức mới (ví dụ Mock Contest). Có `MISMATCH` thì hiệu chỉnh generator trước khi tin kết quả trên bộ đề sinh.
- Không sinh lại `dev` hay `holdout` một cách lặng lẽ, vì như thế mọi kết quả cũ sẽ mất ý nghĩa so sánh.
- Khi holdout đã bị mở quá nhiều lần (khoảng 5 lần thăng hạng), sinh một bộ holdout mới với seed mới và ghi chú vào nhật ký.

## Các bước và cổng

Không qua cổng của một bước thì không sang bước sau.

| # | Bước | Làm gì | Cổng |
|---|---|---|---|
| 0 | Mở experiment | Chép `experiments/_template/` thành `experiments/ENNN_<slug>/`, thêm một dòng `planned` vào nhật ký | — |
| 1 | Giả thuyết | Viết `PROTOCOL.md`: cơ chế, dự đoán, tiêu chí chấp nhận/bác bỏ, ngân sách thời gian, lưới tham số (khoá trước). Xem khoảng trống so với trần (`distinct/brands`, `cumulative/ceiling` trong kết quả của champion) để chọn chỗ đáng làm | `PROTOCOL.md` được commit trước khi chạy dev |
| 2 | Cài đặt | Viết solver hoặc tham số mới, đăng ký trong `SOLVERS` ([src/solvers/__init__.py](../src/solvers/__init__.py)), thêm test nếu có logic mới | `pytest` pass; hợp lệ 100% trên `practice` và `dev` |
| 3 | Đánh giá trên dev | `bench --set dev --out experiments/ENNN_.../results` cho cả champion và ứng viên (solver ngẫu nhiên chạy ≥ 3 seed), rồi `compare --prefix DEV_A --prefix DEV_B --by fuel_bin` và `compare --prefix DEV_S`. Làm tương tự với `practice` và `mock` | Mặc định, trừ khi PROTOCOL ghi khác: hợp lệ 100% trên mọi bộ; số thắng > số thua với sign test p ≤ 0,05 trên `DEV_A` + `DEV_B`; không thua đa số ở tầng nào (mức × khoảng nhiên liệu); không thua trên practice; thời gian ≤ 50% `daySeconds` |
| 4 | Tinh chỉnh (tuỳ chọn) | Chỉ chỉnh trên dev, theo lưới đã khoá ở bước 1. Mỗi cấu hình là một lần thử và đều phải ghi lại. Chọn vùng ổn định (cấu hình lân cận cũng tốt), không chọn đỉnh nhọn | Không thêm cấu hình ngoài lưới sau khi đã thấy kết quả |
| 5 | Xác nhận holdout | Chạy đúng một lần `bench --set holdout --reason "ENNN: thăng hạng"` cho champion và ứng viên, rồi `compare --prefix HO_A --prefix HO_B` | Hợp lệ 100% trên mọi đề, số thắng ≥ số thua trên `HO_A` + `HO_B`. Nếu trượt: không thăng hạng, và không được chỉnh tiếp rồi mở lại holdout cho cùng ý tưởng |
| 6 | Xác nhận server | Cần người dùng đồng ý. Nộp ứng viên lên practice ít nhất 1 đề | Điểm online bằng điểm offline |
| 7 | Báo cáo | Viết `REPORT.md`: số liệu, khoảng cách tổng quát hoá (dev / holdout / fresh / đề chính thức), phân tích cơ chế (đề thắng và đề thua, kể cả thua trên stress), quyết định. Cập nhật nhật ký và champion; commit cùng các file kết quả JSON | Experiment không có REPORT thì coi như chưa chạy |

Câu lệnh mẫu:

```bash
E=experiments/E001_xxx/results
python scripts/run_lab.py bench --set dev -s greedy --out $E          # champion
python scripts/run_lab.py bench --set dev -s my --seeds 0,1,2 --param time_limit=5 --out $E
python scripts/run_lab.py compare $E/dev__greedy.json $E/dev__my.json
python scripts/run_lab.py bench --set holdout -s greedy -s my --out $E --reason "E001: thăng hạng"
```

## Đọc kết quả

- **Trần điểm lỏng**, có sẵn trong mỗi bản ghi kết quả:
  - `distinct` ≤ `brands_total`;
  - `cumulative` ≤ `brands_total × days`;
  - `servings` ≤ tổng kho × số ngày.
  
  Khoảng cách tới trần chỉ ra tiêu chí nào còn chỗ để cải thiện.
- **Tiêu chí quyết định:** `compare` ghi tiêu chí nào phân thắng thua ở từng đề. Thắng nhờ `servings` trong khi `distinct` hoà thì giá trị thấp hơn nhiều so với thắng ở `cumulative`.
- **Tầng (`--by fuel_bin|agents|brands`):** cho biết cải tiến có tác dụng ở loại đề nào. Nhiên liệu là trục quan trọng nhất, vì quyết định có xe tiếp nhiên liệu hay không đã tách điểm của greedy thành hai cụm (0,94 và 0,37 trần).
- **Tiêu chí 1–2 sẽ bão hoà.** Trên đề giống thật, solver tốt sẽ gần trần loại theo ngày, nên đối thủ mạnh sẽ bị phân định ở tiêu chí 3 (số phần). Một cải tiến thắng chủ yếu nhờ `servings` khi các tiêu chí trên đã hoà vẫn rất có giá trị.
- **Mức A, B và stress:** thắng trên A/B mà sụp trên `S` là dấu hiệu solver dựa vào đặc thù của đề luyện tập (ví dụ luôn có 10 ngày, bản đồ 30–32); cần ghi rõ trong REPORT.
