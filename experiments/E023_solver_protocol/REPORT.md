# E023 — báo cáo bước đầu: đường ống và solver nhẹ

Chỉ kiểm tra **đường ống** trên lô `case_batch_v3_seed0` (d36d904f404db87c) bằng hai solver nhẹ, chạy trên cloud (không phải số đo thời gian). Không phải so sánh champion/ứng viên.

| Solver | Hợp lệ | distinct/brands | cumulative/ceiling | ngày chậm nhất / giới hạn |
|---|---|---|---|---|
| wait | 400/400 | 0 | 0 | — |
| greedy | 400/400 | 1.000 | 0.737 | 0.001 |

`compare --unit case --by layer`: **greedy vs wait 148 W / 0 L / 0 T** (L1 12, L2 72, L3 48, L4 16), quyết định ở `distinct`; theo instance 400/0/0. Hai cách ra cùng chiều, nhưng chỉ con số 148 được dùng làm bằng chứng (protocol mục 2).

Kết quả: `results/case_batch_v3_seed0__{wait,greedy}.json`. Chạy tại git `a72976f+dirty`, nên chỉ có giá trị kiểm tra đường ống, không dùng quyết định (protocol mục 5).

Chưa làm: champion (`planner`) và ứng viên; holdout hình học `v3_holdout_seed1` (chưa sinh); `fresh`; đo thời gian trên laptop jobs=1; bảng độ nhạy R-052.

## Cập nhật vòng 11 (sau REVIEW R-054 đến R-057)

Chưa chạy ứng viên nào. Sửa công cụ và protocol: comparator từ chối kết quả thiếu/trùng bản ghi hoặc lệch seed (R-055); holdout batch được bảo vệ bằng mã (khóa ứng viên, mở một lần, log trước khi chạy, một vòng cho một holdout) (R-054); file case holdout 136 case / 352 instance không L1, chưa sinh map (R-056); `compare --cand-seeds`, báo cáo bốn tầng `gap`; `--unit case --by scenario` bị từ chối (R-057). Hash protocol mới trong `PROTOCOL.sha256`; hash cũ ghi ở mục "Sửa đổi" của PROTOCOL.md.

## Cập nhật vòng 12 (sau REVIEW vòng 11: R-054, R-055, R-056)

Chưa chạy ứng viên nào. Thiết kế lại một lần thay vì vá: một vòng một tập ứng viên có SEAL (không khóa/mở nhãn mới sau đó), một cổng đọc cho mọi đường nạp holdout, `compare`/`gap` bắt kết quả đủ so với manifest (hai phía cùng thiếu vẫn bị từ chối), kết quả `-q` chỉ qua `--partial-ok` và không bao giờ vào `gap`, `gap` bắt cùng cặp solver/tham số/seed ở mọi tầng. Giới hạn công bố: nhật ký sửa tay được, dev một map seed, `--cand-seeds` là seed solver. Test: `tests/test_overfit_gate.py`.
