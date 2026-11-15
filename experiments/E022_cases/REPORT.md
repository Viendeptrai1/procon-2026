# E022 — Báo cáo: bộ case phủ miền khảo sát và pilot bộ sinh case → map

Ngày 2026-11-14, bản sửa 2. Không đụng server, không mở `holdout`, `lowho`, `final`, không dùng tập thử cuối (seed `20261116`). Thiết kế: `PROTOCOL.md`; hợp đồng dựng map: `CASE_TO_MAP.md`; nguồn ràng buộc: `constraints_sources.md`.

## Kết quả chính

1. **Cổng dừng đặt trước chưa đạt.** Bộ 148 case (L1 12, L2 72, L3 48, L4 16; 400 instance) đạt p95 nhưng không đạt max so với phân vị 10 của 200 thiết kế ngẫu nhiên (bảng dưới). Không đổi ngưỡng.
2. **Bộ sinh dựng được mọi case tổng hợp.** 136/136 case L2, L3, L4 dựng được; giá trị thực nằm trong sai số công bố. Pilot 12 case: dựng 12/12, `greedy_sf` hợp lệ 24/24 instance (quiet và mid).
3. **Giới hạn thật được ghi, không giấu:** 6/136 case có khoảng cách xuất phát nhỏ hơn 9 (map có cạnh 16 đến 18 với 5 đến 7 xe, khoảng cách thực 7 hoặc 8).

## Thiết kế case (bản sửa 2)

Hai lần chạy của bản sửa 2, theo thứ tự (không có lần chạy thứ ba):

| Lần | Thay đổi | Hạn ngạch L3 | p95 (so p10 đối chứng) | Max (so p10 đối chứng) | Đạt |
|---|---|---|---|---|---|
| A | rút (busy, gap) đều trên 34 cặp hợp lệ (R-034); chọn L3 một pha như bản sửa 1 | **chưa đạt**: vùng giữa 10/12 | 0,948 so với 0,947 | 1,273 so với 1,125 | không |
| B | chọn L3 ba pha (vùng giữa, ngày và xe, maximin), để hạn ngạch luôn đạt được | đạt: ngày thấp nhất 4, xe thấp nhất 7, vùng giữa 12 | **0,940** so với 0,944 | 1,178 so với 1,122 | không (max) |

Lần B là bản hiện hành. Thay đổi từ A sang B được làm vì hạn ngạch không đạt, không phải vì cổng; mình đã thấy kết quả cổng của lần A trước khi sửa, nên ghi hai lần ra đây.

Khoảng cách tới 2000 case thử (càng thấp càng tốt):

| Tập | Trung vị | p90 | p95 | Max |
|---|---:|---:|---:|---:|
| Thiết kế 148 case (lần B) | 0,767 | 0,901 | 0,940 | 1,178 |
| `dev` (48 map A, B) | 1,044 | 1,314 | 1,386 | 1,706 |
| Thiết kế ngẫu nhiên, phân vị 10 | — | — | 0,944 | 1,122 |

Thiết kế tốt bằng hoặc hơn 98% thiết kế ngẫu nhiên ở p95 và 40% ở max. Max phụ thuộc vài case thử ở góc xa, mà 48 case L3 tự do khó phủ khi 100 case còn lại cố định. L3 thực tế: ngày {4: 14, 5: 9, 6: 4, 7: 4, 8: 5, 9: 5, 10: 7}, xe {4: 12, 5: 7, 6: 10, 7: 19}. Hai case ngoài miền do làm tròn: K113 và K121 (rho 0,909 và 0,917). Hash canonical của `cases_draft.json` (sau khi 12 case L1 thêm trường `config_sha256`, mọi trường khác giữ nguyên) `07cbbfc2be151af3743c463aa77be2214c4f8dd018ffaa9d9b49207ab242b4fc`; bản trước khi thêm trường: `d1dc2409cb0cde2803ef71d2c2b38a0b0c8b31ac554ac90e8663ae7b60c577e2`. Phủ cặp trục (chỉ số phụ): `dev` 0,674; cả bốn lớp 1,000.

