"""
Frame decoding helpers for the educational protocol.
"""

from __future__ import annotations

from typing import Any, Dict, List, Tuple

from .layers import decapsulate_layers
from .types import flags_to_list


def decode_frame(frame_bytes: bytes) -> Tuple[bytes, List[Dict[str, Any]], Dict[str, Any]]:
    """
    Decapsulate the provided frame.

    Returns:
        payload: raw application payload bytes.
        trace: ordered steps for visualization.
        headers: dict with deserialized header objects.
    """
    headers_dict, trace, payload = decapsulate_layers(frame_bytes)

    # Ensure transport flags are presented as names for consumers
    for step in trace:
        if step["layer"] == "Transport":
            header = step["header"]
            if isinstance(header.get("flags"), list):
                continue
            transport_header: TransportLayerHeader = headers_dict["Transport"]
            header["flags"] = flags_to_list(transport_header.flags)

    return payload, trace, headers_dict
