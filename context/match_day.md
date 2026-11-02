# Quy trình ngày thi

Luồng trận thật và các quan sát làm căn cứ nằm ở [rules.md §7](rules.md#7-tiến-trình-trận-và-nộp-bài) và [bằng chứng 2026-10-31](../docs/evidence/2026-10-31_live_match_flow.md).
Trang này chỉ nói cần làm gì.

## Trước trận (ít nhất 30 phút)

1. `git status` sạch, trên đúng commit của champion. Chạy `pytest -q`; mọi test phải qua.
2. Tắt các ứng dụng nặng: champion cần khoảng 1 giây CPU mỗi ngày, nhưng máy quá tải đã từng làm chậm 3 lần (E008).
3. `python scripts/run_lab.py test-conn`: kiểm tra đăng nhập, xem id của trận thi trong danh sách.
4. Tập dượt offline với đồng hồ thật: `python scripts/run_lab.py play -q Q06 --set mock --fake --day-seconds 10`. Mỗi ngày phải in `final=main` và còn nhiều giây trước hạn.
5. `python scripts/run_lab.py games --match <id>`: xem các câu của trận và trạng thái của chúng (chỉ đọc).

## Trong trận

- Chạy **tự lái** trước khi cửa sổ chọn xe mở: `python scripts/run_lab.py play --match <id>`. Lệnh này tự tham gia mọi câu vừa chuyển sang `selecting_agents` hoặc `in_progress`. Các câu có thể chạy chồng lên nhau; mỗi câu có một luồng riêng.
- Chỉ chơi một câu: `python scripts/run_lab.py play -g <game_id>`.
- Mỗi ngày, mỗi câu có một dòng `[live] day d/N: final=... score=(mới, loại, phần) safe=... main=... left Xs`.
  - `final=safe` ở nhiều ngày liên tiếp nghĩa là solver chính gặp lỗi. Xem `main_failed` hoặc `main_late` trong `runs/<thời điểm>_<câu>/events.jsonl`. Ngày đó vẫn có kế hoạch hợp lệ.
  - Có dòng `REJECTED` nghĩa là server từ chối kế hoạch. Ghi lại nguyên văn để làm bằng chứng.
- **Nếu chương trình bị tắt hoặc treo:** chạy lại đúng lệnh cũ. Chương trình đọc lại trạng thái từ server, chơi tiếp ngày đang mở với thời gian còn lại, và lấy các chuỗi đã thu từ server. Nếu đã lỡ cửa sổ chọn xe, server giữ loại xe hiện có (mặc định là toàn xe tuần tra).
  - Đã kiểm trên FakeServer (`tests/test_live.py`): chết trước hoặc sau lần nộp của một ngày rồi chạy lại cho đúng điểm của trận không gián đoạn; vào trận sau cửa sổ chọn xe vẫn nộp đủ mọi ngày.
  - Chế độ tự lái tự vào lại một câu nếu luồng của câu đó bị lỗi (in `CRASHED`) mà câu vẫn đang mở.
  - Token hết hạn giữa trận (server trả 401): client tự đăng nhập lại một lần rồi gọi lại.

## Sau trận

- `runs/` lưu toàn bộ cấu hình, trạng thái mỗi ngày, các lần nộp và phản hồi của server (gitignored). Nếu có điều gì khác với rules.md, viết bằng chứng mới vào `docs/evidence/`.
- Lấy kết quả: `GET /api/game/result`. Đối chiếu với điểm `score` cuối mỗi ngày trong log.
