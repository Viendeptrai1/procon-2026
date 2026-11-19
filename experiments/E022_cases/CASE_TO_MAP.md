# E022 — Hợp đồng case → map (R-035)

Viết ngày 2026-11-14, sửa theo R-037 đến R-040 (phiên bản bộ sinh 2). Bộ sinh: `src/lab/case_generator.py` (`validate_case`, `generate_case`, `wrap_real`, `realized`, `config_hash`). Bộ sinh cũ `src/lab/generator.py` (profile A, B, stress) **không bị sửa**, nên mọi bộ đề đã đóng băng giữ nguyên fingerprint (test đã có).

## 1. Nguyên tắc

- **Không đổi giá trị yêu cầu một cách ngầm.** Sau khi sinh, đo lại giá trị thực trên instance (`realized`) và ghi cạnh giá trị yêu cầu. Case không dựng được thì ném `CaseNotRealizable` kèm lý do; không tự đổi tham số. `validate_case` chạy trước khi sinh (**biên luật VN đã xác minh: cạnh 8 đến 32, 4 đến 10 ngày, 3 đến 8 xe**, theo `docs/official/2026_Procon_Problem VI.md`, `RULE_LIMITS`; kiểu và phạm vi số nguyên, `1 ≤ brands ≤ spots`, `busy < jam`, `s`, `phi`, `t`, `terrain` hữu hạn và hợp lệ, spot + xe ≤ số ô), và sau khi sinh kiểm lại số điểm bán, số loại, số xe, kho bằng số xe (R-037). API chung chỉ áp **luật**; miền khảo sát hẹp hơn của thiết kế (cạnh 16 đến 32, ngày 4 đến 7, xe 4 đến 7) là lựa chọn thiết kế do `design.py` giữ, không gọi là luật; `s`, `phi`, hai ngưỡng chưa có cận VN đã xác minh nên không bị chặn ở đây (R-041).
- Mỗi instance, tổng hợp lẫn L1, có cùng một schema metadata: `case_id`, `case_hash`, `layer`, `origin_kind` (`synthetic` hoặc `real`), `map_seed` (`null` cho L1 vì map thật không do bộ sinh rút), `case_generator_version`, `realized` (đo trên instance; L1 đo từ file nguồn) (R-038). Seed ngẫu nhiên là chuỗi `"case:{case_id}:{map_seed}:v{RNG_TAG}"` với `RNG_TAG = 1` cố định, để nâng phiên bản bộ sinh không làm đổi map đã có. Phiên bản 2 chỉ thêm kiểm tra và metadata; nội dung gameplay của 24 file pilot giữ nguyên từng byte.
- Instance pilot nằm trong thư mục riêng (`data/instances/case_pilot/`), tách khỏi mọi bộ cũ.

## 2. Công thức dựng map (L2, L3, L4)

| Thành phần | Quy tắc | Sai số công bố |
|---|---|---|
| Địa hình | số ô đường, núi, ao = floor(tỉ lệ × số ô) theo `terrain` của case (pha giữa mẫu A và B theo `t`), phần còn lại là đồng bằng; xáo trộn độc lập, vẽ lại đến khi mọi ô đi được liên thông (cùng hàm với profile A và B) | mỗi tỉ lệ lệch tối đa 3/(W·H) so với yêu cầu (phần dư dồn vào đồng bằng) |
| Điểm bán | số điểm bán của case, đặt trên ô đồng bằng có ít nhất một ô đường kề (hiệu chỉnh từ map thật) | chính xác |
| Loại udon | số loại của case; mỗi loại ít nhất một điểm, các điểm còn lại rút đều | chính xác |
| Kho | mọi điểm có kho = số xe của case (quyết định cho bộ mới: **không dùng nhánh "mixed"** của profile A cũ) | chính xác |
| Xe xuất phát | ô đồng bằng không phải điểm bán; ưu tiên khoảng cách đôi một 9 ô hex, hạ dần khi tìm kiếm có giới hạn (tối đa 2000 lần thử mỗi mức) không đặt được; **không** tuyên bố đây là mức lớn nhất khả thi (R-040); **một danh sách duy nhất** cho đội duy nhất (như `dev`) | khoảng cách thực được ghi; có thể < 9 trên map nhỏ |
| Số bước mỗi ngày | dạng từng ngày rút đều độc lập trong [0,386; 1,614] × trung bình (tỉ lệ 61/158 đến 255/158 của khuôn A), rồi co về tổng = round(s·(W+H)·số ngày) bằng phần dư lớn nhất | \|s thực − s\| ≤ 0,5/(số ngày·(W+H)) |
| Nhiên liệu | round(phi × bước ngày 1) | \|phi thực − phi\| ≤ 0,5/bước ngày 1 |
| Ngưỡng | busy và jam lấy nguyên từ case | chính xác |
| Giây mỗi ngày | 45 khi t ≥ 0,5; ngược lại rút 30 hoặc 45 (như profile B và A) | — |
| Số đội, `players` | 1, như `dev`; giao thông thêm sau bằng `src/lab/traffic.py` | — |

Không dùng khoảng bước cố định A (61–255) hay B (59–210) của bộ sinh cũ cho case mới.

## 3. L1 (map thật)

`wrap_real` đọc **nguyên bản đồ, bước mỗi ngày và nhiên liệu gốc**, kiểm băm map + điểm bán **và** băm toàn bộ cấu hình trận (`config_sha256`: map, điểm bán và kho, bước và giây mỗi ngày, nhiên liệu, hai ngưỡng, thời gian chọn xe, các danh sách xuất phát; không gồm tên, id, `players`, `traffic`) khớp với case, rồi trả một bản sao (deep copy); file gốc không bao giờ bị sửa. File nguồn đổi nhiên liệu, bước ngày, xuất phát hay ngưỡng thì `wrap_real` từ chối (R-039). Chính sách N: **toàn bộ benchmark nhiễu dùng N = 46** (hằng số E020) để cùng một mô hình; `make_variant` đặt `players` = `traffic.teams` = 46, còn `real_team_count` (46 hoặc 47) chỉ là thông tin về file nguồn. Muốn mô phỏng đúng số đội từng trận thì làm biến thể riêng, không đổi lặng lẽ bộ đang so.

## 4. Chọn pilot (khoảng 12 case)

Chọn theo quy tắc cố định, không chọn theo kết quả: L1: practice Q01 (khuôn A) và mock Q11 (khuôn B). L2: case đầu tiên có làm tròn cả sigma và rho; case đầu tiên chỉ làm tròn rho; case days = 4 của gốc A; case phi = 3,0 của gốc A. L3: 2 case "vùng giữa" đầu tiên theo id; 2 case ngoài miền do làm tròn. L4: case đầu và cuối theo id. Mỗi case một seed map (0), hai mức giao thông (`quiet`, `mid`). Đây là tập kiểm kỹ thuật, không phải mẫu thống kê để xếp hạng solver.

## 5. Điều chưa quyết

- Thứ tự ngày dài ngắn không được kiểm soát (iid), như bộ sinh cũ.
- Hình dạng phân bố chuỗi (chuỗi chỉ một điểm là có thể xảy ra, độ hiếm không được kiểm soát).
- Địa hình chỉ trên đoạn giữa A và B.
- Xuất phát gần hoặc xa điểm bán không được kiểm soát.
