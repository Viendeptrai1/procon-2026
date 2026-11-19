# E020 — Báo cáo phép đo thử (pilot)

## Hai thuật toán được so

- **E013** = `planner_rr200_depot_guard_lam_beam`: chèn điểm udon vào tuyến + 200 vòng phá-và-làm-lại, agent tiếp nhiên liệu ở kho, guard hết xăng.
- **E019** = `planner_e019_mstart` (champion hiện tại): E013 + nhiều điểm xuất phát, vài phương án rồi mô phỏng chọn (rollout), thử lại khi thiếu loại udon.
- `greedy_sf`: thuật toán đơn giản, dùng làm phương án an toàn.

## Bộ đề

`dev_tr` = 48 map của `dev` × 4 mức nhiễu (quiet, light, mid, heavy) = 192 file. Nhiễu ngoài (ext) cố định theo từng map, lưu trong file đề, N = 46 đội. Chi tiết: PROTOCOL.md.

## Kết quả pilot (12 map × 4 mức, seed 0)

| | Thắng | Thua | Hòa |
|---|---|---|---|
| E019 vs E013 (48 bài) | 32 | 6 | 10 |

Quyết định ở số suất ăn (36 bài) và tích lũy (2 bài); E019 không có bài lỗi.

| Nhóm / mức | W | L | T | Suất ăn |
|---|---|---|---|---|
| A heavy | 4 | 2 | 2 | +1.1% |
| A mid | 7 | 1 | 0 | +1.1% |
| A light | 6 | 1 | 1 | +0.6% |
| A quiet | 5 | 2 | 1 | +0.4% |
| B heavy | 4 | 0 | 0 | +8.2% |
| B mid | 2 | 0 | 2 | +3.6% |
| B light | 2 | 0 | 2 | +6.6% |
| B quiet | 2 | 0 | 2 | +9.0% |

Kết luận: lợi thế của E019 không biến mất khi có nhiễu; không thấy xu hướng theo mức nhiễu. Mỗi nhóm chỉ 2–8 map nên p từng nhóm lớn; chỉ tổng thể có ý nghĩa.

`greedy_sf` trên dev_tr: 192/192 hợp lệ; suất ăn so với dev: A quiet +9.1%, light +7.7%, mid +6.5%, heavy +1.2%; B +5.7%, +3.9%, +1.7%, +1.6%.

## Hạn chế

- Pilot chỉ 12 map, 1 seed; phép đo đầy đủ (48 map × 3 seed) khoảng 14 giờ CPU, chưa chạy.
- Nhiễu không phản ứng với tắc đường của ta; hằng số (10/30/60%, N=46, r, hotspot) chưa hiệu chỉnh với trận thật.
- `dev_tr` chỉ dùng phát triển, chưa có bản đối ứng holdout.

## Lệnh

```
python scripts/run_lab.py bench --set dev_tr -s <solver> --seeds 0,1,2 --out <thư mục>
python scripts/run_lab.py compare <base>.json <cand>.json --by scenario
```
