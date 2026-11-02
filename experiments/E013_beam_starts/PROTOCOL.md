# E013: Beam search làm lời giải khởi đầu cho kế hoạch có trạm

Viết và commit file này **trước khi** chạy trên dev. Sau đó không sửa các mục 1–5; mọi thay đổi ghi ở mục "Sửa đổi".

## 1. Giả thuyết

So với champion E011b (`planner`, `iterations=200, depot, rescue, guard, depot_lam`), chỉ thêm `beam=200`. Trong kế hoạch có trạm, thêm hai lời giải khởi đầu dựng bằng **beam search theo từng xe**:

- một bản xếp hạng trạng thái theo thứ tự luật chấm (chuỗi mới, chuỗi mới hôm nay, số bước);
- một bản chỉ theo số phần.

Vòng phá rồi dựng lại chạy từ cả ba lời giải khởi đầu (chèn rẻ nhất, cùng hai bản beam). **Tổng số vòng vẫn là 200**, chia đều cho các lời giải khởi đầu. Kết quả là lời giải tốt nhất trong mọi lượt. Kế hoạch không trạm của chốt chặn không đổi.

## 2. Cơ chế

**Chẩn đoán (Q03 ngày 1).** Hai đội chọn xe giống nhau và xuất phát cùng chỗ.

| Cách giải | Số phần |
|---|---|
| Planner hiện tại (mọi seed; 2000 vòng; annealing; không giới hạn nhiên liệu) | 61–64 |
| Phenikaa 2 | 69 |
| OR-Tools tối ưu tiếp từ lời giải của planner (cận dưới tham khảo) | 65 |

- Ở Q03, Q06 và Q09, kho của mọi spot lớn hơn số xe tuần tra, nên bài toán tách được thành từng xe.
- Beam search cho một xe, độ rộng 2000, chỉ tối đa số phần: Q03 **70**, Q06 **57**, Q09 **57** (Phenikaa: 69, 57, 55).
- Kết luận: chèn rẻ nhất cộng phá rồi dựng lại kẹt ở cực trị địa phương vì nó tham lam; beam search duyệt thứ tự ghé có hệ thống hơn.

**Thử nghiệm phụ không hiệu quả** (ghi lại, không thành thí nghiệm):
- simulated annealing trong vòng phá rồi dựng lại (`anneal`): Q03 ngày 1 ra 62 ở mọi nhiệt độ;
- tìm kiếm cục bộ relocate (`relocate`): bằng hoặc kém hơn, chậm gấp đôi.

Cả hai tham số còn trong code, mặc định tắt.

**Đã chạy thử trước khi viết file này** (seed 0, chỉ trên các đề đã dùng để gỡ lỗi):

| Thời điểm | Q03 | Q06 | Q09 |
|---|---|---|---|
| Ngày 1, beam 500, trước khi chia ngân sách | 67–69 | 55 | 52 |
| Cả trận, beam 200, chia ngân sách (champion 673 / 733 / 681) | **657** | **743** | **711** |

- Thời gian (seed 0, chạy tuần tự): DEV_A24 2,7 giây, DEV_S01 7,5 giây mỗi ngày lâu nhất.
- Độ rộng 200 được chọn vì thời gian: độ rộng 500 đưa DEV_S01 và DEV_S05 lên khoảng 9 giây, quá sát chốt 12 giây khi chạy song song.

**Rủi ro:**
1. Chia 200 vòng cho 3 lời giải khởi đầu thì mỗi lượt tìm kiếm ngắn hơn. Thấy ở Q03 (−16).
2. Beam tham lam theo từng xe (các xe sau nhận phần còn lại), nên có thể dồn chuỗi khó cho xe cuối.
3. Thời gian tăng khoảng 1,5–2 lần.

## 3. Dự đoán

1. Dev A + B: W > L. Số phần / trần chặt tăng ≥ +0,01 ở cả A và B (E011: A 0,740, B 0,824).
2. Loại theo ngày / trần không giảm quá 0,001.
3. Thắng chủ yếu nhờ `servings`. Thua tập trung ở các đề nhiên liệu thấp (giống Q03).

## 4. Tiêu chí

- **Chấp nhận (cổng mặc định):**
  - hợp lệ 100%; `capped_days = 0`; `depot_fallback_days` ≤ 1%;
  - `DEV_A` + `DEV_B` (trung bình 3 seed): W > L với p ≤ 0,05; không tầng nào thua nhiều hơn thắng;
  - mock W ≥ L. Practice chỉ báo cáo;
  - thời gian tuần tự trên practice + mock ≤ 50% `daySeconds`;
  - holdout (seed 4001, mới phục vụ E011b) mở một lần cho ứng viên: `HO_A` + `HO_B` W > L với p ≤ 0,05; không tầng nào (6 đề mỗi tầng) thua nhiều hơn thắng.
- **Bác bỏ:** vi phạm bất kỳ điều kiện nào.
- **Nếu qua:** kiểm trên server practice (cần người dùng đồng ý), rồi thăng hạng.

## 5. Thiết lập

- Champion: `planner_rr200_depot_guard_lam`. Lấy dev, practice, mock từ E011 và holdout từ E011b. Với `beam=0`, code mới cho đúng kết quả cũ: Q06 733 và Q09 681 seed 0 trùng E011; có test so sánh beam=0 với mặc định.
- Ứng viên: champion cộng `--param beam=200`, label `planner_rr200_depot_guard_lam_beam`, 3 seed, `--jobs 6`, chạy bằng `bash`.
- Không lưới tinh chỉnh.

```bash
E=experiments/E013_beam_starts/results
mkdir -p $E && cp experiments/E011_depot_lambda/results/{dev,practice,mock}__planner_rr200_depot_guard_lam.json $E/ && cp experiments/E011b_depot_lambda_retest/results/holdout__planner_rr200_depot_guard_lam.json $E/
P="-s planner --param iterations=200 --param depot=true --param rescue=true --param guard=true --param depot_lam=true --param beam=200"
for S in dev practice mock; do
  python scripts/run_lab.py bench --set $S $P --seeds 0,1,2 --label planner_rr200_depot_guard_lam_beam --out $E --jobs 6
done
C=planner_rr200_depot_guard_lam; N=planner_rr200_depot_guard_lam_beam
python scripts/run_lab.py compare $E/dev__$C.json $E/dev__$N.json --prefix DEV_A --prefix DEV_B --by fuel_bin
python scripts/run_lab.py compare $E/mock__$C.json $E/mock__$N.json
for S in practice mock; do
  python scripts/run_lab.py bench --set $S $P --seeds 0 --label beam_serial --out $E/timing --jobs 1
done
# only if every gate above passes:
python scripts/run_lab.py bench --set holdout $P --seeds 0,1,2 --label $N --out $E --jobs 6 --reason "E013: thăng hạng"
python scripts/run_lab.py compare $E/holdout__$C.json $E/holdout__$N.json --prefix HO_A --prefix HO_B --by fuel_bin
```

## Sửa đổi
