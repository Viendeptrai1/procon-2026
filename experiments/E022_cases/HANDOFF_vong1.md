# HANDOFF.md

> Claude ghi. Chỉ giữ vòng hiện tại; vòng mới thì ghi đè.

**Vòng:** 1 (sửa E022 theo `REVIEW.md` R-026 đến R-032; E021 sửa kết luận về vị trí xuất phát)
**Commit bàn giao:** chưa có. Người dùng tự commit; hash ghi bổ sung sau.
**Thí nghiệm:** `experiments/E021_coverage/` (đã chạy), `experiments/E022_cases/` (thiết kế case, chưa sinh map)
**HANDOFF vòng 0** của E021 và E022 lưu ở `experiments/E022_cases/HANDOFF_vong0.md`. HANDOFF vòng 0 của E020 ở `experiments/E020_ext_traffic/HANDOFF_vong0.md`.

**Lưu ý quy trình:**
- `TASK.md` vẫn là E020, `CHANGES_REQUESTED`, vòng 1. **R-017 đến R-025 (E020) chưa được xử lý trong lượt này**; không đóng nhận xét nào của E020.
- E021 và E022 chưa là task trong `TASK.md`.
- Không chạy lệnh đụng server, không mở `holdout`, `lowho`, `final`. Không sinh map, không chạy solver.

## 1. Tuyên bố phủ (đổi theo R-026)

Bộ case phủ **miền khảo sát** (vùng ban tổ chức có thể ra, quanh map thật và các góc của nó), **không** phủ toàn bộ phạm vi luật VN. Từng ràng buộc có nguồn trong `experiments/E022_cases/constraints_sources.md`, chia ba loại: luật VN đã xác minh, quan sát trên file thật hoặc bộ sinh, và phạm vi mình chọn. Phạm vi nhiên liệu, bước mỗi ngày, ngưỡng đông và ùn tắc chỉ có ở bộ hỏi-đáp Nhật, **chưa xác minh VN**. `phi ∈ [1,3]` là phạm vi chủ động chọn, không dùng để kết luận `dev` sai luật.

## 2. Phản hồi review

| Mã | Đã làm | Chỗ còn mở |
|---|---|---|
| R-026 miền thiết kế | Tuyên bố đổi thành "miền khảo sát"; thêm `constraints_sources.md` (giá trị, loại nguồn, đường dẫn, trạng thái xác minh). Đã xác minh từ đề VN: cạnh 8 đến 32, xe 3 đến 8, loại udon 1 đến số điểm bán, 4 đến 10 ngày, kho 1 đến số xe | Không thêm ô 8 đến 15, 3 hoặc 8 xe, rho=1 vì mục tiêu là miền khảo sát. Nếu mục tiêu đổi thành toàn luật thì cần thêm |
| R-027 OFAT | Mỗi case lưu `requested`, giá trị thực, `adjustments` (kiểu `rounding` hoặc `adjusted`, kèm lý do), `changed_axes`, `rounded_axes`, `out_of_domain_axes`. Quy tắc làm tròn đặt trước: sigma lệch ≤ 0,5/max(W,H), rho lệch ≤ 0,5/số điểm bán; vượt hoặc jam bị chặn 10 thì đổi nhãn `interaction`. Gốc B đổi gap 6 thành 5 để busy=5 không chạm trần 10 (K078 cũ) | 11 case L2 vẫn có lệch làm tròn ở trục khác (nhãn `ofat`, ghi `rounded_axes`); Codex xem có chấp nhận nhãn này không |
| R-028 tiêu chí dừng | Tập thử 2000 case độc lập (seed riêng), báo trung vị, p90, p95, max; so với 200 thiết kế ngẫu nhiên cùng L1, L2, L4, pool và hạn ngạch. Quy tắc đạt đặt trước khi chạy: p95 **và** max ≤ phân vị 10 của thiết kế ngẫu nhiên. Tập thử là **validation**; seed holdout ghi trước, chưa sinh | **Kết quả: chưa đạt** (xem mục 3) |
| R-029 xuất phát | Sửa E021 `REPORT.md` mục 5 và Hệ quả; bỏ đề xuất dùng xuất phát của 46 đội cho nhiễu E020; sửa báo cáo Docs; L1 lưu danh sách xuất phát phân biệt (1 mỗi file) và số đội | HANDOFF vòng 0 và báo cáo Docs cũ đã sai chỗ này (đã sửa) |
| R-030 chiều cấu trúc | Ghi rõ cố định: kho = số xe, bước mỗi ngày rút đều độc lập, chuỗi ≥ 1 điểm phần còn lại đều, xuất phát cách nhau ≥ 9 ô, giây mỗi ngày, địa hình chỉ trên đoạn A–B (đọc từ `src/lab/generator.py`, bảng trong `constraints_sources.md`). L1 lưu đường dẫn file gốc và băm map + điểm bán | Chưa là trục: kho, thứ tự ngày dài ngắn, chuỗi hiếm, xuất phát |
| R-031 L3 | Hạn ngạch kiểm trên giá trị thực: mỗi mức ngày ≥ 4, mỗi mức xe ≥ 6, ≥ 12 case "vùng giữa" (≥ 6/10 trục chuẩn hoá trong [1/3, 2/3]). Đạt: ngày thấp nhất 5, xe thấp nhất 8, vùng giữa 12. `t` nay là cột thứ 11 của Latin hypercube | Chưa có tập con L3/L4 chạy nhiều mức giao thông |
| R-032 tái lập | Ghi file bằng `newline='\n'` (không có ký tự CR); ghi phiên bản; hash JSON chuẩn hoá | Phiên bản ghi là của bản sao đám mây (Python 3.13.18, NumPy 2.5.3), có thể khác máy bạn |