## Bộ sinh case → map

`src/lab/case_generator.py`; test `tests/test_case_generator.py` (50 test sau bản sửa vòng 3; toàn bộ suite 181 test qua ở bản sao đám mây). Bộ sinh cũ `src/lab/generator.py` không bị sửa; fingerprint `dev` `2d82b50941c62751` và `dev_tr` `cfab6949823cbffe` được test giữ nguyên.

Đo trên 136 case tổng hợp (một seed map):

| Đại lượng | Sai lệch lớn nhất | Giới hạn công bố |
|---|---:|---|
| s (bước trung bình / (W+H)) | 0,0031 | 0,5/(ngày·(W+H)) |
| phi (nhiên liệu / bước ngày 1) | 0,0084 | 0,5/bước ngày 1 |
| tỉ lệ địa hình | 0,0076 | 3/(W·H) |

## Pilot 12 case (kỹ thuật, không phải mẫu thống kê)

Chọn theo quy tắc cố định (CASE_TO_MAP mục 4), map seed 0, quiet và mid, thư mục `data/instances/case_pilot/` (24 file, fingerprint `8869e7d4fd3dd527`).

- **L1** (practice Q01, mock Q11): giữ nguyên bản đồ, bước, nhiên liệu; khoảng cách tới `dev` gần nhất 3,77 và 3,62, trùng E021.
- **Các case tổng hợp:** khoảng cách tới map thật gần nhất từ 3,4 (K040) đến 12,4 (K085, góc 16×16, 4 ngày, s = 1,2, phi = 1,0). Map tổng hợp khuôn A cỡ 30×30 gần map thật nhất; map nhỏ hoặc ít ngày nằm xa, như dự kiến vì map thật chỉ từ 25 đến 32.
- **Đặc trưng ngoài khoảng của 12 map thật** hầu hết là đặc trưng bị thiết kế đẩy ra (ngày, số điểm bán, kích thước, nhiên liệu). Riêng `adj_same` (độ vón cục địa hình) của map khuôn A tổng hợp 0,248 đến 0,254, thấp hơn mức thấp nhất của map thật (0,2557) và nằm trong khoảng của `dev` (0,2472): đây là giới hạn đã biết của bộ sinh (map thật vón hơn khoảng 0,005), không phải lỗi mới.
- **Chơi được:** `greedy_sf` hợp lệ 24/24. Số liệu điểm không dùng để xếp hạng.

## Sửa theo review vòng 2 (R-037 đến R-040), bộ sinh phiên bản 2

- R-037: `validate_case` từ chối case sai trước khi sinh và có kiểm hậu điều kiện (số điểm bán, loại, xe, kho). Test: 13 kiểu case sai, riêng `brands > spots`.
- R-038: metadata chung cho tổng hợp và L1 (`origin_kind`, `map_seed` = null cho L1, `case_generator_version`, `realized` đo từ file nguồn), test cả sau `make_variant`.
- R-039: `config_sha256` (băm toàn bộ cấu hình trận) ghi trong case L1 và kiểm khi `wrap_real`; test đổi nhiên liệu, bước ngày, giây ngày, hai ngưỡng, ô xuất phát đều bị từ chối.
- R-040: mô tả khoảng cách xuất phát đổi thành "ưu tiên 9, hạ dần, ghi giá trị thực".
- Chính sách N cho L1: giữ 46 cho cả benchmark nhiễu; 47 chỉ là thông tin nguồn.
- Kiểm lại pilot: dựng lại 12 case; **gameplay (`data`) của 24/24 file giữ nguyên**, fingerprint vẫn `8869e7d4fd3dd527`; chỉ `metadata` đổi (có `origin_kind`, `config_sha256`, `realized` cho L1). Khoảng cách E021, đặc trưng ngoài miền, greedy_sf hợp lệ 24/24 trùng kết quả cũ. Lý do gameplay không đổi: chuỗi seed dùng hằng số `RNG_TAG = 1`, tách khỏi `CASE_GENERATOR_VERSION = 2` (lần thử đầu đưa số phiên bản vào seed làm đổi 20/24 file; đã phát hiện khi so và sửa).

