# 04 — `lookahead`: luyện kim nhìn trước ngày mai

**Code:** `LookaheadTeam` trong `src/arena/teams/lookahead.py` (kế thừa `AnnealTeam`, **không sửa** `anneal.py`).
Thay chỗ đội yếu nhất `giai_dau_v1` là `dijkstra:k=0,prio=servings` (hạng TB 17,4/20).

Tham số: `lookahead:k=<auto|0|1|2>,prio=<types|servings>,budget=<giây>,w=<điểm phạt>`.

Phần lõi giống hệt `anneal` (`03_luyen_kim.md`): lời giải đầu bằng Dijkstra tham lam, 6 phép biến đổi lộ trình, chấm điểm bằng simulator, nhiệt độ 300 → 3, giữ phương án tốt nhất. Chỉ khác 3 chỗ.

## 1. Chọn xe tiếp nhiên liệu bằng chạy thử mọi cách chọn

`anneal` lấy "xe ở giữa nhất" làm xe tiếp nhiên liệu, rồi chỉ thử k = 0, 1, 2. Ở Q01 và Q03, luật này chọn đúng phương án tệ nhất.

`lookahead` thử **mọi tổ hợp**:

```text
với k = 0, 1, 2:
    với mọi cách chọn k xe trong n xe:
        chạy thử cả trận bằng Dijkstra tham lam, 2 kịch bản:
            (a) đường luôn thông thoáng
            (b) ngày 1 thông thoáng, từ ngày 2 mọi ô đường đều đông
        điểm = cộng (số loại cả trận, tổng loại theo ngày, số phần) của 2 kịch bản
chọn điểm cao nhất; hoà thì giữ phương án thử trước (ít xe tiếp NL hơn)
```

n = 5 có 1 + 5 + 10 = 16 tổ hợp. Mất 0,7–2 giây, chỉ chạy một lần trước trận.

| Đề | Xe tiếp NL (anneal) | Xe tiếp NL (lookahead) |
| --- | --- | --- |
| Q01 | 0 | 3 |
| Q03 | 4 | 1 |
| Q04 | 1 | 0 |
| Q06 | 4 | 0 |
| Q07 | 1 | 1 |
| Q08 | 3 | 1 |
| Q09 | 4 | 0 |
| Q10 | 1 | 0 |

Số xe tiếp nhiên liệu vẫn là 1 ở mọi đề. Chỉ **xe nào** làm việc đó là thay đổi.

## 2. Phạt nếu cuối ngày để mất loại cho ngày mai

Số step của từng ngày đã biết từ đầu trận. Khi chấm một phương án của hôm nay:

```text
nếu không phải ngày cuối:
    đặt các xe tuần tra ở chỗ dừng cuối ngày, đồng hồ = 0
    xe đứng sẵn ở điểm udon -> loại đó coi như có
    lặp: xe có đồng hồ nhỏ nhất chọn điểm GẦN NHẤT của một loại CHƯA AI NHẬN,
         nếu tới kịp trong 90% số step ngày mai (dự phòng đường ngày mai tắc hơn);
         nhận loại đó, cộng thời gian đi vào đồng hồ của xe
         không còn điểm nào tới kịp -> xe đó nghỉ
    mất = tổng số loại - số loại đã nhận
    điểm -= 50.000 × mất
```

Mức 50.000 nằm giữa hai mức của điểm ngày:
- nhỏ hơn 1 loại chắc chắn hôm nay (100.000), nên không đánh đổi loại hôm nay lấy khả năng ngày mai;
- lớn hơn mọi số phần trong ngày (100/phần), nên sẵn sàng bỏ vài phần để dừng ở chỗ tốt hơn.

Đây là cách sửa lỗi Q01 ngày 6 (chỉ 69 step), khi `anneal` không tới kịp 1–2 loại và tụt hạng.

Bản đầu tiên chỉ hỏi "mỗi loại có xe nào tới được không", tính riêng từng xe. Trong một giải thử, khoản phạt này **không bật lần nào**: 3 xe đứng rải rác thì loại nào cũng có xe tới được. Nhưng để lấy đủ 20 loại, mỗi xe phải đi lần lượt nhiều điểm. Bản hiện tại cho các xe **chia nhau** nhận loại và cộng dồn thời gian, nên sát thực tế hơn.

