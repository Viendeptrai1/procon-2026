# E017: Xe tiếp nhiên liệu đổi trạm giữa ngày, chỉ khi xăng cực ít

Viết và commit file này **trước khi** chạy trên dev. Sau đó không sửa các mục 1–5; mọi thay đổi ghi ở mục "Sửa đổi".

## 1. Giả thuyết

So với champion E015c, ứng viên chỉ thêm `mobile=true, mobile_gate=1.3`. Ở những ngày có số bước lớn hơn 1,3 × dung tích bình, kế hoạch có trạm được thử thêm các lịch **hai trạm**:

- các spot được chia làm hai nửa theo chiều dài hơn của bản đồ, mỗi nửa có một trạm;
- xe tiếp nhiên liệu đứng ở trạm gần trước, tới bước chuyển (1/3, 1/2 hoặc 2/3 ngày) thì chạy sang trạm kia và ở đó tới hết ngày;
- xe tuần tra được nạp ở trạm nào đang có xe tiếp nhiên liệu.

Lịch được chọn như cách chọn trạm hiện nay: theo mục tiêu của ngày sau khi chèn rẻ nhất. Ứng viên tăng số phần trên những bản đồ thiếu xăng, và **không đổi gì** trên các bản đồ khác.

## 2. Cơ chế

- **Chẩn đoán (2/11).** Ở Q03 (bình 161), xe tuần tra cạn tới 1–10% và nạp 3–8 lần mỗi ngày tại một trạm đứng yên. Những ngày dài, mình thua đội dẫn đầu 7–8 phần. Xe tiếp nhiên liệu của họ di chuyển trong ngày.
- **Thăm dò** (3 seed, so với E015c):

| Biến thể | Bộ | Kết quả |
|---|---|---|
| Luôn thử hai trạm | practice + mock | practice 2 W / 6 L; mock 2 / 6, nhưng **Q18 (bình 68) +23 phần, +1 loại theo ngày** |
| Luôn thử hai trạm | tune | 14 / 14 / 2: B nhiên liệu thấp 5/1, A nhiên liệu cao 1/5 |
| Điều kiện ngày > 1,0 × bình | tune | 5 / 3 / 22 |
| Điều kiện ngày > 0,8 × bình | tune | 7 / 6 / 17 |
| **Điều kiện ngày > 1,3 × bình** | tune | **5 / 0 / 25**: chỉ các đề B bình ≤ 110 bị ảnh hưởng, cả 5 thắng (+0,3% tới +3,4%) |
| Thêm kế hoạch hai trạm vào rollout | tune | 13 / 8 / 9 |

  Bộ `tune` (seed 7001) không trùng dev hay holdout. Ngưỡng 1,3 được chọn trên tune.
- **Phạm vi hẹp có chủ đích.** Ở các đề không có ngày nào vượt 1,3 × bình, mã chạy y hệt champion nên kết quả trùng khớp. Vì vậy sign test trên toàn dev sẽ có rất nhiều hòa và ít sức thống kê. Các cổng ở mục 4 được đặt cho đúng phạm vi đó.
- **Rủi ro:**
  1. Chọn lịch theo mục tiêu trước khi tìm kiếm có thể chọn sai.
  2. Thêm 4 lịch ứng viên làm tăng thời gian xây kế hoạch có trạm.
  3. Chia đôi theo trục là cách thô; bản đồ có cụm spot lệch có thể không hợp.

## 3. Dự đoán

1. Dev: chỉ các đề có ngày > 1,3 × bình thay đổi (chủ yếu `DEV_B` nhiên liệu 60–149); ở đó W > L, không đề nào khác đổi kết quả.
2. Số phần / trần chặt của `DEV_B` tăng khoảng +0,005; `DEV_A` không đổi.
3. Mock Q18 tăng. Practice chỉ có Q03 bị tác động (bình 161, ngày dài nhất 227 bước).

Đề bị tác động, tính trước từ dữ liệu đề: dev 9 / 48 (`DEV_A01`, `DEV_A19`, `DEV_B01`, `B03`, `B04`, `B05`, `B07`, `B09`, `B11`), holdout 14 / 60, practice 1 / 8 (Q03), mock 2 / 8 (Q03, Q18).

## 4. Tiêu chí

"Đề bị tác động" = đề có ít nhất một ngày với số bước > 1,3 × `fuelLimits`. Danh sách này được tính từ dữ liệu đề trước khi chạy, không phụ thuộc kết quả.

- **Chấp nhận:**
  - hợp lệ 100%; `capped_days = 0`; `skipped_starts = 0` trên `DEV_A`, `DEV_B`, practice, mock; `depot_fallback_days` ≤ 1%;
  - dev, đề **không** bị tác động: kết quả trùng khớp với champion (kiểm tra tính đúng của điều kiện);
  - dev, đề bị tác động (trung bình 3 seed): W > L;
  - mock W ≥ L. Practice chỉ báo cáo;
  - thời gian tuần tự trên laptop, practice + mock (khi người dùng cho phép): ngày lâu nhất ≤ 50% `daySeconds`;
  - **holdout mới** (seed 5001, chưa mở lần nào), mở một lần cho cả champion lẫn ứng viên: đề bị tác động W > L; và gộp các đề bị tác động của dev + holdout, sign test **p ≤ 0,05**; đề không bị tác động trùng khớp.
- **Bác bỏ:** vi phạm bất kỳ điều kiện nào.
- **Nếu qua:** kiểm trên server practice Q03, câu practice duy nhất bị tác động (cần người dùng đồng ý), rồi thăng hạng.

## 5. Thiết lập

- Champion: `planner_e015c_roll3_admit`, kết quả dev, practice, mock lấy từ E015c. Holdout mới chạy lại cho champion.
- Ứng viên: label `planner_e017_mobile13`, 3 seed, `bench --modal`.

```bash
E=experiments/E017_mobile_refuel/results
mkdir -p $E && cp experiments/E015c_rollout_admit/results/{dev,practice,mock}__planner_e015c_roll3_admit.json $E/
C="-s planner --param iterations=200 --param depot=true --param rescue=true --param guard=true --param depot_lam=true --param beam=200 --param starts='\"0:0,0.5:0,0:1\"' --param rollout=40 --param admit=1.25"
for S in dev practice mock; do
  eval python scripts/run_lab.py bench --set $S $C --param mobile=true --param mobile_gate=1.3 --seeds 0,1,2 --label planner_e017_mobile13 --out $E --modal
done
python experiments/E017_mobile_refuel/affected.py   # affected instances + compare split by affected / not affected
# only if every dev gate passes:
eval python scripts/run_lab.py bench --set holdout $C --seeds 0,1,2 --label planner_e015c_roll3_admit --out $E --modal --reason "'E017: champion trên holdout 5001'"
eval python scripts/run_lab.py bench --set holdout $C --param mobile=true --param mobile_gate=1.3 --seeds 0,1,2 --label planner_e017_mobile13 --out $E --modal --reason "'E017: thăng hạng'"
python experiments/E017_mobile_refuel/affected.py --holdout
```

## Sửa đổi
