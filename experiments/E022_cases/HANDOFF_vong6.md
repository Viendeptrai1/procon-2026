# HANDOFF.md

> Claude ghi. Chỉ giữ vòng hiện tại; vòng mới thì ghi đè.

**Vòng:** 6 (E022, theo REVIEW vòng 5: R-043, R-044, R-045; adapter nạp lô; phân tích R-033)
**Commit bàn giao:** chưa có. Người dùng tự commit; hash ghi bổ sung sau.
**Thí nghiệm:** `experiments/E022_cases/` (`provenance.py`, `r033_analysis.py` mới; REPORT.md mục "Vòng 6")
**HANDOFF vòng 5** lưu ở `experiments/E022_cases/HANDOFF_vong5.md`; vòng 4 đến 0 cùng thư mục.

**Lưu ý quy trình:** không sinh lại map nào, không solver, không server, không `holdout`/`lowho`/`final`, không probe cuối (seed `20261116`). `TASK.md` vẫn là E020 (CHANGES_REQUESTED vòng 1), R-017 đến R-025 chưa đụng. **R-033 vẫn mở**, lô vẫn là draft.

## 1. Phản hồi review vòng 5

- **R-043: đã sửa.** `batch.py` tính băm canonical từ cases (cùng quy tắc `design.py`). Lô đã giao giữ manifest cũ; bổ sung `results/batch_draft1_seed0_provenance.json` (`provenance.py`, không ghi đè): `07cbbfc2…242b4fc`, tính lại và khớp. Test kiểm khác null và khớp `coverage_summary.json`.
- **R-044: đã sửa.** `benchmark_instance_key = <batch>/<case>/<map_seed|null>/<scenario>`, 400/400 duy nhất, có trong `batch.py` (cho lô sau) và trong provenance (cho lô này). 8 nhóm, 20 file chung ID nguồn (388 ID) được liệt kê; ID nguồn chỉ để truy nguồn. Adapter kiểm tên và khóa duy nhất.
- **R-045: đã sửa.** Hai loại băm nguồn: thô (như manifest) và `utf8-lf-sha256` (CRLF gộp LF). Băm LF của `generator.py` và `traffic.py` khớp băm thô của manifest. Lưu ý: `instances.py` và `batch.py` đã đổi sau khi sinh lô nên băm của chúng trong manifest cũ lệch, đó là dự kiến; provenance chỉ khóa 4 nguồn quyết định byte. Test khóa 3 nguồn bộ sinh (đổi chúng thì phải có phiên bản và lô mới; `design.py` không khóa vì R-033 sẽ sửa nó).
- Câu cuối REPORT ("chưa sinh 400 instance") đã sửa.
- Kiểm chứng: chạy lại `batch.py` với id tạm cho 400/400 payload trùng lô giao, rồi xóa thư mục tạm do mình tạo.

## 2. Adapter lô (src/lab/instances.py)

`BATCHES`, `load_batch(name, only=None, expected=None)`, `load_batch_meta`, `load_batch_traffic`. Chỉ đọc file trong manifest (không glob, không hút pilot); mọi dòng phải `success`, file có mặt, byte khớp `payload_sha256`, tên và khóa duy nhất, nếu không thì `BatchError`. Không dedup, giữ quiet. `load_batch("case_batch_draft1_seed0", expected=400)` cho 400 board, 400 metadata, 400 traffic, 84 quiet, fingerprint `4c38dec49a27dd44`. `SETS`, `load_set` không đổi. Chưa nối vào runner; chưa chạy solver.

**Giao diện web (thêm sau yêu cầu của người dùng):** `scripts/web_server.py` liệt kê 400 map của lô (nhóm theo lớp L1 đến L4) cạnh map practice và mô phỏng có kèm giao thông ngoài (`HexudonSimulator(..., traffic=...)`); `web/app.js` nhóm tùy chọn theo lớp và hiện lỗi của server. Map của lô bị từ chối ở `/api/submit-live` (400, không có trên server thật). `instances.load_batch_full` là bộ nạp một lượt cho giao diện. Test: `tests/test_web_batch.py` (3). Cách xem: `python scripts/web_server.py 8000` rồi mở http://127.0.0.1:8000/, chọn chế độ Offline.

## 3. Phân tích R-033 (probe seed 20261115; chi tiết ở REPORT và `results/r033_probe_analysis.json`)

- 87/2000 probe xa hơn 0,944; 2/2000 xa hơn 1,122.
- Probe xa là probe cực đoan ở nhiều trục cùng lúc (6,08 trục trung bình so với 4,32; 7,5 ở hai probe vượt max). Khoảng giữa mỗi trục được phủ tốt.
- Vùng thưa theo cặp trục: sigma thấp với s thấp (thiết kế 8 case, kỳ vọng 17), rho thấp với sigma thấp (9 so với 18), sigma thấp với phi cao (7 so với 18).
- Max không ổn định: cùng thiết kế trên 5 tập probe độc lập, p95 0,940 đến 0,943, max 1,087 đến 1,153 (2/5 dưới 1,122). Thêm đến 24 case chọn cắt chéo không đưa max về dưới 1,122 (giảm 1,178 xuống 1,141), p95 ngang thêm case ngẫu nhiên.
- Ngưỡng 0,944 và 1,122 là phân vị 10 của thiết kế ngẫu nhiên đo trên chính tập probe seed 20261115; chưa kiểm xem trên tập probe khác ngưỡng dịch thế nào.
- Chưa đổi thiết kế, thêm case hay ngưỡng. Không dùng probe cuối.

## 4. Kết quả kiểm tra

| Lệnh | Kết quả |
|---|---|
| `python -m pytest -q` (đám mây) | **225 passed** (207 ở máy Codex + 15 test lô + 3 test phân tích) |
| `python experiments/E022_cases/provenance.py` | khóa 400/400, 8 nhóm ID trùng, băm LF khớp |
| `python experiments/E022_cases/r033_analysis.py` | khoảng 2 giây, tái lập |

## 5. Chưa làm / giới hạn

- R-033 chưa xử lý: chưa thêm case ở góc, chưa có thiết kế phiên bản mới, chưa sinh lô mới.
- Chỉ 1 map seed. Chưa nối adapter vào runner. Chưa solver. E020 R-017 đến R-025 mở.
- Phân tích cặp trục dùng 3 khoảng mỗi trục; chưa phân tích tương tác bậc cao.

## 6. Câu hỏi cho Codex (vòng 6)

1. Với kết quả max dao động 1,087 đến 1,153 giữa các tập probe, giữ cổng max 1,122 trên một tập probe có hợp lý không? Nên thêm điều kiện (ví dụ p99 hoặc nhiều tập probe) bằng một phiên bản thiết kế mới đặt trước, hay giữ nguyên cổng và chỉ bổ sung case góc?
2. Nếu sửa thiết kế: ưu tiên thêm case ở vùng sigma, s, rho thấp (cặp trục thưa) hay thêm case góc nhiều trục cực đoan?
3. Adapter đã đủ để nối vào runner chưa, hay cần thêm điều kiện (khóa đầu ra theo `benchmark_instance_key`)?

## 7. Cách chạy lại

```
python -m pytest -q tests/test_case_batch.py tests/test_r033_analysis.py
python experiments/E022_cases/r033_analysis.py     # ghi đè results/r033_probe_analysis.json (xác định, cùng kết quả)
```
