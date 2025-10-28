"""
Physical transport utilities (UDP/TCP sockets + condition simulation).
"""

from __future__ import annotations

import errno
import logging
import random
import socket
import struct
import threading
import time
from dataclasses import dataclass
from typing import Callable, Optional, Tuple

logger = logging.getLogger(__name__)


FrameCallback = Callable[[bytes, Tuple[str, int]], None]


@dataclass
class TransportSettings:
    """Configuration options for the transport channel."""

    mode: str = "udp"  # "udp" or "tcp"
    udp_loss_rate: float = 0.1
    tcp_delay_range: Tuple[float, float] = (0.05, 0.3)


class TransportListener:
    """Background listener that forwards received frames to a callback."""

    def __init__(
        self,
        ip: str,
        port: int,
        callback: FrameCallback,
        settings: TransportSettings,
    ) -> None:
        self._ip = ip
        self._port = port
        self._callback = callback
        self._settings = settings
        self._stop_event = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        if self._settings.mode == "tcp":
            # Nudge the blocking accept by connecting and closing immediately.
            try:
                with socket.create_connection((self._ip, self._port), timeout=0.2):
                    pass
            except OSError:
                pass
        self._thread.join(timeout=1.0)

    def _run(self) -> None:
        if self._settings.mode.lower() == "udp":
            self._run_udp()
        elif self._settings.mode.lower() == "tcp":
            self._run_tcp()
        else:
            raise ValueError(f"Unsupported transport mode: {self._settings.mode}")

    def _run_udp(self) -> None:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.bind((self._ip, self._port))
            sock.settimeout(0.5)
            logger.info("UDP listener bound to %s:%s", self._ip, self._port)
            while not self._stop_event.is_set():
                try:
                    data, addr = sock.recvfrom(65535)
                except socket.timeout:
                    continue
                except OSError as exc:
                    logger.error("UDP listener error: %s", exc)
                    break

                logger.debug("UDP frame received from %s:%s (%d bytes)", addr[0], addr[1], len(data))
                self._callback(data, addr)

    def _run_tcp(self) -> None:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server_sock:
            server_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            server_sock.bind((self._ip, self._port))
            server_sock.listen()
            server_sock.settimeout(0.5)
            logger.info("TCP listener bound to %s:%s", self._ip, self._port)
            while not self._stop_event.is_set():
                try:
                    client_sock, addr = server_sock.accept()
                except socket.timeout:
                    continue
                except OSError as exc:
                    logger.error("TCP listener error: %s", exc)
                    break

                with client_sock:
                    logger.debug("TCP connection from %s:%s", addr[0], addr[1])
                    try:
                        frame = _recv_framed_bytes(client_sock)
                    except OSError as exc:
                        logger.warning("TCP receive error from %s:%s -> %s", addr[0], addr[1], exc)
                        continue
                    self._callback(frame, addr)


def listen(
    ip: str,
    port: int,
    on_frame_received_callback: FrameCallback,
    *,
    mode: str = "udp",
    udp_loss_rate: float = 0.1,
    tcp_delay_range: Tuple[float, float] = (0.05, 0.3),
) -> TransportListener:
    """
    Create and start a listener that forwards frames to the provided callback.

    Returns a TransportListener handle that can be stopped.
    """
    settings = TransportSettings(mode=mode, udp_loss_rate=udp_loss_rate, tcp_delay_range=tcp_delay_range)
    listener = TransportListener(ip=ip, port=port, callback=on_frame_received_callback, settings=settings)
    listener.start()
    return listener


def send_frame(
    ip: str,
    port: int,
    frame_bytes: bytes,
    *,
    mode: str = "udp",
    udp_loss_rate: float = 0.1,
    tcp_delay_range: Tuple[float, float] = (0.05, 0.3),
) -> None:
    """
    Send the provided frame over the selected transport mode.

    UDP: simulates random loss by dropping frames based on the configured loss rate.
    TCP: simulates latency by waiting a random interval before sending.
    """
    mode_lower = mode.lower()
    if mode_lower == "udp":
        _send_udp(ip, port, frame_bytes, loss_rate=udp_loss_rate)
    elif mode_lower == "tcp":
        _send_tcp(ip, port, frame_bytes, delay_range=tcp_delay_range)
    else:
        raise ValueError(f"Unsupported transport mode: {mode}")


def _send_udp(ip: str, port: int, frame: bytes, *, loss_rate: float) -> None:
    if random.random() < max(0.0, min(loss_rate, 1.0)):
        logger.warning("Simulated UDP loss: dropping frame to %s:%s", ip, port)
        return

    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        try:
            sock.sendto(frame, (ip, port))
        except OSError as exc:
            if exc.errno == errno.EMSGSIZE:
                raise OSError(
                    errno.EMSGSIZE,
                    f"UDP frame of {len(frame)} bytes exceeds payload limit; use TCP or reduce the payload size.",
                ) from exc
            raise
    logger.debug("Sent UDP frame to %s:%s (%d bytes)", ip, port, len(frame))


def _send_tcp(ip: str, port: int, frame: bytes, *, delay_range: Tuple[float, float]) -> None:
    delay_low, delay_high = delay_range
    if delay_high > 0:
        delay = random.uniform(max(0.0, delay_low), max(delay_high, delay_low))
        logger.info("Simulated TCP latency: sleeping %.3fs before send", delay)
        time.sleep(delay)

    with socket.create_connection((ip, port), timeout=5.0) as sock:
        packet = struct.pack("!I", len(frame)) + frame
        sock.sendall(packet)
    logger.debug("Sent TCP frame to %s:%s (%d bytes)", ip, port, len(frame))


def _recv_framed_bytes(sock: socket.socket) -> bytes:
    """Receive a length-prefixed frame over TCP."""
    header = _recv_exact(sock, 4)
    if not header:
        raise OSError("Connection closed before length header received")
    (length,) = struct.unpack("!I", header)
    if length <= 0 or length > 5 * 1024 * 1024:
        raise OSError(f"Invalid frame length: {length}")
    return _recv_exact(sock, length)


def _recv_exact(sock: socket.socket, length: int) -> bytes:
    """Receive exactly N bytes from the socket."""
    chunks = []
    remaining = length
    while remaining > 0:
        chunk = sock.recv(remaining)
        if not chunk:
            raise OSError("Socket closed during receive")
        chunks.append(chunk)
        remaining -= len(chunk)
    return b"".join(chunks)
