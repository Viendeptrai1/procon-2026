# HEXUDON: So sánh Python E019, E033 và C++ v4.5

**Kết quả chính:** Trên 102 bản đồ cùng seed 0, C++ v4.5 **thắng 100, thua 0, hòa 2** trước mỗi bản Python. So với **E033**, bản C++ tăng **8 C2** (tổng số loại tính theo ngày) và **1.551 phần (+3,15%)**. So với **E019**, mức tăng là **7 C2** và **1.728 phần (+3,52%)**. Cả ba bản có cùng số loại udon toàn trận trên từng map.

## 1. Ba phiên bản được so sánh

- **Bản Python trước nâng cấp:** `planner_e019_mstart` (E019), cấu hình champion cũ mà repo dùng làm đối chứng trong thí nghiệm E037. Dữ liệu E019 dùng ở bảng chính được ghi tại commit `0cf7297`. [Luồng E019](../context/e019_workflow.md) · [Báo cáo E019](../experiments/E019_mobile_start/REPORT.md)
- **Bản Python có hẹn đổ xăng:** E033 dùng cấu hình E019 cộng `meet=true`, đo ở commit `5f13ac9`. E033 giữ cách chấm rollout của E019 và thêm một phương án cho xe tiếp xăng ra gặp xe tuần tra. Kết quả vòng xác nhận ở mục 4 giải thích vì sao E033 chưa được chọn làm champion. [Giao thức E033](../experiments/E033_meet/PROTOCOL.md) · [Báo cáo E033](../experiments/E033_meet/REPORT.md)
- **Bản C++ sau nâng cấp:** `cpp_planner` v4.5 (E039), mặc định trên `traffic-and-rollout` ở commit `0ca8a60`. Kết quả bảng chính được đo ở `848ac70` với `pick_mode="rollout"`, `kind_time=8.0`. Bản này xây trên v3.1 (E037) và v4.4 (E038). [Cấu hình champion](../scripts/run_lab.py) · [Báo cáo E039](../experiments/E039_pick_mode/REPORT.md)

Ba bản cùng giải bài toán lập tuyến cho nhiều xe trên lưới hex, dưới ràng buộc bước đi, xăng, tồn kho ở từng điểm bán và giao thông. Điểm được ưu tiên theo thứ tự **C1** (số loại udon khác nhau cả trận), **C2** (tổng số loại khác nhau tính từng ngày), rồi **C3** (tổng số phần). Luật thi dùng thời gian phản hồi để phân hạng khi ba điểm bằng nhau. Bảng benchmark bên dưới giữ các cặp đó là hòa và trình bày thời gian riêng. [Bộ tính điểm](../src/core/scorer.py) · [Bộ so sánh benchmark](../src/lab/compare.py)

## 2. Thuật toán thay đổi ở đâu?

