# E019: Đổi trạm thành kế hoạch khởi đầu riêng, để rollout so với ngày mai

Viết và commit file này **trước khi** chạy trên dev. Sau đó không sửa các mục 1–5; mọi thay đổi ghi ở mục "Sửa đổi".

## 1. Giả thuyết

So với champion E015c, ứng viên dùng `starts="0:0,0.5:0,0:1,0:0m", mobile_gate=1.3, complete=8`:

- Thêm **kế hoạch khởi đầu thứ 4** (seed như kế hoạch đầu, `m`): kế hoạch có trạm được thử thêm các lịch hai trạm của E017. Kế hoạch này chỉ chạy ở ngày có số bước > 1,3 × bình; ngày khác nó trùng kế hoạch đầu nên bị bỏ qua.
- Ba kế hoạch đầu giữ nguyên như champion (**không** có lịch hai trạm).
- Gom đủ loại như E018: còn thiếu loại hôm nay thì lập thêm tối đa 8 kế hoạch.

Lịch hai trạm vì vậy chỉ được giữ khi nó thắng theo **hôm nay + ngày mai** (rollout của E015c), và không kém kế hoạch đầu về loại hôm nay.

Ứng viên tăng số phần trên bản đồ thiếu xăng và không thua ở tiêu chí 1–2.

## 2. Cơ chế

- **Vì sao E017/E018 hỏng.** Lịch hai trạm được chọn **bên trong** từng kế hoạch, chỉ theo mục tiêu hôm nay, nên rollout không bao giờ so nó với lịch một trạm. Chẩn đoán LT_B16 (bình 65), cả 3 seed:
  - ngày 0 (198 bước): lịch hai trạm +9 phần;
  - ngày 1 (63 bước) chỉ còn 15/16 loại, dù đã có 8 kế hoạch thêm, vì vị trí cuối ngày 0 khiến việc gom đủ là không thể.
- **Bộ đề xăng thấp mới** (3/11): mọi bộ cũ chỉ có 3–4 bản đồ có ngày ≥ 2 bình, quá ít cho một sign test. `lowtune` (seed 7501) và `lowho` (seed 5501) mỗi bộ có 30 đề tầng B, xăng 60–149.
- **Thăm dò** (3 seed, Modal, so với E015c):

| Biến thể | `lowtune` | `tune` |
|---|---|---|
| E018 (lịch hai trạm trong mọi kế hoạch, ngưỡng 1,3) | 13 W / 8 L; mất loại ở LT_B10, B27 | 6 / 0 |
| như trên, ngưỡng 2,0 | 7 W / 1 L; LT_B16 mất loại | – |
| kế hoạch thứ 4, ngưỡng 2,0 | 4 W / 0 L | – |
| kế hoạch thứ 4, ngưỡng 1,6 | 8 W / 1 L | 5 / 0 |
| **kế hoạch thứ 4, ngưỡng 1,3** | **14 W / 0 L / 16 T** (p = 0,0001), +1 loại theo ngày (LT_B16) | **6 W / 0 L / 24 T** |

  Ngưỡng được chọn trên `lowtune` và `tune`. Holdout 5001 đã được nhìn một lần ở E018 và không dùng để chọn gì.
- **Rủi ro:**
  1. Thêm một kế hoạch ở ngày dài làm tăng thời gian; `admit` vẫn chặn khi không kịp.
  2. Rollout 40 vòng có thể đánh giá sai ngày mai.
  3. Đây là lần thử thứ ba của ý tưởng đổi trạm (E017, E018), nên cổng quyết định dùng một bộ đề chưa ai nhìn, với ngưỡng chặt hơn.

## 3. Dự đoán

1. `lowho`: W > L rõ, không thua tiêu chí 1–2.
2. Dev và holdout 5001: chỉ một số đề tầng B và A ít xăng đổi kết quả, không thua tiêu chí 1–2.
3. Mock Q18 tăng số phần, giữ 112 loại theo ngày.

