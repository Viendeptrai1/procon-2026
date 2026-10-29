"""Luật mô phỏng đấu trường HEXUDON (theo đề Procon Việt Nam 2026).

Mọi điểm luật mà đề chưa nói hết đều là một cờ ở đây, để đổi một dòng
khi kiểm chứng bằng replay của server BTC.
"""

from __future__ import annotations
from dataclasses import dataclass

# Mã địa hình trong map.cells
PLAIN, ROAD, MOUNTAIN, POND = 0, 1, 2, 3
# Mã trạng thái đường
SMOOTH, CONGESTED, JAMMED = 0, 1, 2
# Loại xe
PATROL, REFUEL = 0, 1

# Thời gian rời ô (step), theo ô xuất phát
STEP_COST = {PLAIN: 2, MOUNTAIN: 3}
ROAD_STEP_COST = {SMOOTH: 1, CONGESTED: 2, JAMMED: 4}
# Xăng tiêu thụ khi rời ô (chỉ xe tuần tra)
FUEL_COST = {PLAIN: 1, ROAD: 2, MOUNTAIN: 2}

# Độ lệch 6 hướng [hàng chẵn, hàng lẻ] -> (dRow, dCol). Hàng chẵn lệch phải (even-r).
DELTA = (
    ((-1, 0), (-1, 1), (0, 1), (1, 1), (1, 0), (0, -1)),
    ((-1, -1), (-1, 0), (0, 1), (1, 0), (1, -1), (0, -1)),
)


@dataclass(frozen=True)
class RuleConfig:
    # "per_agent": 2 xe cùng ô đường trong 1 step tính 2 (theo đề: "tất cả các tác nhân").
    # "per_cell": mỗi đội mỗi ô mỗi step tính tối đa 1 (cách simulator cũ của repo).
    traffic_count: str = "per_agent"
    # "players": chia cho trường players của đề. "teams": chia cho số đội thật trong trận.
    traffic_divisor: str = "players"
    # Đếm cả xe tiếp nhiên liệu vào lưu lượng (đề: "tất cả các tác nhân").
    traffic_include_refuel: bool = True
    # Xe đứng sẵn ở điểm udon từ hôm trước lấy được ở step 1.
    collect_on_start_cell: bool = True

    def describe(self) -> str:
        return (
            f"traffic_count={self.traffic_count}, traffic_divisor={self.traffic_divisor}, "
            f"traffic_include_refuel={self.traffic_include_refuel}, "
            f"collect_on_start_cell={self.collect_on_start_cell}"
        )


DEFAULT_RULES = RuleConfig()


def traffic_status(load: float, busy: int, jammed: int) -> int:
    if load >= jammed:
        return JAMMED
    if load >= busy:
        return CONGESTED
    return SMOOTH