| Thành phần | Python E019 | Python E033 | C++ v4.5 |
|---|---|---|---|
| **Chọn loại xe đầu trận** | Quy tắc `need` chọn xe cuối làm xe tiếp xăng khi nhu cầu xăng ước tính vượt dung tích bình. | Như E019. | Mô phỏng nhanh cả trận để so phương án 0 xe tiếp xăng với từng cách chọn 1 xe. Tối đa 4 seed cho mỗi phương án, mỗi lần dùng 350 vòng và beam 120. Có phương án trung tâm `central` để quay về nếu kết quả mô phỏng thiếu ổn định hoặc cửa sổ chọn xe còn dưới 2,5 giây. |
| **Lập tuyến trong ngày** | Dijkstra với chi phí `bước + λ × xăng`, chèn điểm theo thứ tự ưu tiên loại rồi số phần, thêm các điểm khởi đầu từ beam 200 và dùng 200 vòng gỡ rồi chèn lại trong lần dựng tuyến chính. | Giữ khung E019, thử thêm một cách dựng tuyến `MeetRoutes` với ngân sách xăng tạm tính bằng xăng đang có cộng một bình. | Giữ khung tìm kiếm theo tuyến nhưng chạy nhiều phương án song song trong C++17. Mặc định 4.000 vòng và beam 400. Tính cả hàng nhặt khi đi ngang spot, tối ưu thứ tự ghé bằng `2-opt`, chuyển/đổi điểm giữa các xe, ghép tuyến từ tập ứng viên và sửa tuyến để lấy loại còn thiếu. |
| **Tiếp xăng** | So tuyến có trạm cố định với tuyến không trạm. Lịch hai trạm là một phương án riêng khi có ngày dài hơn ngưỡng `mobile_gate=1.3`. Xe tiếp xăng có thể cứu xe ít xăng cuối ngày. | Mỗi xe tuần tra được hẹn tối đa một lần, tại spot muộn nhất mà bình hiện tại còn đủ xăng để tới và đoạn còn lại vừa một bình. Xe nào đến trước thì chờ. Nếu vượt thời gian hoặc xăng, cắt đuôi tuyến hay bỏ hẹn. | Mở rộng tuyến hẹn gặp lên tối đa hai lần hẹn mỗi xe một ngày, kể cả tại vị trí xuất phát. Tiếp xăng chủ động theo đoạn tuyến ở ô không phải đường; dùng Dijkstra ngược để tìm điểm hẹn khả thi. |
| **Nhìn trước từ kế hoạch hôm nay** | Mô phỏng hôm nay và lập nhanh kế hoạch cho ngày mai bằng 40 vòng. Nếu vẫn thiếu loại hôm nay thì thử thêm tối đa 8 phương án khi còn thời gian. | Phương án hẹn phải vượt bước so điểm trong ngày (`guard`) rồi mới cạnh tranh ở rollout hôm nay + ngày mai. Planner nhanh cho ngày mai vẫn dùng cấu hình E019. | Sàng lọc theo điểm hôm nay, chấm một ngày tương lai cho nhóm còn lại rồi mở rộng tối đa ba ngày tương lai cho các ứng viên tốt. Điểm số phần tương lai được giảm trọng số bằng hệ số 0,82. Khi ngày sau quá ngắn, thử bố trí xe xa nhau ở cuối ngày để dễ phủ đủ loại. |
| **Giao thông** | Rollout dự báo giao thông ngày sau từ dấu vết di chuyển của riêng đội mình. | Như E019. | `traffic_mode="auto"` nhận diện tình huống nhiều đội từ dữ liệu quan sát. Với một đội, thử né các ô đường gần ngưỡng tắc. Với nhiều đội, dùng trạng thái đường đã quan sát làm dự báo cho các ngày rollout. |
| **Kiểm tra và giới hạn thời gian** | Dùng simulator Python để so các phương án và loại kế hoạch phạm luật. | Tính thêm phương án hẹn trong cùng ngân sách ngày. Trên map nặng, phần tính thêm có thể lấy thời gian của các lượt `complete` dùng để tìm loại còn thiếu. | Python vẫn điều phối và kiểm tra kế hoạch C++ trả về bằng `HexudonSimulator`, dùng GreedyBFS dự phòng nếu không có kế hoạch hợp lệ. Ngân sách tìm kiếm mặc định là 35% thời gian mỗi ngày. |

E019 đặt nền cho việc thử nhiều tuyến rồi dùng mô phỏng để chấm cả hôm nay và ngày mai. E033 đưa điểm hẹn vào cách dựng tuyến này. Bản C++ mở rộng hẹn tiếp xăng, đồng thời tăng số vòng tìm kiếm và thêm các cách chấm tuyến. Chênh lệch điểm đo được là hiệu quả của **toàn bộ gói nâng cấp**. Riêng bước chọn xe của E039 là một phép thử hẹp hơn vì giữ nguyên phần lập tuyến v4.4.

