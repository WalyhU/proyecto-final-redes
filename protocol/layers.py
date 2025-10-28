"""
Layer header definitions and (de)encapsulation helpers.
"""

from __future__ import annotations

import json
import struct
import time
import uuid
from dataclasses import dataclass, asdict
from typing import Any, Dict, List, Tuple

from . import checksum
from .types import ContentType, TransportFlag, flags_to_list

_HEADER_LEN_FMT = "!I"


def _json_dumps(value: Dict[str, Any]) -> bytes:
    """Serialize a header dictionary to compact JSON bytes."""
    return json.dumps(value, separators=(",", ":"), sort_keys=True).encode("utf-8")


def _json_loads(data: bytes) -> Dict[str, Any]:
    """Deserialize compact JSON bytes into a dictionary."""
    return json.loads(data.decode("utf-8"))


def _pack_header(header_bytes: bytes, payload: bytes) -> bytes:
    """Prefix the header bytes with their length and attach the payload."""
    return struct.pack(_HEADER_LEN_FMT, len(header_bytes)) + header_bytes + payload


def _extract_header(frame_bytes: bytes) -> Tuple[bytes, bytes]:
    """
    Pop the leading header (with its length prefix) from the frame.

    Returns a tuple of (raw_header_bytes, remaining_payload).
    """
    if len(frame_bytes) < struct.calcsize(_HEADER_LEN_FMT):
        raise ValueError("Frame too short to contain header length")
    (header_len,) = struct.unpack(_HEADER_LEN_FMT, frame_bytes[:4])
    if len(frame_bytes) < 4 + header_len:
        raise ValueError("Frame truncated while reading header")
    header_bytes = frame_bytes[4 : 4 + header_len]
    payload = frame_bytes[4 + header_len :]
    return header_bytes, payload


@dataclass
class AppLayerHeader:
    """Application layer metadata."""

    content_type: str
    filename: str | None
    size_bytes: int

    def to_bytes(self) -> bytes:
        return _json_dumps(
            {
                "content_type": self.content_type,
                "filename": self.filename,
                "size_bytes": self.size_bytes,
            }
        )

    @classmethod
    def from_bytes(cls, data: bytes) -> "AppLayerHeader":
        payload = _json_loads(data)
        return cls(
            content_type=payload["content_type"],
            filename=payload.get("filename"),
            size_bytes=payload["size_bytes"],
        )


@dataclass
class SessionLayerHeader:
    """Session layer metadata."""

    session_id: str
    timestamp_ms: int
    sender_user: str

    def to_bytes(self) -> bytes:
        return _json_dumps(
            {
                "session_id": self.session_id,
                "timestamp_ms": self.timestamp_ms,
                "sender_user": self.sender_user,
            }
        )

    @classmethod
    def from_bytes(cls, data: bytes) -> "SessionLayerHeader":
        payload = _json_loads(data)
        return cls(
            session_id=payload["session_id"],
            timestamp_ms=payload["timestamp_ms"],
            sender_user=payload["sender_user"],
        )

    @classmethod
    def create(cls, sender_user: str, session_id: str | None = None) -> "SessionLayerHeader":
        """Factory helper with sensible defaults."""
        return cls(
            session_id=session_id or str(uuid.uuid4()),
            timestamp_ms=int(time.time() * 1000),
            sender_user=sender_user,
        )


@dataclass
class TransportLayerHeader:
    """Transport layer metadata supporting stop-and-wait semantics."""

    seq_num: int
    ack_num: int
    flags: TransportFlag
    length: int

    def to_bytes(self) -> bytes:
        return _json_dumps(
            {
                "seq_num": self.seq_num,
                "ack_num": self.ack_num,
                "flags": flags_to_list(self.flags),
                "length": self.length,
            }
        )

    @classmethod
    def from_bytes(cls, data: bytes) -> "TransportLayerHeader":
        payload = _json_loads(data)
        flags = TransportFlag.NONE
        for name in payload["flags"]:
            flags |= TransportFlag[name]
        return cls(
            seq_num=payload["seq_num"],
            ack_num=payload["ack_num"],
            flags=flags,
            length=payload["length"],
        )


