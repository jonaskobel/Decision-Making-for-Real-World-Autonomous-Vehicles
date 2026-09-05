from __future__ import annotations

from dataclasses import dataclass, field
from math import hypot, inf, isfinite, sqrt
from typing import Any


@dataclass(slots=True)
class RunningStats:
    count: int = 0
    mean: float = 0.0
    m2: float = 0.0
    minimum: float = field(default=inf)
    maximum: float = field(default=-inf)

    def add(self, value: float) -> None:
        if not isfinite(value):
            return

        self.count += 1

        delta = value - self.mean
        self.mean += delta / self.count
        delta2 = value - self.mean
        self.m2 += delta * delta2

        self.minimum = min(self.minimum, value)
        self.maximum = max(self.maximum, value)

    def result(self, name: str) -> dict[str, float | int | None]:
        if self.count == 0:
            return {
                f"mean_{name}": None,
                f"std_{name}": None,
                f"min_{name}": None,
                f"max_{name}": None,
            }

        std = (
            sqrt(self.m2 / (self.count - 1))
            if self.count > 1
            else 0.0
        )

        return {
            f"mean_{name}": self.mean,
            f"std_{name}": std,
            f"min_{name}": self.minimum,
            f"max_{name}": self.maximum,
        }

class Ego:
    def __init__(
        self,
        standstill_threshold_mps: float = 0.1,
        maximum_time_gap_s: float = 1.0,
    ) -> None:
        self._standstill_threshold_mps = (
            standstill_threshold_mps
        )
        self._maximum_time_gap_s = maximum_time_gap_s

        # Bewegungszustand
        self._longitudinal_velocity = RunningStats()
        self._lateral_velocity = RunningStats()
        self._speed = RunningStats()
        self._heading_rate = RunningStats()
        self._absolute_heading_rate = RunningStats()

        # Numerisch abgeleitete Dynamik
        self._derived_acceleration = RunningStats()
        self._absolute_derived_acceleration = RunningStats()
        self._derived_jerk = RunningStats()
        self._absolute_derived_jerk = RunningStats()

        # Lokalisierungsunsicherheit
        self._horizontal_position_std = RunningStats()
        self._yaw_std = RunningStats()

        # Twist-Unsicherheit
        self._longitudinal_velocity_std = RunningStats()
        self._heading_rate_std = RunningStats()

        # Konsistenz zwischen Position und Twist
        self._position_velocity_residual = RunningStats()

        self._sample_count = 0

        self._first_timestamp_ns: int | None = None
        self._last_timestamp_ns: int | None = None
        self._previous_timestamp_ns: int | None = None

        self._first_position: tuple[float, float] | None = None
        self._last_position: tuple[float, float] | None = None
        self._previous_position: tuple[float, float] | None = None

        self._previous_longitudinal_velocity: float | None = None
        self._previous_acceleration: float | None = None

        self._observed_duration_s = 0.0
        self._total_standstill_s = 0.0
        self._current_standstill_s = 0.0
        self._maximum_standstill_s = 0.0
        self._reverse_duration_s = 0.0

        self._distance_travelled_m = 0.0

        self._invalid_timestamp_count = 0
        self._time_gap_count = 0
        self._pose_covariance_count = 0
        self._nonzero_pose_covariance_count = 0

    @staticmethod
    def _timestamp_ns(message: Any) -> int:
        stamp = message.header.stamp

        return (
            int(stamp.sec) * 1_000_000_000
            + int(stamp.nanosec)
        )

    def process(self, message: Any) -> None:
        timestamp_ns = self._timestamp_ns(message)

        twist = message.twist.twist
        pose = message.pose.pose

        longitudinal_velocity = float(twist.linear.x)
        lateral_velocity = float(twist.linear.y)
        heading_rate = float(twist.angular.z)

        speed = hypot(
            longitudinal_velocity,
            lateral_velocity,
        )

        position = (
            float(pose.position.x),
            float(pose.position.y),
        )

        self._sample_count += 1

        self._longitudinal_velocity.add(
            longitudinal_velocity
        )
        self._lateral_velocity.add(
            lateral_velocity
        )
        self._speed.add(speed)
        self._heading_rate.add(heading_rate)
        self._absolute_heading_rate.add(
            abs(heading_rate)
        )

        if self._first_timestamp_ns is None:
            self._first_timestamp_ns = timestamp_ns

        self._last_timestamp_ns = timestamp_ns

        if self._first_position is None:
            self._first_position = position

        self._last_position = position

        self._process_pose_covariance(message)
        self._process_twist_covariance(message)

        self._process_temporal_features(
            timestamp_ns=timestamp_ns,
            position=position,
            longitudinal_velocity=longitudinal_velocity,
            speed=speed,
        )

        self._previous_timestamp_ns = timestamp_ns
        self._previous_position = position
        self._previous_longitudinal_velocity = (
            longitudinal_velocity
        )

    def _process_temporal_features(
        self,
        timestamp_ns: int,
        position: tuple[float, float],
        longitudinal_velocity: float,
        speed: float,
    ) -> None:
        if self._previous_timestamp_ns is None:
            return

        dt_s = (
            timestamp_ns - self._previous_timestamp_ns
        ) / 1e9

        if dt_s <= 0.0:
            self._invalid_timestamp_count += 1
            self._previous_acceleration = None
            self._current_standstill_s = 0.0
            return

        if dt_s > self._maximum_time_gap_s:
            self._time_gap_count += 1
            self._previous_acceleration = None
            self._current_standstill_s = 0.0
            return

        self._observed_duration_s += dt_s

        self._update_standstill(
            speed=speed,
            dt_s=dt_s,
        )

        if longitudinal_velocity < (
            -self._standstill_threshold_mps
        ):
            self._reverse_duration_s += dt_s

        self._update_position_features(
            position=position,
            speed=speed,
            dt_s=dt_s,
        )

        self._update_derived_dynamics(
            longitudinal_velocity=longitudinal_velocity,
            dt_s=dt_s,
        )

    def _update_standstill(
        self,
        speed: float,
        dt_s: float,
    ) -> None:
        if speed <= self._standstill_threshold_mps:
            self._total_standstill_s += dt_s
            self._current_standstill_s += dt_s

            self._maximum_standstill_s = max(
                self._maximum_standstill_s,
                self._current_standstill_s,
            )
        else:
            self._current_standstill_s = 0.0

    def _update_position_features(
        self,
        position: tuple[float, float],
        speed: float,
        dt_s: float,
    ) -> None:
        if self._previous_position is None:
            return

        dx = position[0] - self._previous_position[0]
        dy = position[1] - self._previous_position[1]

        position_delta_m = hypot(dx, dy)
        self._distance_travelled_m += position_delta_m

        position_based_speed = position_delta_m / dt_s

        self._position_velocity_residual.add(
            abs(position_based_speed - speed)
        )

    def _update_derived_dynamics(
        self,
        longitudinal_velocity: float,
        dt_s: float,
    ) -> None:
        if self._previous_longitudinal_velocity is None:
            return

        acceleration = (
            longitudinal_velocity
            - self._previous_longitudinal_velocity
        ) / dt_s

        self._derived_acceleration.add(acceleration)
        self._absolute_derived_acceleration.add(
            abs(acceleration)
        )

        if self._previous_acceleration is not None:
            jerk = (
                acceleration
                - self._previous_acceleration
            ) / dt_s

            self._derived_jerk.add(jerk)
            self._absolute_derived_jerk.add(abs(jerk))

        self._previous_acceleration = acceleration

    def _process_pose_covariance(
        self,
        message: Any,
    ) -> None:
        covariance = message.pose.covariance

        if len(covariance) < 36:
            return

        variance_x = float(covariance[0])
        covariance_xy = float(covariance[1])
        variance_y = float(covariance[7])
        variance_yaw = float(covariance[35])

        values = (
            variance_x,
            covariance_xy,
            variance_y,
            variance_yaw,
        )

        if not all(isfinite(value) for value in values):
            return

        if variance_x < 0.0 or variance_y < 0.0:
            return

        self._pose_covariance_count += 1

        if any(abs(value) > 0.0 for value in values):
            self._nonzero_pose_covariance_count += 1

        # Größte Eigenwertachse der horizontalen
        # 2x2-Positionskovarianz.
        discriminant = sqrt(
            max(
                0.0,
                (variance_x - variance_y) ** 2
                + 4.0 * covariance_xy**2,
            )
        )

        largest_eigenvalue = 0.5 * (
            variance_x
            + variance_y
            + discriminant
        )

        horizontal_position_std = sqrt(
            max(0.0, largest_eigenvalue)
        )

        self._horizontal_position_std.add(
            horizontal_position_std
        )

        if variance_yaw >= 0.0:
            self._yaw_std.add(
                sqrt(variance_yaw)
            )

    def _process_twist_covariance(
        self,
        message: Any,
    ) -> None:
        covariance = message.twist.covariance

        if len(covariance) < 36:
            return

        longitudinal_variance = float(covariance[0])
        heading_rate_variance = float(covariance[35])

        if (
            isfinite(longitudinal_variance)
            and longitudinal_variance >= 0.0
        ):
            self._longitudinal_velocity_std.add(
                sqrt(longitudinal_variance)
            )

        if (
            isfinite(heading_rate_variance)
            and heading_rate_variance >= 0.0
        ):
            self._heading_rate_std.add(
                sqrt(heading_rate_variance)
            )

    def finalize(self) -> dict[str, float | int | None]:
        result: dict[str, float | int | None] = {
            "sample_count": self._sample_count,
            "start_time_ns": self._first_timestamp_ns,
            "end_time_ns": self._last_timestamp_ns,
            "observed_duration_s":
                self._observed_duration_s,
            "total_standstill_s":
                self._total_standstill_s,
            "maximum_continuous_standstill_s":
                self._maximum_standstill_s,
            "reverse_duration_s":
                self._reverse_duration_s,
            "distance_travelled_m":
                self._distance_travelled_m,
            "invalid_timestamp_count":
                self._invalid_timestamp_count,
            "time_gap_count":
                self._time_gap_count,
        }

        result["standstill_ratio"] = (
            self._total_standstill_s
            / self._observed_duration_s
            if self._observed_duration_s > 0.0
            else None
        )

        result["reverse_ratio"] = (
            self._reverse_duration_s
            / self._observed_duration_s
            if self._observed_duration_s > 0.0
            else None
        )

        result["net_displacement_m"] = (
            hypot(
                self._last_position[0]
                - self._first_position[0],
                self._last_position[1]
                - self._first_position[1],
            )
            if (
                self._first_position is not None
                and self._last_position is not None
            )
            else None
        )

        result["pose_covariance_nonzero_ratio"] = (
            self._nonzero_pose_covariance_count
            / self._pose_covariance_count
            if self._pose_covariance_count > 0
            else None
        )

        result.update(
            self._longitudinal_velocity.result(
                "longitudinal_velocity_mps"
            )
        )
        result.update(
            self._lateral_velocity.result(
                "lateral_velocity_mps"
            )
        )
        result.update(
            self._speed.result("speed_mps")
        )
        result.update(
            self._heading_rate.result(
                "heading_rate_radps"
            )
        )
        result.update(
            self._absolute_heading_rate.result(
                "absolute_heading_rate_radps"
            )
        )
        result.update(
            self._derived_acceleration.result(
                "derived_longitudinal_acceleration_mps2"
            )
        )
        result.update(
            self._absolute_derived_acceleration.result(
                "absolute_derived_acceleration_mps2"
            )
        )
        result.update(
            self._derived_jerk.result(
                "derived_longitudinal_jerk_mps3"
            )
        )
        result.update(
            self._absolute_derived_jerk.result(
                "absolute_derived_jerk_mps3"
            )
        )
        result.update(
            self._horizontal_position_std.result(
                "horizontal_position_std_m"
            )
        )
        result.update(
            self._yaw_std.result("yaw_std_rad")
        )
        result.update(
            self._longitudinal_velocity_std.result(
                "longitudinal_velocity_std_mps"
            )
        )
        result.update(
            self._heading_rate_std.result(
                "heading_rate_std_radps"
            )
        )
        result.update(
            self._position_velocity_residual.result(
                "position_velocity_residual_mps"
            )
        )

        return result


# class Ego:
#     def __init__(self):
#         self._count = 0
#         self._mean_longitudinal_velocity_mps = 0.0

#     def process(self, message) -> None:
#         velocity = float(
#             message.twist.twist.linear.x
#         )

#         self._count += 1

#         # calc mean velocity
#         self._mean_longitudinal_velocity_mps += (
#             velocity
#             - self._mean_longitudinal_velocity_mps
#         ) / self._count

#     def finalize(self) -> dict:
#         return {
#             "mean_longitudinal_velocity_mps": (
#                 self._mean_longitudinal_velocity_mps
#                 if self._count > 0
#                 else None
#             ),
#             "sample_count": self._count,
#         }