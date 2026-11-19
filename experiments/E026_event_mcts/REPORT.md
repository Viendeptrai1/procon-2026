# E026 — kiểm tra ba baseline MCTS

Đã triển khai mcts_greedy, mcts_beam_rollout, mcts_beam_polish. Dùng chung state sự kiện, ba họ tuyến và simulator; giới hạn tiếp tế cố định trong ngày như PROTOCOL. Chưa chạy đủ 400 trên server, chưa đánh giá thăng hạng. E024/E025 và các kết quả cũ giữ nguyên.

## Kiểm tra

- Toàn repo chính: 388 test đạt, 280,23 giây; một warning dependency requests có từ môi trường.
- 33 test mới: random macro paths đối chiếu từng frame với simulator, nguồn chi phí đường đi, fuel, pickup/refill, thời điểm sự kiện, ba chế độ qua nhiều ngày, incumbent và tiny deadline.
- Gói tách riêng: 68 test MCTS + kernel E024 đạt.
- Verify bundle: 400 file dev đúng fingerprint; nguồn, protocol, logging helper và cận được băm. Không chứa .env hay tập niêm phong.
- Runner cuối: một instance đủ 10 ngày cho mỗi profile, tất cả hợp lệ và PARTIAL. Resume giữ đúng ba record checkpoint, không chạy lại. Đây là smoke kỹ thuật, không dùng xếp hạng.

## Pilot ngày đầu: sáu case, ba solver

18/18 lượt hợp lệ, 16/18 lượt cải thiện greedy khởi tạo theo bộ ba ưu tiên. Ngân sách tối đa 3 giây/ngày, 128 vòng; polish dành 75% số vòng / 70% thời gian cho cây. Thời gian là soft cap, còn chi phí kiểm nghiệm và ghi chẩn đoán. Pilot chạy cùng lúc với kiểm tra repo nên không dùng để kết luận tốc độ.

| Case | Solver | Greedy đầu | Cuối | Vòng MCTS hoàn tất |
|---|---|---|---|---:|
| CASE_K012_heavy | mcts_greedy | 14/14/22 | 16/16/18 | 128 |
| CASE_K012_heavy | mcts_beam_rollout | 14/14/22 | 16/16/19 | 106 |
| CASE_K012_heavy | mcts_beam_polish | 14/14/22 | 16/16/18 | 96 |
| CASE_K023_quiet | mcts_greedy | 15/15/34 | 15/15/40 | 73 |
| CASE_K023_quiet | mcts_beam_rollout | 15/15/34 | 15/15/41 | 27 |
| CASE_K023_quiet | mcts_beam_polish | 15/15/34 | 15/15/41 | 46 |
| CASE_K026_mid | mcts_greedy | 15/15/146 | 15/15/146 | 14 |
| CASE_K026_mid | mcts_beam_rollout | 15/15/146 | 15/15/146 | 5 |
| CASE_K026_mid | mcts_beam_polish | 15/15/146 | 15/15/148 | 9 |
| CASE_K085_mid | mcts_greedy | 8/8/26 | 8/8/29 | 128 |
| CASE_K085_mid | mcts_beam_rollout | 8/8/26 | 8/8/30 | 97 |
| CASE_K085_mid | mcts_beam_polish | 8/8/26 | 8/8/29 | 96 |
| CASE_K091_mid | mcts_greedy | 8/8/29 | 8/8/31 | 128 |
| CASE_K091_mid | mcts_beam_rollout | 8/8/29 | 8/8/31 | 107 |
| CASE_K091_mid | mcts_beam_polish | 8/8/29 | 8/8/31 | 96 |
| CASE_K097_mid | mcts_greedy | 16/16/36 | 16/16/53 | 50 |
| CASE_K097_mid | mcts_beam_rollout | 16/16/36 | 16/16/48 | 19 |
| CASE_K097_mid | mcts_beam_polish | 16/16/36 | 16/16/47 | 37 |

K097 là ví dụ âm: MCTS thuần 53 phần, beam rollout 48 và beam polish 47, cùng đủ16 loại. K026: polish148 phần, hai bản còn lại146. Không chọn cấu hình thắng theo pilot nhỏ hoặc chỉnh tham số theo các số này.

## Giới hạn cần đọc khi phân tích

Cùng trần thời gian và số vòng không có nghĩa cùng lượng tính toán đã dùng. Beam hoàn thành nông depth2/6 rồi greedy, không tìm toàn horizon bằng beam. UCT dùng reward mixed-radix chuẩn hóa: bảo toàn thứ tự hai nghiệm hoàn chỉnh nhưng kỳ vọng reward không tương đương ưu tiên từ điển theo rủi ro. Đáp án cuối luôn chọn theo tuple chính xác. Kế hoạch đầu và mọi ứng viên thắng phải hoàn thành cả ngày; giữ kế hoạch đầu nếu không cải thiện.

Tiếp tế một trạm, đường đi chỉ ba họ, không biết traffic ngày sau, không tối ưu vị trí cuối ngày. Có thể kém E013/E019 dù vượt greedy riêng. Chưa có đối chứng lấy mẫu không cây hay nhiều seed; chưa thể tách riêng lợi ích UCT. Sau lượt400 cần phân tích loại-ngày trước số phần, cap, số vòng, nguồn kế hoạch và điểm tốt nhất theo thời gian.

Giao qua tools/remote_benchmark/e026 trên nhánh codex/remote-benchmark-seed0. Xem README của gói để pull, chạy CPU jobs1, resume và tải kết quả về dự án chính.
