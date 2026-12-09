# E071: chốt bản cuối cho ngày thi (v5.2.1 so với v5.3-A đầy đủ trên các kịch bản thi)

Ngày viết: 2026-12-09, trước khi chạy. Máy: **M5** (người dùng yêu cầu), hai nhánh cùng máy, cùng map mới (rep ≥ 301, chưa dùng ở đâu).

## Nhánh

- **A (champion):** v5.2.1 = `CHAMPION` trên `main`.
- **C (v5.3-A của bạn cùng đội, ghép lên v5.2.1):** worktree `e067-arch-on-v521` (commit `da7a80e`), `CHAMPION` + `adaptive_depth=true, arch_k=2, arch_cap=6, arch_slack=3`, đúng cấu hình README của nhánh `v5.3A-archive`.

Cả hai `threads=4`, 2 trận chạy song song mỗi nhánh, `nice 10`.

## Kịch bản thi và khối đo

| Khối | Kịch bản | Map | Đội | Trận |
|---|---|---|---|---|
| R1S | Vòng 1, 4 lượt, đối thủ mạnh | V1_easy/med/hard/vhard × {base, fuel_low} × rep 301–304 | N4, 3 × v5.0 | 32 |
| R1W | Vòng 1, đối thủ yếu (không gây hại) | 4 profile V1 × base × rep 311–314 | N4, weak | 16 |
| R2 | Vòng vớt / vòng 2 | 4 profile V1 × base × rep 321–322 | N8, default | 8 |
| F | Chung kết | V3_med + V3_hard × base × rep 331–334 | N10, default | 8 |

## Luật chốt

C thay A **chỉ khi đồng thời**:
1. Gộp mọi khối: thắng > thua với p ≤ 0,05 (kiểm dấu một phía).
2. Không khối nào thua > thắng.
3. ΣΔC1 ≥ 0 và ΣΔC2 ≥ 0 ở mọi khối.
4. An toàn: 100% hợp lệ, không fallback, ngày chậm nhất ≤ 0,5 × giây/ngày.
5. Người dùng đồng ý.

Thiếu một điều kiện: giữ v5.2.1 làm bản cuối. Không chỉnh tham số rồi đo lại trên cùng map.

## Lệnh

[run.sh](run.sh), rồi [gate.py](gate.py).
