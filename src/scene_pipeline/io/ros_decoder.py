"""Standard MCAP ROS2 decoding plus one explicitly validated legacy IDL schema."""

import re

from mcap.records import Schema
from mcap_ros2.decoder import DecoderFactory

LEGACY = "tier4_perception_msgs/msg/TrafficLightArray"
STRUCTS = {
    "TrafficLightArray": (
        "std_msgs::msg::Header header",
        "sequence<tier4_perception_msgs::msg::TrafficLight> signals",
    ),
    "Header": ("builtin_interfaces::msg::Time stamp", "string frame_id"),
    "Time": ("int32 sec", "uint32 nanosec"),
    "TrafficLight": (
        "int64 traffic_light_id",
        "uint8 traffic_light_type",
        "sequence<tier4_perception_msgs::msg::TrafficLightElement> elements",
    ),
    "TrafficLightElement": (
        "uint8 color",
        "uint8 shape",
        "uint8 status",
        "double confidence",
    ),
}


def convert_legacy_schema(schema: Schema) -> Schema:
    """Convert only the known TrafficLightArray IDL layout.

    Args: schema is the embedded ros2idl definition.
    Returns: Equivalent ros2msg schema, preserving recorded enum constants.
    Raises: ValueError if the exact supported struct layouts do not match.
    """
    text = re.sub(
        r'@verbatim\s*\((?:[^()"]|"(?:\\.|[^"\\])*")*\)',
        "",
        schema.data.decode(),
        flags=re.S,
    )
    text = re.sub(r"//[^\n]*", "", text)
    sections = re.split(r"=+\s*IDL:\s*", text)
    messages = []
    found = set()
    for section in sections:
        match = re.search(
            r"^([\w/]+).*?struct\s+(\w+)\s*\{(.*?)\}", section.strip(), re.S
        )
        if match is None:
            continue
        full_name, name, body = match.groups()
        fields = tuple(
            " ".join(part.split()) for part in body.split(";") if part.strip()
        )
        if name not in STRUCTS or fields != STRUCTS[name]:
            raise ValueError(f"Unsupported legacy IDL structure: {name}")
        found.add(name)
        lines = [convert_idl_field(value) for value in fields]
        constants = re.findall(r"const\s+(\w+)\s+(\w+)\s*=\s*(\d+)\s*;", section)
        lines.extend(f"{kind} {key}={value}" for kind, key, value in constants)
        prefix = "" if full_name == LEGACY else "=" * 80 + f"\nMSG: {full_name}\n"
        messages.append(prefix + "\n".join(lines))
    if found != set(STRUCTS) or not messages:
        raise ValueError("Incomplete legacy TrafficLightArray schema")
    return Schema(
        id=schema.id,
        name=schema.name,
        encoding="ros2msg",
        data="\n".join(messages).encode(),
    )


def convert_idl_field(field: str) -> str:
    """Convert a previously validated field declaration.

    Args: field contains its IDL type and name.
    Returns: Corresponding ros2msg field declaration.
    """

    kind, name = field.rsplit(" ", 1)
    sequence = kind.startswith("sequence<")

    if sequence:
        kind = kind[len("sequence<") : -1]
    kind = kind.replace("::msg::", "/").replace("double", "float64")
    return f"{kind}{'[]' if sequence else ''} {name}"


class RosDecoder(DecoderFactory):
    """MCAP decoder factory. Args: None; each reader owns its decoder cache."""

    def decoder_for(self, message_encoding: str, schema: Schema | None):
        """Find a decoder.

        Args: message_encoding and schema are supplied by mcap.
        Returns: A decoding callable or None for unsupported encodings.
        """

        if schema is not None and schema.encoding == "ros2idl":

            if schema.name != LEGACY:
                raise ValueError(f"Unsupported IDL message: {schema.name}")

            schema = convert_legacy_schema(schema)
        return super().decoder_for(message_encoding, schema)