Trong mã E039, ngưỡng 99% trần C2 của phương án `central` chặn việc đổi xe chỉ vì dự báo C2/C3 dễ nhiễu; ứng viên hơn rõ về C1 vẫn có thể được chọn. Khi C1/C2 ngang nhau, phương án mới ban đầu phải cải thiện C3 hơn ngưỡng tương ứng (`0,8%` nếu có 1 xe tiếp xăng, `1%` nếu có 0 xe), với mức sàn 4 phần trong code. [Planner Python](../src/solvers/route_planner.py) · [Lớp điều phối C++](../src/solvers/cpp_planner.py) · [Lõi C++](../src/solvers/cpp_core/hex_engine.cpp)

## 3. Kết quả trực tiếp: C++ v4.5 so với Python E019

Bảng được tính lại từ JSON lưu trong repo. Hai phía có cùng fingerprint của bộ đề, cùng danh sách bản đồ và đúng một record seed 0 cho mỗi map. `holdout` gồm 60 đề A/B và 12 đề kiểm tra sức chịu tải (`HO_S`); `lowho` gồm 30 đề ít xăng. Δ là **C++ trừ Python**; phần trăm C3 tính trên tổng số phần của Python trong từng hàng.

| Bộ đề | Map | Thắng / thua / hòa | Δ C1 | Δ C2 | Tổng C3 Python → C++ | Δ C3 |
|---|---:|---:|---:|---:|---:|---:|
| `holdout` A/B | 60 | 60 / 0 / 0 | 0 | +2 | 35.019 → 35.970 | +951 (+2,72%) |
| `holdout` stress | 12 | 10 / 0 / 2 | 0 | +4 | 4.748 → 4.963 | +215 (+4,53%) |
| `lowho` ít xăng | 30 | 30 / 0 / 0 | 0 | +1 | 9.326 → 9.888 | +562 (+6,03%) |
| **Tổng** | **102** | **100 / 0 / 2** | **0** | **+7** | **49.093 → 50.821** | **+1.728 (+3,52%)** |

Cả hai bản có **102/102 lượt hợp lệ**. V4.5 có **0 ngày dùng phương án dự phòng** và **0 ngày được ghi là chạm ngân sách tìm kiếm** trên hai bộ này. Trong 100 trận thắng, 3 trận phân hạng ở C2 và 97 trận phân hạng ở C3. Hai trận hòa là `HO_S07` và `HO_S11`.

| Bản đồ | C1 / C2 / C3: Python → C++ | Kết quả đáng chú ý |
|---|---|---|
| `HO_S08` | `18 / 90 / 548` → `18 / 90 / 675` | +127 phần (+23,18%), mức tăng tuyệt đối lớn nhất trong 102 cặp. |
| `LH_B16` | `16 / 112 / 334` → `16 / 112 / 402` | +68 phần (+20,36%) trên đề ít xăng. |
| `LH_B18` | `16 / 112 / 269` → `16 / 112 / 333` | +64 phần (+23,79%) trên đề ít xăng. |
| `HO_S10` | `45 / 321 / 342` → `45 / 325 / 344` | +4 C2, mức tăng C2 lớn nhất trong 102 cặp. |

Nguồn thô: [E019 holdout](../experiments/E019_mobile_start/results/holdout__planner_e019_mstart.json) · [E019 lowho](../experiments/E019_mobile_start/results/lowho__planner_e019_mstart.json) · [E039 holdout](../experiments/E039_pick_mode/results/holdout__cpp_v44_rollout.json) · [E039 lowho](../experiments/E039_pick_mode/results/lowho__cpp_v44_rollout.json).

## 4. Kết quả trực tiếp: C++ v4.5 so với Python E033

Mục này dùng cùng 102 map và seed 0 như mục 3. Hai bộ có fingerprint trùng giữa E033 và E039 (`9ade33a7cff0c05d` cho `holdout`, `08c49ac38e153a00` cho `lowho`), mỗi map có đúng một bản ghi hợp lệ ở mỗi bản.

