# E068: tắt chiến thuật nhiều đội trên map kẹt đường và ngày ngắn (`jam_self`)

Ngày viết: 2026-12-09 khoảng 11:45, trước khi chạy cổng. Máy: Modal (người dùng đồng ý), cả hai nhánh trên cùng image.

## Bằng chứng trước cổng (chẩn đoán, không quyết định)

- **E062 P3:** kịch bản `lean` (fuel 1,0–1,3 × số bước ngày 1, mọi ngày ≤ 1,4(w+h), busy = 1, jam = 2; nằm trong khoảng luật) thua C2 ở 3/12 trận, ΔC2 −10. Kịch bản `jam` (busy 1 / jam 2 nhưng ngày và fuel bình thường) không thua C2 trận nào.
- **Chẩn đoán trên 12 map `lean` mới** (rep 4–9, V1_hard + V1_vhard, `lean_probe/`): `traffic_mode=self` so với champion được 8 thắng / 4 thua, ΔC2 +50, ΔC3 +67.

## Ứng viên

`CHAMPION` cộng `jam_self=1.5`. Engine chạy như `traffic_mode=self` (mô hình giao thông một đội của v5.0, bỏ phần dàn xe Voronoi và prior ngày 0 của v5.1) **chỉ khi** busy ≤ 1, jam ≤ 2 **và** số bước trung vị mỗi ngày ≤ 1,5 × (w + h). Các map khác giữ nguyên v5.2.1. Test: `test_jam_self_router_switches_only_jammed_short_boards`.

Theo luật sinh đề (busy 1–5, jam ≥ max(2, busy) … 10), điều kiện busy/jam chỉ đúng ở khoảng 2% map. Ước tính phần lợi khi thi là nhỏ nhưng tập trung: mỗi lần kích hoạt, ta có thể lấy lại vài type C2.

## Cổng (map mới, rep ≥ 101; mọi nhánh chạy trên Modal)

| Khối | Map | Đội | Cặp | Điều kiện |
|---|---|---|---|---|
| T (mục tiêu) | `lean`, rep 101–112, 4 profile V1 | N4, 3 × v5.0 | 48 | ΣΔC1 ≥ 0, **ΣΔC2 > 0**, thắng > thua với p ≤ 0,10 |
| B (biên: fuel bình thường) | `jam_short`, rep 101–108, 4 profile V1 | N4, 3 × v5.0 | 32 | ΣΔC1 ≥ 0, ΣΔC2 ≥ 0, thắng ≥ thua |
| W (đối thủ yếu) | `lean`, rep 201–208, V1_easy + V1_vhard | N4, weak | 16 | ΣΔC1 ≥ 0, ΣΔC2 ≥ 0, thắng ≥ thua |
| F (chung kết) | `lean`, rep 101–104, V3_med + V3_hard | N10, default | 8 | ΣΔC1 ≥ 0, ΣΔC2 ≥ 0 |

- **An toàn (mọi khối):** 100% hợp lệ, không fallback, ngày dài nhất ≤ 0,5 × giây/ngày.
- Map không thoả điều kiện (busy > 1, jam > 2, hoặc ngày dài) cho kết quả giống hệt v5.2.1 theo cấu trúc code, nên không cần đo.
- **Đạt mọi khối:** báo người dùng; `CHAMPION` chỉ đổi khi người dùng đồng ý.
- **Trượt:** giữ v5.2.1; không chỉnh ngưỡng 1,5 rồi đo lại trên cùng map.

## Lệnh

[run_modal.sh](run_modal.sh), rồi [gate.py](gate.py).
