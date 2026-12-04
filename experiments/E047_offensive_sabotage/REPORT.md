# E047: Chế độ tấn công gây tắc miễn phí (`sabotage_mode="refuel_tail"`), báo cáo

- **Ngày:** 2026-12-04
- **Trạng thái:** **giữ dạng tùy chọn (`sabotage_mode="off"` mặc định; `"refuel_tail"` sẵn sàng bật tay)** — không đạt tiêu chí bật mặc định vì có hiệu ứng boomerang `-1 C2` trên nhóm `EX`, dù thực sự gây sát thương bất đối xứng rõ rệt về `C3` trong đối kháng 1v1 (`N2`).
- **Commit đo:** `0b4c580` (trên nền `E046b` `1b67c11`)

---

## 1. Kết quả đối kháng 1v1 Arena N2 (`ood_dev`, 40 đề, đấu trực diện với `cpp_v50` cố định)

| Phiên bản | Điểm đội mình (`seat0`) | Điểm đối thủ `v50` (`seat1`) | Hiệu số `(ours − opp)` | Đối đầu trực tiếp `H2H` (`#1`) | `Valid` / `cap` |
|---|---|---|---|---|---|
| **`E046b` (`sabotage_mode="off"`)** | `7682 C2 / 26,881 C3` | `7682 C2 / 26,834 C3` | `+0 C2 / +47 C3` | `21 W / 13 L / 6 T` (`#1: 27/40`) | `40/40`, `cap=0` |
| **`E047` (`sabotage_mode="refuel_tail"`)** | `7681 C2 / 26,841 C3` | `7682 C2 / 26,722 C3` | `-1 C2 / +119 C3` | `21 W / 13 L / 6 T` (`#1: 27/40`) | `40/40`, `cap=0` |

### Phân rã theo từng nhóm cấu trúc (N2 1v1)

| Nhóm | `E046b (OFF)` hiệu số `(ours − opp)` & `H2H` | `E047 (SAB)` hiệu số `(ours − opp)` & `H2H` | Nhận xét |
|---|---|---|---|
| `AR` (trục vòng) | `+0 C2, +8 C3` (`6W / 2L / 2T`) | **`+0 C2, +16 C3`** (`6W / 2L / 2T`) | Tăng gấp đôi khoảng cách C3 |
| `CH` (cầu cổ chai) | `+0 C2, -9 C3` (`3W / 6L / 1T`) | `+0 C2, -11 C3` (`3W / 5L / 2T`) | Cả 2 đội đều phải qua cầu → boomerang ngang nhau |
| **`CL` (cụm + cô lập)** | `+0 C2, +0 C3` (`5W / 5L / 0T`) | **`+0 C2, +45 C3`** (**`7W / 3L / 0T`**) | **Ăn đứt**: hạ đối thủ `-40 C3` trong khi ta tăng `+5 C3` |
| **`EX` (biên cực khó)** | **`+0 C2, +48 C3`** (**`7W / 0L / 3T`**) | `-1 C2, +69 C3` (`5W / 3L / 2T`) | **Boomerang C2**: ta mất `-2 C2` (`2058→2056`) vs đối thủ `-1 C2` |

*(Ghi chú: Luồng Arena N4 của E047 chạy được `12/40` map — `AR` `#1: 6/10`, `CH01-02` `1/2` — thì workspace Modal `hzkhalid02` báo `ConflictError: workspace is disabled` nên dừng giữa chừng; không lưu file kết quả dở dang.)*

---

## 2. Chẩn đoán cơ chế (Kết luận lý thuyết trò chơi thực nghiệm)

1. **Tấn công gây tắc thực sự có tác dụng bất đối xứng trên C3:**
   - Trong trận 1v1 (`N2`), các đợt xuất kích khứ hồi bằng bước nghỉ của xe tiếp xăng (`0` tổn thất trong ngày) đã đánh tụt **`-112 C3`** của đối thủ `cpp_v50` (`26,834 → 26,722`) trong khi chỉ dội ngược **`-40 C3`** về đội mình (`26,881 → 26,841`), nâng chênh lệch C3 từ **`+47 → +119 C3`**.
   - Đặc biệt hiệu quả trên map phân cụm lệch (`CL`: `5W/5L → 7W/3L`, `+45 C3` margin) — nơi 2 đội tách vùng rõ rệt.
2. **Tại sao KHÔNG nên bật mặc định khi thi thật BTC:**
   - Trên các map C2 siêu căng (`EX`), việc làm đỏ thêm ô đường trên bản đồ chung có thể dội ngược làm chính ta rớt `-1..-2 C2` vào 1–2 ngày sau — mà luật BTC ưu tiên tuyệt đối `C1 → C2 → C3` (mất 1 C2 là thua trắng dù hơn `+69 C3`!).
   - Trong trận thi BTC thật có **20–46 đội**, mẫu số lớn làm lực gây tắc của 1 xe bị pha loãng mạnh (hàm `_apply_refuel_tail_sabotage` cũng đã tự khóa khi `n_teams > 8`).
3. **Quyết định:** Giữ `sabotage_mode="off"` làm mặc định sạch và an toàn tuyệt đối (không đụng hiệu năng `E046b`), đồng thời giữ nguyên tùy chọn `--param sabotage_mode='"refuel_tail"'` trong [cpp_planner.py](file:///Users/kotori/Documents/procon/src/solvers/cpp_planner.py) nếu sau này cần test đối kháng ít đội (`N2` / `N4`).

## 3. Tệp kết quả
- `experiments/E047_offensive_sabotage/results/ood_dev_N2__cpp_e047_sab.json`
- `experiments/E047_offensive_sabotage/results/ood_dev_N2__cpp_e047_sab_raw.json`
