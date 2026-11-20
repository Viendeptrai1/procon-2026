# E028: báo cáo vòng quyết định (dev + lowtune, seed 0 1 2)

> **Code đã gỡ khỏi nhánh** khi dọn repo ngày 19/11/2026 (thí nghiệm bị bác). Bản còn code để chạy lại: commit
> `0591f68` trên nhánh `codex/remote-benchmark-seed0` (`git checkout 0591f68`).

**Kết luận: BÁC BỎ** theo PROTOCOL đã khoá. Không mở `lowho`/`holdout`. `CHAMPION` giữ nguyên E019.

Dữ liệu: `results/e028/{dev,lowtune}__{e019,e028}__s{0,1,2}.json` (server khoa-gpu, 30 trận song song).
Chấm bằng `python3 -m jpbench.arms` (đơn vị là map, gộp 3 seed) và một phân tích theo instance.

## Đối chiếu tiêu chí

| # | Tiêu chí | Kết quả | Đạt |
|---|---|---|---|
| 1 | Hợp lệ 100% | 270/270 | ✓ |
| 2a | Không map nào giảm C1 | không map nào | ✓ |
| 2b | Tổng C2 không giảm ở tầng nào | A −2, B +2, S 0, LOW −1 | ✗ |
| 3 | Theo map: thắng > thua, p ≤ 0,05 (hai phía) | 40 W / 31 L / 19 T, p = 0,34 | ✗ |
| 5 | Thời gian chọn ≤ 30 s | lớn nhất 30,5 s, trung bình 10,9 s (server tải 30 trận) | ✗ (sát ngưỡng) |

## Điều đọc được

- **Cách ly đúng:** 136/137 instance không đổi đội hình cho kết quả trùng E019 từng con số. Riêng DEV_S01 seed 2
  lệch 1 phần, do giới hạn thời gian trên server tải nặng.
- **Đội hình đổi ở 133/270 instance**, nhiều hơn hẳn dự đoán (≤ 15% dev, ≤ 25% lowtune).
- **Lựa chọn không ổn định:** 63/90 map cho đội hình khác nhau giữa 3 seed. Chỉ 18 map đổi đội hình ở cả 3 seed,
  và trên 18 map đó kết quả là 10 W / 8 L. Nghĩa là phần lớn việc "dời xe tiếp nhiên liệu sang vị trí khác" là do
  nhiễu của diễn thử chọn ra, không phải tín hiệu.
  - Dời vị trí xe tiếp nhiên liệu: 127 instance, 68 W / 51 L / 8 T.
  - Chọn 0 xe tiếp nhiên liệu: chỉ 6 instance, nhưng thắng cả 6. Đây là tín hiệu duy nhất rõ ràng, khớp với quan
    sát Sendai (13/13 trên case_batch).
- **Lợi về số phần nhỏ:** trên các instance bị đổi, servings/bound 0,812 → 0,819 (+0,65% C3). Theo tầng: A +0,18%,
  B −0,18%, S +2,3%, LOW +0,7%.
- **C2 đổi ở 7 instance** (4 lên, 3 xuống), đều là dời vị trí xe tiếp nhiên liệu:
  - giảm: DEV_A08 s2, DEV_A32 s2, LT_B27 s1 và s2;
  - tăng: DEV_B10 s1 và s2, LT_B16 s2.
- Theo instance (không phải đơn vị đã khoá), kết quả là 74 W / 51 L, p = 0,049. Con số này không dùng để quyết
  định: các seed của cùng một map không độc lập với nhau, và tiêu chí C2 vẫn bị vi phạm.

## Đề xuất (thí nghiệm mới, không vá vào E028)

**E028b:** chỉ cho chọn giữa đội hình theo quy tắc `need` và đội hình 0 xe tiếp nhiên liệu. Đội hình 0 xe chỉ được
chọn khi diễn thử cả trận thắng với biên độ rõ ràng (cùng số ngày, C2 không thấp hơn). Bỏ hẳn việc dời vị trí xe
tiếp nhiên liệu, vì dữ liệu cho thấy phần đó là nhiễu. Cần PROTOCOL riêng. Bộ quyết định nên có thêm các map thừa
xăng, vì `dev` + `lowtune` chỉ có 6 instance chọn 0 xe.

Chưa có lần chạy E019 seed 3 4 5 để đo nhiễu (`run_e028.sh noise`). Kết luận trên không phụ thuộc vào lần đo đó,
vì tiêu chí 2b đã không đạt.
