# E023 — Protocol so sánh solver trên lô v3 (bước 3: chống overfit)

- Viết 2026-11-15, **trước khi** chạy bất kỳ solver nào ngoài `wait` và `greedy` (hai solver nhẹ, chỉ kiểm tra đường ống).
- Không server, không `holdout`/`lowho`/`final`, không probe 20261116. Không đổi lô, thiết kế v3, ngưỡng R-033. `TASK.md` (E020) không đổi.
- Sau khi chạy ứng viên đầu tiên không sửa mục 1–7; mọi thay đổi ghi ở mục "Sửa đổi".

## 1. Câu hỏi

Một solver (champion hoặc ứng viên) có hơn solver kia **một cách ổn định trên miền khảo sát**, hay chỉ hơn nhờ khớp với một lô cụ thể? Protocol này chỉ nói cách đo; nó không chọn ứng viên.

## 2. Lô và đơn vị phân tích

- Lô phát triển: `case_batch_v3_seed0`, fingerprint **d36d904f404db87c** (400 instance, 148 case). Đóng băng; lô khác fingerprint không so với nhau như một tập.
- **Đơn vị phân tích chính là case (148)**, không phải instance (400): 4 mức nhiễu của một map dùng chung hình học nên không độc lập. `compare --unit case` gộp mọi mức và seed của một case thành một cặp (trung bình tiêu chí; hợp lệ chỉ khi mọi instance và seed hợp lệ). Sign test báo trên 148 case, và theo lớp (L1 12, L2 72, L3 48, L4 16). Kết quả theo instance chỉ để đọc chi tiết, không làm bằng chứng.
- Thứ tự xếp hạng: hợp lệ → số loại udon cả trận → số loại theo ngày → số phần (PRODUCT.md). Không gộp điểm tự chế.

## 3. Phân tầng chống overfit

| Tầng | Dùng để | Quy tắc |
|---|---|---|
| `dev` = `v3_seed0` | phát triển, xem thoải mái | mọi thử nghiệm đều tính vào số lần thử |
| `practice`, `mock` | đối chiếu đề thật (8 + 8) | không thua champion |
| `holdout` hình học: `python experiments/E022_cases/batch.py --map-seed 1 --batch-id v3_holdout_seed1 --cases cases_v3_holdout.json` | xác nhận thăng hạng: 136 case tham số (L2 72, L3 48, L4 16), **map mới**; **352 instance** (L1 là map thật nguyên bản nên không có hình học mới và đã bị bỏ khỏi file case) | **Chưa sinh** (`cases_v3_holdout.json` chỉ là danh sách case, không có map). Chỉ sinh khi thăng hạng; được bảo vệ bằng mã (`src/lab/holdout.py`): xem mục 3a |
| `fresh` tham số | kiểm tra trên vùng tham số chưa nằm trong 148 case | 48 case rút iid bằng `design.draw` với seed mới (đặt khi cần, ghi vào nhật ký trước khi sinh); chạy khi cần báo khoảng cách tổng quát hoá |

Giới hạn công bố: holdout hình học dùng lại cùng vector tham số, nên chỉ kiểm tra khái quát qua hình học/seed map, không qua không gian tham số; việc đó là của `fresh`. Các seed probe 20261115, 9001–9005, 20261201–05 đã bị nhìn thấy; 20261116 niêm phong.

### 3a. Cơ chế mở holdout (bắt buộc bằng mã)

1. **Một vòng = một tập ứng viên.** `run_lab.py holdout-lock --set case_batch_v3_holdout_seed1 --round <E###> --reason ... -s <champion> -s <candidate> ... [--label ..] [--seeds ..] [--seeds-for ..] [--param ..]` khóa **mọi** ứng viên của vòng trong một lệnh (solver, nhãn, tham số, seed, git sha, trên commit sạch) rồi ghi dòng SEAL vào `experiments/HOLDOUT_LOG.md`. Sau SEAL hoặc OPEN không khóa thêm được gì, kể cả nhãn mới.
2. `bench --set case_batch_v3_holdout_seed1 --round <E###> --reason ... -s ...`: chỉ nhãn đã niêm phong, khóa khớp từng chữ, cây sạch, chạy cả tập (không `-q`), mỗi nhãn mở một lần; dòng OPEN ghi **trước** khi chạy.
3. **Một cổng đọc duy nhất:** mọi đường nạp lô (`_batch_rows` và các hàm gọi nó) từ chối holdout được bảo vệ cho đến khi có OPEN đầu tiên. Web và `build_viewer.py` đi qua cổng này.
4. Mỗi holdout chỉ phục vụ **một vòng**; vòng sau dùng map seed kế (2, 3…). Trượt thì không chỉnh rồi mở lại.
5. **Kết quả phải đủ so với manifest** (không so với chính kết quả): `compare`/`gap` trên lô có manifest yêu cầu đúng tập instance và fingerprint của lô, cả hai phía; thiếu cùng một nhóm case ở hai phía cũng bị từ chối. Chạy `-q` được đóng dấu `partial`: `compare` chỉ nhận khi có `--partial-ok` (đầu ra ghi PARTIAL, không phải bằng chứng); `gap` không bao giờ nhận.
6. **`gap` yêu cầu cùng một cặp** (solver, tham số, seed) cho champion và cho ứng viên ở mọi tầng; khác một thứ là lỗi.

