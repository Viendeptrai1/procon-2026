# Context làm việc

Đây là bản đồ duy nhất của tài liệu trong repo. Đọc trang này trước, rồi chỉ mở module đúng với việc đang làm.
Lập ngày 30/10/2026.

## Ba tầng tài liệu

| Tầng | Nơi | Vai trò |
|---|---|---|
| **Luật** | `context/` | Nguồn duy nhất cho luật và quy ước hiện hành. Mỗi chủ đề một file; file khác chỉ dẫn link tới đây |
| **Gốc** | [`docs/official/`](../docs/official/) | Đề chính thức (md, pdf, hình) và API_DOCS. Chỉ đọc, không sửa |
| **Bằng chứng** | [`docs/evidence/`](../docs/evidence/README.md) | Kết quả kiểm chứng trên server, có ghi ngày. Luật trích dẫn bằng chứng, nhưng bằng chứng tự nó không phải là luật |

Sách ở [`docs/books/`](../docs/books/README.md) là lý thuyết thuật toán, không phải luật.

## Chọn module

| Công việc | Đọc |
|---|---|
| Hiểu luật, sửa simulator, kiểm tra một kế hoạch có hợp lệ không | [rules.md](rules.md) |
| Chiến thuật dựa vào hành vi chưa được kiểm chứng (giao thông trong trận nhiều đội, nộp lại trong ngày) | [OPEN_QUESTIONS.md](OPEN_QUESTIONS.md) |
| Kết quả kiểm chứng trên server | [docs/evidence/](../docs/evidence/README.md), ví dụ [thí nghiệm Q10 ngày 30/10](../docs/evidence/2026-10-30_q10_rules_probe.md) |
| **Phát triển hoặc cải tiến solver: quy trình, bộ đề, cổng thăng hạng** | [solution_process.md](solution_process.md), hồ sơ ở [experiments/](../experiments/README.md) |
| **Champion hiện tại (`cpp_planner` v5.2.1): thành phần và kết quả** | bảng champion trong [experiments/README.md](../experiments/README.md), tóm tắt ở mục *Key findings* của [CLAUDE.md](../CLAUDE.md) |
| **Cấu hình đề thi và bảng đấu chính thức (thông báo BTC 07/12/2026)** | [contest_2026_config.md](contest_2026_config.md) |
| Champion cũ E019 (Python `planner`) làm gì, theo thứ tự chạy | [e019_workflow.md](e019_workflow.md) |
| Chạy benchmark so sánh solver (repo, đội Nhật), các thuật toán đã thử và kết quả E027–E035 | [tools/jpbench/README.md](../tools/jpbench/README.md) |
| Viết solver mới, API của `HexGrid`, đăng ký solver | [solver_development.md](solver_development.md) |
| Cấu trúc code theo tầng, luồng một trận đấu | [architecture.md](architecture.md) |
| **Ngày thi: chạy trận thật, xử lý sự cố** | [match_day.md](match_day.md) |
| Endpoint của server, schema JSON | [API_DOCS.md](../docs/official/API_DOCS.md) |
| Câu chữ gốc của đề | [2026_Procon_Problem VI.md](../docs/official/2026_Procon_Problem%20VI.md) |
| Thuật toán: tìm kiếm, local search, SA, beam, CSP, lập kế hoạch | [docs/books/](../docs/books/README.md), bắt đầu từ [sổ tay đọc sách](../docs/books/notes/hexudon_reading_map.md) |

## Tra cứu

```bash
python3 scripts/kb/kb.py search "simulated annealing" [--corpus rules|official|evidence|books] [--limit 8]
python3 scripts/kb/kb.py read <id> [--context 1]
```

Chỉ mục nằm ở `.kb/` (gitignored) và tự dựng lại khi có file `.md` nào mới hơn chỉ mục.
Tìm được cả tiếng Anh lẫn tiếng Việt, gõ không dấu cũng được.

## Mức tin cậy

Thứ tự từ mạnh đến yếu:

1. Bằng chứng server có ngày, nhãn `[Server YYYY-MM-DD]`.
2. Đề chính thức, nhãn `[Đề]`.
3. API_DOCS do đội tự tổng hợp, nhãn `[API]`.
4. Cách simulator hiện tại hiểu, nhãn `[Sim]`.

Khi hai nguồn mâu thuẫn, ghi cả hai vào [OPEN_QUESTIONS.md](OPEN_QUESTIONS.md); đừng tự chọn một bên. README cũ hoặc một khẳng định không kèm bằng chứng (ví dụ "đã khớp 100% với server") không được dùng để bác bỏ đề.

## Duy trì

- Mỗi chủ đề chỉ có một nơi chính. Khi thay một luật, sửa đúng module đó, ghi ngày và bằng chứng, và xoá luật cũ. Không giữ bản sao hay archive; lịch sử đã có trong git.
- Kết quả thí nghiệm dài thì để ở `docs/evidence/`. Trong `context/` chỉ ghi kết luận kèm link.
- Khi sửa simulator theo bằng chứng mới, sửa luôn [rules.md](rules.md) và thêm test vào `tests/test_simulator.py`.
