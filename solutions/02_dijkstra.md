# 02 — `dijkstra`: tham lam theo thời gian thật

**Code:** `DijkstraTeam` trong `src/arena/teams/simple.py`. Hàm chọn điểm là `make_greedy_chooser` và bộ giải mã là `execute_routes`, cả hai trong `src/arena/teams/routing.py`.

**Ý tưởng:** cả đội tiến cùng nhau theo thời gian. Mỗi khi một xe tuần tra tới đích, nó chọn điểm udon **tới được nhanh nhất theo thời gian thật** (Dijkstra, tính cả đường tắc hôm nay), ưu tiên loại chưa có. Hết xăng thì gọi xe tiếp nhiên liệu tới.

Tham số chiến lược: `dijkstra:k=<số xe tiếp NL>,prio=<types|servings>,noise=<nhiễu>`.

## 1. Chọn loại xe (trước trận)

`k` xe "ở giữa nhất" (xem `00_nen_tang_chung.md` mục 4) làm xe tiếp nhiên liệu, còn lại là xe tuần tra. `k` cố định theo tham số chiến lược.

## 2. Xe tuần tra: chọn điểm tiếp theo

Kế hoạch được lập bằng `execute_routes` với **danh sách điểm rỗng**, nên mọi lựa chọn đều do hàm chọn điểm. Mỗi lần một xe tuần tra cần điểm mới:

```text
thời gian từ vị trí hiện tại tới mọi ô = cây Dijkstra (thời gian thật hôm nay)
ứng viên = các điểm udon:
    khác ô đang đứng,
    xe này chưa ghé hôm nay,
    kho của đội còn > 0,
    tới kịp: thời điểm hiện tại + thời gian đi ≤ số step của ngày

với prio=types, xếp mỗi ứng viên vào một nhóm:
    nhóm 0: loại chưa có trong trận, chưa lấy hôm nay, chưa xe nào khác đang nhắm tới
    nhóm 1: loại chưa lấy hôm nay, chưa xe nào khác đang nhắm tới
    nhóm 2: còn lại
với prio=servings: mọi ứng viên cùng một nhóm

chọn ứng viên có (nhóm, thời gian đi) nhỏ nhất
    (noise > 0: thời gian đi được nhân với (1 + noise × số ngẫu nhiên), tạo biến thể)
đánh dấu loại của điểm đó là "đang có xe nhắm tới" cho tới khi xe tới nơi
```

**"Đang có xe nhắm tới"** giúp hai xe không cùng chạy đi lấy một loại mới. Xe thứ hai sẽ chọn loại khác, nhờ vậy cả đội phủ đủ loại trong ngày nhanh hơn.

Xe đi theo đường Dijkstra tới điểm đã chọn. Mọi điểm udon ghé ngang trên đường cũng được lấy, nếu còn kho.

## 3. Thứ tự lên kế hoạch: xe nào đi trước

Không lên kế hoạch xong xe 0 rồi mới tới xe 1. Thay vào đó, ở mỗi vòng, **xe tuần tra đang ở thời điểm sớm nhất** được đi thêm một chặng (tới điểm kế tiếp). Như vậy các xe "chạy song song":
- việc trừ kho của đội gần đúng thứ tự thời gian thật;
- yêu cầu gọi xe tiếp nhiên liệu đến theo đúng thứ tự thời gian, nên xe tiếp nhiên liệu không bị điều đi phục vụ một xe "ở tương lai" trước.

## 4. Xe tuần tra thiếu xăng: gọi xe tiếp nhiên liệu

Khi không đủ xăng cho bước tiếp theo, xe tuần tra gọi xe tiếp nhiên liệu (cơ chế đầy đủ ở `00_nen_tang_chung.md` mục 6):
1. Chọn xe tiếp nhiên liệu tới được sớm nhất.
2. Xe tuần tra đứng chờ tại chỗ; xe tiếp nhiên liệu chạy tới.
3. Từ step gặp nhau, xe tuần tra đầy bình và đi tiếp.
4. Không ai tới kịp trong ngày thì xe tuần tra dừng tới hết ngày.

## 5. Xe tiếp nhiên liệu

