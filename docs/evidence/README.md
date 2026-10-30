# Bằng chứng kiểm chứng

Mỗi lần kiểm chứng trên server tạo một file `YYYY-MM-DD_<chu_de>.md`. File đã ghi thì không sửa nữa;
nếu có kết quả mới thì tạo file mới. Luật trong [context/rules.md](../../context/rules.md) trích dẫn các file này.

Mẫu:

```markdown
# <Câu hỏi> (Q<n> trong OPEN_QUESTIONS)

- Ngày, server, chế độ: 2026-11-02, hexudon.hairbui76.id.vn, practice
- Đề: Q03 (`<question_id>`), commit `<git sha>`

## Thiết lập
Kế hoạch đã nộp (JSON actions của từng ngày), và lý do chọn kế hoạch đó.

## Quan sát
Phản hồi thô của server (`/api/game/day`, `/replay`, `/practice/score`), chỉ giữ phần liên quan.

## Kết luận
Luật rút ra, và simulator khớp hay lệch.
```