## Sửa theo review vòng 3 (R-041, R-042)

- R-041: `validate_case` chặn biên luật VN đã xác minh (cạnh 8 đến 32, 4 đến 10 ngày, 3 đến 8 xe; `RULE_LIMITS`), tách khỏi miền khảo sát 16 đến 32 / 4 đến 7 của thiết kế. Test: 9 giá trị ngoài biên bị từ chối cả ở `validate_case` lẫn `generate_case`, 8 biên trong được chấp nhận. `s`, `phi`, ngưỡng không bị chặn (chưa xác minh VN).
- R-042: 8 hash gameplay cố định (`GOLDEN` trong test: nhỏ, lớn, làm tròn, góc L4, L3) lấy từ bộ sinh v1 và kiểm bằng cách so với 8 map pilot v1 lưu từ trước (0 khác biệt). Chỉ băm `data`, không băm metadata hay giao thông.
- Docstring "largest feasible" đã sửa. Kiểm lại pilot: 24/24 file giống hệt bản vòng 3 cả `data` lẫn `metadata`, fingerprint `8869e7d4fd3dd527`, 24/24 chơi được. Chưa chạy lại cổng thiết kế vì `design.py` và `cases_draft.json` không đổi.

## Lô draft 400 instance, 1 map seed (batch.py)

`python experiments/E022_cases/batch.py` dựng mỗi case một lần với map seed 0 và các mức giao thông của nó, vào `data/instances/case_batch/draft1_seed0/{map_seed_0,map_seed_null}/<case_id>__<scenario>.json` (400 file, 5,3 MB). `map_seed_null` là 12 map thật L1. Không đụng bộ cũ, không chạy solver, không probe cuối. Manifest `results/batch_draft1_seed0_manifest.json` (mỗi lần thử: trạng thái, requested, realized, băm payload, đường dẫn) và `results/batch_draft1_seed0_summary.json` (tổng kết). **Đây là bản draft: cổng độ phủ (R-033) chưa đạt, chưa phải benchmark.**

- **Dựng được 400/400, 0 case unrealizable hay lỗi.** L1 48, L2 288, L3 48, L4 16. Không trùng tên, file hay băm payload. 148 cấu hình map độc lập (không có hai case chung hình học); 400 instance = 84 map × 4 mức giao thông + 64 map × 1, nên bốn mức giao thông của một map không phải bốn map độc lập.
- **Hậu điều kiện không dùng solver:** kích thước, số ngày, số điểm bán, số loại, số xe, ngưỡng, điểm bán trên đồng bằng có đường kề, xe trên đồng bằng không trùng điểm bán, liên thông, bước và nhiên liệu ≥ 1; kho = số xe chỉ kiểm cho map tổng hợp. Kết quả 0 vi phạm. (Lần chạy đầu báo 1 vi phạm ở K004: đó là map thật Q06 có kho 5 và 6, kiểm tra của chính `batch.py` quá chặt với L1; mình sửa kiểm tra rồi chạy lại cả lô, không đổi bộ sinh hay case.)
- **Yêu cầu so với thực tế (136 map tổng hợp):** |s thực − s| tối đa 0,003; |phi thực − phi| tối đa 0,008; rho và sigma lệch 0; tỉ lệ địa hình lệch tối đa 0,008. Khoảng cách xuất phát tối thiểu thực: 9 hoặc hơn ở 130/136 map (14: 4, 13: 2, 12: 5, 11: 15, 10: 30, 9: 74), thấp hơn 9 ở 6 map (8: 5, 7: 1), 4,4%.
- **Độ phủ thiết kế trên vector thực (tập thử 2000, seed 20261115):** thiết kế theo giá trị yêu cầu: p95 0,940, max 1,178; map đã dựng theo giá trị thực: p95 0,936, max 1,178. **Ngưỡng 0,944 (p95) đạt; 1,122 (max) vẫn chưa đạt**: làm tròn và đặt điểm không làm xấu thêm độ phủ, cũng không cứu được cổng max.
- **Đặc trưng E021 của các map đã dựng:** khoảng cách tới map thật gần nhất (đơn vị z): `dev` trung vị 3,67, p90 4,59, max 5,56 (để so); L1 0 (chính nó); L2 trung vị 3,92, max 11,49; L3 trung vị 8,35, max 13,69; L4 trung vị 9,10, max 15,41. Số map có ít nhất một đặc trưng ngoài khoảng của 12 map thật: L1 0/12, L2 67/72, L3 48/48, L4 16/16 (`dev` cũng 40/48). Đặc trưng ngoài khoảng nhiều nhất ở 136 map tổng hợp: khoảng cách tới điểm bán gần nhất (`spacing`, 81 map; thật 0,15 đến 0,21, tổng hợp đến 0,50), số mảng đường `road_parts` (73), bước trung bình (72), `day_hops` (65), số loại (63). L3 và L4 xa map thật hơn `dev` là chủ ý (phủ rìa miền khảo sát), nhưng đây cũng nghĩa là chúng **chưa được kiểm là giống trận thật**; chưa gắn đặc trưng với hiệu năng.
- Pilot 12 case khớp lô: 18/18 file pilot có bản tương ứng trong lô đều trùng từng byte; 6 file pilot còn lại (mức quiet của L3 và L4) chỉ có ở pilot, không thuộc 400.
- Fingerprint `dev` `2d82b50941c62751` và `dev_tr` `cfab6949823cbffe` trước và sau khi chạy: không đổi.