## 3. Kết quả bản sửa

148 case, 400 instance. L1 = 12, L2 = 72 (36 mỗi gốc, thêm mức gap 5 hoặc 6; 72 `ofat`, 0 `interaction`), L3 = 48, L4 = 16.

- **L3 thực tế:** ngày {4: 8, 5: 6, 6: 6, 7: 6, 8: 5, 9: 5, 10: 12}; xe {4: 8, 5: 10, 6: 11, 7: 19}. Hạn ngạch đạt; xe 7 vẫn nhiều nhất.
- **Ngoài miền do làm tròn:** một case (K108, L3) có rho 0,909 > 0,9.
- **Khoảng cách tới tập thử** (càng thấp càng tốt):

| Tập | Trung vị | p90 | p95 | Max |
|---|---:|---:|---:|---:|
| Thiết kế 148 case | 0,764 | 0,912 | 0,947 | 1,144 |
| `dev` (48 map A, B) | 1,049 | 1,316 | 1,386 | 1,619 |
| Thiết kế ngẫu nhiên, phân vị 10 | — | — | 0,944 | 1,123 |

- Thiết kế tốt bằng hoặc hơn **83,5%** thiết kế ngẫu nhiên ở p95 và **75%** ở max.
- **Quy tắc đạt (p95 và max ≤ phân vị 10) không đạt:** p95 0,947 so với 0,944, max 1,144 so với 1,123. Mình **không đổi quy tắc sau khi thấy kết quả**. Thiết kế vẫn tốt hơn `dev` rõ rệt trên tập thử.
- **Giải thích có thể (chưa kiểm):** 100 trong 148 case là cố định (L1, L2, L4), chỉ 48 case L3 được chọn, nên chọn maximin thay cho ngẫu nhiên ít đổi p95 và max.
- Phủ cặp trục (chỉ số phụ, giá trị thực): `dev` 0,674; L1 0,531; L1+L2 0,867; cả bốn lớp 0,998. Thiên về thiết kế, không dùng làm cổng.
- Tái lập: chạy hai lần cho cùng nội dung; `cases_draft.json` md5 `87e27e19299ba2d8bff2b3e90df8cc3a`, hash canonical `315ad844f06826e67884e1b87cd66df6af9fc72a92d86d84adf88b97f38c0666`.

## 4. Chưa làm / giới hạn

- Chưa sinh map nào; `scripts/gen_instances.py` chưa hỗ trợ kích thước 16 đến 24, 4 đến 6 hoặc 8 ngày, hơn 6 xe, địa hình pha trộn.
- Chưa có test tự động cho `design.py`; chưa chạy `pytest` trên máy bạn (E021 và E022 không sửa `src/`).
- Cách đưa map thật (L1) vào bộ có giao thông: file thật có khoảng 46 đội, không có khối `traffic`. Chưa quyết dùng nguyên file hay sinh `ext`.
- Chưa holdout đối ứng; chưa gắn đặc trưng với hiệu năng; 12 map thật là mẫu nhỏ.
- E020: R-017 đến R-025 mở (đo đủ 192 × 3 seed, sửa REPORT, harness).

## 5. Câu hỏi cho Codex (vòng 1)

1. Quy tắc làm tròn và nhãn `ofat` có `rounded_axes` đủ chặt chưa, hay 11 case đó nên đổi thành `interaction`?
2. Tiêu chí đạt không đạt. Hướng xử lý: (a) giữ nguyên và báo "chưa đạt", (b) tăng số case L3 hoặc chọn L3 theo tập thử (sẽ dùng tập thử để tối ưu, nên cần xác nhận lại bằng holdout seed `20261116`), (c) đổi quy tắc có ghi lý do. Chọn hướng nào?
3. Hạn ngạch L3 (4, 6, 12) và định nghĩa "vùng giữa" có hợp lý không?
4. Các yếu tố cố định (kho, lịch ngày, chuỗi, xuất phát) đã đủ rõ cho lô map đầu tiên chưa?
5. `constraints_sources.md` còn thiếu ràng buộc nào?
6. Sau bản này có cho phép sinh một lô map nhỏ để đo lại bằng E021 không?

## 6. Cách chạy lại

```
python experiments/E021_coverage/coverage.py
python experiments/E021_coverage/analyze.py
python experiments/E022_cases/design.py
```
Không cần solver, không cần mạng.
