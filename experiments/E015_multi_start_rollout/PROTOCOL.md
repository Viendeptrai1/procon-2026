# E015: Nhiều kế hoạch mỗi ngày, chọn theo hôm nay hoặc theo hôm nay + ngày mai

Viết và commit file này **trước khi** chạy trên dev. Sau đó không sửa các mục 1–5; mọi thay đổi ghi ở mục "Sửa đổi".

## 1. Giả thuyết

Champion E013 lập **một** kế hoạch mỗi ngày trong khoảng 1–4 giây, trong khi mỗi ngày của trận thật có 30–45 giây. Có hai ứng viên, chỉ khác champion ở tham số `starts` và `rollout`:

- **E015a, `multi3`**: `starts="0:0,0:1,0:2"`, `rollout=0`.
  - Lập 3 kế hoạch đầy đủ của champion với seed s, s+1, s+2.
  - Chọn kế hoạch tốt nhất theo điểm hôm nay (chuỗi mới, loại hôm nay, số phần).
- **E015b, `roll3`**: `starts="0:0,0.5:0,0:1"`, `rollout=40`.
  - Lập 3 kế hoạch:
    - kế hoạch của champion;
    - kế hoạch có phụ phí κ = 0,5 cho mỗi nước đi rời ô đường bộ (chỉ dùng khi tìm đường);
    - kế hoạch của champion với seed s+1.
  - Mỗi kế hoạch được chấm bằng điểm hôm nay **cộng điểm ngày mai**. Điểm ngày mai do một planner nhanh (40 vòng, không beam) lập, từ vị trí, nhiên liệu và **lưu lượng đường bộ** mà kế hoạch hôm nay để lại.
  - Lịch sử đường bộ là lịch sử của chính các kế hoạch mình đã nộp, đúng như simulator ghi.
  - Một kế hoạch chỉ được chọn nếu điểm hôm nay của nó (chuỗi mới, loại hôm nay) không kém kế hoạch của champion.

Cả hai ứng viên dùng chung một ngân sách thời gian mỗi ngày: `time_limit` khi thi thật, hoặc 0,8 × `daySeconds` khi bench.

## 2. Cơ chế

**Chẩn đoán (2/11, seed 0, practice + mock, các đề đã dùng để gỡ lỗi).** Tắc đường do chính đội mình gây ra là tổn thất lớn nhất còn lại:

| | Q03 | Q06 | Q08 | Q09 | Q10 |
|---|---|---|---|---|---|
| Champion | 657 | 743 | 705 | 711 | 714 |
| Đường không bao giờ tắc | 803 | 846 | 850 | 835 | 851 |
| Phenikaa | 689 | 778 | 708 | 732 | 725 |

- Ngưỡng đông/tắc chỉ khoảng 2–5. Từ ngày 2, mỗi ngày có 40–117 ô đường bị đông hoặc tắc.
- Phạt đều mọi ô đường bằng κ (0,5 / 1 / 2) thì tổng thay đổi +7 / −89 / −356 phần: đường bộ vẫn cần dùng. Mỗi ngày cần một lựa chọn khác nhau, nên ứng viên b chọn bằng cách chạy thử ngày mai.
- Planner không thấy hệ quả của hôm nay lên ngày mai. Đó cũng là lý do E010 (tìm lâu hơn) và E014 (chọn xe theo ngày 1) thất bại.

**Thăm dò đã chạy trước khi viết file này** (seed 0, 12 đề practice + mock, so với champion):

| Cách | Thắng / thua | Tổng số phần |
|---|---|---|
| Rollout, ứng viên κ {0; 0,5; 1} | 7 / 4 (Q02 mất 1 loại theo ngày) | +97 |
| Rollout, ứng viên seed {0; 1; 2} | 9 / 3 | +61 |
| **Rollout, trộn (= E015b)** | **11 / 1** | **+107** |
| Chỉ theo hôm nay, ứng viên κ | 6 / 1 | +32 |
| **Chỉ theo hôm nay, ứng viên seed (= E015a)** | 8 / 2 | +79 |

Với 1 seed và 12 đề, nhiễu (±20 phần mỗi đề) quá lớn để tách phần đóng góp của rollout khỏi phần của "nhiều kế hoạch". Vì vậy cả hai ứng viên được đưa lên dev.

