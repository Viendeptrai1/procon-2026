# E029–E032: báo cáo vòng quyết định (dev + lowtune, seed 0 1 2)

Mỗi nhánh là E019 cộng đúng một tính năng, so với cùng một mốc E019 (`results/e028/*__e019__s{0,1,2}.json`).
Chấm bằng `python3 -m jpbench.arms` (đơn vị là map, gộp 3 seed) và theo instance. Mọi trận đều hợp lệ (270/270
mỗi nhánh), và không nhánh nào làm giảm C1 ở map nào.

## Kết quả theo tiêu chí đã khoá

| Nhánh | Map khác E019 | Thắng / thua (map) | p | C2 theo tầng (A, B, S, LOW) | C3/bound | Kết luận |
|---|---|---|---|---|---|---|
| E028 (để so) | 71 | 40 / 31 | 0,34 | −2, +2, 0, −1 | 0,8175 | bác bỏ |
| E029 `judge` | 81 | 37 / 44 | 0,51 | −1, +4, 0, −1 | 0,8144 | **bác bỏ** |
| E030 `reach` | 6 | 0 / 6 | 0,03 | 0, 0, 0, 0 | 0,8141 | **không tác động** (inconclusive) |
| E031 `alns` | 81 | 46 / 35 | 0,27 | +2, +2, 0, +1 | 0,8144 | **chưa đạt** (p) |
| E032 `multi_stop` | 20 | 13 / 7 | 0,26 | 0, 0, 0, 0 | 0,8148 | **chưa đạt** (p), có tín hiệu |

Mốc E019: C3/bound 0,8142. Không nhánh nào thăng hạng; `CHAMPION` giữ E019. Không mở `lowho`/`holdout`.

## Lỗi đo phải ghi trước: tải máy không bằng nhau

Mốc E019 chạy một mình với 30 trận song song. Các nhánh chạy hai nhánh một lúc, tổng 60 trận trên 64 lõi.

- **Bằng chứng:** E030 không kích hoạt lần nào (xem dưới), nên lẽ ra phải trùng E019 từng con số. Thực tế nó lệch ở
  10 instance, thua 9, tất cả là chênh vài phần trên các map nặng (DEV_S01, S05, S11, S12, A11, A24).
- **Thời gian:** số ngày vượt 50% `daySeconds` tăng từ 12 (E019) lên 51–100 (các nhánh). Solver có giới hạn thời
  gian, nên khi máy chậm thì số vòng tìm kiếm giảm và điểm giảm nhẹ.
- **Ảnh hưởng:** các nhánh bị thiệt một chút, chủ yếu ở tầng S và map nặng. Lỗi này không đảo được kết luận của
  E029 và E031 (thua hoặc ngang ở chính các tầng không nặng), nhưng có thể che bớt phần lợi của E032.

## Từng nhánh

**E029 (chấm lại pool bằng 2 kịch bản, nhìn trước 2 ngày): bác bỏ.**
- Phương án chọn bị đổi ở 931/1965 ngày (47%), dự đoán là 5–20%. Quy tắc thách đấu quá dễ qua: phương án nào
  ngang loại ở cả 2 kịch bản và hơn chút ít ở kịch bản 1 là thay được. Ở 2 ngày tới thì nhiễu của planner nhanh
  lớn hơn chênh lệch thật.
- Theo instance 100 W / 105 L. C2: B +4 (DEV_B10 cả 3 seed lên 112), nhưng A −1 và LOW −1 (DEV_A28 s0, A32 s0,
  A16 s1, LT_B27 s1 mất 1 loại). C3 gần như không đổi.
- Tốn gấp 1,9 lần thời gian E019.

**E030 (cận tiếp cận loại cho ngày mai): không tác động trên bộ quyết định.**
- 1965 ngày được kiểm tra, không ngày nào có loại "chắc chắn không tới kịp". Map `dev`/`lowtune` có spot dày đặc
  nên cận lạc quan luôn ≤ `daySteps`. Các trường hợp E030 sửa được (K069, K091) chỉ có trên `case_batch`.
- 10 khác biệt đều do tải máy (mục trên).
- Muốn thử lại cần cận chặt hơn (tính giao thông thật và nhiên liệu) hoặc một bộ đề có ngày ngắn. Đó là thí
  nghiệm mới.

**E031 (ALNS bước 1): chưa đạt.**
- Theo map 46 W / 35 L, p = 0,27. C2 tăng nhẹ ở A, B, LOW (+2, +2, +1), không tầng nào giảm.
- C3 khác nhau theo tầng: B +0,61%, LOW +0,16%, nhưng A −0,32% và S −0,35%. Tầng A và S cũng là nơi bị tải
  máy ảnh hưởng nhiều nhất, và E031 tự nó chậm hơn (×1,7).
- Trọng số cuối của 4 toán tử gỡ gần nhau (0,86 / 0,77 / 0,65 / 0,77): không toán tử nào nổi bật hẳn.

