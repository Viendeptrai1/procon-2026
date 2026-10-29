Thư mục kết quả đấu trường HEXUDON
==================================

summary.txt   Bảng xếp hạng. "Vị trí TB" = (hạng - 1) / (số đội - 1), 0% = luôn nhất.
flags.txt     Hạn chế tự phát hiện của từng chiến lược. Đọc file này trước.

team_days.csv (mỗi dòng: 1 đội, 1 ngày, 1 trận)
  types / types_max        số loại lấy hôm nay / tổng số loại trên bản đồ
  new_types                loại lần đầu lấy trong trận
  types_so_far             số loại đã có tính tới hết hôm nay
  missed_reachable         số loại hôm nay KHÔNG lấy dù có xe tuần tra tới kịp (từ vị trí đầu ngày)
  missed_new_reachable     trong đó, số loại còn chưa có trong trận (bỏ lỡ nặng nhất)
  missed_brands            mã các loại bỏ lỡ
  servings / serving_cap   số phần / mức trần (tổng min(kho, số xe tuần tra) qua mọi điểm)
  refuels                  số lần xe tuần tra được đổ xăng
  patrols_out_of_fuel      số xe tuần tra cuối ngày không đủ xăng để đi tiếp 1 ô
  patrol_fuel_min/avg      xăng cuối ngày của xe tuần tra
  pct_move                 % step của xe tuần tra dùng để di chuyển
  pct_jam                  % step mất thêm vì đường đông/tắc (so với lúc thông thoáng)
  pct_mid_wait             % step đứng chờ giữa ngày (thường là chờ xe tiếp nhiên liệu)
  pct_tail_idle            % step đứng yên từ lần tới nơi cuối cùng tới hết ngày
  refueler_pct_idle        % step xe tiếp nhiên liệu không di chuyển

agent_days.csv (mỗi dòng: 1 xe, 1 ngày)
  move_steps, jam_extra_steps, mid_wait_steps, tail_idle_steps   chia step trong ngày
  tail_reason              het_xang = đứng cuối ngày vì hết xăng; ranh = còn xăng nhưng không đi
  spot_arrivals / wasted_spot_arrivals   số lần tới điểm udon / số lần tới mà không lấy được

anneal.csv (mỗi dòng: 1 ngày của 1 đội luyện kim)
  iters                    số phương án đã thử
  best_at_s / best_at_frac thời điểm tìm ra phương án tốt nhất (giây / tỉ lệ thời gian)
                           gần 1 = vẫn đang tốt lên lúc hết giờ -> cho thêm thời gian có lợi
  gain_servings / gain_types / gain_new_types
                           số phần / số loại hôm nay / số loại mới của trận tăng thêm so với tham lam
  <phép>_tried/accepted/improved_best   thống kê từng phép biến đổi

traffic.csv   số ô đường thông thoáng / đông / tắc mỗi ngày của mỗi trận.
teams/        hồ sơ từng chiến lược.
matches/      dữ liệu đầy đủ từng trận (JSON).
