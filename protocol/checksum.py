"""
Checksum helpers for the educational protocol.
"""

from __future__ import annotations

import zlib


def compute_crc(data: bytes) -> int:
    """
    Compute a CRC32 checksum over the given data.

    Using CRC32 keeps the implementation simple while still allowing
    us to reason about error detection during the demo.
    """
    return zlib.crc32(data) & 0xFFFFFFFF


def verify_crc(data: bytes, expected_crc: int) -> bool:
    """Return True when the CRC matches the expectation."""
    return compute_crc(data) == expected_crc
