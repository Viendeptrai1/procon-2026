# E034: báo cáo vòng quyết định (dev + lowtune, seed 0–5)

> **Code đã gỡ khỏi nhánh** khi dọn repo ngày 19/11/2026 (thí nghiệm bị bác). Bản còn code để chạy lại: commit
> `0591f68` trên nhánh `codex/remote-benchmark-seed0` (`git checkout 0591f68`).

**Kết luận: BÁC BỎ.** Theo map 30 W / 45 L / 15 T (p = 0,11), số thua nhiều hơn số thắng.

| # | Tiêu chí | Kết quả | Đạt |
|---|---|---|---|
| 1 | Hợp lệ 100% | 540/540 | ✓ |
| 2 | Không map nào giảm C1 | không map nào | ✓ |
| 3 | Tổng C2 không giảm ở tầng nào | A 0, B +2, S 0, LOW −1 | ✗ |
| 4 | Theo map: thắng > thua, p ≤ 0,05 | 30 W / 45 L | ✗ |

- Theo instance 139 W / 173 L. Số phần: A −0,05%, B +0,13%, S −0,07%, LOW −0,10%. Tổng thời gian ×1,30.
- C2 dao động ở chính các map hay dao động (DEV_A28, DEV_A32, DEV_B10, LT_B02): lên 3 lần, xuống 4 lần.
- Phương án khác phương án 1 vẫn được chọn ở 1439/4470 ngày (32%). Kế hoạch ngày mai được giữ lại hầu như không có
  ích: chỉ thắng ở 134/3930 lần thử (3%).
- Diễn giải: dùng 2 seed và biên độ 1% không làm phần "ngày mai" bớt nhiễu đủ để chọn tốt hơn. Kế hoạch ngày mai từ
  planner nhanh (40 vòng) kém hơn kế hoạch dựng mới mỗi ngày (200 vòng), nên hầu như luôn thua.
- Không làm bước 2 (chơi thử tới hết trận) trên nền này. Nếu quay lại hướng chấm điểm tương lai, cần planner chơi thử
  mạnh hơn hẳn, không chỉ thêm seed.

## Phân tích nguyên nhân (theo từng ngày)

Tìm ngày đầu tiên E034 và E019 cho kết quả khác nhau, ở 361 trận có khác biệt:

- **E034 giữ phương án 1 ở 220/361 ngày đó.** Tức là ngày đó E019 đã đổi sang phương án khác, còn E034 từ chối đổi vì
  luật biên độ. Ngày đó E034 kém hơn ở 210 trận, hơn ở 150 trận (trung bình −0,30 phần). Các ngày sau không bù lại:
  trong 210 trận bị kém hôm đó, chỉ 61 trận gỡ lại được cả trận.
- **Trận càng ít đổi phương án thì càng thua:** đổi < 25% số ngày: 36 W / 65 L; đổi 25–50%: 65 W / 73 L; đổi ≥ 50%:
  38 W / 35 L.
- Ứng viên `carry` được chọn ở 50 ngày khác biệt, nhưng tính chung chỉ thắng 134/3930 lần thử.
- Thời gian mỗi trận ×1,31 (trung vị).

**Kết luận:** giả thuyết sai ở tiền đề. Việc E019 đổi sang phương án khác nhìn chung **có ích**, dù mỗi lần chỉ thêm
được vài phần. Biên độ 1% của số phần hai ngày (khoảng 1–3 phần) lớn hơn phần lợi thật của phần lớn các lần đổi, nên
luật biên độ chặn mất các lần đổi tốt. Lấy min theo 2 seed khiến cách chấm thêm bi quan. Nhiễu đo được khi đổi seed
(233/270 trận khác kết quả) là nhiễu của cả lộ trình trận đấu, không chứng minh được rằng bước chọn phương án mỗi ngày
là chỗ gây hại. Hướng "chọn ít nhiễu hơn" không nên tiếp tục bằng cách làm cho việc đổi phương án khó hơn.
