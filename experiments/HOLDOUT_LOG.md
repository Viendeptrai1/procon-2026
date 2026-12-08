# Nhật ký mở holdout

Mỗi lần chạy `bench --set holdout` tự thêm một dòng. Không sửa hay xoá dòng nào.

| Thời điểm | Git | Solver | Tham số | Lý do |
|---|---|---|---|---|
| 2026-10-30T19:35:40 | a7f4ecb+dirty | wait | {} | E000: hiệu chuẩn baseline, lần mở đầu tiên |
| 2026-10-30T19:35:41 | a7f4ecb+dirty | greedy | {} | E000: hiệu chuẩn baseline, lần mở đầu tiên |
| 2026-10-30T20:12:53 | 01873ed | wait | {} | E000: chạy lại trên commit sạch 01873ed (không có lựa chọn nào dựa trên lần mở này) |
| 2026-10-30T20:12:55 | 01873ed | greedy | {} | E000: chạy lại trên commit sạch 01873ed (không có lựa chọn nào dựa trên lần mở này) |
| 2026-10-31T10:49:09 | 18b996b | wait | {} | E000: mốc ban đầu trên holdout v2 (lần mở đầu tiên của bộ này) |
| 2026-10-31T10:49:10 | 18b996b | greedy | {} | E000: mốc ban đầu trên holdout v2 (lần mở đầu tiên của bộ này) |
| 2026-10-31T10:56:04 | 47e10e7 | wait | {} | E000: mốc ban đầu trên holdout v3 (lần mở đầu tiên của bộ này) |
| 2026-10-31T10:56:06 | 47e10e7 | greedy | {} | E000: mốc ban đầu trên holdout v3 (lần mở đầu tiên của bộ này) |
| 2026-10-31T11:40:25 | 88da50d | greedy | {} | E001: thăng hạng |
| 2026-10-31T11:40:28 | 88da50d | greedy_need | {"refuel_policy": "need"} | E001: thăng hạng |
| 2026-10-31T12:14:05 | 89eb046 | greedy_need | {"refuel_policy": "need"} | E003c: thăng hạng |
| 2026-10-31T12:14:14 | 89eb046 | greedy_sf | {"refuel_policy": "need", "path_metric": "steps_fuel"} | E003c: thăng hạng |
| 2026-10-31T12:24:07 | c3c51ae | greedy_sf | {"refuel_policy": "need", "path_metric": "steps_fuel"} | E003b: thăng hạng |
| 2026-10-31T12:24:31 | c3c51ae | planner | {} | E003b: thăng hạng |
| 2026-10-31 | — | — | — | **Holdout được sinh lại (seed 2001, fingerprint 9c15f0df70839fee). Các dòng phía trên thuộc holdout cũ.** |
| 2026-10-31T12:58:32 | 9cd912b | planner | {} | E003d: thăng hạng |
| 2026-10-31T13:00:43 | 9cd912b | planner_rr200 | {"iterations": 200} | E003d: thăng hạng |
| 2026-10-31T23:46:01 | dd8b81a | planner_rr200_depot | {"iterations": 200, "depot": true} | E005b: thăng hạng |
| 2026-10-31 | — | — | — | **Holdout được sinh lại (seed 3001, fingerprint 6678592f2861d629), vì E005b trượt trên holdout cũ và bản sửa E005c cần đề chưa ai thấy. Các dòng phía trên thuộc holdout cũ.** |
| 2026-11-01T03:03:40 | 7081c05 | planner_rr200 | {"iterations": 200} | E005c: thăng hạng (champion, holdout mới) |
| 2026-11-01T03:08:06 | 7081c05 | planner_rr200_depot_guard | {"iterations": 200, "depot": true, "guard": true, "rescue": true} | E005c: thăng hạng |
| 2026-11-01T15:03:24 | abda27e | planner_rr200_depot_guard_lam | {"iterations": 200, "depot": true, "rescue": true, "guard": true, "depot_lam": true} | E011: thăng hạng |
| 2026-11-01 | — | — | — | **Holdout được sinh lại (seed 4001, 6 đề mỗi khoảng nhiên liệu tầng B, fingerprint f41c1a5b3716d4c2), vì cổng theo tầng với 3 đề quá nhiễu (E011). Các dòng phía trên thuộc holdout cũ.** |
| 2026-11-01T20:48:39 | f1ea565 | planner_rr200_depot_guard | {"iterations": 200, "depot": true, "rescue": true, "guard": true} | E011b: thăng hạng (champion E005c, holdout seed 4001) |
| 2026-11-01T20:55:08 | f1ea565 | planner_rr200_depot_guard_lam | {"iterations": 200, "depot": true, "rescue": true, "guard": true, "depot_lam": true} | E011b: thăng hạng (E011, lần thử thứ hai) |
| 2026-11-02T10:08:02 | cec35b1 | planner_rr200_depot_guard_lam_beam | {"iterations": 200, "depot": true, "rescue": true, "guard": true, "depot_lam": true, "beam": 200} | E013: thăng hạng |
| 2026-11-02T20:56:46 | b0cccab | planner_e015c_roll3_admit | {"iterations": 200, "depot": true, "rescue": true, "guard": true, "depot_lam": true, "beam": 200, "starts": "0:0,0.5:0,0:1", "rollout": 40, "admit": 1.25} | E015c: thăng hạng (holdout seed 4001) |
| 2026-11-03T14:53:28 | 43bafeb | planner_e018_complete_mobile | {"iterations": 200, "depot": true, "rescue": true, "guard": true, "depot_lam": true, "beam": 200, "starts": "0:0,0.5:0,0:1", "rollout": 40, "admit": 1.25, "complete": 8, "mobile": true, "mobile_gate": 1.3} | E018: thăng hạng |
| 2026-11-03T14:53:28 | 43bafeb | planner_e015c_roll3_admit | {"iterations": 200, "depot": true, "rescue": true, "guard": true, "depot_lam": true, "beam": 200, "starts": "0:0,0.5:0,0:1", "rollout": 40, "admit": 1.25} | E018: champion trên holdout 5001 |
| 2026-11-03T15:12:52 | 0cf7297 | planner_e015c_roll3_admit | {"iterations": 200, "depot": true, "rescue": true, "guard": true, "depot_lam": true, "beam": 200, "rollout": 40, "admit": 1.25, "starts": "0:0,0.5:0,0:1"} | [LOWHO] E019: champion trên lowho 5501 |
| 2026-11-03T15:12:56 | 0cf7297 | planner_e019_mstart | {"iterations": 200, "depot": true, "rescue": true, "guard": true, "depot_lam": true, "beam": 200, "rollout": 40, "admit": 1.25, "starts": "0:0,0.5:0,0:1,0:0m", "mobile_gate": 1.3, "complete": 8} | [LOWHO] E019: thăng hạng |
| 2026-11-03T15:16:59 | 0cf7297 | planner_e019_mstart | {"iterations": 200, "depot": true, "rescue": true, "guard": true, "depot_lam": true, "beam": 200, "rollout": 40, "admit": 1.25, "starts": "0:0,0.5:0,0:1,0:0m", "mobile_gate": 1.3, "complete": 8} | E019: thăng hạng (lần mở thứ hai của 5001) |
| 2026-11-20T18:19:48 | d2dea66 | cpp_v31 | {} | E037: xác nhận thăng hạng cpp_planner v3.1 |
| 2026-11-20T18:23:12 | d2dea66 | cpp_v31 | {} | [LOWHO] E037: xác nhận thăng hạng cpp_planner v3.1 |
| 2026-11-27T00:38:35 | 338219c | cpp_v44 | {} | E038: xác nhận thăng hạng cpp_planner v4.4 |
| 2026-11-27T00:43:08 | 338219c | cpp_v44 | {} | E038: xác nhận thăng hạng cpp_v4.4 (spread_mode + detour_polish + auto multi_team) |
| 2026-11-27T00:45:01 | 338219c | cpp_v44 | {} | [LOWHO] E038: xác nhận thăng hạng cpp_planner v4.4 |
| 2026-11-27T00:49:13 | 338219c | cpp_v44 | {} | [LOWHO] E038: xác nhận thăng hạng cpp_v4.4 trên lowho |
| 2026-11-27T06:31:29 | 848ac70 | cpp_v44_rollout | {"pick_mode": "rollout", "kind_time": 8.0} | E039: xác nhận pick_mode=rollout_v3 vs central trên holdout |
| 2026-11-27T06:34:16 | 848ac70 | cpp_v44_rollout | {"pick_mode": "rollout", "kind_time": 8.0} | [LOWHO] [LOWHO] E039: xác nhận pick_mode=rollout_v3 vs central trên lowho |
| 2026-12-01T04:19:22 | c1d2278 | cpp_v50 | {} | E040: xác nhận cpp_v5 (khử tắc đường nội ngày + tiếp xăng nhận biết tải đường) trên holdout |
| 2026-12-01T04:22:30 | c1d2278 | cpp_v50 | {} | [LOWHO] E040: xác nhận cpp_v5 trên lowho |
| 2026-12-03T20:16:21 | 9e79244 | greedy_sf | {"refuel_policy": "need", "path_metric": "steps_fuel"} | [FINAL] E045: kiem chung cuoi truoc ngay thi (SAFE baseline) |
| 2026-12-03T20:17:59 | 9e79244 | planner_e019_mstart | {"iterations": 200, "depot": true, "rescue": true, "guard": true, "depot_lam": true, "beam": 200, "starts": "0:0,0.5:0,0:1,0:0m", "rollout": 40, "admit": 1.25, "mobile_gate": 1.3, "complete": 8} | [FINAL] E045: kiem chung cuoi truoc ngay thi (champion Python E019) |
| 2026-12-03T20:20:15 | 9e79244 | cpp_v50 | {} | [FINAL] E045: kiem chung cuoi truoc ngay thi (champion cpp_planner v5.0) |
| 2026-12-04T10:05:01 | d542eb5 | cpp_v50 | {"lib_path": "/opt/hex_engine/libhex_engine_v50.so", "seed": 0} | [OOD_SEALED:SOLO] E046b blind verification vs v50 on ood_sealed SOLO |
| 2026-12-04T10:05:38 | d542eb5 | cpp_e046b | {"seed": 0} | [OOD_SEALED:N2] E046b blind verification vs v50 on ood_sealed N2 1v1 |
| 2026-12-04T10:06:16 | d542eb5 | cpp_e046b | {"seed": 0} | [OOD_SEALED:SOLO] E046b blind verification vs v50 on ood_sealed SOLO |
| 2026-12-04T10:07:05 | d542eb5 | cpp_e046b | {"seed": 0} | [OOD_SEALED:N4] E046b blind verification vs v50 on ood_sealed N4 |
| 2026-12-04T10:07:20 | d542eb5 | cpp_v50 | {"lib_path": "/opt/hex_engine/libhex_engine_v50.so", "seed": 0} | [OOD_SEALED:N4] E046b blind verification vs v50 on ood_sealed N4 |
| 2026-12-04T10:08:43 | d542eb5 | cpp_v50 | {"lib_path": "/opt/hex_engine/libhex_engine_v50.so", "seed": 0} | [TIGHT_HO:SOLO] E046b promotion check vs v50 on tight_ho SOLO |
| 2026-12-04T10:08:59 | d542eb5 | cpp_v50 | {"lib_path": "/opt/hex_engine/libhex_engine_v50.so", "seed": 0} | [HOLDOUT:SOLO] E046b promotion check vs v50 on holdout SOLO |
| 2026-12-04T10:09:33 | d542eb5 | cpp_e046b | {"seed": 0} | [TIGHT_HO:SOLO] E046b promotion check vs v50 on tight_ho SOLO |
| 2026-12-04T10:10:15 | d542eb5 | cpp_e046b | {"seed": 0} | [HOLDOUT:SOLO] E046b promotion check vs v50 on holdout SOLO |
| 2026-12-07T10:18:47 | 36bedd6+dirty | e048g | {"seed": 0} | [HOLDOUT:SOLO] E048g blind verification on holdout (72 maps) |
| 2026-12-07T10:19:33 | 36bedd6+dirty | e048g | {"seed": 0} | [TIGHT_HO:SOLO] E048g blind verification on tight_ho (20 maps) |
| 2026-12-07T10:20:36 | 36bedd6+dirty | e048g | {"seed": 0} | [OOD_SEALED:SOLO] E048g blind verification on ood_sealed SOLO (40 maps) |
| 2026-12-07T18:59:42 | e3ede4e | v52_m2 | {"threads": 4, "adaptive_depth": true, "val_mode": 4, "val_alpha": 1.5, "val_root": 0.15, "seed": 0} | [OOD_SEALED:N4] E051 v5.2 full 40-match sealed blind N4 verification on Apple M2 |
| 2026-12-07T20:05:20 | e3ede4e+dirty | e052_m2_8t | {"threads": 8, "adaptive_depth": true, "val_mode": 4, "val_alpha": 1.5, "val_root": 0.15, "seed": 0} | [OOD_SEALED:N4] E052 3-seed Better Judge sealed blind N4 verification on M2 (8t symmetric) |
| 2026-12-08T05:29:27 | e224e41+dirty | ctrl_m2 | {"threads": 8, "val_mode": 4, "val_alpha": 1.5, "val_root": 0.15, "seed": 0} | [TIGHT_HO:SOLO] Same-machine Apple M2 control baseline (e224e41) for E055-E057 blind gate |
| 2026-12-08T05:35:25 | e224e41+dirty | v53_cand | {"threads": 8, "val_mode": 4, "val_alpha": 1.5, "val_root": 0.15, "meet_v2": true, "sel_v2": 3, "last_day_turbo": true, "seed": 0} | [TIGHT_HO:SOLO] v53_cand (meet_v2 multi-team gated + sel_v2=3 + last_day_turbo) sealed blind SOLO verification |
| 2026-12-08T06:12:39 | e224e41+dirty | ctrl_m2 | {"threads": 8, "val_mode": 4, "val_alpha": 1.5, "val_root": 0.15, "seed": 0} | [OOD_SEALED:N4] Same-machine Apple M2 control baseline (e224e41) on ood_sealed N4 for E055-E057 blind gate |
| 2026-12-08T06:50:30 | e224e41+dirty | v53_cand | {"threads": 8, "val_mode": 4, "val_alpha": 1.5, "val_root": 0.15, "meet_v2": true, "sel_v2": 3, "last_day_turbo": true, "seed": 0} | [OOD_SEALED:N4] v53_cand (meet_v2 multi-team gated + sel_v2=3 + last_day_turbo) sealed blind ood_sealed N4 verification |
| 2026-12-08T07:10:36 | e224e41+dirty | v53_clean | {"threads": 8, "val_mode": 4, "val_alpha": 1.5, "val_root": 0.15, "meet_v2": true, "last_day_turbo": true, "kind_scale_6p": true, "seed": 0} | [TIGHT_HO:SOLO] v5.3-clean (last_day_turbo + m_cnt>=5 meet_v2 + 7-agent kind_scale_6p) sealed blind SOLO tight_ho gate |
| 2026-12-08T07:50:33 | e224e41+dirty | v53_clean | {"threads": 8, "val_mode": 4, "val_alpha": 1.5, "val_root": 0.15, "meet_v2": true, "last_day_turbo": true, "kind_scale_6p": true, "seed": 0} | [OOD_SEALED:N4] v5.3-clean (last_day_turbo + m_cnt>=5 meet_v2 + 7-agent kind_scale_6p) sealed blind ood_sealed N4 gate |
| 2026-12-08T15:37:42 | 6344eec+dirty | e059 | {"threads": 8, "val_mode": 4, "val_alpha": 1.5, "val_root": 0.15, "last_day_turbo": true, "seed": 0} | [TIGHT_HO:SOLO] E059 monotonic Final-Day Global Cross-Start Pool Packing verification on blind tight_ho |
