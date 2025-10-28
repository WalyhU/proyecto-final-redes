"""
Predefined demo scenarios for classroom presentations.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Tuple


@dataclass
class DemoScenario:
    """Describes a repeatable network condition demo."""

    name: str
    description: str
    transport_mode: str
    udp_loss_rate: float
    tcp_delay_range: Tuple[float, float]
    highlights: List[str]


def get_scenarios() -> List[DemoScenario]:
    """Return the list of ready-to-run demo scenarios."""
    return [
        DemoScenario(
            name="Entrega confiable sobre UDP",
            description="Simula pérdida del 30% para mostrar retransmisiones y ACKs.",
            transport_mode="udp",
            udp_loss_rate=0.3,
            tcp_delay_range=(0.0, 0.0),
            highlights=[
                "Enviar un mensaje de texto y observar los reintentos marcados como RETRANSMIT.",
                "Resaltar cómo los ACKs confirman la recepción a pesar de la pérdida física.",
            ],
        ),
        DemoScenario(
            name="Latencia sobre TCP",
            description="Fuerza un retraso aleatorio de hasta 1.5s para hablar de latencia.",
            transport_mode="tcp",
            udp_loss_rate=0.0,
            tcp_delay_range=(0.5, 1.5),
            highlights=[
                "Enviar una imagen y observar la barra de progreso mental (espera antes de ACK).",
                "Explicar cómo la capa de transporte propia sigue confirmando recepción.",
            ],
        ),
        DemoScenario(
            name="Transferencia binaria rápida",
            description="Canal sin pérdida ni retraso para mostrar encapsulación limpia.",
            transport_mode="udp",
            udp_loss_rate=0.0,
            tcp_delay_range=(0.0, 0.0),
            highlights=[
                "Mostrar paso a paso la encapsulación con el trazado visual.",
                "Comparar el tiempo de llegada con el escenario de latencia.",
            ],
        ),
    ]
