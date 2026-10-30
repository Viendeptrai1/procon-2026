# Experiments

Hồ sơ của mọi thí nghiệm về solver. Quy trình nằm ở [context/solution_process.md](../context/solution_process.md).

Mỗi thí nghiệm là một thư mục `ENNN_<slug>/`, chép từ [`_template/`](_template/), gồm:
- `PROTOCOL.md`: viết và commit **trước khi chạy**;
- `REPORT.md`: viết sau khi có kết quả;
- `results/*.json`: kết quả do `bench --out` sinh ra.

Mọi lần mở holdout đều được ghi tự động vào [HOLDOUT_LOG.md](HOLDOUT_LOG.md).

## Champion hiện tại

| Solver | Tham số | Thăng hạng ở | Practice (loại / loại theo ngày so với trần) | Dev | Holdout |
|---|---|---|---|---|---|
| `greedy` (GreedyBFS) | mặc định | [E000](E000_baseline/REPORT.md) (mốc ban đầu) | 1.000 / 0.669 | 1.000 / 0.734 | 1.000 / 0.623 |

## Nhật ký

| ID | Ngày | Giả thuyết | Trạng thái | Kết quả |
|---|---|---|---|---|
| [E000](E000_baseline/) | 2026-10-30 | Hiệu chuẩn: đo `wait` và `greedy` trên cả ba bộ đề để lập mốc | done | `greedy` gom đủ 100% số loại udon trên mọi đề; khoảng trống nằm ở loại theo ngày, nhất là đề kiểu P (41–55% trần) |
| E001 | — | Phân tích: tính trần chặt hơn cho số loại theo ngày (số chuỗi thực sự tới được trong ngân sách bước và nhiên liệu của từng ngày), rồi chẩn đoán vì sao greedy chỉ đạt 0.30 trên DEV_P04/P05/P09 | planned | — |
| E002 | — | Cuối mỗi ngày, cho xe tuần tra đậu trên spot thuộc các chuỗi khác nhau, để được thu miễn phí ở bước 1 ngày sau (luật đã kiểm chứng 30/10) | planned | — |
| E003 | — | Tìm kiếm cục bộ (SA/ILS) trên thứ tự spot của từng xe, dùng ngân sách thời gian mà greedy đang bỏ trống | planned | — |

Trạng thái: `planned` → `running` → `accepted` (thăng hạng) / `rejected` / `inconclusive`.

## REJECTED

Các ý tưởng đã bị bác bỏ, kèm lý do. Chỉ được mở lại khi có lý do mới, và phải ghi rõ lý do đó.

| Ý tưởng | Experiment | Lý do |
|---|---|---|
| — | — | — |

## Thay đổi bộ đề

| Ngày | Thay đổi |
|---|---|
| 2026-10-30 | Tạo `dev` (DEV_P01–12, DEV_R01–12) và `holdout` (HO_P01–12, HO_R01–12), generator v1 |