**E032 (lịch xe tiếp nhiên liệu 3 trạm): chưa đạt, nhưng là tín hiệu tốt nhất.**
- Lịch 3 trạm được dựng ở 120/270 trận. Chỉ 33 instance khác E019, và C2 không đổi ở đâu cả.
- Tầng B + LOW: 20 W / 3 L theo instance (+0,25% và +0,13% C3), đúng nhóm mà giả thuyết nhắm tới.
- Thua chủ yếu ở S (1 W / 6 L), là tầng không nên bị tác động; nghi do tải máy như E030.
- Theo map 13 W / 7 L, p = 0,26, nên không đạt tiêu chí 4.

## Việc tiếp theo

1. **Đo lại cho công bằng:** chạy E032 (và E031 nếu muốn) **một mình**, 30 trận song song như mốc. Cùng lúc
   chạy E019 seed 3 4 5 để đo nhiễu. Không đổi code nên không cần PROTOCOL mới; đây là sửa lỗi đo, và mọi file
   của lần chạy cũ được giữ lại.
2. Nếu E032 qua trong lần đo công bằng → mở `lowho` một lần để xác nhận, như PROTOCOL.
3. E028b (chỉ 0 xe tiếp nhiên liệu) vẫn là ứng viên riêng.
4. E029 và E030 dừng ở đây. Nếu làm lại thì cần ý mới (quy tắc thách đấu có biên độ; cận chặt hơn), viết
   PROTOCOL mới.

## Đo lại cùng tải máy (19/11/2026, chiều)

E031 và E032 chạy lại **một mình**, 30 trận song song như mốc E019. Code không đổi. Kết quả lần chạy cũ (2 nhánh
một lúc) để ở `results/arms_load60/`. Cùng đợt chạy E019 seed 3 4 5 để đo nhiễu.

**Nhiễu của E019 (seed 3–5 so với seed 0–2):** 233/270 instance khác nhau, lệch trung bình 0,93% số phần, C2 khác ở
10 instance; theo map 50 W / 34 L / 6 T, p = 0,10. Nghĩa là chỉ đổi seed đã làm gần như mọi map đổi kết quả. Một
nhánh động vào mọi quyết định (như E029, E031) chỉ có ý nghĩa khi vượt rõ mức này.

**Lỗi tải máy đã được xác nhận và loại bỏ.** Ở lần đo lại, E032 khác E019 ở đúng 24 instance, và cả 24 đều là trận
có dùng lịch 3 trạm; 150 trận không dùng tính năng trùng E019 từng con số. Số ngày vượt 50% `daySeconds` trở về
12–13 như E019.

| Nhánh | Map khác E019 | Thắng / thua (map) | p (map) | Theo instance | C2 | C3 theo tầng |
|---|---|---|---|---|---|---|
| E031 | 80 | 45 / 35 | 0,31 | 119 / 112 | A +2, B +2, LOW +1 | A −0,32%, B +0,61%, S −0,40%, LOW +0,16% |
| E032 | 14 | 11 / 3 | **0,057** | 20 / 4 (p = 0,0015) | không đổi | B +0,25%, LOW +0,13%, A 0, S −0,02% |

**E031: bác bỏ.** Kết quả gần như y hệt lần chạy dưới tải nặng, và lần này E031 không chậm hơn E019 (tổng thời gian
×1,00). Vậy việc thua ở tầng A (−0,32%, 44 W / 59 L) là thật, không phải do tải máy hay do chậm. Giả thiết "ALNS
thua vì bị cắt vòng" bị bác. Chấp nhận record-to-record và chèn regret giúp map nhỏ ít xăng (B, LOW) nhưng làm tuyến
tầng A tệ đi.

**E032: chưa đạt tiêu chí 4, sát ngưỡng.**
- Tiêu chí 1, 2, 3, 5 đạt: hợp lệ 100%, không giảm C1, C2 không đổi ở tầng nào, thời gian như E019.
- Tiêu chí 4 (theo map, p ≤ 0,05): 11 W / 3 L, p = 0,057. Không đạt, dù 14 map khác nhau (≥ 8).
- Tín hiệu nhất quán: mọi khác biệt đều nằm ở trận dùng lịch 3 trạm, 20/24 instance thắng, đúng nhóm giả thuyết
  nhắm tới (B, LOW). Thắng lớn nhất: DEV_B07 (+26 phần qua 3 seed), LT_B17 (+19), LT_B10 (+10).
- Thua: LT_B15 (−11; seed 0 −11, seed 1 +15, seed 2 −15), LT_B24 (−2), DEV_S03 (−4).
- Theo đúng PROTOCOL, E032 **không** thăng hạng ở vòng này. Không nới tiêu chí sau khi đã thấy kết quả.

**Đề xuất:** E032b, một PROTOCOL mới viết trước khi chạy: cùng code, thêm seed 3 4 5 trên `dev` + `lowtune` (mốc
E019 seed 3–5 đã có), và quyết định trên seed 3–5 một mình, như một lần lặp lại độc lập, với cùng tiêu chí. Như vậy
không gộp dữ liệu cũ để kéo p xuống. Nếu qua thì mở `lowho` một lần.
