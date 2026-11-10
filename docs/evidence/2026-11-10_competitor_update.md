# Đối thủ một tuần sau: UMT 1 xuất hiện, Phenikaa 1 mạnh lên, mình tụt xuống khoảng hạng 3

- Ngày, server, chế độ: 2026-11-10, hexudon.hairbui76.id.vn, Practice Match #11 (49 đội) và Mock Contest #14 (48 đội).
- Cách làm: **chỉ đọc**.
  - `GET /manager/api/match` và `/manager/api/question` để tìm trận và đề mới;
  - `GET /api/game/practice/score` cho 49 đội × 8 câu (không có request lỗi);
  - `GET /api/game/practice/peer` của Phenikaa 1 (61) và UMT 1 (85) ở Q03, Q06, Q09.
  - Không nộp gì. Dữ liệu thô ở `runs/analysis/2026-11-10/` (gitignored).
- Điểm của mình: champion E019, seed 0, khớp server (kiểm 2026-11-03, sau đó đã reset để giấu).

## Quan sát

**Đề không đổi.**
- Không có trận hay đề mới.
- 17 đề (practice + mock) có `map`, `spots`, `fuelLimits`, `daySteps`, `daySeconds` và các ngưỡng giống hệt bản cache.
- Chỉ `teams` dài thêm 2 đội (practice 47 → 49, mock 46 → 48), vị trí xuất phát không đổi.

**Bảng practice** (ai cũng đủ loại cả trận và loại theo ngày, nên chỉ so số phần):

| Câu | Nhất | Nhì | Mình (E019) | Hạng nếu hiện điểm | Thua đội nhất |
|---|---|---|---|---|---|
| Q01 | UMT 1: 640 | IUH 1: 605 | 624 | 2 | −16 (−2,5%) |
| Q03 | UMT 1: 712 | Phenikaa 1: 709 | 673 | 4 (sau đội 13: 687) | −39 (−5,5%) |
| Q04 | Phenikaa 1: 674 | UMT 1: 659 | 651 | 3 | −23 (−3,4%) |
| Q06 | Phenikaa 1: 793 | UMT 1: 788 | 768 | 3 | −25 (−3,2%) |
| Q07 | Phenikaa 1: 874 | UMT 1: 854 | 862 | 2 | −12 (−1,4%) |
| Q08 | Phenikaa 1: 724 | UMT 1: 721 | 709 | 3 | −15 (−2,1%) |
| Q09 | Phenikaa 1: 745 | UMT 1: 735 | 719 | 3 | −26 (−3,5%) |
| Q10 | UMT 1: 737 | Phenikaa 1: 733 | 725 | 3 | −12 (−1,6%) |

Các thay đổi so với 2026-11-03:

- **Phenikaa 1 tăng ở mọi câu**: Q03 658 → 709, Q04 663 → 674, Q06 774 → 793, Q07 865 → 874, Q08 708 → 724, Q09 732 → 745, Q10 718 → 733.
- **UMT 1 (85)** là đội mới, top 2 ở mọi câu.
- **IUH 1** tăng mạnh, ví dụ Q03 436 → 654, Q07 579 → 846.
- **Phenikaa 2** đã giấu điểm, như mình.
- 11–17 đội có điểm mỗi câu, tuần trước là 2–7. Nhiều ID mới (6–27) không có tên trong `/manager/api/match/11`.
- `days_submitted` của UMT 1 và Phenikaa 1 là 55 ở mọi câu, tức một lượt 10 ngày (mình cũng 55 sau một lượt). Practice không đo thời gian (`cumulative_response_time` = 0), nên không biết họ dùng bao nhiêu thời gian tính.

**Theo ngày** (số phần của họ trừ số phần của mình):

| Câu | Phenikaa 1 | UMT 1 |
|---|---|---|
| Q03 | −1, −1, **+10**, +1, +5, +4, +4, +5, +6, +6 | +1, +4, +6, +3, +3, **+10**, +2, +2, **+10**, +1 |
| Q06 | +2, +4, 0, +4, −1, +1, **+8**, +6, +1, 0 | +2, +7, 0, −2, −4, +6, **+8**, +2, +2, −1 |
| Q09 | 0, −4, +4, **+11**, +3, +5, +5, −5, +4, +3 | +3, +1, +2, +6, +3, −2, +4, −3, +2, 0 |

- Ngày 1 gần như ngang nhau. Khoảng cách dồn ở **các ngày dài (180–228 bước)**: +6 tới +11 mỗi ngày.
- **Xe tiếp nhiên liệu.** UMT 1 dời xe tiếp nhiên liệu xa giữa các ngày (15–25 ô ở Q03, Q09); Phenikaa 1 dời 0–11 ô. Phenikaa 1 dùng xe số 1 (Q03), 0 (Q06), 2 (Q09); UMT 1 luôn dùng xe cuối, như mình.
- **Nhiên liệu cuối ngày ở Q03.**
  - Tổng xăng của Phenikaa 1 là 289–570, thường **thấp hơn** mình (335–579), ví dụ ngày 4: 289 so với 579.
  - Ở Q09, UMT 1 cuối ngày lại nhiều xăng hơn mình.
  - Vậy không có một quy luật xăng chung giữa hai đội.

## Kết luận

- Champion E019 giờ đứng khoảng **hạng 3** trên practice, thua đội nhất 1,4–5,5% số phần (tuần trước: hạng 2, thua 0–2,3%).
- Khoảng cách nằm chủ yếu ở các ngày dài, nơi xe phải nạp xăng giữa ngày. Hai đội dẫn đầu xử lý khác nhau: UMT 1 dời trạm xa mỗi ngày, Phenikaa 1 tiêu xăng mạnh hơn. Hai hướng đáng thử cho mình:
  1. Ứng viên trạm xa hơn: hiện chỉ có ô của xe hoặc 4 ô trung tâm trong nửa ngày đường.
  2. Bớt giữ xăng cuối ngày (điều kiện phải quay về được trạm).
- Practice không giới hạn thời gian, nên một phần khoảng cách có thể do họ tính lâu hơn mức một trận thật cho phép (30–45 giây mỗi ngày).
