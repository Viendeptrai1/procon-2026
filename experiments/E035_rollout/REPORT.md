# E035: báo cáo (bước 0 + hai nhánh, dev + lowtune, seed 0–5)

**Kết luận: cả hai nhánh BÁC BỎ theo tiêu chí đã khoá** (tiêu chí 3: C2 giảm ở tầng A và LOW so với E033).
Rollout mạnh hơn chọn phương án đúng hơn và tăng số phần, nhưng lấy thời gian của việc gỡ loại còn thiếu.

## Bước 0: rollout chọn trùng "trọng tài" bao nhiêu (tune, 60 trận, 468 ngày có ≥ 2 phương án)

| Cách chấm | Trùng trọng tài | Ngày mất C1/C2 | Phần mất / ngày | Giây / lần chấm |
|---|---|---|---|---|
| base (E019/E033) | 77,4% | 0 | 0,35 | 0,43 |
| A (`rollout_meet`) | 80,6% | 0 | 0,26 | 0,90 |
| B (A + 100 vòng + beam 50) | 87,8% | 0 | 0,15 | 1,79 |
| trọng tài | | | | 6,84 |

Theo dự đoán ghi trước: A tăng 3,2 điểm phần trăm (< ngưỡng 5), B tăng 10,5.

## Hai nhánh, so với E033

| | E035a | E035b |
|---|---|---|
| Theo map | 47 W / 34 L / 9 T, p = 0,18 | 58 W / 26 L / 6 T, p = 0,0006 |
| Theo instance | 203 W / 138 L | 247 W / 175 L |
| C1 | không giảm | không giảm |
| C2 so với E033 | A −2, LOW −3 | A −2, LOW −3 |
| Số phần theo tầng | A +0,04%, B −0,09%, S −0,01%, LOW +0,27% | A **+0,22%**, B −0,04%, S **−0,40%**, LOW **+0,32%** |
| Số phần / cận | 0,8182 → 0,8190 | 0,8182 → 0,8194 |
| Tổng thời gian | ×1,19 | ×1,51 |
| Số trận có ngày > 50% `daySeconds` (server) | 95 (E033: 74) | 214 (E033: 74) |

Để tham khảo, so với E019 theo map: E035a 61 W / 21 L, E035b 70 W / 16 L.

## C2 giảm ở đâu

Mọi thay đổi C2 nằm ở 5 map "sát mép", nơi kết quả vốn lật qua lật lại giữa các phiên bản: DEV_A28, DEV_A32,
LT_B02, LT_B16, LT_B27. Ở tầng A, thay đổi chỉ là lật qua lại (so với E019: A +2). Mất thật là **LT_B02**: seed 4 ở cả hai
nhánh, seed 2 ở E035b, mỗi lần 112 → 110.

LT_B02 mất 2 loại ở **ngày 5**, một ngày rất ngắn (khoảng 20 phần cả ngày):

| LT_B02 seed 4, (loại, phần) theo ngày | ngày 4 | ngày 5 | ngày 6 |
|---|---|---|---|
| E033 | (16, 57) | **(16, 22)** | (16, 53) |
| E035a | (16, 56) | **(14, 18)** | (16, 54) |
| E035b | (16, 57) | **(14, 20)** | (16, 54) |

Ở E035b seed 4, phương án hẹn gặp không được giữ ngày nào, nên lỗi không nằm ở kế hoạch hẹn gặp. Giải thích hợp lý
nhất, cùng cơ chế với HO_S10 của E033: rollout nặng hơn (×2 ở A, ×4 ở B) lấy mất thời gian của các seed `complete`,
vốn là thứ gỡ loại còn thiếu ở ngày ngắn. Bản ghi `jpbench` không có số seed `complete` mỗi ngày nên chưa đo trực
tiếp được; E036 phải ghi số này.

Tầng S của E035b (−0,40%, 10 W / 26 L) cũng khớp với giải thích này: S là các map nặng nhất về thời gian.

## Bài học

1. Rollout mạnh hơn **có ích** cho việc chọn phương án: cả bước 0 lẫn kết quả số phần đều cho thấy vậy (A, LOW).
2. Thời gian trong ngày là tài nguyên chung giữa ba thứ: dựng phương án, chấm rollout, và seed `complete`. Thứ tự hiện
   tại để `complete` chạy sau cùng, nên mọi thứ thêm vào phía trước đều có thể làm mất loại ở ngày ngắn.
3. Đề xuất **E036**: ưu tiên thời gian cho việc gỡ loại. Seed `complete` chạy trước phương án hẹn gặp, giống E033b,
   và khi phương án đang giữ còn thiếu loại thì dùng rollout nhẹ (base) cho các seed đó. Sau đó chạy E033 + rollout B
   trên nền này. PROTOCOL riêng, `dev` + `lowtune` 6 seed, so với E033; ghi thêm số seed `complete` mỗi ngày.
