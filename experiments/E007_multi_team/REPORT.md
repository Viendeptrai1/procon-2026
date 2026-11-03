# E007: Champion khi nhiều đội cùng chơi, báo cáo đo lường

- **Loại: đo lường**, không phải ứng viên thăng hạng. Câu hỏi: E015c giả định chơi một mình khi chạy thử ngày mai. Khi lưu lượng đường bị chia cho nhiều đội như trận thật, E015c có còn hơn E013 không?
- Cách đo: `src/lab/multi.py` (commit `6e250c2`) cho nhiều đội chơi cùng bản đồ; mỗi đội có xe và kho riêng, lưu lượng cộng lại rồi chia cho số đội. Script: [e007_probe.py](e007_probe.py), chạy trên Modal qua script scratch `mdiag.py`; dữ liệu thô: [rows.json](rows.json).
- Bộ đề: `tune` (30) + practice (8), seed 0. Đội của mình lần lượt là E015c và E013, cùng một nhóm đối thủ:
  - N = 1: chơi một mình;
  - N = 2: thêm E013 (seed 7);
  - N = 4: thêm E013 (seed 7, 8) và `greedy_sf`;
  - N = 6: thêm E013 (seed 7, 10), E015c (seed 9) và hai `greedy_sf`.

## Kết quả

| Số đội | E015c so với E013 (W / L / T) | p | Số phần | Hạng trung bình E015c / E013 |
|---|---|---|---|---|
| 1 | 29 / 6 / 3 | 0,0001 | +1,20% | 1,00 / 1,00 |
| 2 | 22 / 14 / 2 | 0,24 | +0,30% | 1,21 / 1,32 |
| 4 | 25 / 10 / 3 | 0,017 | +0,56% | 1,50 / 1,68 |
| 6 | 26 / 8 / 4 | 0,003 | +0,56% | 2,08 / 2,32 |

## Kết luận

- **E015c không sụp khi có nhiều đội.** Nó vẫn hơn E013 ở mọi kịch bản và có hạng trung bình tốt hơn.
- Lợi thế co lại khoảng một nửa: từ +1,2% khi chơi một mình xuống +0,3–0,6%. Đúng như rủi ro đã ghi ở E015: phần chạy thử ngày mai đoán tắc đường như khi chơi một mình.
- Yếu nhất khi có **đúng một đối thủ mạnh** (N = 2, p = 0,24): đối thủ dùng cùng các tuyến, nên lưu lượng thật lệch nhiều nhất so với dự đoán.
- Hướng cải thiện nếu cần: ước lượng lưu lượng của đối thủ từ tình trạng đường server gửi mỗi ngày, rồi dùng nó khi chạy thử ngày mai. Đây là việc chỉ nên làm khi biết số đội mỗi trận ([Q4](../../context/OPEN_QUESTIONS.md#q4)).
