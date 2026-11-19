# E027: dựng lại quy trình của Akashi và Sendai (Procon 37 Nhật) theo luật VN

**Trạng thái: baseline để học hỏi và so sánh, chưa phải ứng viên thay champion.** Thí nghiệm này chưa có
PROTOCOL tiền đăng ký. Khi một ý tưởng ở đây được đem đi thử để thay E019, nó sẽ có PROTOCOL riêng.

## Cái gì được dựng lại

Code viết mới bằng Python từ mô tả thuật toán, không chép code của hai đội (hai repo gốc không có license).
Mô tả chi tiết nằm ở `docs/research/procon37_japan_top_teams.md` §5–6 và `SOLUTION.md` của Sendai.

| Phần | File | Lấy ý tưởng từ |
|---|---|---|
| Kế hoạch dạng **sự kiện**: ghé spot / hẹn xe xăng ở điểm dừng k; xe xăng có lịch điểm dừng + giờ đi. Bộ biên dịch ra lệnh đi, kiểm thời gian và xăng theo luật VN, cắt kế hoạch tại chỗ hết khả thi. Chấm điểm thu udon chính xác như simulator. | `src/solvers/jp_core.py` | Sendai §5 (sự kiện + compiler), Akashi §5.3, C013 ("mô phỏng tới chỗ hết khả thi rồi cắt") |
| Nhiều chế độ đường: Akashi 6 chế độ (thời gian / cân bằng / xăng / 3 mức đi xuyên spot), Sendai 3 chế độ (10000t+f, 10000f+t, 3t+4f). Dijkstra ngược từ đích. | `jp_core.DayGrid` | Akashi §5.3, Sendai §5 |
| Chèn rẻ nhất (xếp hạng sơ bộ theo lợi ích / số bước tăng thêm, compile thật theo lô), sửa xăng bằng cách chèn điểm hẹn, phá-dựng | `jp_core.greedy_insert`, `repair_fuel`, `ruin_recreate` | cả hai đội |
| **`akashi`**: SA 12 chu kỳ (mỗi chu kỳ hạ nhiệt `T0(1−c)²+Tmin`, quay về bản tốt nhất), ~18 kiểu biến đổi (trong tuyến, giữa tuyến, xe xăng, chế độ đường, phá-dựng). Giá trị `100000·Knew + 1500·Kday + 20·B` cộng phạt thiếu xăng cuối ngày. Chọn trong vài bản tốt nhất bằng `A0 + 0,75·S1 + 0,05·(S0−A0)` với S1 = kế hoạch ngày mai (kịch bản giao thông xấu hơn được tính trên map ≤ 16 spot). Chọn loại xe: thử từng vị trí của 1 xe xăng (và 0 xe nếu 2 bình đủ cả trận) trên ngày 1–2. | `src/solvers/jp_akashi.py` | Akashi §5.2–5.6 |
| **`sendai`**: danh mục 4 cấu hình (coverage, balanced, balls, balls_high), mỗi cấu hình chèn + phá-dựng với nhóm lời giải tốt. Mỗi ứng viên được **diễn thử tới hết trận** và so bằng (C1, C2, C3) cả trận, dưới giao thông thường và giao thông xấu; ứng viên thách đấu chỉ thay ứng viên chính nếu không làm giảm C1/C2 ở kịch bản nào. Chọn loại xe: mọi cách đặt 0–2 xe xăng, lọc bằng diễn thử nhanh rồi đánh giá kỹ top 3. Giữ kế hoạch ngày mai làm điểm xuất phát hôm sau. | `src/solvers/jp_sendai.py` | Sendai §3–4, §6, §9–10 |

**Không dựng lại:** 77 luồng / 3 máy và chia sẻ lời giải của Akashi; beam dựng lại tuyến của Akashi; 8 binary C++, phép lặp mẫu nhiều ngày của `planner_v10` và bộ chia CPU động của Sendai. Python đơn luồng nên số lần thử ít hơn hai đội hàng chục tới hàng trăm lần.

Mọi kế hoạch trước khi nộp được chạy lại bằng `HexudonSimulator`; nếu không hợp lệ thì lấy ứng viên kế tiếp, cuối cùng là đứng yên.

## Tham số chính

- `time_frac` (0,35): phần của `daySeconds` dùng mỗi ngày. Hoặc `time_limit` (giây) cố định.
- `kind_time` (12 / 15 s): ngân sách chọn loại xe.
- `akashi`: `T0` 300, `Tmin` 20, `cycles` 12, `w_short` 15, `future_weight` 0,75, `max_stops` 4.
- `sendai`: `profiles`, `gen_frac` 0,55 (phần còn lại cho diễn thử), `elite` 4, `max_refuel` 2.

## Kiểm tra trên máy dev (2 nhân, `time_limit=4`, chưa phải số liệu so sánh)

| Instance | `akashi` | `sendai` | E019 |
|---|---|---|---|
| K001_quiet | 20/200/635 | 20/200/653–658 | 20/200/730 |
| K091_mid | 8/**80**/297 | 8/**80**/312 | 8/78/323 |
| K069_heavy | 16/**106**/150 | 16/97/127 | 16/100/162 |
| K085_mid | 8/30/99 | 8/32/118 | 8/32/131 |

`tests/test_jp_solvers.py`: 60 kế hoạch ngẫu nhiên có điểm dừng và hẹn xe xăng, bộ biên dịch khớp simulator
về tính hợp lệ, số suất, loại và vị trí cuối ngày; xăng mô hình không bao giờ cao hơn thực tế. Cả hai solver
chơi trọn trận hợp lệ.

Hai lỗi đã sửa trong lúc dựng, ghi lại để khỏi lặp: (1) chèn rẻ nhất chỉ compile 10 ứng viên đầu bảng rồi
dừng → 45 suất ngày đầu K001 thay vì 84; (2) thưởng xăng còn lại 1/đơn vị ngang một suất → solver giữ xăng
thay vì ghé spot (đã hạ xuống 0,1).

## Chạy trên server

```bash
python3 scripts/register_jp_solvers.py          # một lần, nếu __init__.py chưa có akashi/sendai
pytest tests/test_jp_solvers.py -q
python3 scripts/run_lab.py bench --set case_batch_v3_seed0 -s akashi --jobs 30 --out experiments/E027_jp_rebuild/results
python3 scripts/run_lab.py bench --set case_batch_v3_seed0 -s sendai --jobs 30 --out experiments/E027_jp_rebuild/results
```