Ví dụ Q01, cuối ngày 5 (ngày 6 chỉ có 69 step): lời giải tham lam ban đầu để mất 2–3 loại cho ngày mai, còn phương án luyện kim được nộp thì mất 0. Ước lượng vẫn bỏ qua xăng, kho và tắc đường ngày mai, nên không bảo đảm chắc chắn.

## 3. Đổ xăng cuối ngày theo nhu cầu ngày mai

`anneal`: xe tiếp nhiên liệu tới cạnh xe tuần tra **ít xăng nhất**.
`lookahead`: tới cạnh xe tuần tra **thiếu nhiều nhất so với nhu cầu ngày mai**:

```text
nhu cầu = 0,55 × số step ngày mai      (≈ xăng tiêu cho mỗi step khi chạy liên tục)
ưu tiên = xăng hiện tại - nhu cầu      (nhỏ hơn = được đổ trước)
```

**Lưu ý:** nhu cầu hiện là một con số chung cho mọi xe, nên thứ tự ưu tiên trùng với "ít xăng nhất". Thay đổi này **hiện chưa có tác dụng thực tế**, chỉ có tác dụng khi ước lượng nhu cầu riêng cho từng xe. Tham số `refuel_key` mới trong `execute_routes` là chỗ để gắn ước lượng đó. Không truyền tham số này thì kết quả giữ y như cũ; có test kiểm tra điều đó.

## 4. Thống kê mỗi ngày

Ngoài các số như `anneal`, mỗi ngày còn ghi:
- `missing_tomorrow_init`: số loại không tới được ngày mai, tính theo lời giải tham lam ban đầu;
- `missing_tomorrow_best`: cùng số đó, tính theo phương án được nộp.

Dữ liệu này nằm trong `anneal.csv` hoặc trong mục `anneal` của từng ngày trong file trận.

## 5. Kết quả

### `results/giai_dau_v2` (24 trận = 8 đề × 3 lượt, 1,5 giây/ngày)

| Chiến lược | Hạng TB | Tổng loại/ngày | Số phần | Số lần hạng 1 |
| --- | --- | --- | --- | --- |
| anneal:k=1 | 3,00 | 169,7 | 624,9 | 9 |
| anneal:k=auto | 3,05 | 169,0 | 627,8 | 9 |
| lookahead:k=auto | 3,56 | 169,8 | 620,8 | 6 |

So từng trận với `anneal:k=auto`: tổng loại/ngày **+0,06** (riêng Q01 +0,5), số phần **−3,3 ± 1,5**.

### `results/thu_tach_lookahead`: tắt từng phần (16 trận, 1,5 giây/ngày)

So từng trận với `anneal:k=auto`:

| Bản | Tổng loại/ngày | Số phần |
| --- | --- | --- |
| lookahead đầy đủ | +0,09 | −2,8 ± 2,2 |
| bỏ chạy thử, chọn xe ở giữa (`pick=central`) | +0,12 | −1,8 ± 2,8 |
| bỏ phạt ngày mai (`w=0`) | +0,00 | −1,6 ± 1,3 |
| `anneal:k=1` (chiến lược y hệt, để đo nhiễu) | +0,03 | −1,0 ± 1,9 |

## 6. Kết luận

- `anneal:k=1` và `anneal:k=auto` thực chất là cùng một chiến lược, vậy mà vẫn lệch nhau ~1 ± 2 phần mỗi trận. Đó là **mức nhiễu**. Mọi chênh lệch ở trên đều nằm quanh mức này.
- **Phạt mất loại ngày mai:** có tác dụng nhỏ đúng hướng (+0,1 loại/ngày mỗi trận, chủ yếu ở Q01), đổi lại mất ~1–2 phần. Tiêu chí 2 đứng trước số phần nên vẫn đáng giữ, nhưng hiệu quả rất nhỏ.
- **Chọn xe tiếp nhiên liệu bằng chạy thử:** không đo được lợi ích. Chạy thử bằng Dijkstra tham lam không dự đoán đúng kết quả của luyện kim trong trận thật.
- **Đổ xăng theo nhu cầu ngày mai:** hiện chưa có tác dụng (xem mục 3).

`lookahead` **chưa đủ tốt để thay `anneal`** làm chiến lược chính. Cải tiến cho thấy lợi rõ nhất vẫn là **tốc độ**: ở `giai_dau_v1`, cho chạy 0,3 / 1,5 / 5 giây mỗi ngày được 694 / 709 / 731 phần. Đó là hướng nên làm tiếp: chỉ mô phỏng lại những xe bị đổi, và chạy nhiều seed song song.
