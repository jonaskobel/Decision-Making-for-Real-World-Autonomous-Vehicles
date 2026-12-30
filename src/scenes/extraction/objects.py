"""Lossless numeric projection of the supported PredictedObjects schema."""

from uuid import UUID

from ..types import BagMessage, ChannelUpdate, ObjectBatch
from .helpers import array, xyz, xyzw, stamp, number, update

TOPIC = "/perception/object_recognition/objects"
CLASS_NAMES = (
    "UNKNOWN",
    "CAR",
    "TRUCK",
    "BUS",
    "TRAILER",
    "MOTORCYCLE",
    "BICYCLE",
    "PEDESTRIAN",
)


def extract_classifications(objects) -> tuple:
    """Flatten classifications.

    Args: objects is the message object sequence.
    Returns: Best labels, offsets and all label/probability pairs.
    """

    labels, offsets, values = [], [0], []
    for obj in objects:
        classes = [(number(c.label), float(c.probability)) for c in obj.classification]
        labels.append(max(classes, key=lambda item: item[1])[0] if classes else 0)
        values.extend(classes)
        offsets.append(len(values))
    return array(labels, dtype="int64"), array(offsets, dtype="int64"), array(values, 2)


def append_paths(paths, owner: int, buffers: dict) -> None:
    """Append one object's predictions to flat buffers.

    Args: paths are recorded predictions; owner is the object index; buffers collect values.
    Returns: None; buffers are updated in place.
    """

    for path in paths:
        buffers["owner"].append(owner)
        buffers["step"].append(stamp(path.time_step))
        buffers["confidence"].append(float(path.confidence))
        buffers["position"].extend(xyz(p.position) for p in path.path)
        buffers["orientation"].extend(xyzw(p.orientation) for p in path.path)
        buffers["offsets"].append(len(buffers["position"]))


def extract_paths(objects) -> tuple:
    """Flatten prediction paths.

    Args: objects is the message sequence.
    Returns: Owner, offsets, step, confidence, position and orientation arrays.
    """

    buffers = {
        key: [] for key in ("owner", "step", "confidence", "position", "orientation")
    }
    buffers["offsets"] = [0]
    for index, obj in enumerate(objects):
        append_paths(obj.kinematics.predicted_paths, index, buffers)

    return (
        array(buffers["owner"], dtype="int64"),
        array(buffers["offsets"], dtype="int64"),
        array(buffers["step"], dtype="int64"),
        array(buffers["confidence"]),
        array(buffers["position"], 3),
        array(buffers["orientation"], 4),
    )


def extract_footprints(objects) -> tuple:
    """Flatten local shape polygons.

    Args: objects is the message sequence.
    Returns: Per-object offsets and XYZ points.
    """
    offsets, points = [0], []
    for obj in objects:
        points.extend(xyz(p) for p in obj.shape.footprint.points)
        offsets.append(len(points))
    return array(offsets, dtype="int64"), array(points, 3)


def extract_attributes(objects) -> dict:
    """Preserve remaining kinematic and shape fields.

    Args: objects is the message sequence.
    Returns: Immutable arrays for covariances, accelerations and metadata.
    """

    kin = [obj.kinematics for obj in objects]

    return {
        "existence_probability": array([obj.existence_probability for obj in objects]),
        "shape_type": array([number(obj.shape.type) for obj in objects], dtype="int64"),
        "pose_covariance": array(
            [k.initial_pose_with_covariance.covariance for k in kin], 36
        ),
        "twist_covariance": array(
            [k.initial_twist_with_covariance.covariance for k in kin], 36
        ),
        "angular_velocity": array(
            [xyz(k.initial_twist_with_covariance.twist.angular) for k in kin], 3
        ),
        "acceleration": array(
            [xyz(k.initial_acceleration_with_covariance.accel.linear) for k in kin], 3
        ),
        "angular_acceleration": array(
            [xyz(k.initial_acceleration_with_covariance.accel.angular) for k in kin], 3
        ),
        "acceleration_covariance": array(
            [k.initial_acceleration_with_covariance.covariance for k in kin], 36
        ),
    }


class ObjectExtractor:
    """Predicted object producer. Args: None; one batch is produced per message."""

    topics = (TOPIC,)
    provides = ("objects.tracked",)

    def extract(self, message: BagMessage) -> tuple[ChannelUpdate, ...]:
        """Extract all observations, classes, footprints and predictions.

        Args: message contains PredictedObjects.
        Returns: One objects.tracked update; empty messages remain empty.
        """

        objects = message.data.objects
        poses = [o.kinematics.initial_pose_with_covariance.pose for o in objects]
        data = ObjectBatch(
            array(
                [str(UUID(bytes=bytes(o.object_id.uuid))) for o in objects], dtype="U36"
            ),
            array([xyz(p.position) for p in poses], 3),
            array([xyzw(p.orientation) for p in poses], 4),
            array(
                [
                    xyz(o.kinematics.initial_twist_with_covariance.twist.linear)
                    for o in objects
                ],
                3,
            ),
            array([xyz(o.shape.dimensions) for o in objects], 3),
            *extract_classifications(objects),
            *extract_paths(objects),
            *extract_footprints(objects),
            extract_attributes(objects),
        )
        return (update("objects.tracked", message, data),)