## Giới hạn

- Cổng dừng chưa đạt; chưa chấp nhận bộ 148 case là chính thức.
- Pilot chỉ một seed map mỗi case: chưa tách hiệu ứng tham số khỏi hiệu ứng cấu trúc ngẫu nhiên.
- Thứ tự ngày dài ngắn, cấu trúc chuỗi, xuất phát gần xa điểm bán không được kiểm soát (xem `constraints_sources.md`).
- Chưa chạy solver nặng, chưa có holdout đối ứng. Lô draft 400 instance (1 seed) đã sinh (xem mục lô draft); lô này chưa dùng được để benchmark vì R-033 chưa đạt.
- Phạm vi nhiên liệu, bước và ngưỡng chưa xác minh từ đề VN.
- L1 dùng N = 46 (hằng số E020) cho giao thông, trong khi file thật có 46 hoặc 47 đội.


## Vòng 6: sửa R-043 đến R-045, adapter nạp lô, phân tích R-033

Không sinh lại map nào. Chạy lại `batch.py` với id tạm cho ra đúng 400 payload như lô giao (băm trùng cả 400), rồi xóa thư mục tạm do mình tạo.

**R-043 đến R-045.** `batch.py` (cho lô sau) tính băm canonical từ danh sách case, thêm `benchmark_instance_key` cho từng dòng, ghi băm nguồn theo hai cách (thô và `utf8-lf-sha256`, CRLF gộp về LF). Lô đã giao giữ nguyên manifest; phần bổ sung nằm ở `results/batch_draft1_seed0_provenance.json` (do `provenance.py` sinh, không ghi đè): băm canonical `07cbbfc2…242b4fc` (tính lại, khớp), 400 khóa duy nhất, 8 nhóm 20 file dùng chung ID nguồn (388 ID khác nhau; ID nguồn chỉ để truy nguồn, không dùng để nối), băm LF của `case_generator.py`, `generator.py`, `traffic.py`, `design.py` (khớp băm thô trong manifest). `instances.py` và `batch.py` sửa sau khi sinh lô nên băm của chúng trong manifest cũ lệch là đúng dự kiến, không nằm trong nhóm nguồn quyết định byte.

**Adapter.** `src/lab/instances.py`: `load_batch`, `load_batch_meta`, `load_batch_traffic`, `BATCHES["case_batch_draft1_seed0"]`. Đọc đúng các file trong manifest, không glob; mọi dòng phải `success`, file có mặt, byte khớp `payload_sha256`, tên và khóa duy nhất, nếu không thì `BatchError` (không bỏ qua im lặng). Không dedup (khác `load_set`), giữ cả quiet. Kết quả: 400 board, 400 metadata, 400 traffic; 84 quiet; fingerprint `4c38dec49a27dd44`. `SETS` và `load_set` không đổi.

