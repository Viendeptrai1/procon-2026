# ENNN: <tên ngắn>

Viết và commit file này **trước khi** chạy trên dev. Sau đó không sửa các mục 1–5; mọi thay đổi ghi ở mục "Sửa đổi".

## 1. Giả thuyết

<Thay đổi gì so với champion (`<solver>`, `<tham số>`), chỉ một ý.>

## 2. Cơ chế

<Vì sao thay đổi này tăng điểm: tác động lên tiêu chí nào (distinct / cumulative / servings), trên loại đề nào (P / R, nhiên liệu thấp, nhiều chuỗi, bản đồ nhỏ…). Dẫn luật trong context/rules.md, hoặc mục sách trong docs/books/notes/hexudon_reading_map.md, nếu có.>

## 3. Dự đoán

<Định lượng, ví dụ: "cumulative/ceiling trên DEV_O tăng từ 0.63 lên ≥ 0.80; distinct không giảm ở đề nào; thắng chủ yếu ở tầng fuel_bin=1–2 của DEV_O".>

## 4. Tiêu chí

- **Chấp nhận:** <mặc định: hợp lệ 100%; dev W > L với sign test p ≤ 0,05; không thua trên practice; thời gian một ngày ≤ 50% daySeconds>
- **Bác bỏ:** <ví dụ: dev W ≤ L, hoặc thua ở `distinct` trên bất kỳ đề nào>

## 5. Thiết lập

- Ứng viên: `<solver key>`, tham số `<...>`, seed `<0,1,2 | không>`
- Ngân sách thời gian: `<time_limit>` (dev) / `<time_limit>` (thăng hạng)
- Lưới tinh chỉnh (khoá trước, nếu có): `<...>`
- Lệnh chạy:

```bash
E=experiments/ENNN_<slug>/results
python scripts/run_lab.py bench --set dev -s <champion> --out $E
python scripts/run_lab.py bench --set dev -s <cand> --out $E
python scripts/run_lab.py compare $E/dev__<champion>.json $E/dev__<cand>.json
```

## Sửa đổi

<Ngày, nội dung, lý do. Để trống nếu không có.>
