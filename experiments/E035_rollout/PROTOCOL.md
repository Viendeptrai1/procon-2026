# E035: rollout chơi thử ngày mai giống planner thật hơn

**Trạng thái:** khoá trước khi chạy, ngày 2026-11-19. **So với:** E033 (E019 + `meet=true`), cùng 6 seed 0–5 đã có
trong `results/arms/e033__*`. Nếu E033 không qua bước xác nhận `lowho`/`holdout`, kết quả E035 chỉ dùng để tham khảo.

## Giả thuyết

Rollout chấm mỗi phương án bằng "hôm nay + ngày mai", với ngày mai do một planner nhanh chơi thử: 40 vòng, 1 phương án,
không beam, **không hẹn đổ xăng**. Planner thật của E033 thì có hẹn gặp, beam, 5 phương án. Vì vậy rollout chấm sai
những trạng thái cuối ngày mà ngày mai planner thật xử lý tốt (ví dụ xe còn ít xăng nhưng được hẹn gặp). Cho planner
chơi thử giống planner thật hơn sẽ chọn phương án đúng hơn, và tăng số phần mà không mất loại.

## Bước 0: đo (chẩn đoán, không quyết định)

`python3 -m jpbench.rollout_probe --set tune --seeds 0 1`. Trận do E033 chơi, không giới hạn thời gian. Mỗi phương án
mà rollout chấm được chấm thêm bằng bản A, bản B, và **trọng tài** (planner thật của E033 lập ngày mai: 200 vòng, beam
200, 4 phương án + hẹn gặp, `complete` 8). Với mỗi ngày có ≥ 2 phương án, đếm:
- **trùng trọng tài:** phương án evaluator chọn có điểm trọng tài bằng điểm tốt nhất;
- **thiệt:** số ngày mất C1/C2 và số phần mất theo điểm trọng tài.

Dự đoán, ghi trước:
- Nếu rollout hiện tại trùng trọng tài ≥ 90% số ngày và thiệt < 0,5 phần/ngày, thì A/B khó có lợi rõ.
- Nếu A trùng trọng tài nhiều hơn rollout hiện tại ≥ 5 điểm phần trăm, A đáng chạy.

Kết quả bước 0 được báo cáo nhưng **không** thay tiêu chí dưới đây.

## Hai nhánh (độc lập, mỗi nhánh so với E033)

| Nhánh | Tham số thêm vào E033 | Ý nghĩa |
|---|---|---|
| `e035a` | `rollout_meet=true` | planner chơi thử được hẹn gặp (thêm 1 phương án sau phương án đầu) |
| `e035b` | `rollout_meet=true rollout=100 rollout_beam=50` | như A, thêm 100 vòng và beam rộng 50 |

## Tiêu chí (khoá trước khi chạy)

Đơn vị là map, gộp 6 seed (0–5) bằng cách cộng (C1, C2, C3) rồi so theo thứ tự từ điển. Chạy một mình, 30 trận song
song, như E033. Chấm: `python3 -m jpbench.arms results/arms --seeds 0,1,2,3,4,5 --base-arm e033 --only e035a,e035b`.

**Qua vòng dev** khi đạt cả 5 điều:
1. Hợp lệ 100% trên `dev` + `lowtune`.
2. Không map nào giảm C1.
3. Tổng C2 không giảm ở tầng nào (A, B, S, LOW).
4. Số map thắng > số map thua, sign test hai phía p ≤ 0,05, với ít nhất 8 map khác nhau.
5. Ngày chậm nhất ≤ 50% `daySeconds` trên laptop `--jobs 1`, đo trước khi thăng hạng.

**Bác bỏ** khi vi phạm 1–3 hoặc 5, hoặc số thua ≥ số thắng. Nếu cả A và B cùng qua, chọn bản rẻ hơn (A) trừ khi B
hơn A rõ (so trực tiếp B với A, cùng tiêu chí 4). Qua vòng dev thì mở `holdout` một lần như mọi lần.
