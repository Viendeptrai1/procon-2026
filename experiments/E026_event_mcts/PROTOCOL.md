# E026 — MCTS toàn đội theo sự kiện: ba baseline

## Giả thuyết và phạm vi

MCTS điều phối thử nhánh có thể cải thiện greedy; beam trong rollout hoặc tìm lại suffix có thể tăng chất lượng trên cùng giới hạn thời gian nhưng giảm số lần thử. Không giả định thắng E013/E019. Chỉ dev case_batch_v3_seed0, fingerprint d36d904f404db87c, 400 instance / 148 case, solver seed 0. Không mở holdout/fresh/final/lowho. Không dùng dữ liệu traffic ngày sau. Chỉ tối ưu phần còn lại của ngày hiện tại, không rollout ngày mai.

## State/action/physics

State gồm JointState E024 (tick, vị trí, pending move/fuel, kho, mask lấy từng xe, loại/phần), các lệnh đường đi đã cam kết còn lại, điểm tiếp tế và xe chưa được giao việc. Giao mục tiêu cho từng xe rảnh không làm tăng tick. Khi đã gán đủ, tất cả xe di chuyển đồng thời đến sự kiện có xe tuần tra cần quyết định tiếp. Lệnh xuất ra vẫn là direction/wait theo luật. Tái dùng kernel DayContext đã differential-test, không gọi tìm kiếm beam E024 hay E013/E019.

Một xe tiếp tế cuối danh sách, giữ nguyên cả trận như E024. Mỗi ngày xe tiếp tế chọn một điểm trong tập: chỗ xuất phát, medoid spot, medoid xe tuần tra (loại trùng). Xe đến đó rồi đứng hết ngày; không mô hình tiếp tế di động. Xe tuần tra có thể ghé trạm, chờ tới lúc được nạp, rồi tiếp tục. Không bảo đảm mọi xe đều có thể tới trạm.

Hành động udon/refuel dùng ba họ tuyến: nhanh nhất, step+2*fuel, fuel-first (hệ số 1e6, lớn hơn tối đa step của đường đơn trong map luật). Chi phí ô xuất phát, lọc bằng thời gian còn lại và fuel hiện tại. Đây là tập ứng viên, không phải toàn bộ đường Pareto; không tính lợi ích nạp xăng giữa một macro đang đi. Simulator vẫn thực hiện mọi thu/nạp tự động, kể cả tại ô nguồn khi đang di chuyển. Các spot đều có thể được mở; UCT progressive widening, xen kẽ thứ tự heuristic và chọn ngẫu nhiên nhánh chưa mở. WAIT một tick luôn được thử, nên không cam kết chờ tới hết ngày.

## Ba cấu hình đã chốt

- mcts_greedy: UCT + rollout greedy, xác suất 0.2 chọn ngẫu nhiên trong 3 hành động đầu.
- mcts_beam_rollout: thay completion bằng beam sự kiện width=3, branching=3, depth=2 quyết định, sau đó greedy tới hết ngày. Không phải beam đầy đủ toàn horizon.
- mcts_beam_polish: dùng 75% số vòng, tối đa 70% ngân sách cho MCTS+greedy; phần còn lại beam depth=6 trên gốc và tối đa 3 prefix khác từ rollout tốt. Giữ nguyên prefix, tìm lại suffix; không phải đổi tùy ý toàn bộ tuyến. Chưa cam kết dùng hết phần thời gian dư.

Tất cả iterations=128 (trần), exploration=0.2, refuel_count=1, time_fraction=0.3, time_limit=3 giây/ngày, seed=0. Thời hạn mềm min(3,0.3*daySeconds), gồm dựng context và tìm kiếm; kiểm tra cuối bằng simulator có overhead. Nếu hết vòng thì dừng sớm, không đợi hết giờ. Đây là cùng giới hạn thời gian/vòng, không cùng số phép tính hoặc đúng bằng compute. Không chỉnh cấu hình theo pilot.

Mỗi thuật dựng cùng greedy đầu ngày và giữ incumbent all-wait hợp lệ. Chỉ thay incumbent khi bộ ba (loại mới cả trận, loại hôm nay, số phần) tốt hơn theo từ điển. UCT dùng scalar mixed-radix chuẩn hóa [0,1] bảo toàn thứ tự của từng kết quả cuối ngày; trung bình kỳ vọng scalar KHÔNG bảo đảm tối ưu kỳ vọng từ điển. Mục tiêu chọn kế hoạch cuối vẫn so tuple chính xác. Giữ phương án hoàn chỉnh tốt nhất, không ghép các đoạn không tương thích.

## Đánh giá và quyết định

Pilot kỹ thuật 6 case phát triển (K012_heavy, K024_heavy, K026_quiet, K085_mid, K091_mid, K097_mid), ngày đầu; bổ sung cả trận cho case ngắn. Pilot không xếp hạng, không dùng sửa tham số. Điều kiện đưa lên server: test qua, pilot hợp lệ, internal score khớp simulator; đủ chẩn đoán.

Chạy jobs=1, cùng host/Python, đủ 400 instance mỗi cấu hình ×seed0 =1200 lượt giải. Không chạy lại E013/E019. So W/L/T theo 148 case (trung bình mức traffic), từng lớp, loại/ceiling và phần/bound. Báo cả số mất loại ngày, cap, thời gian p50/p95/max. Bổ sung độ nhạy bỏ heavy và 7 case heavy stress như runner cũ. So E013/E019 đã lưu chỉ là tham chiếu khác môi trường, không dùng để suy tỷ lệ tốc độ.

Diagnostics từng ngày: observation/seen/actions để replay, điểm greedy và cuối, nguồn kế hoạch thắng, số vòng MCTS/rollout/beam, lượt thăm/giá trị nhánh trạm, số event/frame, đường điểm cải thiện theo giây. Không gọi completions là tổng số mô phỏng: beam_completions đếm riêng các completion nội bộ. Chỉ ghi đường cải thiện, không phải mọi mẫu anytime.

Xác nhận MCTS có ích khi tăng điểm so greedy trên nhiều ngày/case và lợi ích tương xứng runtime; hybrid chỉ đáng giữ khi cải thiện có hệ thống so mcts_greedy mà không mất tiêu chí ưu tiên cao. Nếu không cải thiện, báo kết quả âm; không đổi protocol để hợp thức hóa. Chưa có đối chứng rollout lấy mẫu độc lập trong gói ba solver này và chưa đo nhiều seed; không quy lợi ích riêng cho UCT hoặc kết luận chống overfit/thăng hạng.
