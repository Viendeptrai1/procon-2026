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

## Bộ đề

| Bộ | Nơi | Dùng để |
|---|---|---|
| `practice` | `data/questions/` (8 đề khác nhau) | Kiểm tra trên đề thật của server. Chỉ là một lát cắt hẹp của luật |
| `dev` | `data/instances/dev/`: 12 đề kiểu `practice` (`DEV_P*`) và 12 đề trải hết phạm vi luật (`DEV_R*`) | Phát triển, xem thoải mái |
| `holdout` | `data/instances/holdout/`: `HO_P*` và `HO_R*`, seed khác dev | Chỉ dùng để xác nhận thăng hạng. Phải có `--reason`, mỗi lần mở đều được ghi log |

Bộ đề do [generator.py](../src/lab/generator.py) sinh ra, tuân theo luật trong [rules.md](rules.md), và được commit vào git.
- Không sinh lại `dev` hay `holdout` một cách lặng lẽ, vì như thế mọi kết quả cũ sẽ mất ý nghĩa so sánh.
- Khi holdout đã bị mở quá nhiều lần (khoảng 5 lần thăng hạng), sinh một bộ holdout mới với seed mới và ghi chú vào nhật ký.

## Các bước và cổng

Không qua cổng của một bước thì không sang bước sau.

| # | Bước | Làm gì | Cổng |
|---|---|---|---|
| 0 | Mở experiment | Chép `experiments/_template/` thành `experiments/ENNN_<slug>/`, thêm một dòng `planned` vào nhật ký | — |
| 1 | Giả thuyết | Viết `PROTOCOL.md`: cơ chế, dự đoán, tiêu chí chấp nhận/bác bỏ, ngân sách thời gian, lưới tham số (khoá trước). Xem khoảng trống so với trần (`distinct/brands`, `cumulative/ceiling` trong kết quả của champion) để chọn chỗ đáng làm | `PROTOCOL.md` được commit trước khi chạy dev |
| 2 | Cài đặt | Viết solver hoặc tham số mới, đăng ký trong `SOLVERS` ([src/solvers/__init__.py](../src/solvers/__init__.py)), thêm test nếu có logic mới | `pytest` pass; hợp lệ 100% trên `practice` và `dev` |
| 3 | Đánh giá trên dev | `bench --set dev --out experiments/ENNN_.../results` cho cả champion và ứng viên (solver ngẫu nhiên chạy ≥ 3 seed), rồi `compare`. Làm tương tự với `practice` | Mặc định, trừ khi PROTOCOL ghi khác: hợp lệ 100%, số thắng > số thua với sign test p ≤ 0,05 trên dev, không thua trên practice, thời gian ≤ 50% `daySeconds` |
| 4 | Tinh chỉnh (tuỳ chọn) | Chỉ chỉnh trên dev, theo lưới đã khoá ở bước 1. Mỗi cấu hình là một lần thử và đều phải ghi lại. Chọn vùng ổn định (cấu hình lân cận cũng tốt), không chọn đỉnh nhọn | Không thêm cấu hình ngoài lưới sau khi đã thấy kết quả |
| 5 | Xác nhận holdout | Chạy đúng một lần `bench --set holdout --reason "ENNN: thăng hạng"` cho champion và ứng viên, rồi `compare` | Hợp lệ 100%, số thắng ≥ số thua. Nếu trượt: không thăng hạng, và không được chỉnh tiếp rồi mở lại holdout cho cùng ý tưởng |
| 6 | Xác nhận server | Cần người dùng đồng ý. Nộp ứng viên lên practice ít nhất 1 đề | Điểm online bằng điểm offline |
| 7 | Báo cáo | Viết `REPORT.md`: số liệu, phân tích cơ chế (đề thắng và đề thua), quyết định. Cập nhật nhật ký và champion; commit cùng các file kết quả JSON | Experiment không có REPORT thì coi như chưa chạy |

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
- **Đề `R` và đề `P`:** cải tiến chỉ thắng trên `P` (giống đề luyện tập) mà thua trên `R` (trải hết phạm vi luật) là dấu hiệu đang học thuộc kiểu đề luyện tập.
