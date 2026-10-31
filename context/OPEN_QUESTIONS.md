# Các điểm luật chưa thống nhất

Các chỗ mà đề không nói rõ, hoặc simulator hiểu khác đề. Xếp theo mức ảnh hưởng đến điểm.
Trước khi tối ưu solver dựa vào một hành vi trong danh sách này, hãy kiểm chứng nó trước.

Khi kiểm chứng xong một câu:
1. Lưu bằng chứng vào `docs/evidence/YYYY-MM-DD_<chủ_đề>.md`, theo [mẫu](../docs/evidence/README.md).
2. Sửa luật trong [rules.md](rules.md) và đổi nhãn sang `[Server YYYY-MM-DD]`.
3. Nếu simulator sai thì sửa simulator và thêm test.
4. Xoá câu đó khỏi file này.

Mọi thử nghiệm đều gửi dữ liệu thật lên server, nên cần người dùng đồng ý trước. Cách làm đã dùng ở
[2026-10-30_q10_rules_probe.md](../docs/evidence/2026-10-30_q10_rules_probe.md) hiệu quả:
1. Liệt kê mọi cách hiểu có thể có.
2. Thiết kế kế hoạch sao cho mỗi cách hiểu cho kết quả khác nhau, và kiểm điều này offline.
3. Nộp kế hoạch lên server.
4. So kết quả với replay ở từng bước.

Đã giải quyết ngày 30/10/2026: Q1 (đậu xe trên spot), Q2 (đếm lưu lượng theo xe) và Q8 (hướng đi). Xem [rules.md](rules.md).

<a id="q4"></a>
## Q4. Trong trận nhiều đội, lưu lượng chia cho bao nhiêu?

- **Đề:** lưu lượng là tổng của mọi đội, chia cho số đội. Tình trạng đường giống nhau cho mọi đội (§Đường bộ).
- **Đã biết:** ở chế độ practice tự chơi, mẫu số là 1, dù `players` = 19.
- **Chưa biết:** trong trận thật nhiều đội (hoặc chế độ `competitive`), "số đội" là số đội đang chơi trong trận hay một con số nào khác. Đối thủ đi trên đường nào thì đường đó sẽ tắc.
- **Ảnh hưởng: lớn trong trận thật.**
  - Trong trận, luôn dùng `traffics` mà server trả về cho ngày hiện tại.
  - Khi lập kế hoạch nhiều ngày, coi tình trạng đường các ngày sau là bất định, vì lượng xe của đối thủ không biết trước.
- **Đã biết thêm (2026-10-31, [tập dượt Q18](../docs/evidence/2026-10-31_live_rehearsal_q18.md)):** khi chỉ đội mình chơi trong trận 46 đội, mọi đường đều thông thoáng cả 7 ngày, dù lưu lượng của đội mình đủ để gây đông đúc nếu mẫu số là 1. Vậy mẫu số là số đội trong trận (≥ 5, phù hợp với 46), không phải số đội có chơi. Hệ quả: đối thủ chơi yếu hoặc bỏ cuộc thì đường thông hơn; simulator offline (mẫu số 1, chỉ mình mình) là trường hợp mọi đội đi giống mình.
- **Đã biết thêm (2026-10-31):** mọi đội xuất phát cùng chỗ; `players` trong `config` của Mock #14 là 46 (số đội trong trận). Chưa đội nào di chuyển trong Mock #14 nên chưa đối chiếu được ([bằng chứng](../docs/evidence/2026-10-31_live_match_flow.md)).
- **Cách kiểm:** dùng chế độ `competitive` (`/api/game/competitive/*`) hoặc trận Mock Contest #14 khi có nhiều đội. Đối chiếu `road_condition` trong replay (replay có frame của mọi đội) với tổng số bước lưu lại của mọi đội.

<a id="q7"></a>
## Q7. Nộp quá nhiều lần, và kế hoạch không hợp lệ

- **Đã kiểm (2026-10-31, [bằng chứng](../docs/evidence/2026-10-31_live_rehearsal_q18.md)):** ở trận thật, nộp đè được nhận (`200 {"ok": true, "day": d}`), và server chấm kế hoạch nộp sau cùng (`GET /actions` ghi `submit_count`). Thời gian phản hồi đo từ lúc ngày mở tới lần nộp cuối; có thể được làm tròn tới giây cho mỗi ngày (12,0 giây so với 11,0 giây đo được).
- **Chưa biết:**
  - Server trả gì khi kế hoạch không hợp lệ: mã lỗi ngay lúc nộp, hay nhận rồi bỏ qua.
  - Nộp bao nhiêu lần thì bị coi là "quá nhiều". Theo người dùng (2026-10-31, chưa có bằng chứng): không giới hạn số lần nộp, chỉ giới hạn theo tài khoản. `LiveMatch` nộp tối đa 2 lần mỗi ngày.
- **Ảnh hưởng: thấp.** Simulator kiểm mọi kế hoạch trước khi nộp.
- **Cách kiểm:** hỏi BTC về giới hạn số lần nộp. Có thể cố ý nộp một kế hoạch sai số bước ở một ngày của trận mock, sau khi đã nộp kế hoạch tốt.

<a id="q5"></a>
## Q5. Thiếu nhiên liệu lúc bắt đầu, nhưng được tiếp trong lúc rời ô

- **Đã biết:** nhiên liệu bị trừ ở bước tới ô mới. Xe tới ô có xe tiếp nhiên liệu thì được nạp đầy ngay ở bước đó, sau khi đã trừ.
- **Chưa biết:** đề nói "đưa ra chỉ dẫn di chuyển khi không đủ nhiên liệu là không hợp lệ". Nếu xe tuần tra không đủ nhiên liệu lúc bắt đầu, nhưng xe tiếp nhiên liệu tới ô đó trước khi nó rời đi xong, thì sao? Simulator coi là không hợp lệ.
- **Ảnh hưởng: thấp.** Solver chỉ cần không lập kế hoạch kiểu này.
- **Cách kiểm:** cần làm cạn bình của một xe. Q03 có `fuelLimits` = 161, tức khoảng 80 nước đi trên đồng bằng.

<a id="q3"></a>
## Q3. Có tính thêm bước `t = 0` vào lưu lượng không?

- **Đã biết:** tính các bước `t = 1 … S`, theo từng xe, kể cả xe tiếp nhiên liệu.
- **Chưa biết:** có tính thêm `t = 0` không. Nếu có, một xe kết thúc ngày trên ô đường sẽ bị đếm hai lần: ở `t = S` của ngày d và ở `t = 0` của ngày d+1.
- **Ảnh hưởng: thấp.** Chỉ ảnh hưởng khi xe qua đêm trên ô đường.
- **Cách kiểm:** cho một xe kết thúc ngày 1 trên một ô đường, rồi rời ô đó ngay đầu ngày 2. Chọn số bước sao cho chênh lệch 1 lượt đếm làm đổi tình trạng của ngày 3.

<a id="q6"></a>
## Q6. Nộp tổng số bước ít hơn `daySteps` có hợp lệ không?

- **Đề:** chỉ cấm nước đi vượt qua cuối ngày.
- **API_DOCS (đội tự viết):** tổng số bước phải bằng đúng.
- **Ảnh hưởng: thấp.** Solver luôn bù lệnh chờ ở cuối; simulator yêu cầu bằng đúng. Không cần kiểm.
