"""MCAP ROS2 decoder with one validated EDGAR legacy IDL compatibility case.

The stock mcap_ros2 decoder accepts ros2msg, but not ros2idl. The EDGAR
recording also contains the legacy tier4 TrafficLightArray as bundled IDL.
Its five exact layouts are validated before supplying an equivalent ros2msg
schema to the stock CDR decoder. This is deliberately not an IDL translator.
"""

from collections.abc import Callable
import re
from typing import Any

from mcap.records import Schema
from mcap.well_known import MessageEncoding, SchemaEncoding
from mcap_ros2.decoder import DecoderFactory

__all__ = ["EDGARDecoderFactory"]

_LEGACY_TYPE = "tier4_perception_msgs/msg/TrafficLightArray"

# Ordered field declarations, including signedness, sequence bounds and widths,
# are part of the accepted layout. Constants are checked as well so that decoded
# enum labels retain the semantics of this specific recorded version.
_IDL_BODIES = {
    _LEGACY_TYPE: """
        module tier4_perception_msgs { module msg {
          struct TrafficLightArray {
            std_msgs::msg::Header header;
            sequence<tier4_perception_msgs::msg::TrafficLight> signals;
          };
        }; };
    """,
    "std_msgs/msg/Header": """
        module std_msgs { module msg {
          struct Header { builtin_interfaces::msg::Time stamp; string frame_id; };
        }; };
    """,
    "builtin_interfaces/msg/Time": """
        module builtin_interfaces { module msg {
          struct Time { int32 sec; uint32 nanosec; };
        }; };
    """,
    "tier4_perception_msgs/msg/TrafficLight": """
        module tier4_perception_msgs { module msg {
          module TrafficLight_Constants {
            const uint8 CAR_TRAFFIC_LIGHT = 0;
            const uint8 PEDESTRIAN_TRAFFIC_LIGHT = 1;
          };
          struct TrafficLight {
            int64 traffic_light_id;
            uint8 traffic_light_type;
            sequence<tier4_perception_msgs::msg::TrafficLightElement> elements;
          };
        }; };
    """,
    "tier4_perception_msgs/msg/TrafficLightElement": """
        module tier4_perception_msgs { module msg {
          module TrafficLightElement_Constants {
            const uint8 RED = 1; const uint8 AMBER = 2;
            const uint8 GREEN = 3; const uint8 WHITE = 4;
            const uint8 CIRCLE = 5; const uint8 LEFT_ARROW = 6;
            const uint8 RIGHT_ARROW = 7; const uint8 UP_ARROW = 8;
            const uint8 UP_LEFT_ARROW = 9; const uint8 UP_RIGHT_ARROW = 10;
            const uint8 DOWN_ARROW = 11; const uint8 DOWN_LEFT_ARROW = 12;
            const uint8 DOWN_RIGHT_ARROW = 13; const uint8 CROSS = 14;
            const uint8 SOLID_OFF = 15; const uint8 SOLID_ON = 16;
            const uint8 FLASHING = 17; const uint8 UNKNOWN = 18;
          };
          struct TrafficLightElement {
            uint8 color; uint8 shape; uint8 status; double confidence;
          };
        }; };
    """,
}

_EXPECTED_INCLUDES = {
    _LEGACY_TYPE: {
        "std_msgs/msg/Header.idl",
        "tier4_perception_msgs/msg/TrafficLight.idl",
    },
    "std_msgs/msg/Header": {"builtin_interfaces/msg/Time.idl"},
    "builtin_interfaces/msg/Time": set(),
    "tier4_perception_msgs/msg/TrafficLight": {
        "tier4_perception_msgs/msg/TrafficLightElement.idl"
    },
    "tier4_perception_msgs/msg/TrafficLightElement": set(),
}

_ROS2MSG = """std_msgs/Header header
tier4_perception_msgs/TrafficLight[] signals
================================================================================
MSG: std_msgs/Header
builtin_interfaces/Time stamp
string frame_id
================================================================================
MSG: builtin_interfaces/Time
int32 sec
uint32 nanosec
================================================================================
MSG: tier4_perception_msgs/TrafficLight
uint8 CAR_TRAFFIC_LIGHT=0
uint8 PEDESTRIAN_TRAFFIC_LIGHT=1
int64 traffic_light_id
uint8 traffic_light_type
tier4_perception_msgs/TrafficLightElement[] elements
================================================================================
MSG: tier4_perception_msgs/TrafficLightElement
uint8 RED=1
uint8 AMBER=2
uint8 GREEN=3
uint8 WHITE=4
uint8 CIRCLE=5
uint8 LEFT_ARROW=6
uint8 RIGHT_ARROW=7
uint8 UP_ARROW=8
uint8 UP_LEFT_ARROW=9
uint8 UP_RIGHT_ARROW=10
uint8 DOWN_ARROW=11
uint8 DOWN_LEFT_ARROW=12
uint8 DOWN_RIGHT_ARROW=13
uint8 CROSS=14
uint8 SOLID_OFF=15
uint8 SOLID_ON=16
uint8 FLASHING=17
uint8 UNKNOWN=18
uint8 color
uint8 shape
uint8 status
float64 confidence
"""

