# E033: báo cáo vòng quyết định (dev + lowtune, seed 0–5)

**Kết luận: QUA vòng dev.** Bước tiếp theo theo PROTOCOL: mở `lowho` và `holdout` một lần, đo thời gian trên laptop.
`CHAMPION` chưa đổi cho tới khi xác nhận xong.

Dữ liệu: `results/arms/e033__{dev,lowtune}__s{0..5}.json`, mốc `results/e028/*__e019__s{0..5}.json`. Chạy một mình,
30 trận song song, cùng điều kiện với mốc.

## Đối chiếu tiêu chí

| # | Tiêu chí | Kết quả | Đạt |
|---|---|---|---|
| 1 | Hợp lệ 100% | 540/540; 4411 kế hoạch hẹn gặp được dựng, 0 kế hoạch lỗi | ✓ |
| 2 | Không map nào giảm C1 | không map nào | ✓ |
| 3 | Tổng C2 không giảm ở tầng nào | A +4, B 0, S 0, LOW +1 | ✓ |
| 4 | Theo map: thắng > thua, p ≤ 0,05 | 62 W / 3 L / 25 T, p < 1e-15 | ✓ |
| 5 | Ngày chậm nhất ≤ 50% `daySeconds` trên laptop | chưa đo. Server: lớn nhất 80% (E019 72%), tổng thời gian ×1,39 | chờ |

## Phần lợi đến từ đâu

- **Không có lỗi đo:** 208 trận mà kế hoạch hẹn gặp chưa lần nào được giữ đều trùng E019 từng con số. Mọi khác biệt
  (209 trận) nằm trong 332 trận có ít nhất một ngày giữ kế hoạch hẹn gặp. Theo instance: **188 W / 21 L**.
- **Theo tầng** (số phần, cộng 6 seed):

  | Tầng | Thắng / thua (instance) | Số phần | Số phần / cận |
  |---|---|---|---|
  | LOW | 92 / 10 | +462 (+0,79%) | 0,855 → 0,862 |
  | B | 29 / 0 | +128 (+0,57%) | 0,853 → 0,858 |
  | S | 15 / 3 | +71 (+0,17%) | 0,831 → 0,832 |
  | A | 52 / 8 | +178 (+0,11%) | 0,763 → 0,764 |

  Đúng như giả thuyết: lợi nhiều nhất ở map ít xăng. Kế hoạch hẹn gặp được giữ ở 794 ngày, trong đó 463 ngày ở LOW.
- **C2:** thêm loại ở DEV_A32 (s1 198 → 200, s5 198 → 199), DEV_A28 s4 (199 → 200), LT_B16 s3 (111 → 112). Không
  giảm ở đâu.
- **Thua nhỏ:** 21 trận, mỗi trận mất 1–7 phần; lớn nhất là DEV_S01 s5 (−7) và DEV_S08 s5 (−6).
- **Thắng lớn nhất:** LT_B15 s1 (+32), DEV_B07 s1 (+24), DEV_S03 s2 (+21), DEV_B09 s5 (+17).

## Điều chưa tách được

Kế hoạch hẹn gặp chỉ được dùng thông qua một phương án thêm, và phương án đó cạnh tranh ở rollout. Phần lợi vì thế
có thể một phần đến từ việc có thêm một ứng viên khác biệt, chứ không chỉ từ việc hẹn gặp. Một nhánh đối chứng (thêm
phương án `0:2` không hẹn gặp) sẽ tách được hai phần này. Việc này không ảnh hưởng tới quyết định thăng hạng, chỉ
ảnh hưởng tới việc giải thích kết quả.

## Bước tiếp theo

1. Mở `lowho` và `holdout` một lần (`run_lab.py bench ... --reason`, được ghi vào `HOLDOUT_LOG.md`): số thắng ≥ số thua,
   không map nào giảm C1 hoặc C2.
2. Đo thời gian trên laptop `--jobs 1` với các map chậm nhất (DEV_S12, DEV_S03, DEV_A24).
3. Nếu cả hai đạt: đổi `CHAMPION` thành E019 + `meet=true` và xác nhận trên server practice (cần người dùng đồng ý).
