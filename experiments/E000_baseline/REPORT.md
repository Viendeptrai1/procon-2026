# E000: Hiệu chuẩn baseline, báo cáo

- **Trạng thái:** done (hiệu chuẩn). `greedy` trở thành champion ban đầu.
- **Commit đo:** `a7f4ecb+dirty`. Phần chưa commit là công cụ đo (registry, benchmark, compare, generator); simulator và hai solver giống hệt `a7f4ecb`. Theo nguyên tắc 1, sẽ chạy lại trên commit sạch ngay sau khi commit bộ công cụ.
- **Fingerprint bộ đề:** practice `a8ca2020c80d9330` (8 đề, đã bỏ Q02 vì trùng Q01), dev `325228b9f124dc54`, holdout `03d38f34dcea3ba9`.

## Kết quả

| Bộ | Solver | Hợp lệ | distinct/brands | cumulative/ceiling | Thời gian ngày tối đa / daySeconds |
|---|---|---|---|---|---|
| practice | wait | 8/8 | 0.000 | 0.000 | 0.000 |
| practice | greedy | 8/8 | **1.000** | 0.669 | 0.001 |
| dev | wait | 24/24 | 0.000 | 0.000 | 0.000 |
| dev | greedy | 24/24 | **1.000** | 0.734 | 0.001 |
| holdout | wait | 24/24 | 0.000 | 0.000 | 0.000 |
| holdout | greedy | 24/24 | **1.000** | 0.623 | 0.001 |

`compare` greedy vs wait trên dev: 24 thắng / 0 thua / 0 hoà, p < 0,0001, quyết định bởi `distinct` ở cả 24 đề. Chuỗi công cụ hoạt động đúng.

Tách theo kiểu đề (greedy):

| Bộ | Kiểu | n | cumulative/ceiling: trung bình (min–max) | servings/ceiling |
|---|---|---|---|---|
| practice | Q | 8 | 0.669 (0.347–0.987) | 0.177 |
| dev | P | 12 | **0.552** (0.300–0.987) | 0.169 |
| dev | R | 12 | 0.915 (0.500–1.000) | 0.723 |
| holdout | P | 12 | **0.410** (0.287–0.933) | 0.139 |
| holdout | R | 12 | 0.835 (0.395–1.000) | 0.539 |

Các đề dev tệ nhất: DEV_P04, DEV_P05, DEV_P09 (0.300), DEV_P12 (0.360).

## So với dự đoán

Đúng: cả hai solver hợp lệ 100%, và thời gian chạy không đáng kể (≤ 0,1% `daySeconds`).

## Phân tích

1. **Tiêu chí 1 đã bão hoà.** Greedy gom đủ mọi loại udon trên mọi đề của cả ba bộ. Khi đối thủ cũng làm được điều này, thắng thua sẽ được quyết định ở **tiêu chí 2** (`cumulative_daily_types`). Mọi cải tiến sắp tới nên được đánh giá chủ yếu ở tiêu chí này. `compare` cho biết tiêu chí nào quyết định từng cặp.
2. **Khoảng trống nằm ở đề kiểu P**, tức đề giống đề luyện tập: bản đồ 30–32, 15–20 chuỗi, 10 ngày, 4–6 xe. Ở đây greedy chỉ đạt 41–55% trần, trong khi ở đề R là 84–92%.
3. **Trần hiện tại còn lỏng.** Trần `brands × days` giả định mọi xe gom đủ mọi chuỗi mỗi ngày. Trên bản đồ 30×30 với 4–6 xe và 61–255 bước mỗi ngày, điều đó có thể bất khả thi về mặt vật lý. Cần một trần chặt hơn để biết 0.3 là kém thật hay là gần tối ưu.
4. **Thời gian gần như chưa dùng tới.** Greedy chạy khoảng 0,03 giây mỗi ngày trên tổng ngân sách 30–45 giây. Gần như toàn bộ ngân sách còn trống cho tìm kiếm (SA, beam, ILS).

## Quyết định

`greedy` (mặc định) là champion ban đầu. Đã ghi các ý tưởng tiếp theo vào nhật ký dưới dạng `planned`.
