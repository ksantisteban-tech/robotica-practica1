"""Estructura de datos compartida entre el grabador y el escritor de CSV."""

from dataclasses import dataclass
from typing import Dict


@dataclass
class JointSample:
    """Estado cinemático de todas las articulaciones en un instante."""

    timestamp: float
    positions: Dict[str, float]
    velocities: Dict[str, float]
    accelerations: Dict[str, float]
