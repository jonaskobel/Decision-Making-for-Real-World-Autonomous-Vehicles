

#extract ego position
"""
# @dataclass
ego:
- position
- speed
- direction
- trajactory_planed
- dimensions
"""

#extract all other objects
"""
@dataclass
object:
- position
- speed
- stationary True / False
- direction
- dimensions
- lane
- trajectory_planed
- class_confidence
- is_in_ego_path: None / True / False
"""

#ego_path
"""
@dataclass
ego_path:
- angel
- max_radius
"""

#lanes
"""
@dataclass
lanes:
- num_detected_lanes
- x_coordinates
- y_coordinates
"""
