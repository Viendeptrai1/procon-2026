# E018: Gom đủ loại bằng kế hoạch thêm, kèm xe tiếp nhiên liệu đổi trạm

Viết và commit file này **trước khi** chạy trên dev. Sau đó không sửa các mục 1–5; mọi thay đổi ghi ở mục "Sửa đổi".

## 1. Giả thuyết

So với champion E015c, ứng viên thêm `complete=8, mobile=true, mobile_gate=1.3`:

- **Gom đủ loại (`complete=8`).** Sau 3 kế hoạch thường lệ, nếu kế hoạch được giữ vẫn thiếu một loại udon của bản đồ hôm nay, lập thêm tối đa 8 kế hoạch (kappa 0, seed mới), dừng ngay khi đủ loại. Mỗi kế hoạch thêm chỉ bắt đầu nếu nó kịp xong, ước theo thời gian của kế hoạch đầu, trong `complete_until = 0,5 × daySeconds`. Kế hoạch thêm được chấm như các kế hoạch khác: hôm nay không kém kế hoạch đầu về loại, rồi xếp theo hôm nay + ngày mai.
- **Đổi trạm (`mobile`, như E017).** Ở ngày có số bước > 1,3 × bình, thử thêm các lịch hai trạm.

Ứng viên tăng số phần trên bản đồ thiếu xăng và **không bao giờ thua** ở tiêu chí 1–2 (loại cả trận, loại theo ngày).

## 2. Cơ chế

- **Chẩn đoán vì sao E017 thua (3/11).** Mock Q18 seed 1 mất một loại ở ngày 5 (64 bước). Hôm đó lịch hai trạm **không** được bật (64 < 1,3 × 68). Lịch hai trạm chỉ được chọn ở ngày 1 và 3, và làm vị trí đầu ngày 5 khác đi.
  - Từ đúng trạng thái đầu ngày 5 đó, kế hoạch 200 vòng gom đủ 16 loại ở **4/10 seed**, còn 2000 vòng thì ở **10/10 seed**.
  - Ngày đó chỉ dùng 1,2 trên 45 giây.
  - Vậy lỗi nằm ở tìm kiếm của ngày ngắn, có cả trong champion: dev DEV_A28, A32, B10 thấp hơn trần loại theo ngày; holdout cũ HO_A02, A14.
  - Một chốt chặn kiểu "hôm nay không kém về loại" không vá được lỗi này, vì loại bị mất ở một ngày khác.
- **Thăm dò trên `tune`** (seed 7001, 3 seed, Modal, so với E015c):

| Biến thể | Kết quả |
|---|---|
| `complete=8` | 1 W / 0 L / 29 T. Kế hoạch thêm chạy 11 lần trên 90 lượt, chỉ ở ngày thiếu loại. TU_A14 seed 1: 199 → 200 loại theo ngày. Các lượt khác trùng khớp |
| `complete=8` + mobile 1,3 | **6 W / 0 L / 24 T** (p = 0,031): TU_A14 về loại theo ngày; TU_B01, B03, B07, B09, B11 về số phần (+0,3% tới +3,4%) |

  Ngày lâu nhất trên Modal: 0,43 `daySeconds` (champion 0,54).
- **Rủi ro:**
  1. Kế hoạch thêm với seed khác có thể đổi vị trí cuối ngày và làm mất loại ở ngày sau. Rollout ngày mai giảm rủi ro này nhưng không loại bỏ.
  2. Ở ngày có loại không thể gom được, cả 8 kế hoạch thêm chạy vô ích, tốn tới `complete_until`. Thời gian chỉ là tiêu chí 4.
  3. Phần mobile mang theo các rủi ro của E017 (Q03 −1,7 phần).

## 3. Dự đoán

1. Dev: các đề không có ngày nào > 1,3 × bình và không thiếu loại thì trùng khớp; W > L trên toàn dev; DEV_A28, A32, B10 không thua về loại theo ngày.
2. Mock Q18 giữ 112 loại theo ngày ở cả 3 seed và tăng số phần.
3. Bản chỉ có `complete=8` (đối chứng tách phần): gần như toàn hòa, không thua đề nào.

## 4. Tiêu chí

So theo trung bình 3 seed, thứ tự xếp hạng chính thức. "Thua tiêu chí 1–2" = trung bình loại cả trận hoặc loại theo ngày thấp hơn champion.

- **Chấp nhận** (tất cả):
  - hợp lệ 100%; `capped_days = 0`; `skipped_starts = 0` trên `DEV_A`, `DEV_B`, practice, mock; `depot_fallback_days` ≤ 1%;
  - dev (`DEV_A` + `DEV_B`): W > L, và **không đề nào thua tiêu chí 1–2**;
  - mock: W ≥ L, và **không đề nào thua tiêu chí 1–2**. Practice chỉ báo cáo;
  - thời gian tuần tự trên laptop, practice + mock (khi người dùng cho phép): ngày lâu nhất ≤ 50% `daySeconds`;
  - **holdout** (seed 5001, chưa mở lần nào), mở một lần cho cả champion lẫn ứng viên: W > L với sign test **p ≤ 0,05**, và số đề thua tiêu chí 1–2 ≤ số đề thắng tiêu chí 1–2.
- **Bác bỏ:** vi phạm bất kỳ điều kiện nào.
- **Nếu qua:** kiểm trên server practice Q03 (câu practice duy nhất có ngày > 1,3 × bình; cần người dùng đồng ý, sau đó hỏi có reset lại không), rồi thăng hạng.
- Đối chứng `complete=8` không có mobile chạy trên dev + mock, **chỉ báo cáo**, không quyết định gì. Nếu ứng viên trượt chỉ vì phần mobile, đối chứng có thể thành một thí nghiệm riêng với PROTOCOL mới.

## 5. Thiết lập

- Champion: `planner_e015c_roll3_admit`; kết quả dev, practice, mock lấy từ E015c. Holdout chạy mới cho champion.
- Ứng viên: label `planner_e018_complete_mobile`; đối chứng: `planner_e018_complete`. 3 seed, `bench --modal`.

```bash
E=experiments/E018_complete_brands/results
mkdir -p $E && cp experiments/E015c_rollout_admit/results/{dev,practice,mock}__planner_e015c_roll3_admit.json $E/
C="-s planner --param iterations=200 --param depot=true --param rescue=true --param guard=true --param depot_lam=true --param beam=200 --param starts='\"0:0,0.5:0,0:1\"' --param rollout=40 --param admit=1.25"
for S in dev practice mock; do
  eval python scripts/run_lab.py bench --set $S $C --param complete=8 --param mobile=true --param mobile_gate=1.3 --seeds 0,1,2 --label planner_e018_complete_mobile --out $E --modal
done
for S in dev mock; do
  eval python scripts/run_lab.py bench --set $S $C --param complete=8 --seeds 0,1,2 --label planner_e018_complete --out $E --modal
done
python experiments/E018_complete_brands/gates.py          # W/L, criteria 1-2 losses, validity counters
# only if every dev + mock gate passes:
eval python scripts/run_lab.py bench --set holdout $C --seeds 0,1,2 --label planner_e015c_roll3_admit --out $E --modal --reason "'E018: champion trên holdout 5001'"
eval python scripts/run_lab.py bench --set holdout $C --param complete=8 --param mobile=true --param mobile_gate=1.3 --seeds 0,1,2 --label planner_e018_complete_mobile --out $E --modal --reason "'E018: thăng hạng'"
python experiments/E018_complete_brands/gates.py --holdout
```

## Sửa đổi