**Phân tích R-033** (`r033_analysis.py`, `results/r033_probe_analysis.json`; probe seed 20261115, không dùng seed holdout, không đổi thiết kế hay ngưỡng):

| Phát hiện | Số liệu |
|---|---|
| Quy mô | 87/2000 probe xa hơn 0,944; 2/2000 xa hơn 1,122 |
| Lỗ nằm ở góc nhiều trục cùng lúc | số trục cực đoan (dưới 0,2 hoặc trên 0,8) trung bình 4,32 ở mọi probe, 6,08 ở probe xa hơn 0,944, 7,5 ở 2 probe xa hơn 1,122. Probe có ≤ 4 trục cực đoan: tỉ lệ xa ≤ 1,4%; có ≥ 5 trục: 8,7% |
| Giữa mỗi trục được phủ tốt | probe ở khoảng giữa của từng trục có tỉ lệ xa thấp hơn mức chung (lift 0,41 đến 0,83) |
| Vùng thưa nhất theo cặp trục (3×3 ô, ô có ≥ 25 probe) | sigma thấp với s thấp (13% xa, lift 2,96; thiết kế có 8 case, kỳ vọng đều 17,2); rho thấp với sigma thấp (lift 2,57; 9 so với 18,5); sigma thấp với phi cao (2,54; 7 so với 18,1). 68/405 ô có lift > 1,5. Theo một trục: sigma thấp lift 1,74, s thấp 1,54, rho thấp 1,43 |
| Max và p95 dao động giữa các tập probe | cùng thiết kế, 5 tập probe khác (seed phân tích 9001 đến 9005): p95 0,940 đến 0,943, max 1,087 đến 1,153. **Đây chỉ là số thô**; ngưỡng 0,944 và 1,122 thuộc về seed 20261115, nên không đọc 'bao nhiêu tập dưới ngưỡng' như 'bao nhiêu tập qua cổng'. Đối chứng đúng theo từng tập nằm ở mục 'Vòng 7' (R-047) |
| Thêm case có cứu được max không (cắt chéo: chọn từ nửa A của probe, đo nửa B) | với **cách chọn này** (thêm các probe đang xa nhất): thêm 4 case đưa max nửa B từ 1,178 xuống 1,141, thêm đến 24 case vẫn 1,141 (không đạt 1,122); p95 giảm từ 0,947 xuống 0,916 ở 24 case, ngang thêm case ngẫu nhiên (0,915). Không chứng minh mọi cách thêm vài chục case đều vô ích; nửa B là validation đã được quan sát, không phải kiểm chứng độc lập |

Nghĩa là: max của 2000 probe trong không gian 10 chiều là thống kê đuôi, dao động giữa các tập probe, và không bị đẩy xuống ổn định bằng vài chục case thêm. Thiết kế hiện tại thiếu phủ ở góc nhiều trục cực đoan, nhất là vùng sigma, s, rho thấp. Đây là phân tích, chưa phải sửa.

Test: `tests/test_case_batch.py` (15), `tests/test_r033_analysis.py` (3). Toàn bộ suite trong cloud: 225 passed.


## Vòng 7: R-046 và R-047

