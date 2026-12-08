## (a) Per configuration

| config | profile | n | valid | #1 | top 2 | top 5 | avg rank | decided_by | max_day_sec | fallback |
|---|---|---|---|---|---|---|---|---|---|---|
| v521 | V3_hard | 12 | 12/12 | 5 | 8 | 12 | 2.08 | {'C3': 12} | 6.80 | 0 |
| v521 | V3_med | 12 | 12/12 | 3 | 8 | 12 | 2.17 | {'C3': 10, 'tie': 2} | 1.87 | 0 |
| v521 | all | 24 | 24/24 | 8 | 16 | 24 | 2.12 | {'C3': 22, 'tie': 2} | 6.80 | 0 |
| v521_deep | V3_hard | 12 | 12/12 | 9 | 12 | 12 | 1.25 | {'C3': 8, 'tie': 4} | 9.78 | 0 |
| v521_deep | V3_med | 12 | 12/12 | 3 | 8 | 12 | 2.33 | {'tie': 2, 'C3': 10} | 3.27 | 0 |
| v521_deep | all | 24 | 24/24 | 12 | 20 | 24 | 1.79 | {'C3': 18, 'tie': 6} | 9.78 | 0 |
| v521_sab | V3_hard | 12 | 12/12 | 5 | 8 | 12 | 2.08 | {'C3': 12} | 5.44 | 0 |
| v521_sab | V3_med | 12 | 12/12 | 3 | 8 | 12 | 2.17 | {'C3': 10, 'tie': 2} | 2.59 | 0 |
| v521_sab | all | 24 | 24/24 | 8 | 16 | 24 | 2.12 | {'C3': 22, 'tie': 2} | 5.44 | 0 |

## (b) Paired against v521 (same maps)

| config | profile | n | rank better / worse | (C1,C2,C3) W / L | ΔC2 | ΔC3 | ΔC3 per map |
|---|---|---|---|---|---|---|---|
| v521_deep | V3_hard | 12 | 7 / 2 | 6 / 3 | +0 | +29 | -2 +7 +2 -2 +3 +9 +0 +7 +0 +0 -1 +6 |
| v521_deep | V3_med | 12 | 4 / 4 | 4 / 5 | +0 | -9 | +2 -4 +0 +0 -2 +0 +2 -3 -2 +1 -4 +1 |
| v521_sab | V3_hard | 12 | 0 / 0 | 0 / 0 | +0 | +0 | +0 +0 +0 +0 +0 +0 +0 +0 +0 +0 +0 +0 |
| v521_sab | V3_med | 12 | 0 / 0 | 0 / 0 | +0 | +0 | +0 +0 +0 +0 +0 +0 +0 +0 +0 +0 +0 +0 |

## (c)

### v521: V3_hard, C2 ceiling and where we lose to the best rival

| map | ceiling C2 | ours C1/C2/C3 | best rival | rank | gap C3 | days we lose servings to best rival (Δ) |
|---|---|---|---|---|---|---|
| FA_V3_hard_01 | 208 | 26/208/829 | cpp_planner:13 26/208/825 | #1 | +4 | - |
| FA_V3_hard_02 | 208 | 26/208/886 | cpp_planner:11 26/208/887 | #3 | -1 | d2 -1, d7 -1, d8 -1 |
| FA_V3_hard_03 | 208 | 26/208/770 | cpp_planner:12 26/208/774 | #4 | -4 | d1 -2, d7 -2, d8 -1 |
| FA_V3_hard_04 | 208 | 26/208/915 | cpp_planner:14 26/208/913 | #1 | +2 | d8 -2 |
| FA_V3_hard_05 | 208 | 26/208/944 | cpp_planner:13 26/208/943 | #1 | +1 | d5 -2 |
| FA_V3_hard_06 | 208 | 26/208/983 | cpp_planner:12 26/208/986 | #4 | -3 | d2 -2, d4 -1, d5 -1, d8 -1 |
| FA_V3_hard_07 | 208 | 26/208/773 | cpp_planner:14 26/208/775 | #2 | -2 | d4 -3, d7 -1 |
| FA_V3_hard_08 | 208 | 26/208/777 | cpp_planner:11 26/208/779 | #2 | -2 | d1 -1, d4 -1, d5 -1 |
| FA_V3_hard_09 | 208 | 26/208/931 | cpp_planner:12 26/208/927 | #1 | +4 | d3 -1, d6 -1 |
| FA_V3_hard_10 | 208 | 26/208/1055 | cpp_planner:14 26/208/1052 | #1 | +3 | d4 -1 |
| FA_V3_hard_11 | 208 | 26/208/868 | cpp_planner:14 26/208/870 | #3 | -2 | d4 -1, d7 -2 |
| FA_V3_hard_12 | 208 | 26/208/849 | cpp_planner:14 26/208/851 | #2 | -2 | d2 -1, d4 -1, d5 -1, d6 -1 |

