# E004: Trần chặt cho số phần và số loại theo ngày

Viết và commit file này **trước khi** chạy. Sau đó không sửa các mục 1–5; mọi thay đổi ghi ở mục "Sửa đổi".

Đây là **thí nghiệm phân tích**, không thăng hạng solver nào và không mở holdout.

## 1. Câu hỏi

Champion (`greedy`, `refuel_policy=need`) đạt khoảng 0,30 trần lỏng của số phần (kho × số ngày). Câu hỏi: con số đó là kém thật hay đã gần mức tối đa vật lý?
Cần một **trần chặt** mà **không kế hoạch hợp lệ nào vượt được**, để khoảng cách giữa champion và trần phản ánh đúng phần điểm còn có thể lấy.

## 2. Cách tính trần ([src/lab/bounds.py](../../src/lab/bounds.py))

Khoảng cách giữa các spot được tính theo hai thước đo: số bước (đồng bằng 2, đường 1 vì coi mọi đường thông thoáng, núi 3) và nhiên liệu (đồng bằng 1, đường 2, núi 2), đều tính theo ô xuất phát.

1. **Một xe tuần tra, một ngày có S bước.**
   - Các lần thu đầu tiên ở k spot khác nhau tạo thành một đường đi qua k spot, gồm k−1 chặng.
   - Với khoảng cách đối xứng hoá `min(d(a,b), d(b,a))`, theo tính chất tham lam của matroid (Gale), chặng nhỏ thứ i ≥ cạnh nhỏ thứ i của cây khung nhỏ nhất (MST) trên tất cả spot.
   - Vậy `k_d ≤ 1 + max{m : tổng m cạnh MST nhỏ nhất ≤ S}`.
   - Spot đầu tiên miễn phí nếu xe đậu sẵn trên spot. Riêng ngày 1, xe phải đi từ vị trí xuất phát tới spot gần nhất.
2. **Không có xe tiếp nhiên liệu.** Mỗi ngày, chặng thứ j tốn ≥ cạnh nhỏ thứ j của MST theo nhiên liệu. Lấy các chặng rẻ nhất trên mọi ngày tới khi hết `fuelLimits`; cộng thêm lần thu miễn phí đầu mỗi ngày.
3. **Kho:** mỗi spot mỗi ngày cho tối đa `min(kho, số xe tuần tra)` phần.
4. **Kết hợp:**
   - Số phần ≤ max(trần khi không có xe tiếp nhiên liệu với n xe tuần tra, trần khi có ≥ 1 xe tiếp nhiên liệu với n−1 xe tuần tra và bỏ qua nhiên liệu).
   - Số loại trong ngày ≤ `min(số chuỗi, số phần tối đa trong ngày)`.

**Kiểm tra tính đúng** (bắt buộc trước khi đọc kết quả):
- Unit test trên bản đồ nhỏ tính tay được.
- Không có đề nào (dev, practice, mock, fresh) mà champion E000 hay E001 vượt trần. Nếu có đề nào vượt thì trần sai, và thí nghiệm dừng để sửa.

## 3. Dự đoán

Không có dự đoán định lượng; đây là phép đo. Kỳ vọng định tính: trần chặt thấp hơn nhiều so với trần lỏng (kho × số ngày), vì 3–5 xe tuần tra không thể ghé hết 30 spot mỗi ngày.

## 4. Quy tắc quyết định (khoá trước)

Gọi R = số phần của champion / trần chặt, tính trung bình trên dev mức A:
- **R ≥ 0,8:** còn ít chỗ ở tiêu chí 3. Ưu tiên tiếp theo là độ bền (E007) và nhiên liệu thấp (E005).
- **0,6 ≤ R < 0,8:** khoảng trống vừa phải. Ưu tiên E002 (đậu xe trên spot), vì rẻ.
- **R < 0,6:** khoảng trống lớn. Ưu tiên E003 (tìm kiếm cục bộ dùng ngân sách thời gian).

Áp dụng tương tự cho mức B; nếu hai mức cho kết luận khác nhau thì báo cáo cả hai.

Lưu ý: trần là một nới lỏng, nên khoảng cách đo được bằng khoảng cách của solver cộng độ lỏng của trần. R thấp chưa chắc solver kém. REPORT phải ước lượng độ lỏng, ví dụ trên mức B nơi loại theo ngày đã gần trần.

## 5. Thiết lập

- Solver: `greedy` với `refuel_policy=threshold` (E000) và `need` (champion), không seed.
- Bộ đề: practice, mock, dev, và 24 đề fresh (18 mức A + 6 mức B, seed 5000+). Không mở holdout.
- Trần được thêm vào mỗi bản ghi của `bench` (`servings_bound`, `cumulative_bound`) để các experiment sau dùng.

```bash
E=experiments/E004_bounds/results
for S in practice mock dev; do
  python scripts/run_lab.py bench --set $S -s greedy --param refuel_policy='"need"' --label greedy_need --out $E
  python scripts/run_lab.py bench --set $S -s greedy --out $E
done
python experiments/E004_bounds/analysis.py
```

## Sửa đổi

—
