# E069: còn dư địa ở đâu sau E063–E068? (chẩn đoán, không đổi champion)

Ngày: 2026-12-09. Máy: Modal (x86-64-v2, 8 nhân) cho mọi số liệu dưới đây, trừ dòng "máy M5" ở mục 2. Không gọi server thi.

## 1. Practice: v5.2.1 đã ngang hoặc hơn đội mạnh nhất đã biết

`bench --set practice`, CHAMPION, seed 0/1/2, `--modal` ([practice__cpp_v521.json](results/practice__cpp_v521.json)). Đối chiếu với điểm cao nhất đọc được ngày 2026-11-10 ([evidence](../../docs/evidence/2026-11-10_competitor_update.md)); mọi lần chạy đủ loại cả trận và đủ loại theo ngày.

| Câu | Đội nhất (2026-11-10) | v5.2.1 (seed 0/1/2) | TB | Chênh |
|---|---|---|---|---|
| Q01 | UMT 1: 640 | 639 / 646 / 641 | 642 | +2 |
| Q03 | UMT 1: 712 | 725 / 730 / 725 | 727 | +15 |
| Q04 | Phenikaa 1: 674 | 679 / 680 / 675 | 678 | +4 |
| Q06 | Phenikaa 1: 793 | 785 / 794 / 800 | 793 | 0 |
| Q07 | Phenikaa 1: 874 | 874 / 872 / 879 | 875 | +1 |
| Q08 | Phenikaa 1: 724 | 732 / 724 / 730 | 729 | +5 |
| Q09 | Phenikaa 1: 745 | 754 / 753 / 752 | 753 | +8 |
| Q10 | UMT 1: 737 | 736 / 736 / 744 | 739 | +2 |

Ngày lâu nhất dùng 0,22 × `daySeconds`. Điểm của đối thủ đã cũ một tháng; họ có thể đã mạnh lên.

## 2. Độ nhiễu của một cổng: thay đổi rỗng cũng cho 36 thắng / 24 thua

Cổng G1 của E065/E067 (64 trận N4, 3 × v5.0), cùng champion, cùng map:

| So sánh | Trận giống hệt | Thắng / thua | ΣΔC2 | ΣΔC3 |
|---|---|---|---|---|
| Modal so với Modal (chạy lại, [g1_champ_modal_aa](results/g1_champ_modal_aa.json)) | 64 / 64 | 0 / 0 | 0 | 0 |
| Modal so với máy M5 (E063 `g1_champ`, 8 luồng) | 2 / 64 | 36 / 24 | +4 | −3 |

- Engine tất định trên cùng một nền tảng. Khác nền tảng (x86 trên Modal so với ARM trên M5) thì phép tính số thực lệch rất nhỏ, đổi một lựa chọn hòa, và trận rẽ sang hướng khác ngay.
- Vì vậy mọi thay đổi code, dù không có tác dụng thật, đều giống như đổi seed: thắng/thua chênh nhau cỡ ±12 trên 64 trận là bình thường. Hai nhánh của một cổng phải chạy cùng nền tảng (quy tắc đã có), và cổng phải dựa vào phép kiểm dấu, không dựa vào một con số thắng thua thô.

## 3. Đọc lại E063–E068 theo mức nhiễu này

| Thí nghiệm | Thắng / thua / hòa | ΣΔC2 | ΣΔC3 | Đọc |
|---|---|---|---|---|
| E067 v5.3-A trên v5.2.1 (G1) | 29 / 26 / 9 | −6 | +42 | trong nhiễu |
| E068 `jam_self`, khối T | 23 / 22 / 3 | +38 | +105 | trong nhiễu về thắng thua |
| E065 oracle (biết trước giao thông đối thủ), G1 | 40 / 12 / 12 | +2 | +103 (+0,28%) | thật, nhưng nhỏ |
| E065 oracle, G3 (N10) | 2 / 6 / 0 | 0 | −27 | trong nhiễu |

Biết chính xác giao thông của đối thủ ngày hôm sau chỉ đem về khoảng +0,2% số phần. Mọi cách đoán hoặc chống chịu giao thông đối thủ (E066, rollout bền vững) đều bị chặn trên bởi con số này.

## Kết luận

- Trên bài một đội (practice), v5.2.1 đã ở mức đội mạnh nhất từng thấy.
- Trong trận nhiều đội, phần dư địa từ mô hình hóa đối thủ là khoảng 0,2% số phần, cỡ nhiễu của một lần đổi seed.
- Bốn ứng viên liên tiếp (E063, E064, E067, E068) không vượt nhiễu. Với kiến trúc hiện tại, solver đã chạm giới hạn đo được bằng các bộ đề của mình.
- Không mở E066 và rollout bền vững. Giữ v5.2.1.

## 4. Trần tìm kiếm: cùng engine, tìm kiếm khoảng 4 lần nhiều hơn

`iterations=16000, beam_width=800, rollout_iters=960, rollout_beam=240, time_limit=40` so với champion (4000 / 400 / 320 / 120), mọi nhánh trên Modal ([search_ceiling/](search_ceiling/)).

| Bộ | Cặp | Thắng / thua / hòa | p | ΣΔC2 | ΣΔC3 | Số phần / cận trên | Ngày lâu nhất |
|---|---|---|---|---|---|---|---|
| `tune`, một đội | 30 | 17 / 10 / 3 | 0,25 | 0 | +57 (+0,31%) | 0,809 → 0,811 | 5,4 → 12,5 s |
| G1, N4 (3 × v5.0) | 64 | 33 / 26 / 5 | 0,22 | −5 | +87 (+0,24%) | | ≤ 10,5 s |

- Gấp 16 lần (`iterations=64000, beam_width=1600, rollout_iters=1920, rollout_beam=400`, ngày lâu nhất 35,7 s) trên `tune`: 17 / 9 / 4, +47 (+0,26%), số phần / cận trên 0,811. **Không hơn gấp 4 lần**: tìm kiếm đã bão hòa.
- Tìm kiếm nhiều gấp 4 lần chỉ thêm khoảng 0,3% số phần, và không đạt ý nghĩa thống kê ở cả hai bộ. Phần cách cận trên (khoảng 19%) phần lớn là do cận lỏng, không phải do tìm kiếm thiếu.
- Cộng với mục 3: cả hai trần (biết trước đối thủ, tính toán gấp 4 lần) đều chỉ khoảng 0,2–0,3%. Với kiến trúc hiện tại, solver đã bão hòa.

## 5. C2 trên map `lean`: không phải điểm yếu so với đối thủ

Hạng C2 trung bình của mình trong 4 đội (2,5 = ngang v5.0), gộp E062 P3, lean_probe và khối T/B của E068 (nhánh champion):

| Kịch bản | Trận | Hạng C2 TB |
|---|---|---|
| lean | 72 | 2,51 |
| jam_short | 32 | 2,48 |
| worst | 12 | 2,33 |
| fuel_vlow (ngoài luật) | 12 | 2,75 |

Mức "thua C2" ở E062 P3 là do so với đội **tốt nhất** trong 3 đối thủ trên loại map rất dao động. So theo hạng, mình ngang v5.0.