Xe tiếp nhiên liệu **không có kế hoạch riêng**. Chuỗi lệnh của nó được tạo ra từ:
- **các lần được gọi trong ngày:** chạy tới chỗ xe tuần tra cần xăng, chờ tới lúc gặp;
- **cuối ngày:** chạy tới cạnh xe tuần tra ít xăng nhất, để xe đó bắt đầu ngày mai với bình đầy.

Thời gian còn lại, xe tiếp nhiên liệu đứng yên.

## 6. Ví dụ thật: Q03, `dijkstra:k=1,prio=types`

Xe 4 làm xe tiếp nhiên liệu (xe ở giữa nhất). Đội xếp hạng 5–6/20, 548 phần.

**Ngày 1** (117 step): 20/20 loại, **50 phần** (greedy_bfs được 41), 4 lần đổ xăng.

| Xe | Ô đầu → cuối | Xăng đầu → cuối | Phần | Loại theo thứ tự lấy (14 lần đầu) |
| --- | --- | --- | --- | --- |
| 0 tuần tra | 480 → 174 | 161 → 101 | 14 | 8, 1, 11, 7, 6, 14, 19, 10, 16, 0, 19, 13, 6, 9 |
| 1 tuần tra | 170 → 648 | 161 → 143 | 11 | 15, 4, 17, 13, 19, 10, 16, 0, 19, 14, 7 |
| 2 tuần tra | 53 → 751 | 161 → 161 | 12 | 2, 5, 12, 9, 6, 13, 18, 6, 1, 11, 7, 14 |
| 3 tuần tra | 191 → 174 | 161 → 123 | 13 | 15, 0, 3, 18, 19, 16, 19, 10, 14, 0, 13, 6, 9 |
| 4 tiếp NL | 340 → 751 | — | 0 | Chạy 22 step, đổ xăng 4 lần (cho cả 4 xe) |

Đầu ngày, mỗi xe chạy đi lấy những loại khác nhau (xe 0: 8, 1, 11...; xe 1: 15, 4, 17...; xe 2: 2, 5, 12...). Đó là tác dụng của việc đánh dấu "đang có xe nhắm tới". Sau khi đủ 20 loại, các xe chuyển sang lấy điểm gần nhất (các loại lặp lại như 19, 6).

**Ngày 3** (181 step): 20/20 loại, **67 phần** (greedy_bfs chỉ được 21), 8 lần đổ xăng. Xe 2 bắt đầu ngày với chỉ 32 xăng nhưng vẫn lấy được 16 phần, nhờ được đổ xăng giữa ngày ở step 46.

## 7. Số liệu trong `giai_dau_v1`

| Chiến lược | Hạng TB | Phần / trận | Tiêu chí 2 / trần | Step di chuyển / phần |
| --- | --- | --- | --- | --- |
| dijkstra:k=1,prio=types | 4,6 | 599 | 99,8% | 9,2 |
| dijkstra:k=1,prio=servings | 11,1 | 674 | 85,3% | 8,1 |
| dijkstra:k=2,prio=types | 7,7 | 435 | 98,6% | 9,6 |
| dijkstra:k=0,prio=types | 16,4 | 165 | 28,2% | 8,3 |

- `prio=servings` đi hiệu quả hơn (ít step mỗi phần) nhưng bỏ lỡ ~2,6 loại/ngày, nên thua về tiêu chí 2.
- `k=1` là tốt nhất; `k=0` hết xăng gần như mỗi ngày.

## 8. Điểm yếu còn lại

- **Chỉ nhìn một bước:** chọn điểm gần nhất ngay lúc này, không xét điểm đó dẫn tới đâu tiếp theo. Lộ trình cả ngày thường đi vòng.
- **Chỉ nghĩ cho hôm nay:** không chuẩn bị vị trí cho ngày mai. Ở Q01 ngày 6 (69 step), đội bỏ lỡ 1 loại.
- **Xe tiếp nhiên liệu chỉ phản ứng khi được gọi**, nên rảnh ~62% thời gian.
- **Không tính tới tắc đường ngày sau:** đi đường nào hôm nay sẽ làm đường đó tắc ngày mai, nhưng thuật toán không quan tâm.

Luyện kim (`03_luyen_kim.md`) sửa điểm yếu thứ nhất: nó sắp xếp lại lộ trình của cả đội.