@dataclass
class LinkLayerHeader:
    """Link layer metadata including addressing and CRC."""

    src_mac: str
    dst_mac: str
    crc: int

    def to_bytes(self) -> bytes:
        return _json_dumps(
            {
                "src_mac": self.src_mac,
                "dst_mac": self.dst_mac,
                "crc": self.crc,
            }
        )

    @classmethod
    def from_bytes(cls, data: bytes) -> "LinkLayerHeader":
        payload = _json_loads(data)
        return cls(
            src_mac=payload["src_mac"],
            dst_mac=payload["dst_mac"],
            crc=payload["crc"],
        )


def encapsulate_layers(
    *,
    app_header: AppLayerHeader,
    session_header: SessionLayerHeader,
    transport_header: TransportLayerHeader,
    link_header: LinkLayerHeader,
    payload: bytes,
) -> Tuple[bytes, List[Dict[str, Any]]]:
    """
    Encapsulate payload bytes through each protocol layer.

    Returns the final frame and a trace describing each step.
    """
    trace: List[Dict[str, Any]] = []
    current_payload = payload

    def _trace(layer_name: str, header_obj: Any, resulting_payload: bytes) -> None:
        header_dict = asdict(header_obj)
        if isinstance(header_obj, TransportLayerHeader):
            header_dict["flags"] = flags_to_list(header_obj.flags)
        trace.append(
            {
                "layer": layer_name,
                "header": header_dict,
                "payload_size": len(resulting_payload),
            }
        )

    # Application layer
    app_packed = _pack_header(app_header.to_bytes(), current_payload)
    _trace("Application", app_header, app_packed)

    # Session layer
    session_packed = _pack_header(session_header.to_bytes(), app_packed)
    _trace("Session", session_header, session_packed)

    # Transport layer
    transport_header.length = len(session_packed)
    transport_packed = _pack_header(transport_header.to_bytes(), session_packed)
    _trace("Transport", transport_header, transport_packed)

    # Link layer (CRC must be computed over the encapsulated transport bytes)
    link_header.crc = checksum.compute_crc(transport_packed)
    link_packed = _pack_header(link_header.to_bytes(), transport_packed)
    _trace("Link", link_header, link_packed)

    return link_packed, trace


def decapsulate_layers(frame_bytes: bytes) -> Tuple[Dict[str, Any], List[Dict[str, Any]], bytes]:
    """
    Decapsulate a frame into its headers (per layer) and recover the payload.

    Returns:
        headers: dict keyed by layer name with header objects.
        trace: ordered list of decapsulation steps.
        payload: raw application payload (bytes).
    """
    headers: Dict[str, Any] = {}
    trace: List[Dict[str, Any]] = []
    remaining = frame_bytes

    # Link layer
    raw_header, remaining = _extract_header(remaining)
    link_header = LinkLayerHeader.from_bytes(raw_header)
    if not checksum.verify_crc(remaining, link_header.crc):
        raise ValueError("CRC mismatch: frame corrupted during transmission")
    headers["Link"] = link_header
    trace.append(
        {
            "layer": "Link",
            "header": asdict(link_header),
            "payload_size": len(remaining),
        }
    )

    # Transport layer
    raw_header, remaining = _extract_header(remaining)
    transport_header = TransportLayerHeader.from_bytes(raw_header)
    headers["Transport"] = transport_header
    trace.append(
        {
            "layer": "Transport",
            "header": asdict(transport_header) | {"flags": flags_to_list(transport_header.flags)},
            "payload_size": len(remaining),
        }
    )

    # Session layer
    raw_header, remaining = _extract_header(remaining)
    session_header = SessionLayerHeader.from_bytes(raw_header)
    headers["Session"] = session_header
    trace.append(
        {
            "layer": "Session",
            "header": asdict(session_header),
            "payload_size": len(remaining),
        }
    )

    # Application layer
    raw_header, remaining = _extract_header(remaining)
    app_header = AppLayerHeader.from_bytes(raw_header)
    headers["Application"] = app_header
    trace.append(
        {
            "layer": "Application",
            "header": asdict(app_header),
            "payload_size": len(remaining),
        }
    )

    return headers, trace, remaining
