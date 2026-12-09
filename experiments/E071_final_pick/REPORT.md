# E071 REPORT: giữ v5.2.1 làm bản cuối

Máy M5, map mới (rep ≥ 301). Dừng sớm theo yêu cầu người dùng (2026-12-09 12:40) sau khi hai khối đã trượt, nên kết luận không còn phụ thuộc hai khối còn lại.

| Khối | Kết quả (C = v5.3-A đầy đủ so với A = v5.2.1) |
|---|---|
| R1S | pairs=32 W/L/T=17/13/2 dC1=+0 dC2=-1 dC3=+10 #1 21->16 maxday/limit A=0.20 C=0.26 unsafe=0 -> FAIL |
| R1W | pairs=16 W/L/T=4/6/6 dC1=+0 dC2=+1 dC3=-15 #1 16->16 maxday/limit A=0.18 C=0.19 unsafe=0 -> FAIL |
| R2 | pairs=8 W/L/T=3/5/0 dC1=+0 dC2=+0 dC3=-6 #1 4->3 maxday/limit A=0.19 C=0.26 unsafe=0 -> FAIL |
| F (N10) | không chạy (dừng sớm) |

- R1S: thắng nhiều hơn (17/13) nhưng **ΣΔC2 −1** và số trận về nhất **21 → 16**: trượt điều kiện 3.
- R1W (đối thủ yếu): **4 thắng / 6 thua**, ΔC3 −15: trượt điều kiện 2 (không gây hại).
- An toàn: cả hai nhánh 100% hợp lệ, ngày chậm nhất ≤ 0,26 × giây/ngày.

**Quyết định (người dùng):** giữ v5.2.1 làm bản cuối. v5.3-A chỉ còn là lựa chọn so sánh trên dashboard (`v53a`).
