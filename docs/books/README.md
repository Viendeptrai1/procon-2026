# Sách tham khảo

Toàn văn chỉ nằm trên máy local (gitignored); chỉ README này và `notes/` được đưa vào git.
Sách là lý thuyết thuật toán, **không phải luật**. Luật nằm trong [`context/`](../../context/README.md).
Khi rút được kết luận từ sách mà dự án dùng tới, ghi ngắn vào `notes/`, kèm trích dẫn dạng `sách/chương § mục`.

| Thư mục | Sách | Định dạng |
|---|---|---|
| `aima_4e/` | Russell & Norvig, *Artificial Intelligence: A Modern Approach*, 4th ed. (Global Edition, 2021), 29 chương | Markdown, mỗi chương một file `NN_Ten_Chuong.md` |
| `poole_mackworth_1e/` | Poole & Mackworth, *Artificial Intelligence: Foundations of Computational Agents*, 1st ed. (Cambridge, 2010), 15 chương | Như trên |
| `_pdf/` | PDF gốc của hai cuốn trên | PDF |

Bắt đầu từ [notes/hexudon_reading_map.md](notes/hexudon_reading_map.md): sổ tay chỉ ra mục nào của sách dùng cho phần nào của bài toán.

Văn bản được chuyển từ PDF bằng pdftotext, nên chữ ghi chú lề (ví dụ "Local search", "Objective function"), chữ trong hình và công thức bị chèn lẫn hoặc vỡ. Lời văn và mã giả vẫn đọc được. Khi cần công thức hoặc hình chính xác, mở PDF ở trang ghi tại đầu mỗi chương (`PDF pages a–b`).

## Tra cứu

```bash
python3 scripts/kb/kb.py search "local beam search" --corpus books
python3 scripts/kb/kb.py read <id> --context 1
```

## Thêm sách mới

1. Chép PDF vào `_pdf/`, rồi chạy `python3 scripts/kb/pdf_to_md.py docs/books/_pdf/<file>.pdf <slug>`.
   - Script cần `pdftotext` (`brew install poppler`) và `pypdf`.
   - Nếu mục lục không đánh số chương, thêm `--depth D` để lấy các mục ở cấp D làm chương.
   - Nếu PDF không có mục lục (bookmark), tự tạo `docs/books/<slug>/NN_Ten_Chuong.md` với heading `#`/`##`/`###`.
2. Thêm một dòng vào bảng trên. Nếu sách có mục liên quan trực tiếp đến bài toán, ghi thêm vào sổ tay đọc sách.