**Rủi ro:**
1. Rollout giả định trận một đội. Trong trận thật, lưu lượng chia cho số đội ([Q4](../../context/OPEN_QUESTIONS.md#q4)), nên phần ước lượng giao thông của ngày mai sai lệch khi có nhiều đội.
2. Planner nhanh cho ngày mai có thể xếp hạng kế hoạch khác với planner thật (vấn đề của E008).
3. Thời gian gấp khoảng 3 lần champion: Q03 tuần tự tối đa 6,4–7,1 giây mỗi ngày (21–24% của 30 giây).
4. E010 cho thấy tìm kiếm mạnh hơn theo điểm hôm nay có thể làm cạn nhiên liệu. E015a chỉ có 3 lựa chọn, nên rủi ro thấp hơn 2000 vòng, nhưng vẫn cần kiểm ở các tầng nhiên liệu thấp.

## 3. Dự đoán

1. Cả hai ứng viên: dev A + B W > L. Số phần / trần chặt tăng ≥ +0,01 ở A và B (E013: A 0,757, B 0,834).
2. E015b tăng số phần nhiều hơn E015a, nhất là ở tầng nhiên liệu thấp và trên các đề có nhiều tắc đường.
3. Loại theo ngày / trần không giảm quá 0,001.

## 4. Tiêu chí

Có hai ứng viên, nên ngưỡng p của dev được chia đôi theo Bonferroni.

- **Cổng dev, mỗi ứng viên:**
  - hợp lệ 100%; `capped_days = 0`; `depot_fallback_days` ≤ 1%;
  - `DEV_A` + `DEV_B` (trung bình 3 seed): W > L với **p ≤ 0,025**; không tầng nào thua nhiều hơn thắng;
  - mock W ≥ L. Practice chỉ báo cáo;
  - thời gian tuần tự trên practice + mock: ngày lâu nhất ≤ 50% `daySeconds`.
- **Chọn một ứng viên cho holdout:**
  - nếu cả hai qua dev: ứng viên có số phần / trần chặt trung bình của dev A + B cao hơn;
  - nếu chênh lệch < 0,002: chọn E015a, vì đơn giản hơn và không phụ thuộc giả định một đội.
- **Holdout** (seed 4001, đã phục vụ E011b và E013), mở **một lần** cho ứng viên được chọn: `HO_A` + `HO_B` W > L với p ≤ 0,05; không tầng nào thua nhiều hơn thắng.
- **Bác bỏ:** ứng viên trượt bất kỳ cổng nào. Nếu cả hai trượt dev, E015 bị bác bỏ.
- **Nếu qua:** kiểm trên server practice (cần người dùng đồng ý), rồi thăng hạng.

## 5. Thiết lập

- Champion: `planner_rr200_depot_guard_lam_beam`, kết quả dev, practice, mock và holdout lấy từ E013.
- `starts="0:0"` cho đúng kết quả của champion (có test). Không có `starts` thì code chạy đúng đường cũ.
- Mỗi ứng viên: 3 seed, `--jobs 6`, chạy bằng `bash`. Không lưới tinh chỉnh: κ = 0,5, 40 vòng cho ngày mai và 3 kế hoạch được cố định từ đợt thăm dò.

```bash
E=experiments/E015_multi_start_rollout/results
mkdir -p $E && cp experiments/E013_beam_starts/results/{dev,practice,mock,holdout}__planner_rr200_depot_guard_lam_beam.json $E/
C="-s planner --param iterations=200 --param depot=true --param rescue=true --param guard=true --param depot_lam=true --param beam=200"
A="$C --param starts='\"0:0,0:1,0:2\"'"
B="$C --param starts='\"0:0,0.5:0,0:1\"' --param rollout=40"
for S in dev practice mock; do
  eval python scripts/run_lab.py bench --set $S $A --seeds 0,1,2 --label planner_e015a_multi3 --out $E --jobs 6
  eval python scripts/run_lab.py bench --set $S $B --seeds 0,1,2 --label planner_e015b_roll3 --out $E --jobs 6
done
CH=planner_rr200_depot_guard_lam_beam
for N in planner_e015a_multi3 planner_e015b_roll3; do
  python scripts/run_lab.py compare $E/dev__$CH.json $E/dev__$N.json --prefix DEV_A --prefix DEV_B --by fuel_bin
  python scripts/run_lab.py compare $E/mock__$CH.json $E/mock__$N.json
done
for S in practice mock; do
  eval python scripts/run_lab.py bench --set $S $A --seeds 0 --label planner_e015a_serial --out $E/timing --jobs 1
  eval python scripts/run_lab.py bench --set $S $B --seeds 0 --label planner_e015b_serial --out $E/timing --jobs 1
done
# only for the one candidate chosen by section 4:
# eval python scripts/run_lab.py bench --set holdout <its params> --seeds 0,1,2 --label <N> --out $E --jobs 6 --reason "E015: thăng hạng"
# python scripts/run_lab.py compare $E/holdout__$CH.json $E/holdout__<N>.json --prefix HO_A --prefix HO_B --by fuel_bin
```

## Sửa đổi

**2026-11-02, trước khi có kết quả nào** (lần chạy đầu bị dừng ở 36/180 lượt vì phải tắt máy; chưa đọc kết quả nào).

- Đổi cách chạy dev, practice, mock từ `--jobs 6` trên máy cá nhân sang `bench --modal`: mỗi cặp (đề, seed) chạy trong một container riêng, 1 CPU (`src/lab/modal_bench.py`).
- **Hiệu chuẩn:** champion E013 chạy lại toàn bộ dev trên Modal cho kết quả **trùng khớp 180/180 lượt** (loại, loại theo ngày, số phần) với kết quả cục bộ của E013. Không ngày nào chạm chốt thời gian; ngày lâu nhất 12,2 giây.
- Cổng `capped_days = 0` được xét trên các lượt chạy Modal.
- Cổng thời gian vẫn đo **trên máy cá nhân**, tuần tự (`--jobs 1`), trên practice + mock như mục 5, vì CPU của Modal khác máy thi.
- Các lệnh ở mục 5 giữ nguyên, chỉ thay `--jobs 6` bằng `--modal`.