| Bộ đề | Map | C++ thắng / thua / hòa | Δ C1 | Δ C2 | Tổng C3 E033 → C++ | Δ C3 |
|---|---:|---:|---:|---:|---:|---:|
| `holdout` A/B | 60 | 60 / 0 / 0 | 0 | +2 | 35.081 → 35.970 | +889 (+2,53%) |
| `holdout` stress | 12 | 10 / 0 / 2 | 0 | +6 | 4.756 → 4.963 | +207 (+4,35%) |
| `lowho` ít xăng | 30 | 30 / 0 / 0 | 0 | 0 | 9.433 → 9.888 | +455 (+4,82%) |
| **Tổng** | **102** | **100 / 0 / 2** | **0** | **+8** | **49.270 → 50.821** | **+1.551 (+3,15%)** |

Hai trận thắng theo C2 là `HO_A08` và `HO_S10`. Các trận thắng còn lại phân hạng theo số phần; hòa ở `HO_S07` và `HO_S11`.

| Map | E019 (C1 / C2 / C3) | E033 (C1 / C2 / C3) | C++ v4.5 (C1 / C2 / C3) | So với E033 |
|---|---:|---:|---:|---|
| `HO_S10` | 45 / 321 / 342 | 45 / 319 / 346 | **45 / 325 / 344** | Thắng vì **+6 C2**, dù ít hơn 2 phần. |
| `HO_S08` | 18 / 90 / 548 | 18 / 90 / 548 | **18 / 90 / 675** | +127 phần. |
| `LH_B16` | 16 / 112 / 334 | 16 / 112 / 328 | **16 / 112 / 402** | +74 phần. |
| `LH_B18` | 16 / 112 / 269 | 16 / 112 / 295 | **16 / 112 / 333** | +38 phần; E033 đã tăng 26 phần so với E019. |