### v521_deep: V3_hard, C2 ceiling and where we lose to the best rival

| map | ceiling C2 | ours C1/C2/C3 | best rival | rank | gap C3 | days we lose servings to best rival (Δ) |
|---|---|---|---|---|---|---|
| FA_V3_hard_01 | 208 | 26/208/827 | cpp_planner:12 26/208/828 | #2 | -1 | d4 -1, d5 -1, d7 -1 |
| FA_V3_hard_02 | 208 | 26/208/893 | cpp_planner:11 26/208/892 | #1 | +1 | d2 -1, d4 -1 |
| FA_V3_hard_03 | 208 | 26/208/772 | cpp_planner:11 26/208/774 | #2 | -2 | d4 -1, d6 -2, d7 -2 |
| FA_V3_hard_04 | 208 | 26/208/913 | cpp_planner:12 26/208/913 | #1 | +0 | d2 -2, d5 -1 |
| FA_V3_hard_05 | 208 | 26/208/947 | cpp_planner:11 26/208/947 | #1 | +0 | d4 -2, d5 -1 |
| FA_V3_hard_06 | 208 | 26/208/992 | cpp_planner:14 26/208/991 | #1 | +1 | d2 -1, d5 -1 |
| FA_V3_hard_07 | 208 | 26/208/773 | cpp_planner:12 26/208/773 | #1 | +0 | d1 -1, d5 -1, d6 -1 |
| FA_V3_hard_08 | 208 | 26/208/784 | cpp_planner:12 26/208/782 | #1 | +2 | d5 -2 |
| FA_V3_hard_09 | 208 | 26/208/931 | cpp_planner:11 26/208/927 | #1 | +4 | d8 -1 |
| FA_V3_hard_10 | 208 | 26/208/1055 | cpp_planner:12 26/208/1056 | #2 | -1 | d1 -1, d3 -1, d5 -2 |
| FA_V3_hard_11 | 208 | 26/208/867 | cpp_planner:12 26/208/867 | #1 | +0 | d2 -1, d7 -3 |
| FA_V3_hard_12 | 208 | 26/208/855 | cpp_planner:13 26/208/854 | #1 | +1 | d4 -1, d6 -1, d7 -1 |

### v521 against each rival seat (C1, C2, C3 lexicographic), all 24 maps

| rival | W / L / T | ΔC3 total |
|---|---|---|
| 1:cpp_planner:11 | 13 / 4 / 7 | +34 |
| 2:cpp_planner:12 | 14 / 8 / 2 | +23 |
| 3:cpp_planner:13 | 13 / 9 / 2 | +32 |
| 4:cpp_planner:14 | 12 / 6 / 6 | +27 |
| 5:planner | 24 / 0 / 0 | +550 |
| 6:planner | 24 / 0 / 0 | +550 |
| 7:greedy | 24 / 0 / 0 | +6492 |
| 8:greedy | 24 / 0 / 0 | +6492 |
| 9:greedy | 24 / 0 / 0 | +6492 |
