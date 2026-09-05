from typing import Any

class RosMessageUtils:

    @staticmethod
    def timestamp_ns(message: Any) -> int:
        

        return (
            int(message.stamp.sec) * 1_000_000_000
            + int(message.stamp.nanosec)
        )
    
