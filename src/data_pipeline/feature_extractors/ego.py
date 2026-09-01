class Ego:
    def __init__(self):
        self._count = 0
        self._mean_longitudinal_velocity_mps = 0.0

    def process(self, message) -> None:
        velocity = float(
            message.twist.twist.linear.x
        )

        self._count += 1

        # Laufender Mittelwert ohne Speicherung aller Werte
        self._mean_longitudinal_velocity_mps += (
            velocity
            - self._mean_longitudinal_velocity_mps
        ) / self._count

    def finalize(self) -> dict:
        return {
            "mean_longitudinal_velocity_mps": (
                self._mean_longitudinal_velocity_mps
                if self._count > 0
                else None
            ),
            "sample_count": self._count,
        }