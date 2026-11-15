# E022 — Bảng nguồn của từng ràng buộc

Ba loại nguồn: **VN** = đề Việt Nam đã đọc (`docs/official/2026_Procon_Problem VI.md`); **Quan sát** = đo trên file thật (practice, mock) hoặc trên bộ sinh hiện tại; **Nhật** = bộ hỏi-đáp Nhật như ghi trong `claude/tai-lieu-tham-khao-hexudon.md` (tài liệu này nằm ở Project "procon", không nằm trong repo); **Chọn** = phạm vi do mình chủ động chọn cho benchmark. Trạng thái "chưa xác minh" nghĩa là chưa có nguồn VN.

| Ràng buộc | Giá trị | Loại nguồn | Đường dẫn / mục | Trạng thái |
|---|---|---|---|---|
| Cạnh bản đồ | 8 đến 32 | VN | đề VN, mục "Bản đồ" (dòng 26) | đã xác minh |
| Cạnh dùng trong benchmark | 16 đến 32 | Chọn | E022 `AXES` | chủ động chọn; map thật chỉ 25 đến 32 |
| Số ngày | 4 đến 10 | VN | đề VN dòng 18 | đã xác minh |
| Số xe mỗi đội | 3 đến 8 | VN | đề VN, mục "Các tác nhân" | đã xác minh |
| Số xe dùng trong benchmark | 4 đến 7 | Chọn | E022 `AXES` | chủ động chọn; map thật 4 đến 6 |
| Số loại udon | 1 đến số điểm bán | VN | đề VN, mục "Chuỗi nhượng quyền" | đã xác minh |
| Loại udon dùng trong benchmark | rho = loại/điểm bán từ 0,5 đến 0,9, tối thiểu 2 loại | Chọn | E022 `AXES` | chủ động chọn; map thật rho 0,5 đến 0,8 |
| Kho mỗi điểm | 1 đến số xe | VN | đề VN, mục "Kho dự trữ" | đã xác minh; E022 cố định bằng số xe (xem dưới) |
| Điểm bán nằm trên ô đồng bằng, không trùng ô xuất phát | — | VN | đề VN, mục "Các điểm đến" và "Các tác nhân" | đã xác minh; E021 đo thấy không điểm nào nằm trên đường |
| Số điểm bán | từ số xe đến max(W,H) | Nhật | project doc, mục "Phạm vi tham số" | chưa xác minh VN; map thật 30 đến 32 (A) và 20 (B) |
| Bước mỗi ngày | từ W+H đến 4(W+H) | Nhật | project doc | chưa xác minh VN; map thật s = bước/(W+H) từ 2,05 đến 2,97 |
| Nhiên liệu | 1 đến 3 lần bước ngày 1 (phi) | Nhật | project doc | **chưa xác minh VN**; map thật phi 1,15 đến 2,70; `dev` có 6 map phi < 1 và 12 map phi > 3. Giữ phi là phạm vi chủ động chọn, không dùng để kết luận `dev` sai luật |
| Ngưỡng đông đúc | 1 đến 5 | Nhật | project doc | chưa xác minh VN; đề VN chỉ ghi "thay đổi theo từng trận"; map thật 1 đến 5 |
| Ngưỡng ùn tắc | 2 đến 10, lớn hơn ngưỡng đông | Nhật | project doc | chưa xác minh VN; map thật 3 đến 10 |
| Chia lưu lượng cho số đội | có | VN | đề VN dòng 55 | đã xác minh |
| Danh sách ô xuất phát | **một danh sách duy nhất trong mỗi file**, mọi đội dùng chung | Quan sát | 17 file practice + mock | đã kiểm (17/17); project doc cũng ghi "các đội dùng chung một bộ vị trí xuất phát" |
| Số đội | 46 đến 47 | Quan sát | 17 file practice + mock | đã kiểm |
| Hai khuôn địa hình | A (21/34/20/25%) và B (46/24/15/15%) | Quan sát | E021 | đã kiểm trên 12 map thật |
| Xe xuất phát cách nhau ≥ 9 ô hex | — | Quan sát | `src/lab/generator.py` đầu file | chưa xác minh từ đề VN |

## Các yếu tố cố định ở bản này

Cột "Bộ sinh cũ" mô tả `src/lab/generator.py` (profile A, B, stress) **có điều kiện theo profile**; cột "Quyết định cho bộ mới" là recipe của `src/lab/case_generator.py` (`CASE_TO_MAP.md`).

| Yếu tố | Bộ sinh cũ | Quyết định cho bộ mới | Giới hạn độ phủ kéo theo |
|---|---|---|---|
| Kho mỗi điểm | profile A: bằng số xe, riêng 1/8 số map trộn số xe − 1 và số xe (nhánh "mixed"); profile B: bằng số xe; stress: rút đều 1 đến số xe | luôn bằng số xe, không có nhánh mixed | chưa phủ kho thấp; đề VN cho phép 1 đến số xe |
| Bước mỗi ngày | rút độc lập đều trong khoảng cố định (A 61–255, B 59–210; stress khoảng riêng) | từng ngày rút đều trong [0,386; 1,614] × trung bình, co về tổng = round(s·(W+H)·ngày) | chỉ ấn định trung bình qua s; thứ tự ngày dài ngắn không kiểm soát |
| Chuỗi | mỗi chuỗi ≥ 1 điểm, phần còn lại rút đều | như cũ | **chưa kiểm soát cấu trúc chuỗi hiếm** (chuỗi chỉ một điểm vẫn có thể xảy ra) |
| Xuất phát | ô đồng bằng không phải điểm bán, ưu tiên cách nhau 9 ô hex, hạ dần khi tìm kiếm có giới hạn không đặt được; một danh sách cho đội duy nhất | như cũ; khoảng cách thực được ghi | chưa phủ xuất phát gần hoặc xa điểm bán |
| Giây mỗi ngày | A: 30 hoặc 45; B: 45 | 45 khi t ≥ 0,5; ngược lại 30 hoặc 45 | chưa là trục |
| Địa hình | tỉ lệ cố định theo profile | t chỉ chạy trên đoạn giữa khuôn A và B | không phủ toàn không gian tỉ lệ bốn loại |
