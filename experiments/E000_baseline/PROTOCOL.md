# E000: Hiệu chuẩn baseline

## 1. Giả thuyết

Không có giả thuyết. Đây là thí nghiệm hiệu chuẩn: đo `wait` (đứng yên) và `greedy` (GreedyBFS, mặc định) trên `practice`, `dev` và `holdout`, nhằm:
1. Kiểm tra cả chuỗi công cụ hoạt động (bench, out, compare, nhật ký holdout).
2. Lập mốc champion ban đầu.
3. Xem khoảng trống so với trần nằm ở tiêu chí nào.

## 2. Cơ chế

Không áp dụng.

## 3. Dự đoán

- `wait` được 0 ở mọi tiêu chí và hợp lệ 100%.
- `greedy` hợp lệ 100%, thời gian rất nhỏ so với `daySeconds`.

## 4. Tiêu chí

- **Chấp nhận:** cả hai solver hợp lệ 100% trên cả ba bộ. `compare greedy vs wait` trên dev cho 24 thắng.
- **Bác bỏ:** có bất kỳ đề nào không hợp lệ. Khi đó lỗi nằm ở simulator, solver hoặc generator, và phải sửa trước khi làm experiment nào khác.

## 5. Thiết lập

- Solver: `wait`, `greedy`, không tham số, không seed.
- Holdout mở một lần cho hiệu chuẩn; lần mở này được ghi trong HOLDOUT_LOG.

```bash
E=experiments/E000_baseline/results
python scripts/run_lab.py bench --set practice --out $E
python scripts/run_lab.py bench --set dev --out $E
python scripts/run_lab.py bench --set holdout --out $E --reason "E000: hiệu chuẩn baseline"
python scripts/run_lab.py compare $E/dev__wait.json $E/dev__greedy.json
```

## Sửa đổi

- 2026-10-30: lần chạy đầu tiên (ghi trong HOLDOUT_LOG) dùng code chưa commit (`+dirty`). Phần chưa commit chỉ là công cụ đo; simulator và solver không đổi. Đã chạy lại trên commit sạch `01873ed`, theo nguyên tắc 1, và được cùng mọi điểm số. Holdout đã bị mở 2 lần cho E000; cả hai lần đều không dẫn tới lựa chọn nào.
