# Sách tham khảo

Toàn văn chỉ nằm trên máy local (gitignored); chỉ README này và `notes/` được đưa vào git.
Sách là lý thuyết thuật toán, **không phải luật**. Luật nằm trong [`context/`](../../context/README.md).
Khi rút được kết luận từ sách mà dự án dùng tới, ghi ngắn vào `notes/`, kèm trích dẫn dạng `sách/chương § mục`.

| Thư mục | Sách | Định dạng |
|---|---|---|
| `aima_4e/` | Russell & Norvig, *Artificial Intelligence: A Modern Approach*, 4th ed. (Global Edition, 2021), 29 chương | Markdown, mỗi chương một file `NN_Ten_Chuong.md` |
| `poole_mackworth_1e/` | Poole & Mackworth, *Artificial Intelligence: Foundations of Computational Agents*, 1st ed. (Cambridge, 2010), 15 chương | Như trên |
| `luke_essentials_metaheuristics/` | Sean Luke, *Essentials of Metaheuristics*, 2nd ed. Bản miễn phí của tác giả ([trang gốc](https://cs.gmu.edu/~sean/book/metaheuristics/)), CC BY-ND 3.0 | Như trên. Chương lấy theo mục lục cấp 0, đánh số theo thứ tự nên lệch so với số chương trong sách |
| `brownlee_clever_algorithms/` | Jason Brownlee, *Clever Algorithms: Nature-Inspired Programming Recipes* (2011). Bản miễn phí của tác giả ([trang gốc](https://cleveralgorithms.com/)), CC BY-NC-SA 2.5 AU | Như trên, chương là mục lục cấp 1 |
| `shen_orienteering_survey_2025/` | Shen, Zhou, Lei, Wu, *A survey of the orienteering problem: model evolution, algorithmic advances, and future directions*, [arXiv:2512.16865](https://arxiv.org/abs/2512.16865) (2025) | Mỗi mục lớn một file; `07_Appendix_Tables.md` là các bảng phụ lục |
| `vrp_variants_guide_2019/` | Vidal, Laporte, Matl, *A concise guide to existing and emerging vehicle routing problem variants*, [arXiv:1906.06750](https://arxiv.org/abs/1906.06750) (2019) | Mỗi mục lớn một file |
| `kactl/` | KTH Algorithm Competition Template Library (Lindholm, Sannemo, Wiman; bản 2024-11-24), CC0. Thư viện template C++ cho thi lập trình | 10 chương theo mục lục; mỗi thuật toán là một mục `## Tên.h`, nhờ `pdf_to_md.py --depth 0 --heading '[A-Za-z0-9][A-Za-z0-9_-]*\.(h\|cpp\|sh\|py)'`. PDF trình bày 3 cột nên code bị trộn giữa các cột: dùng để tra **tên thuật toán, mô tả và độ phức tạp**; muốn code sạch thì xem [repo gốc](https://github.com/kth-competitive-programming/kactl). Mục ở trang giao giữa hai chương có thể nằm ở chương sau (ví dụ `DirectedMST.h` trong Geometry) |
| `_pdf/` | PDF gốc của các sách và bài báo trên | PDF |

Những tài liệu sau là open access nhưng trang gốc chặn tải tự động. Nếu muốn đưa vào kho, hãy tải tay bằng trình duyệt vào `_pdf/` rồi chạy `pdf_to_md.py`:
- Gunawan, Lau, Vansteenwegen (2016), *Orienteering Problem: A survey of recent variants, solution approaches and applications*, EJOR. Bản accepted manuscript: [SMU INK](https://ink.library.smu.edu.sg/sis_research/3271).
- *SAILS*: lai giữa simulated annealing và iterated local search cho team orienteering problem with time windows (MISTA 2015), [PDF trên trang OPLib của SMU](https://unicen.smu.edu.sg/sites/unicen.smu.edu.sg/files/downloads/OPLib/Publications/MISTA2015-SAILS-TOPTW.pdf).
- Qin et al. (2021), *A review on the electric vehicle routing problems: Variants and algorithms* (định tuyến có trạm sạc, tương tự việc tiếp nhiên liệu): [PMC8131175](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC8131175/).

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
