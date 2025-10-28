"""
Utilities to build protocol frames from application data.
"""

from __future__ import annotations

import time
import uuid
from dataclasses import asdict
from typing import Any, Dict, List, Tuple

from .layers import (
    AppLayerHeader,
    LinkLayerHeader,
    SessionLayerHeader,
    TransportLayerHeader,
    encapsulate_layers,
)
from .types import ContentType, TransportFlag, flags_to_list


def encode_message(
    *,
    payload: bytes,
    content_type: ContentType | str,
    filename: str | None,
    session_id: str | None,
    sender_user: str,
    seq_num: int,
    ack_num: int,
    flags: TransportFlag,
    src_mac: str,
    dst_mac: str,
    timestamp_ms: int | None = None,
) -> Tuple[bytes, List[Dict[str, Any]], Dict[str, Any]]:
    """
    Encapsulate payload bytes through every layer of the educational protocol.

    Returns:
        frame: final bytes ready to be transmitted.
        trace: visualization-friendly list describing each layer.
        headers: dictionary with the instantiated header objects.
    """
    if isinstance(content_type, ContentType):
        content_type_value = content_type.value
    else:
        content_type_value = str(content_type)

    app_header = AppLayerHeader(
        content_type=content_type_value,
        filename=filename,
        size_bytes=len(payload),
    )

    session_header = SessionLayerHeader(
        session_id=session_id or str(uuid.uuid4()),
        timestamp_ms=timestamp_ms or int(time.time() * 1000),
        sender_user=sender_user,
    )

    transport_header = TransportLayerHeader(
        seq_num=seq_num,
        ack_num=ack_num,
        flags=flags,
        length=0,  # Populated during encapsulation
    )

    link_header = LinkLayerHeader(
        src_mac=src_mac,
        dst_mac=dst_mac,
        crc=0,
    )

    frame, trace = encapsulate_layers(
        app_header=app_header,
        session_header=session_header,
        transport_header=transport_header,
        link_header=link_header,
        payload=payload,
    )

    headers: Dict[str, Any] = {
        "Application": app_header,
        "Session": session_header,
        "Transport": transport_header,
        "Link": link_header,
    }

    trace_with_flags = []
    for entry in trace:
        if entry["layer"] == "Transport":
            updated = dict(entry)
            updated["header"] = asdict(transport_header) | {"flags": flags_to_list(transport_header.flags)}
            trace_with_flags.append(updated)
        else:
            trace_with_flags.append(entry)

    return frame, trace_with_flags, headers
