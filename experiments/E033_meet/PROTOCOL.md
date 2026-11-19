# E033: hẹn đổ xăng trên tuyến (bước 1)

**Trạng thái:** khoá trước khi chạy, ngày 2026-11-19. **So với:** E019. **Tham số nhánh:** `meet=true`.

## Giả thuyết

Ở E019, xe tuần tra phải tự đi tới trạm (1–3 ô cố định) để đổ xăng. Sendai cho xe tiếp nhiên liệu tới **gặp** xe tuần
tra ngay trên tuyến của nó. E032 (thêm trạm thứ 3) cho tín hiệu sạch ở nhóm ít xăng (20/24 instance thắng), cho
thấy giảm quãng đường tới chỗ đổ xăng có giá trị. Cho xe tiếp nhiên liệu tới gặp xe tuần tra tại một spot trên
tuyến của nó sẽ tăng số phần ở tầng B và LOW, không làm mất loại.

## Cơ chế (đã code, `MeetRoutes`, `_meet_actions`)

- Một **phương án thêm** (cùng thiết lập với phương án 1, `meet_start`). Trong phương án này, sau kế hoạch không
  trạm và kế hoạch có trạm, dựng thêm kế hoạch hẹn gặp; nó thay lựa chọn của guard nếu simulator xếp hạng **hơn
  hẳn** hôm nay. Phương án này rồi cạnh tranh với các phương án khác qua rollout (hôm nay + ngày mai), giống cách
  E019 dùng xe tiếp nhiên liệu di động. Các phương án còn lại giữ nguyên E019.
- Dựng tuyến: chèn rẻ nhất với ngân sách xăng lạc quan (xăng hiện có + 1 bình). Sau mỗi lần chèn lại:
  1. Xe nào vượt xăng được hẹn **một lần** tại spot muộn nhất trên tuyến mà tới đó vẫn còn xăng và phần còn lại
     vừa 1 bình. Không có spot như vậy thì cắt đuôi tuyến.
  2. Xe tiếp nhiên liệu đi qua các điểm hẹn theo thứ tự xe tuần tra tới nơi. Giờ hẹn = lúc xe tới sau cùng; xe tới
     trước chờ.
  3. Xe nào vì chờ mà không còn vừa ngày thì cắt đuôi sau điểm hẹn; vẫn không vừa thì bỏ hẹn và cắt tới khi vừa
     xăng của nó.
- Sau điểm hẹn cuối, xe tiếp nhiên liệu tới ô cuối ngày của xe tuần tra ít xăng nhất nếu kịp (như rescue).
- Kế hoạch được simulator kiểm tra; ghi `meet_log` (dựng được, hợp lệ, có được giữ ở guard không).
- Chưa làm ở bước này: nhiều lần hẹn mỗi xe, hẹn ở ô không phải spot, thao tác thêm/bỏ/dời điểm hẹn trong
  ruin-and-recreate, 2 xe tiếp nhiên liệu.

## Dự đoán

Phương án hẹn gặp được dựng ở mọi ngày có xe tiếp nhiên liệu, nhưng chỉ được chọn ở ngày xăng ràng buộc. Khác biệt
tập trung ở `lowtune` và tầng B. Các trận không chọn phương án này có thể vẫn lệch E019 một chút, vì phương án thêm
chiếm thời gian của ngày (thời gian mỗi ngày tăng khoảng 1/4).
## Tiêu chí (giống E028, khoá trước khi chạy)

Đơn vị so sánh là **map** (gộp 6 seed 0–5 bằng cách cộng (C1, C2, C3) rồi so theo thứ tự từ điển). Nhánh này chỉ khác
E019 ở một tính năng, cùng seed, cùng bộ đề. Chấm bằng `python3 -m jpbench.arms results/arms --seeds 0,1,2,3,4,5`. Nhánh chạy **một mình**, 30 trận song song, như mốc E019 (bài học E029–E032).

**Qua vòng dev** khi đạt cả 5 điều:
1. Hợp lệ 100% trên `dev` + `lowtune`, mọi seed.
2. Không map nào giảm C1.
3. Tổng C2 không giảm ở tầng nào (A, B, S, LOW).
4. Số map thắng > số map thua, sign test hai phía p ≤ 0,05, với ít nhất 8 map khác nhau (ít hơn thì
   `inconclusive`, không thăng hạng).
5. Ngày chậm nhất ≤ 50% `daySeconds`, đo trên laptop với `--jobs 1` trước khi thăng hạng. Thời gian trên server (30
   trận song song) chỉ để theo dõi: ở đó chính E019 cũng có ngày tới 70%.

**Bác bỏ** khi vi phạm bất kỳ điều 1–3 hoặc 5, hoặc số thua ≥ số thắng.

Qua vòng dev thì mới mở `lowho` và `holdout` một lần (có `--reason`): số thắng ≥ số thua, không map nào giảm C1
hoặc C2. Mức nhiễu của E019 (seed 3–5 so với 0–2: 50 W / 34 L theo map) cho biết mức thắng/thua do may rủi; kết quả nhánh
chỉ có ý nghĩa khi vượt rõ mức đó.

Các nhánh chạy **độc lập**, mỗi nhánh so với E019. Nếu nhiều nhánh cùng qua, thí nghiệm ghép sẽ có
PROTOCOL riêng; không cộng kết quả các nhánh với nhau.
