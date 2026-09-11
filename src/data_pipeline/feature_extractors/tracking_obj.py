class TrackingFeatures:
    columns = (
        "object_count",
        "moving_object_count",
    )

    def __init__(self, moving_threshold_mps=0.1):
        if moving_threshold_mps < 0:
            raise ValueError("Die Geschwindigkeitsschwelle muss >= 0 sein.")

        self._threshold_squared = moving_threshold_mps**2

    def process(self, message):
        moving_count = 0

        for obj in message.objects:
            velocity = (
                obj.kinematics
                .twist_with_covariance
                .twist.linear
            )

            speed_squared = velocity.x**2 + velocity.y**2
            moving_count += speed_squared > self._threshold_squared

        return (
            len(message.objects),
            moving_count,
        )