**R-046 (adapter kiểm danh tính).** `_batch_rows` đọc từng file một lần và so những gì manifest ghi với những gì file nói: tên và id instance, `case_id`, `layer`, `origin_kind`, `map_seed`, `scenario` (cả trong metadata lẫn trong khối `traffic`), tên phải là `CASE_<case>_<scenario>`, và `benchmark_instance_key` nếu manifest có. Mỗi instance phải có khối `traffic` (quiet cũng có); thiếu là `BatchError`, không đặt `None` im lặng. Mọi bộ nạp dùng cùng dòng đã xác minh, nên lệch tên giờ làm cả bốn (`load_batch`, `load_batch_meta`, `load_batch_traffic`, `load_batch_all`) báo lỗi. `load_batch_all(name, expected)` là cổng vào cho runner: một lượt xác minh, tập tên board, metadata, traffic phải bằng nhau và đủ `expected`. Fingerprint không đổi (`4c38dec49a27dd44`). Test thêm: tên sai nhưng duy nhất (cả bốn bộ nạp), nhãn `instance_id`, `case_id`, `layer`, `origin_kind`, `map_seed`, `scenario`, `benchmark_instance_key` sai, payload đổi tên hoặc đổi scenario với hash đã khớp lại, payload thiếu `traffic`, khối `traffic` của scenario khác. Test trùng tên cũ nay bị chặn sớm hơn (tên không còn khớp file).

**R-047 (đối chứng theo từng tập probe).** `r033_analysis.py` dựng lại đúng 200 thiết kế ngẫu nhiên của `design.py` (cùng pool theo seed thiết kế, cùng L1/L2/L4 cố định, cùng hạn ngạch, cùng seed đối chứng; kiểm: chọn maximin trên pool này cho lại đúng 48 case L3 của thiết kế) và đo thiết kế cùng 200 đối chứng trên từng tập probe, không làm tròn. Quy tắc không đổi: thiết kế phải ≤ phân vị 10 của đối chứng trên cùng tập.

| Seed probe | p95 thiết kế | p10 p95 đối chứng | Tỷ số | Thiết kế ≥ bao nhiêu % đối chứng | Max thiết kế | p10 max đối chứng | Tỷ số | ≥ % đối chứng | Qua p95 / max |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 20261115 (validation) | 0,939971 | 0,943671 | 0,996 | 98% | 1,178175 | 1,121975 | 1,050 | 40% | có / không |
| 9001 | 0,942979 | 0,936835 | 1,007 | 75% | 1,086637 | 1,116170 | 0,974 | 100% | không / có |
| 9002 | 0,940364 | 0,932476 | 1,009 | 65% | 1,100205 | 1,116678 | 0,985 | 98% | không / có |
| 9003 | 0,942335 | 0,937911 | 1,005 | 79% | 1,133141 | 1,117957 | 1,014 | 79% | không / không |
| 9004 | 0,941822 | 0,942782 | 0,999 | 93% | 1,152815 | 1,118690 | 1,031 | 54% | có / không |
| 9005 | 0,939850 | 0,938088 | 1,002 | 85% | 1,146882 | 1,116113 | 1,028 | 52% | không / không |

Trên 5 tập phân tích: p95 qua 1/5, max qua 2/5, cả hai **0/5**; trên tập validation cũng không qua cả hai. Khớp kiểm độc lập của Codex đến 6 chữ số. Tỷ số p95 gần 1 ở mọi tập (0,996 đến 1,009): thiết kế ngang phân vị 10 của đối chứng chứ không vượt xa. Max thay đổi mạnh hơn (thiết kế tốt bằng 40% đến 100% đối chứng tùy tập). Kết luận cũ 'p95 đạt sát biên' không còn đứng vững: đúng hơn là p95 thiết kế ngang ngưỡng đối chứng, qua hay không phụ thuộc tập probe. Cổng hiện tại không đạt. Đây là chẩn đoán, không phải cổng mới; mọi seed ở đây đã được xem (validation hoặc phân tích), không phải holdout sạch.

Test: `tests/test_case_batch.py` (31 sau R-046), `tests/test_r033_analysis.py` (5).

## Vòng 8 — runner nối lô, R-048, một vòng chọn L3 v3 (đã đăng ký trước)

**Runner.** `load_for_runner` (instances.py) đọc lô 400 qua `load_batch_all` (kiểm hash + danh tính, đúng 400), lọc `-q` (tên, case, hoặc benchmark key) áp đều lên bản đồ/meta/traffic, fingerprint tính lại cho phần đã lọc; mỗi record kết quả có `benchmark_instance_key`, kết quả có khối `batch`; `compare --by layer`. Tập thường (`dev`...) không đổi (fingerprint 2d82b509… giữ nguyên). `tests/test_runner_batch.py`: 7 test.