## 4. Tiêu chí

So theo trung bình 3 seed, thứ tự xếp hạng chính thức. "Thua tiêu chí 1–2" = trung bình loại cả trận hoặc loại theo ngày thấp hơn champion.

- **Chấp nhận** (tất cả):
  - hợp lệ 100%; `capped_days = 0`; `skipped_starts = 0` trên `DEV_A`, `DEV_B`, practice, mock, `lowho`; `depot_fallback_days` ≤ 1%;
  - dev (`DEV_A` + `DEV_B`): W ≥ L, không đề nào thua tiêu chí 1–2;
  - mock: W ≥ L, không đề nào thua tiêu chí 1–2. Practice chỉ báo cáo;
  - thời gian tuần tự trên laptop, practice + mock (khi người dùng cho phép): ngày lâu nhất ≤ 50% `daySeconds`;
  - **`lowho`** (seed 5501, chưa mở lần nào), mở một lần cho cả champion lẫn ứng viên: W > L với sign test **p ≤ 0,025**, và không đề nào thua tiêu chí 1–2;
  - **holdout 5001** (lần mở thứ hai): W ≥ L, số đề thua tiêu chí 1–2 ≤ số đề thắng tiêu chí 1–2.
- **Bác bỏ:** vi phạm bất kỳ điều kiện nào. Nếu bị bác bỏ thì dừng hướng đổi trạm.
- **Nếu qua:** kiểm trên server practice Q03 (cần người dùng đồng ý, sau đó hỏi có reset lại không), rồi thăng hạng.

## 5. Thiết lập

- Champion: `planner_e015c_roll3_admit`; kết quả dev, practice, mock lấy từ E015c, holdout 5001 lấy từ E018. `lowho` chạy mới cho champion.
- Ứng viên: label `planner_e019_mstart`, 3 seed, `bench --modal`.

```bash
E=experiments/E019_mobile_start/results
mkdir -p $E && cp experiments/E015c_rollout_admit/results/{dev,practice,mock}__planner_e015c_roll3_admit.json $E/
cp experiments/E018_complete_brands/results/holdout__planner_e015c_roll3_admit.json $E/
B="-s planner --param iterations=200 --param depot=true --param rescue=true --param guard=true --param depot_lam=true --param beam=200 --param rollout=40 --param admit=1.25"
C="$B --param starts='\"0:0,0.5:0,0:1\"'"
N="$B --param starts='\"0:0,0.5:0,0:1,0:0m\"' --param mobile_gate=1.3 --param complete=8"
for S in dev practice mock; do
  eval python scripts/run_lab.py bench --set $S $N --seeds 0,1,2 --label planner_e019_mstart --out $E --modal
done
python experiments/E019_mobile_start/gates.py
# only if every dev + mock gate passes (laptop timing with --jobs 1 --seeds 0 on practice + mock):
eval python scripts/run_lab.py bench --set lowho $C --seeds 0,1,2 --label planner_e015c_roll3_admit --out $E --modal --reason "'E019: champion trên lowho 5501'"
eval python scripts/run_lab.py bench --set lowho $N --seeds 0,1,2 --label planner_e019_mstart --out $E --modal --reason "'E019: thăng hạng'"
eval python scripts/run_lab.py bench --set holdout $N --seeds 0,1,2 --label planner_e019_mstart --out $E --modal --reason "'E019: thăng hạng (lần mở thứ hai của 5001)'"
python experiments/E019_mobile_start/gates.py --decide
```

## Sửa đổi

- 2026-11-03, trước khi mở `lowho`: dev và mock đã qua; đo thời gian trên laptop chưa chạy được (chưa có phép dùng laptop), nên `lowho` và holdout 5001 được mở trước, đo thời gian làm sau. Cổng thời gian vẫn bắt buộc. Trên Modal ngày lâu nhất là 0,45 `daySeconds`.
