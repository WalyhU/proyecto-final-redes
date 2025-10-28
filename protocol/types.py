"""
Type definitions and constants for the educational layered protocol.
"""

from __future__ import annotations

from enum import Enum, IntFlag, auto


class ContentType(str, Enum):
    """Supported application-level content types."""

    TEXT = "text"
    IMAGE = "image"
    VIDEO = "video"
    BINARY = "binary"


class TransportFlag(IntFlag):
    """Bit flags for the transport layer."""

    NONE = 0
    SYN = auto()
    ACK = auto()
    FIN = auto()
    DATA = auto()
    RETRANSMIT = auto()


DEFAULT_TIMEOUT_SECONDS = 2.0
MAX_RETRIES = 3


def flags_to_list(flags: TransportFlag) -> list[str]:
    """Return the active flag names for visualization/debugging."""
    if flags == TransportFlag.NONE:
        return ["NONE"]
    return [flag.name for flag in TransportFlag if flag != TransportFlag.NONE and flag in flags]


def parse_flags(flag_names: list[str]) -> TransportFlag:
    """Parse a list of flag names into the combined TransportFlag."""
    combined = TransportFlag.NONE
    for name in flag_names:
        try:
            combined |= TransportFlag[name]
        except KeyError as exc:
            raise ValueError(f"Unknown transport flag: {name}") from exc
    return combined