**R-048.** `same_rows` so cả hàng vector (giữ bội số), phản ví dụ `[(0,0),(1,1)]` vs `[(0,1),(1,0)]` được test. Chạy lại phân tích: JSON kết quả giống hệt.

**Vòng v3** (`PROTOCOL_v3.md`, sha256 aeddbb88…f0d8, viết trước khi chạy). Chọn tham lam L3 theo tập probe tham chiếu (seed 20261118): V3a trung bình, V3b trung bình 5% xa nhất, V3c 1% xa nhất; cùng pool, quota, L1/L2/L4.
- Dev (20261115), điểm = trung bình tỉ lệ p95 và max so với p10 đối chứng cùng tập; v2 = 1.023. V3a 0.950, **V3b 0.942**, V3c 0.973 → chọn V3b.
- Khoá: `cases_v3_draft.json`, hash 3973de59…347b.
- Xác nhận một lần trên 5 seed mới 20261201–05 (mỗi tập 2000 probe, 200 đối chứng, p10 riêng): **V3b đạt cả p95 và max trên 5/5 tập** (tỉ lệ p95 0.951–0.965, max 0.948–0.971); v2 cùng các tập: 2/5. Quy tắc (≥4/5) → **chấp nhận**.
- Lưu ý trung thực: v3 được tối ưu trên tập tham chiếu còn các đối chứng là ngẫu nhiên không tối ưu; điều này đúng theo quy tắc R-033 đã đăng ký nhưng nghĩa là "phủ tốt hơn ngẫu nhiên", không phải "phủ toàn bộ". Seed 20261201–05 giờ đã nhìn thấy (không còn sạch). 20261116 vẫn niêm phong. Chưa sinh lô bản đồ v3, chưa chạm gate, R-033 chưa đóng (chờ Codex).

## Vòng 9 — sửa R-049/R-050, v3 thành case đầy đủ và lô map `v3_seed0`

- **R-049:** `src/lab/compare.py` in `->` thay cho `→` (không còn ký tự ngoài ASCII trong bảng compare). Test chạy bench+compare với `PYTHONIOENCODING=cp1258`.
- **R-050:** `design_v3.verify_lock` (hash tính lại, 48 chỉ số khác nhau, vector == pool[chỉ số], khớp stage dev); `confirm` và `materialize_v3` gọi nó; test với khoá bị sửa hash/chỉ số/vector.
- **Case v3:** `materialize_v3.py` → `results/cases_v3.json` (148 case; K001–K100 giống hệt v2; K101–K148 là 48 L3 đã khoá, có `selection.pool_index`). Hash canonical `63b6075d…ce56`, lock `3973de59…347b`.
- **Lô mới** `data/instances/case_batch/v3_seed0/` (map seed 0, giữ chính sách nhiễu cũ: L1/L2 4 mức, L3/L4 mid): 400/400 dựng được, 0 lỗi hậu điều kiện, 0 trùng tên/hash payload, fingerprint các tập cũ không đổi. Lô v2 `draft1_seed0` giữ nguyên để đối chiếu (batch.py nhận `--cases`/`--status`; provenance.py đọc file case từ manifest).
- **Độ phủ trên vector thực tế** (`v3_realized_check.json`, chẩn đoán, không đổi quy tắc): lệch thực-tế so với yêu cầu tối đa 0.026 (chuẩn hoá); p95/max thực tế ≤ p10 đối chứng trên cả 6 tập (20261115 và 20261201–05). Các seed này đã nhìn thấy, không phải holdout sạch.
- Runner: `--set case_batch_v3_seed0`, fingerprint đủ lô `d36d904f404db87c`. Giao diện web vẫn đọc lô v2 (BATCH_NAME chưa đổi).
- **Chưa làm / giới hạn:** chưa chạy solver (cần protocol trước); độ phủ vẫn là của miền khảo sát đã công bố, không phải toàn miền luật VN; R-033 cho lô v3 chờ Codex; 20261116 vẫn niêm phong.
