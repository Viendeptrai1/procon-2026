# Quy trình ngày thi

Giao thức dưới đây dùng tên endpoint và payload từ [Swagger của BTC](https://hexudon.hairbui76.id.vn/docs) (đối chiếu OpenAPI ngày 30/11/2026). Luồng đóng/mở theo đồng hồ đã được quan sát trên [Mock #14](../docs/evidence/2026-10-31_live_match_flow.md).

## Chuẩn bị kết nối

Khi có thông tin BTC cấp, điền `PROCON_BASE_URL`, `PROCON_ACCOUNT` và `PROCON_PASSWORD` trong `.env` của máy thi. Nếu dùng file riêng, thêm `--env-file 'D:\private\.env'` ngay sau `scripts/run_lab.py` trong các lệnh dưới đây và thay đường dẫn bằng file thật. Kết nối LAN theo hướng dẫn BTC. Client lấy token qua `POST /manager/api/team/signin`; gọi `/api/game/*` với `Authorization: Bearer <token>`. Token hết hạn sẽ đăng nhập lại một lần nếu có tài khoản và mật khẩu.

```powershell
python -X utf8 scripts/run_lab.py test-conn
python -X utf8 scripts/run_lab.py games --match <match_id>
```

`match_id` là ID trận từ Team Manager. `game_id` khi thi là ID gốc của từng câu, lấy từ danh sách câu hỏi của trận. Cú pháp `question_id:team_id` dùng cho practice cá nhân. Trang `/practice/` và lệnh `submit` phục vụ luyện tập, còn trận theo đồng hồ dùng `play`.

## Nhận cấu hình và nộp

| Giai đoạn | API đội thi dùng | Dữ liệu và cách xử lý |
|---|---|---|
| Khám phá trận | `GET /manager/api/match`, `GET /manager/api/question` | Chọn trận thi và lấy ID từng câu. |
| Chọn xe | `GET /api/game/config`, `GET /api/game/state` | Đọc map, spot, vị trí xuất phát, xăng, `daySteps`, `daySeconds`, hai ngưỡng đường và cửa sổ chọn xe. `/board` có thể trả `409` trong giai đoạn này. |
| Gửi loại xe | `POST /api/game/agent-types` | `{"game_id":"ID_CAU","types":[0,0,1]}`. Mỗi phần tử ứng với một xe theo thứ tự: `0` tuần tra, `1` tiếp xăng. Gửi khi trạng thái `selecting_agents` và còn thời gian. Nếu server đã ghi nhận đội hình, tiếp tục dùng đội hình đó. |
| Đầu ngày | `GET /api/game/state`, `GET /api/game/day` | `state` cho biết ngày, hạn tương đối và loại udon đã thu. `day` cung cấp vị trí, nhiên liệu, `traffics` và `endsAt`. Hai phản hồi phải cùng ngày. |
| Nộp ngày | `POST /api/game/actions` | `{"game_id":"ID_CAU","day":0,"actions":[[-80],[-80],[-80]]}` minh họa 3 xe đứng chờ cả ngày 80 bước. `day` đếm từ 0. Mỗi xe dùng đúng `daySteps[day]` bước. Lệnh `0..5` là hướng, `-k` là chờ `k` bước. |
| Cuối trận | `GET /api/game/result` | Bảng điểm chính thức. `GET /api/game/actions` là lịch sử nộp và `GET /api/game/replay` là diễn biến đã xử lý. |

Vòng chạy dựa trên `endsAt` và `day_deadline_in`. `daySteps` là bước trong game, `daySeconds` là thời gian ngoài đời. Trước hạn, runner gửi một phương án an toàn đã kiểm qua simulator. Phương án chính được gửi lại khi hợp lệ và cải thiện điểm dự kiến theo thứ tự loại mới, loại trong ngày, số phần. Giữ nguyên bài nộp sớm khi điểm bằng nhau vì server dùng thời điểm của lần nộp hợp lệ cuối cùng để phân hạng nếu các điểm udon đều hòa.

## Traffic theo hai ngày

Đối với một ô đường, gọi `Ld` là tổng số bước mọi xe của mọi đội có mặt trên ô đó trong ngày `d`, kể cả xe tiếp xăng. `N` là số đội theo cấu hình trận.

| Ngày người chơi thấy | Tải server dùng |
|---|---|
| 1 | Mọi ô đường thông thoáng |
| 2 | `L1 / N` |
| 3 trở đi | `(L[d-1] + L[d-2]) / N` |

So tải với `busyThreshold` và `jammedThreshold`. Thấp hơn ngưỡng đông thì rời ô đường mất 1 bước; từ ngưỡng đông tới dưới ngưỡng tắc mất 2 bước; từ ngưỡng tắc trở lên mất 4 bước. Trạng thái giữ nguyên trong ngày. Khi thi, chương trình dùng nguyên `traffics` từ server cho ngày đang chơi. Rollout của solver chỉ dự đoán tương lai. Khi chưa có tuyến ngày mai của các đội khác, bản C++ giữ traffic gần nhất làm giả định để chấm các phương án nhiều đội.

Diễn tập offline trên profile giao thông nhiều đội đã lưu:

```powershell
python -X utf8 scripts/run_lab.py play -q DEVTR_A01_heavy --set dev_tr --fake --day-seconds 10
```

FakeServer áp dụng hai ngày giống công thức trên. Load nền đã lưu theo từng ô và ngày, có đơn vị sau khi chia cho `N`, được cộng vào phần của đội mình. Solver chỉ nhận trạng thái đường đã tính cho ngày hiện tại.

## Trong trận

- Nếu muốn dùng giao diện, mở `http://127.0.0.1:8000/contest/`. Server web dùng cùng thông tin kết nối đã cấu hình. Nhập `match_id` để theo cả trận hoặc UUID của `game_id` để vào một câu. Bấm **Kiểm tra trận**, rồi **Bắt đầu nộp thi thật** khi mục tiêu còn mở hoặc sắp mở. Với UUID của câu đã kết thúc, trang chỉ hiển thị trạng thái. **Dừng runner** kết thúc tiến trình trên máy.
- Chạy tự động trước khi cửa sổ chọn xe mở bằng `python -X utf8 scripts/run_lab.py play --match <match_id>`. Với một câu, dùng `python -X utf8 scripts/run_lab.py play -g <game_id>`.
- Nhật ký `[live] day … final=…` cho biết phương án nào được server nhận và còn bao nhiêu giây. `final=safe` có thể là solver chính hòa điểm hoặc thi xong muộn. Xem `main_failed`, `main_late` và lỗi HTTP trong `runs/<lượt chạy>/events.jsonl` khi cần.
- Nếu chạy lại giữa trận, chương trình đọc lại ngày và thời gian còn lại từ server, đồng thời lấy danh sách loại udon đã thu. Khi cửa sổ chọn xe đã đóng, chương trình bắt đầu từ đội hình server đang giữ.

## Sau trận

`runs/` lưu cấu hình, traffic theo ngày, các lần gửi và phản hồi của server. Điểm trong log từng ngày là điểm simulator dự kiến của phương án đã gửi. Đối chiếu kết quả với server bằng các lệnh chỉ đọc sau:

```powershell
python -X utf8 scripts/run_lab.py game-report -g <game_id>
python -X utf8 scripts/run_lab.py game-report -g <game_id> --part actions
python -X utf8 scripts/run_lab.py game-report -g <game_id> --part replay --out runs/replay.json
```
