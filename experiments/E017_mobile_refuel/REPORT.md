# E017: Xe tiếp nhiên liệu đổi trạm giữa ngày, báo cáo

- **Trạng thái: rejected** (cổng mock W ≥ L). Champion giữ nguyên E015c. Không mở holdout; holdout seed 5001 vẫn chưa bị mở.
- Ứng viên ở commit `6e250c2`, chạy trên Modal. Kết quả thô ở [results/](results/).

## Kết quả

| Phần | Kết quả |
|---|---|
| **dev, đề bị tác động (9)** | **6 W / 0 L / 3 T** (sign p = 0,031) |
| dev, đề không bị tác động (39) | trùng khớp champion, đúng như thiết kế |
| practice (chỉ Q03 bị tác động) | 0 W / 1 L / 7 T: Q03 673 → 671,3 |
| **mock** | **0 W / 2 L / 6 T**: Q03 673 → 671,3; **Q18 thua ở loại theo ngày** (112 → 111,7) dù số phần 244,3 → 267 (+9%) |
| Hợp lệ; `capped_days`; `skipped_starts` ngoài DEV_S | 100%; 0; 0 |
| Ngày lâu nhất trên Modal | 0,74 `daySeconds` (DEV_S) |

- Mức tăng trên dev: DEV_B07 244,7 → 282,0 (+15%); DEV_B01 +3,3; DEV_B03 +2,3; DEV_A19 +1,4; DEV_B05, B09 dưới +1.
- Q18: seed 1 mất 1 loại theo ngày (111 so với 112), trong khi cả 3 seed đều tăng 18–29 phần. Theo thứ tự xếp hạng chính thức, mất một loại theo ngày là thua, dù hơn bao nhiêu phần.

So với dự đoán:

1. Chỉ các đề bị tác động thay đổi, ở đó W > L: đúng trên dev.
2. Số phần `DEV_B` tăng khoảng +0,005: đúng về hướng.
3. Mock Q18 tăng: đúng về số phần, nhưng mất loại theo ngày ở 1 seed.

## Kết luận

- Đổi trạm giữa ngày tăng mạnh số phần trên bản đồ thiếu xăng (DEV_B07 +15%, Q18 +9%), nhưng có thể làm mất một loại udon trong ngày. Lịch hai trạm đang được chọn theo mục tiêu trước khi tìm kiếm, nên không có gì chặn một kế hoạch gom ít loại hơn ở những ngày sau.
- Nếu mở lại, cần một chốt chặn về loại theo ngày, như chốt chặn trạm và không trạm của E005c: chỉ giữ kế hoạch hai trạm khi nó không kém kế hoạch một trạm về loại hôm nay. Ngoài ra cần kiểm vì sao một ngày sau mất loại (vị trí cuối ngày, nhiên liệu).
- Code giữ các tham số `mobile` và `mobile_gate`, mặc định tắt.