_COMMENTS_OR_STRINGS = re.compile(r'"(?:\\.|[^"\\])*"|//[^\n]*|/\*.*?\*/', re.DOTALL)
_COMMENT_ANNOTATION = re.compile(
    r'@verbatim\s*\(\s*language\s*=\s*"comment"\s*,\s*text\s*=\s*'
    r'(?:"(?:\\.|[^"\\])*"\s*)+\)',
    re.DOTALL,
)
_INCLUDE = re.compile(r'^\s*#include\s+"([^"\n]+)"\s*$', re.MULTILINE)
_TOKEN = re.compile(r"[A-Za-z_][A-Za-z_0-9]*|[0-9]+|::|[{};<>=,]")


def _unsupported(detail: str) -> NotImplementedError:
    return NotImplementedError(
        "Unsupported ROS2 IDL schema: " + detail + ". "
        "Only the recorded legacy tier4_perception_msgs/msg/TrafficLightArray "
        "layout (int64 traffic_light_id, float64 confidence) is supported. "
        "Use a matching ROS2 decoder or extend the explicitly validated layout."
    )


def _tokens(text: str) -> tuple[str, ...]:
    """Tokenize an allowlisted IDL subset and reject every unknown character."""
    result = []
    position = 0
    for match in _TOKEN.finditer(text):
        if text[position : match.start()].strip():
            raise _unsupported("unsupported annotation or syntax in IDL")
        result.append(match.group())
        position = match.end()
    if text[position:].strip():
        raise _unsupported("unsupported annotation or syntax in IDL")
    return tuple(result)


def _validate_legacy_idl(data: bytes) -> None:
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as error:
        raise _unsupported("schema text is not UTF-8") from error
    # Preserve quoted strings while removing comments (including URLs in
    # @verbatim text). Only comment annotations may then be discarded.
    text = _COMMENTS_OR_STRINGS.sub(
        lambda match: match.group() if match.group().startswith('"') else " ",
        text,
    )
    text = _COMMENT_ANNOTATION.sub(" ", text)
    sections: dict[str, str] = {}
    for block in re.split(r"^={80}\s*$", text, flags=re.MULTILINE):
        if not block.strip():
            continue
        match = re.fullmatch(r"\s*IDL:\s*([A-Za-z_0-9/]+)\s*\n(.*)", block, re.DOTALL)
        if match is None:
            raise _unsupported("expected explicitly named bundled IDL sections")
        name, body = match.groups()
        if name in sections:
            raise _unsupported(f"duplicate IDL section {name}")
        sections[name] = body
    if set(sections) != set(_IDL_BODIES):
        raise _unsupported("missing or unexpected bundled IDL dependency")
    for name, expected in _IDL_BODIES.items():
        body = sections[name]
        includes = _INCLUDE.findall(body)
        if (
            len(includes) != len(set(includes))
            or set(includes) != _EXPECTED_INCLUDES[name]
        ):
            raise _unsupported(f"unexpected dependency includes in {name}")
        body = _INCLUDE.sub(" ", body)
        if _tokens(body) != _tokens(expected):
            raise _unsupported(
                f"module, field order/type, or constant differs in {name}"
            )


class EDGARDecoderFactory(DecoderFactory):
    """Use standard ROS2 decoding plus one schema-checked legacy IDL type.

    Instantiate one factory per reader, as for the stock DecoderFactory.
    Unsupported ros2idl schemas raise an explanatory error; other encodings
    retain the stock decoder factory's dispatch behavior.
    """

    def __init__(self) -> None:
        super().__init__()
        self._legacy_schemas: dict[int, tuple[bytes, Schema]] = {}

    def decoder_for(
        self, message_encoding: str, schema: Schema | None
    ) -> Callable[[bytes], Any] | None:
        if (
            message_encoding != MessageEncoding.CDR
            or schema is None
            or schema.encoding != SchemaEncoding.ROS2IDL
        ):
            return super().decoder_for(message_encoding, schema)
        if schema.name != _LEGACY_TYPE:
            raise _unsupported(f"type {schema.name!r} is not allowlisted")
        cached = self._legacy_schemas.get(schema.id)
        if cached is not None:
            original_data, translated = cached
            if original_data != schema.data:
                raise _unsupported(
                    f"schema ID {schema.id} was reused with different content"
                )
        else:
            _validate_legacy_idl(schema.data)
            translated = Schema(
                id=schema.id,
                name=schema.name,
                encoding=SchemaEncoding.ROS2,
                data=_ROS2MSG.encode("utf-8"),
            )
            self._legacy_schemas[schema.id] = (schema.data, translated)
        return super().decoder_for(message_encoding, translated)
