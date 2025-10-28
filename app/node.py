"""
High-level node abstraction that drives the protocol stack and transport.
"""

from __future__ import annotations

import errno
import logging
import threading
import uuid
from dataclasses import dataclass
from typing import Callable, Optional, Tuple

from protocol import decoder, encoder
from protocol.types import (
    ContentType,
    MAX_RETRIES,
    TransportFlag,
    DEFAULT_TIMEOUT_SECONDS,
)
from . import transport

logger = logging.getLogger(__name__)


TraceCallback = Callable[[dict], None]
PayloadCallback = Callable[[bytes, dict], None]
StatusCallback = Callable[[str], None]


@dataclass
class NodeConfig:
    """Configuration values for a protocol node."""

    node_name: str
    local_ip: str
    local_port: int
    remote_ip: str
    remote_port: int
    local_mac: str
    remote_mac: str
    transport_mode: str = "udp"
    udp_loss_rate: float = 0.1
    tcp_delay_range: Tuple[float, float] = (0.05, 0.3)
    session_id: Optional[str] = None


class ProtocolNode:
    """
    Represents a node that can send/receive frames using the educational protocol.
    """

    def __init__(
        self,
        config: NodeConfig,
        *,
        on_incoming_payload: Optional[PayloadCallback] = None,
        on_outgoing_trace: Optional[TraceCallback] = None,
        on_incoming_trace: Optional[TraceCallback] = None,
        on_status: Optional[StatusCallback] = None,
    ) -> None:
        self.config = config
        self.on_incoming_payload = on_incoming_payload
        self.on_outgoing_trace = on_outgoing_trace
        self.on_incoming_trace = on_incoming_trace
        self.on_status = on_status

        self._listener: Optional[transport.TransportListener] = None
        self._send_lock = threading.Lock()
        self._ack_event = threading.Event()
        self._awaiting_ack_seq: Optional[int] = None
        self._next_seq_num = 1
        self._expected_seq_num = 1
        self._current_session = config.session_id or str(uuid.uuid4())
        self.config.session_id = self._current_session
        self._running = False

    # ------------------------------------------------------------------ Lifecycle
    def start(self) -> None:
        if self._running:
            return
        self._running = True
        self._listener = transport.listen(
            self.config.local_ip,
            self.config.local_port,
            self._handle_frame,
            mode=self.config.transport_mode,
            udp_loss_rate=self.config.udp_loss_rate,
            tcp_delay_range=self.config.tcp_delay_range,
        )
        self._announce(f"Node '{self.config.node_name}' listening on {self.config.local_ip}:{self.config.local_port}")

    def stop(self) -> None:
        if not self._running:
            return
        self._running = False
        if self._listener:
            self._listener.stop()
            self._listener = None
        self._announce(f"Node '{self.config.node_name}' stopped.")

    # ------------------------------------------------------------------ Public API
    def send_text(self, text: str, *, sender_user: str) -> bool:
        return self._send_payload(text.encode("utf-8"), ContentType.TEXT, filename=None, sender_user=sender_user)

    def send_bytes(self, data: bytes, *, content_type: ContentType, filename: Optional[str], sender_user: str) -> bool:
        return self._send_payload(data, content_type, filename=filename, sender_user=sender_user)

    # ------------------------------------------------------------------ Internal helpers
    def _send_payload(
        self,
        payload: bytes,
        content_type: ContentType,
        *,
        filename: Optional[str],
        sender_user: str,
    ) -> bool:
        seq_num = self._reserve_seq()
        attempt = 0
        success = False
        send_error = False
        base_flags = TransportFlag.DATA
        if seq_num == 1:
            base_flags |= TransportFlag.SYN

        content_type_value = content_type.value if isinstance(content_type, ContentType) else str(content_type)
        text_preview: Optional[str] = None
        if content_type_value == ContentType.TEXT.value:
            text_preview = payload.decode("utf-8", errors="replace")

        while attempt <= MAX_RETRIES and not success:
            attempt += 1
            flags = base_flags
            if attempt > 1:
                flags |= TransportFlag.RETRANSMIT

            frame, trace, headers = encoder.encode_message(
                payload=payload,
                content_type=content_type,
                filename=filename,
                session_id=self._current_session,
                sender_user=sender_user,
                seq_num=seq_num,
                ack_num=0,
                flags=flags,
                src_mac=self.config.local_mac,
                dst_mac=self.config.remote_mac,
            )

            if self.on_outgoing_trace:
                self.on_outgoing_trace(
                    {
                        "direction": "outgoing",
                        "attempt": attempt,
                        "trace": trace,
                        "headers": headers,
                        "content_type": content_type_value,
                        "payload_preview": text_preview,
                    }
                )

            with self._send_lock:
                self._awaiting_ack_seq = seq_num
                self._ack_event.clear()

            try:
                transport.send_frame(
                    self.config.remote_ip,
                    self.config.remote_port,
                    frame,
                    mode=self.config.transport_mode,
                    udp_loss_rate=self.config.udp_loss_rate,
                    tcp_delay_range=self.config.tcp_delay_range,
                )
            except OSError as exc:
                send_error = True
                if exc.errno == errno.EMSGSIZE and self.config.transport_mode.lower() == "udp":
                    self._announce(
                        "Frame excede el tamaño máximo de un datagrama UDP. "
                        "Cambie a modo TCP o envíe un archivo más pequeño."
                    )
                else:
                    self._announce(f"Error al enviar frame: {exc}")
                break
            self._announce(
                f"Sent frame seq={seq_num} (attempt {attempt}) to {self.config.remote_ip}:{self.config.remote_port}"
            )

            if self._ack_event.wait(DEFAULT_TIMEOUT_SECONDS):
                success = True
            else:
                self._announce(f"Timeout waiting ACK for seq={seq_num}, retrying...")

        if not success and not send_error:
            self._announce(f"Failed to deliver payload after {attempt} attempts.")
        if send_error:
            success = False

        # Clear awaiting ack to avoid interfering future transmissions
        with self._send_lock:
            self._awaiting_ack_seq = None

        return success

    def _reserve_seq(self) -> int:
        with self._send_lock:
            seq = self._next_seq_num
            self._next_seq_num += 1
        return seq

    def _handle_frame(self, frame_bytes: bytes, addr: Tuple[str, int]) -> None:
        try:
            payload, trace, headers = decoder.decode_frame(frame_bytes)
        except ValueError as exc:
            self._announce(f"Discarded frame due to error: {exc}")
            return

        transport_header = headers["Transport"]
        session_header = headers["Session"]
        app_header = headers["Application"]

        content_type_value = getattr(app_header, "content_type", None)
        payload_preview: Optional[str] = None
        if content_type_value == ContentType.TEXT.value:
            payload_preview = payload.decode("utf-8", errors="replace")

        if self.on_incoming_trace:
            self.on_incoming_trace(
                {
                    "direction": "incoming",
                    "trace": trace,
                    "headers": headers,
                    "content_type": content_type_value,
                    "payload_preview": payload_preview,
                }
            )

        if (transport_header.flags & TransportFlag.ACK) and not (transport_header.flags & TransportFlag.DATA):
            self._process_ack(transport_header.ack_num)
            return

        seq_num = transport_header.seq_num
        duplicate = seq_num < self._expected_seq_num

        if duplicate:
            self._announce(f"Duplicate frame detected (seq={seq_num}), resending ACK.")
        elif seq_num != self._expected_seq_num:
            self._announce(
                f"Out-of-order frame: expected seq={self._expected_seq_num}, received seq={seq_num}. Frame held."
            )
            # Still ACK last correctly received sequence to help remote recover
            self._send_ack(self._expected_seq_num - 1, session_header.session_id)
            return
        else:
            self._expected_seq_num += 1

        if (transport_header.flags & TransportFlag.DATA) and not duplicate:
            if self.on_incoming_payload:
                metadata = {
                    "content_type": app_header.content_type,
                    "filename": app_header.filename,
                    "size_bytes": app_header.size_bytes,
                    "session_id": session_header.session_id,
                    "sender_user": session_header.sender_user,
                    "timestamp_ms": session_header.timestamp_ms,
                }
                self.on_incoming_payload(payload, metadata)

        # Always ACK data frames (even duplicates) to keep the link alive.
        self._send_ack(seq_num, session_header.session_id)

    def _process_ack(self, ack_num: int) -> None:
        with self._send_lock:
            if self._awaiting_ack_seq == ack_num:
                self._announce(f"ACK received for seq={ack_num}")
                self._ack_event.set()
            else:
                self._announce(f"Unexpected ACK for seq={ack_num}")

    def _send_ack(self, seq_num: int, session_id: str) -> None:
        ack_frame, trace, headers = encoder.encode_message(
            payload=b"",
            content_type=ContentType.BINARY,
            filename=None,
            session_id=session_id,
            sender_user=self.config.node_name,
            seq_num=self._reserve_seq(),
            ack_num=seq_num,
            flags=TransportFlag.ACK,
            src_mac=self.config.local_mac,
            dst_mac=self.config.remote_mac,
        )

        if self.on_outgoing_trace:
            self.on_outgoing_trace(
                {
                    "direction": "ack",
                    "trace": trace,
                    "headers": headers,
                    "content_type": ContentType.BINARY.value,
                    "payload_preview": None,
                }
            )

        transport.send_frame(
            self.config.remote_ip,
            self.config.remote_port,
            ack_frame,
            mode=self.config.transport_mode,
            udp_loss_rate=self.config.udp_loss_rate,
            tcp_delay_range=self.config.tcp_delay_range,
        )
        self._announce(f"Sent ACK for seq={seq_num}")

    def _announce(self, message: str) -> None:
        logger.info(message)
        if self.on_status:
            self.on_status(message)