Giới hạn công bố: `HOLDOUT_LOG.md` là nhật ký thêm vào, người dùng sửa tay được; đọc file JSON bằng tay không bị chặn; dev chỉ có một map seed (0); `--cand-seeds` là seed của solver, không phải seed map; holdout dùng lại vector tham số (không gian tham số mới là việc của `fresh`). Cơ chế ngăn nhầm lẫn và tự lừa mình, không ngăn người cố tình gian lận.

## 4. Tiêu chí (mặc định, đặt trước)

Ứng viên so với champion:
- **Chấp nhận trên dev:** hợp lệ 100% trên 400 instance; trên 148 case W > L với sign test p ≤ 0,05; **không thua đa số** ở lớp nào (L1, L2, L3, L4); L1 (map thật) không thua đa số.
- **Tiêu chí 1–2:** số case thua ở `distinct` hoặc `cumulative` ≤ 2 trên L2–L4 và 0 trên L1 (ngưỡng mặc định, người dùng có thể đổi **trước** khi chạy ứng viên đầu tiên).
- **Thời gian:** ngày chậm nhất ≤ 30% `daySeconds`, đo trên laptop với `--jobs 1` (ngưỡng gợi ý của PRODUCT.md). Số đo trên cloud hoặc `--jobs` > 1 không dùng làm cổng.
- **Bác bỏ:** W ≤ L, hoặc không hợp lệ ở bất kỳ instance nào, hoặc thua đa số ở một lớp.
- **Holdout:** hợp lệ 100%, W ≥ L trên các case L2–L4.
- **Cờ đỏ tổng quát hoá** (báo cáo, không tự bác bỏ): tỉ lệ thắng dev và holdout chênh > 0,15, hoặc dấu của hiệu ở một lớp đảo chiều.

## 5. Solver ngẫu nhiên và thiết lập chạy

- Solver có seed: seed 0,1,2 cố định trước; trung bình theo case. `compare` **từ chối** kết quả thiếu instance, mức nhiễu hoặc seed, và bản ghi trùng (R-055); `--cand-seeds 0,1,2` bắt buộc ứng viên có đúng các seed đó.
- Báo cáo bốn tầng: `run_lab.py gap --tier dev B C --tier practice B C --tier holdout B C --tier fresh B C` liệt kê đủ bốn tầng (tầng chưa chạy ghi `not run` và báo cáo ghi chưa đầy đủ), cờ đỏ theo mục 4.
- Cùng ngân sách `time_limit` cho champion và ứng viên; ghi `--param` và git sha (`+dirty` thì không dùng quyết định).
- Lệnh mẫu (trên máy người dùng):

```bash
E=experiments/E023_solver_protocol/results
python scripts/run_lab.py bench --set case_batch_v3_seed0 -s <champion> --out $E --jobs 1
python scripts/run_lab.py bench --set case_batch_v3_seed0 -s <candidate> --seeds 0,1,2 --out $E --jobs 1
python scripts/run_lab.py compare $E/case_batch_v3_seed0__<champion>.json $E/case_batch_v3_seed0__<candidate>.json --unit case --by layer
```

## 6. Nhiễu giao thông (R-052)

Nhiễu v1 là **ngoại lực tổng hợp dùng để stress**, không phải lưu lượng đối thủ khả thi. Ở mức `heavy`, 38 hàng ngày của 7 case (K004, K005, K019, K024, K033, K034, K053) vượt cận ngân sách tải; kết luận không được diễn giải thành "tải của đối thủ thật". Báo cáo luôn có thêm **một bảng độ nhạy** bỏ 7 case đó (và tất cả `heavy`); kết luận chính không được đảo chiều giữa bảng đầy đủ và bảng độ nhạy, nếu đảo thì ghi rõ.

## 7. Không thuộc protocol này

Không chọn champion/ứng viên; không chạy `planner` hay solver nặng ở bước viết protocol; không đối chiếu server (cần người dùng đồng ý và thông tin kết nối); không thêm map seed ngoài holdout đã mô tả; không tuyên bố phủ toàn miền luật VN.

## Sửa đổi

- 2026-11-15, **trước khi chạy ứng viên nào** (sau REVIEW R-054 đến R-057): thêm mục 3a (cơ chế mở holdout bằng mã); sửa lệnh sinh holdout sang `cases_v3_holdout.json` (136 case, 352 instance, không L1); thêm kiểm tra đủ instance/seed và `--cand-seeds`; thêm báo cáo `gap`; `--unit case` chỉ nhận `--by layer`. Hash cũ của protocol: `96198dd68b9c0fd3bde5d1cc70eeaf46d2ada3326b4458f5b7840503495c38b3`.
- 2026-11-15, **trước khi chạy ứng viên nào** (sau REVIEW vòng 11: R-054 blocker, R-055 blocker, R-056 major): viết lại mục 3a (một vòng một tập ứng viên có SEAL, một cổng đọc, kết quả đủ so với manifest, `--partial-ok`, `gap` cùng cặp solver; giới hạn công bố). Hash cũ của protocol: `0c8e75951f887fa7a2cf73fa29ceb7494fda301111f3d29265db4b7168a3341b`.