**E033 so với E019 tại thời điểm thử nghiệm:** Trên `dev` + `lowtune` (90 map × 6 seed), E033 thắng **62 / 3 / 25**, thêm **839 phần (+0,29%)** và **5 C2**, với tổng thời gian solve trên server khoảng **1,39 lần**. Lượt xác nhận riêng, chạy E019 và E033 tại cùng commit `5f13ac9` với 3 seed, cho `lowho` **24 / 0 / 6** và `holdout` **33 / 5 / 34**. `HO_S10` mất tổng 4 C2 qua 3 seed, khiến E033 chưa qua cổng xác nhận. Giải thích trong nhật ký thí nghiệm là phương án hẹn chiếm ngân sách của các lượt `complete`. [Kết quả phát triển E033](../experiments/E033_meet/REPORT.md) · [Kết quả xác nhận](../tools/jpbench/README.md#xác-nhận-e033-trên-bộ-chưa-mở-3-seed-so-với-e019)

**Nguồn E033:** `data/results/e033_confirm.tgz` trong bản checkout lưu kết quả gốc, với các thành phần `experiments/E033_meet/results/holdout__e033.json` và `experiments/E033_meet/results/lowho__e033.json`. SHA-256 của archive là `4441ea7029f1b43ac9084ae12b0dc4e7254f3f227d75a7cef464a7f0afb0f37e`. Archive còn có lần chạy E019 ở `5f13ac9` phục vụ xác nhận E033. Mục 3 và bảng ví dụ vẫn dùng E019 ở `0cf7297` như đã ghi ở mục 1. [Kết quả E039 holdout](../experiments/E039_pick_mode/results/holdout__cpp_v44_rollout.json) · [Kết quả E039 lowho](../experiments/E039_pick_mode/results/lowho__cpp_v44_rollout.json)

## 5. Mỗi đợt nâng cấp đóng góp gì?

| Phép thử của repo | Bộ đo và kết quả | Diễn giải |
|---|---|---|
| **v3.1 (E037) so với E019** | 183 map, **175 / 0 / 8**. `practice_m28` thắng 5/5; `lowho` thắng 30/30. | Bước nhảy chính xuất hiện ngay ở bản C++ đầu tiên, cùng lúc tăng độ sâu tìm kiếm, thay đổi cách tiếp xăng và mở rộng rollout. [E037](../experiments/E037_cpp_planner/REPORT.md) |
| **v3.1 (E037) so với E033** | Tính lại trên 102 map `holdout` + `lowho` seed 0, **96 / 2 / 4**, tổng **+9 C2, +1.323 C3**. | Bản C++ đầu tiên đã tạo phần lớn chênh lệch số phần so với E033. Hai trận thua ở `HO_A17` và `HO_A30` do ít hơn 2 và 1 phần. [JSON E037](../experiments/E037_cpp_planner/results/holdout__cpp_v31.json) |
| **v4.4 (E038) so với v3.1** | 203 map có đối chứng, **103 / 59 / 41**, tổng `+15,33 C2` và `+125,33 C3`. Trên `tight_dev`, `+15 C2` đi kèm `−26 C3`. | Đặt xe tốt hơn cho ngày sau có thể đáng giá hơn gom thêm phần hôm nay. Trên 20 đề `tight_ho` không có cặp đối chứng, v4.4 đạt `6.384/6.400` trần C2. [E038](../experiments/E038_cpp_v4_multiteam/REPORT.md) |
| **Chọn xe v4.5 (E039) so với `central` của v4.4** | Báo cáo E039 ghi 203 map, **19 / 7 / 177**, tổng `+208,67 C3`, C1/C2 giữ nguyên. Riêng 102 map có JSON thô hai phía, tính lại được **7 / 5 / 90**, `+139 C3`. | Lợi ích đến từ ít bản đồ. `HO_S08` riêng đã đóng góp +117 trong +139 phần trên 102 map. `lowho` hòa 30/30, nên mức tăng của nhóm ít xăng so với E019 đã có từ các bản C++ trước bước đổi cách chọn xe. [E039](../experiments/E039_pick_mode/REPORT.md) |

Ở `dev_tr`, báo cáo E038 so **`auto` với `self` trên cùng v4.4** bằng 24 kịch bản giao thông mô phỏng 46 đội (6 bản đồ × 4 mức tải). `auto` đạt **18 thắng, 5 thua, 1 hòa**, thêm **44 phần** và nhận diện chế độ nhiều đội 24/24 lần. Bốn kịch bản trên một bản đồ dùng chung hình học, nên đây là kết quả theo kịch bản. Repo cũng có file 192 lượt chạy `auto` trên `dev_tr` (192/192 hợp lệ); phần dữ liệu lưu kèm dùng ở đây chỉ có phía C++ trên bộ này nên chưa tính được mức hơn E019 trong trận nhiều đội. [Thử traffic E038](../experiments/E038_cpp_v4_multiteam/REPORT.md) · [JSON `dev_tr`](../experiments/E038_cpp_v4_multiteam/results/dev_tr__cpp_v44.json)

Các hàng ở mục này có đối chứng và cách tổng hợp riêng. Những bộ như `practice`, `mock`, `practice_m28` lấy trung bình theo seed khi thí nghiệm có nhiều seed, do đó chênh lệch có thể là số lẻ. Những map xuất hiện ở nhiều thí nghiệm chỉ tính một lần trong từng phép so.

## 6. Thời gian và giới hạn của kết quả

| Bộ đề, seed 0 | Trung vị thời gian giải mỗi trận (E019 / E033 / C++ v4.5) | Ngày lâu nhất (E019 / E033 / C++ v4.5) |
|---|---:|---:|
| `holdout` | 53,36 / 89,65 / 10,29 s | 25,96 / 35,11 / 4,05 s |
| `lowho` | 16,00 / 24,45 / 4,55 s | 4,87 / 5,39 / 1,24 s |

Thời gian trên lấy từ các đợt benchmark đã lưu, có thể khác máy hoặc tải nền. Để xác định hệ số tăng tốc cho máy thi, cần đo lại các solver tuần tự trên cùng máy, cùng seed, cùng cấu hình, và ghi riêng thời gian biên dịch lần đầu. `runtime_total` là tổng thời gian trong `solve_day`; phép chọn loại xe diễn ra trước bộ đếm này. E039 báo cáo thời gian chọn xe lớn nhất 5,58 giây trên nhóm 101 đề trước holdout. [Cách runner đo thời gian](../src/lab/runner.py) · [Loạt thử E039](../experiments/E039_pick_mode/REPORT.md)

- **Độ phủ:** Bảng trực tiếp v4.5 dùng seed 0, `holdout` và `lowho`. Kết quả `practice`/`mock` và các thử nghiệm traffic trong báo cáo từng phiên bản bổ sung góc nhìn, với cấu hình ghi riêng. Báo cáo này tính từ dữ liệu có sẵn và không mở bộ `final` hay nộp trận lên server.
- **Cửa sổ chọn xe và giao thông:** Trong wrapper hiện tại, rollout chọn xe đầu trận chỉ dùng mô hình nhiều đội khi `traffic_mode="multi"` được đặt tường minh. Tự nhận diện của `auto` chạy khi lập kế hoạch từng ngày. Vì vậy, kiểm tra `auto` trên `dev_tr` xác nhận chế độ lập tuyến theo ngày, còn hiệu quả của việc chọn xe trong trận nhiều đội cần một đối chứng riêng.
- **Chạy lại trên Windows:** Wrapper biên dịch lõi bằng `CXX` (mặc định `clang++`) và nạp thư viện bằng `ctypes`. Cấu hình build hiện nhắm `.dylib` trên macOS và `.so` ở các hệ còn lại. Nên kiểm tra compiler và một lượt chạy offline trên đúng môi trường thi trước khi dùng số đo thời gian để ra quyết định.

## 7. Đối chiếu lại hai bảng chính

Chạy đoạn sau từ thư mục gốc repo trong PowerShell để đọc JSON và ghép cặp theo seed 0. Để tính thêm E033, đặt biến môi trường `E033_CONFIRM_ARCHIVE` trỏ tới tệp `e033_confirm.tgz`. Đoạn mã đọc trực tiếp các JSON trong archive.

```powershell
@'
import json
import os
import tarfile
from pathlib import Path
from src.lab.compare import compare

old = Path('experiments/E019_mobile_start/results')
new = Path('experiments/E039_pick_mode/results')
metrics = ('distinct', 'cumulative', 'servings')

def report(name, label, baseline, candidate):
    a = {**baseline, 'seeds': [0], 'records': [r for r in baseline['records'] if r['seed'] == 0]}
    c = compare(a, candidate, require_seeds=[0])
    delta = {k: sum(r[k] for r in candidate['records']) - sum(r[k] for r in a['records']) for k in metrics}
    print(name, label, [c[k] for k in ('wins', 'losses', 'ties')], delta)

archive = os.environ.get('E033_CONFIRM_ARCHIVE')
for name in ('holdout', 'lowho'):
    e019 = json.loads((old / f'{name}__planner_e019_mstart.json').read_text(encoding='utf-8'))
    cpp = json.loads((new / f'{name}__cpp_v44_rollout.json').read_text(encoding='utf-8'))
    report(name, 'E019', e019, cpp)
    if archive:
        with tarfile.open(archive) as data:
            e033 = json.load(data.extractfile(f'experiments/E033_meet/results/{name}__e033.json'))
        report(name, 'E033', e033, cpp)
'@ | python -
```

V4.5 đạt điểm cao hơn cả E019 và E033 trên hai bộ đối chứng trực tiếp. E033 cho thấy giá trị của hẹn tiếp xăng trong khung Python, đồng thời chỉ ra cái giá khi phần tính thêm chen vào ngân sách tìm loại còn thiếu. Với nhánh `traffic-and-rollout`, câu hỏi còn mở là chiến lược giao thông và chọn xe tạo thêm bao nhiêu điểm trên cùng các bản đồ nhiều đội, khi giữ cố định phần lập tuyến.
