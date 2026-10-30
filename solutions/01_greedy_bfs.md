# 01 — `greedy_bfs`: solver có sẵn của repo

**Code:** `src/solvers/greedy_bfs.py` (lớp `GreedyBfsSolver`). Trong đấu trường, nó được bọc bởi `GreedyBfsTeam` (`src/arena/teams/simple.py`). Lớp bọc chỉ thêm hai việc: ép được số xe tiếp nhiên liệu bằng `k`, và đổi kế hoạch rỗng thành lệnh chờ cả ngày.

**Ý tưởng:** mỗi xe tuần tra lần lượt đi tới điểm udon **gần nhất tính theo số ô**, ưu tiên loại chưa có. Xe tiếp nhiên liệu chỉ được lên kế hoạch sau cùng, và đi tới chỗ xe tuần tra ít xăng nhất.

## 1. Chọn loại xe (trước trận)

```text
nếu có ≥ 4 xe VÀ xăng tối đa < 250:
    xe CUỐI danh sách làm xe tiếp nhiên liệu, còn lại là xe tuần tra
ngược lại:
    tất cả là xe tuần tra
```

Với `k` cố định (`greedy_bfs:k=0/1/2`), lớp bọc lấy `k` xe **cuối danh sách** làm xe tiếp nhiên liệu. Vị trí của xe không được xét tới.

## 2. Xe tuần tra: lên kế hoạch lần lượt từng xe

Các xe tuần tra được lên kế hoạch **lần lượt theo số thứ tự** (xe 0 xong cả ngày rồi mới tới xe 1...). Thứ duy nhất các xe chia sẻ là **kho còn lại** và **các loại đã lấy hôm nay** của đội.

Với mỗi xe tuần tra:

```text
nếu đứng sẵn ở điểm udon còn kho -> lấy (step 1)
lặp khi còn ≥ 2 step:
    chia các điểm còn kho, xe này chưa ghé hôm nay, thành 3 nhóm:
        nhóm 1: loại CHƯA CÓ trong cả trận
        nhóm 2: loại chưa lấy HÔM NAY
        nhóm 3: còn lại
    lấy nhóm cao nhất còn điểm; tìm điểm GẦN NHẤT THEO SỐ Ô (BFS)
    đi theo đường BFS, từng bước:
        thời gian bước = theo ô xuất phát và tắc đường hôm nay
        nếu quá số step của ngày  -> dừng
        nếu không đủ xăng          -> dừng
        đi; nếu ghé điểm udon chưa ghé, còn kho -> lấy
        tới điểm đích -> chọn điểm tiếp
    nếu không đi được bước nào -> xe này xong, ĐỨNG YÊN tới hết ngày
thêm lệnh chờ cho đủ số step
```

**Điểm yếu nằm ngay trong cách làm:**
- **Gần theo số ô, không theo thời gian.** BFS coi 1 ô núi (3 step) bằng 1 ô đường thông thoáng (1 step), và không biết đường nào đang tắc. Đường được chọn có thể chậm hơn hẳn đường khác cùng số ô.
- **Không kiểm tra có tới kịp không** trước khi chọn điểm. Xe có thể đi nửa đường tới một điểm xa rồi hết ngày.
- **Thiếu xăng là dừng luôn cả ngày.** Kế hoạch xe tuần tra được lập trước khi lập kế hoạch xe tiếp nhiên liệu, nên xe tuần tra không thể "đứng chờ được đổ xăng rồi đi tiếp".

## 3. Xe tiếp nhiên liệu: lên kế hoạch sau cùng

```text
chỉ XE TIẾP NHIÊN LIỆU ĐẦU TIÊN được lên kế hoạch (xe thứ hai, nếu có, đứng yên cả ngày)
chọn xe tuần tra có xăng DỰ KIẾN CUỐI NGÀY thấp nhất
đi theo đường BFS tới vị trí CUỐI NGÀY của xe đó, đi được bao xa thì đi
thêm lệnh chờ cho đủ số step
```

Xe tiếp nhiên liệu chỉ phục vụ **một** xe tuần tra mỗi ngày, và chỉ ở **vị trí cuối ngày** của xe đó. Nếu tới nơi trước khi hết ngày, xe tuần tra kia được đầy bình cho ngày mai. Các xe tuần tra khác thì không được phục vụ.

## 4. Ví dụ thật: Q03, `greedy_bfs:k=1`

Xe 4 làm xe tiếp nhiên liệu (cuối danh sách). Đội xếp hạng 9/20, 249 phần.

**Ngày 1** (117 step): 20/20 loại, 41 phần.

| Xe | Ô đầu → cuối | Xăng đầu → cuối | Phần lấy | Ghi chú |
| --- | --- | --- | --- | --- |
| 0 tuần tra | 480 → 685 | 161 → 84 | 13 | Đi gần trọn ngày |
| 1 tuần tra | 170 → 116 | 161 → 61 | **4** | Di chuyển 116 step mà chỉ lấy 4 phần: lấy ở step 24, 63, 73 và 116, tức trung bình ~29 step cho mỗi phần (đội mạnh chỉ tốn ~9) |
| 2 tuần tra | 53 → 261 | 161 → 161 | 12 | Được xe 4 đổ xăng ở cuối ngày |
| 3 tuần tra | 191 → 310 | 161 → 64 | 12 | |
| 4 tiếp NL | 340 → 261 | — | 0 | Chỉ chạy 29 step rồi đứng chờ ở chỗ xe 2 |

**Ngày 3** (181 step): 19/20 loại, chỉ **21 phần**.

| Xe | Xăng đầu → cuối | Phần lấy | Chuyện gì xảy ra |
| --- | --- | --- | --- |
| 0 | 161 → 30 | 15 | Bình thường |
| 1 | **0** → 161 | **0** | Bắt đầu ngày với 0 xăng nên kế hoạch là đứng yên cả ngày. Xe 4 tới đổ xăng ở step 50, nhưng kế hoạch đã chốt là đứng yên, nên bỏ phí 131 step còn lại |
| 2 | 76 → 0 | 6 | Hết xăng giữa ngày, đứng yên phần còn lại |
| 3 | **0** → 0 | **0** | Bắt đầu với 0 xăng và không ai tới đổ, đứng yên cả ngày |
| 4 tiếp NL | — | 0 | Chỉ phục vụ được xe 1 |

Ngày này cho thấy rõ hai điểm yếu: xe tuần tra không biết chờ xe tiếp nhiên liệu, và xe tiếp nhiên liệu chỉ phục vụ một xe mỗi ngày.

## 5. Số liệu trong `giai_dau_v1`

| Chỉ số (bản 1 xe tiếp NL) | greedy_bfs | So sánh: dijkstra cùng 1 xe |
| --- | --- | --- |
| Hạng trung bình | 7,4 | 4,6 |
| Số phần / trận | 409 | 599 |
| Tiêu chí 2 / trần | 97,0% | 99,8% |
| Ngày có xe tuần tra hết xăng | 34% | 3% |
| % thời gian xe tuần tra đứng yên cuối ngày | 20,5% | 4,9% |
| Step di chuyển cho mỗi phần | 11,0 | 9,2 |

## 6. Kết luận

Chỉ dùng làm mốc so sánh. Mọi điểm yếu ở trên đã được sửa trong `dijkstra`: tìm đường theo thời gian thật, kiểm tra có tới kịp không, xe tuần tra chờ xe tiếp nhiên liệu rồi đi tiếp, và xe tiếp nhiên liệu phục vụ theo yêu cầu cả ngày.
