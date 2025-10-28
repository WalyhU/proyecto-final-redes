"""
Educational multi-layer protocol package for the Redes de Computadoras II project.
"""

from .encoder import encode_message
from .decoder import decode_frame
from .layers import (
    AppLayerHeader,
    SessionLayerHeader,
    TransportLayerHeader,
    LinkLayerHeader,
    encapsulate_layers,
    decapsulate_layers,
)

__all__ = [
    "encode_message",
    "decode_frame",
    "AppLayerHeader",
    "SessionLayerHeader",
    "TransportLayerHeader",
    "LinkLayerHeader",
    "encapsulate_layers",
    "decapsulate_layers",
]
