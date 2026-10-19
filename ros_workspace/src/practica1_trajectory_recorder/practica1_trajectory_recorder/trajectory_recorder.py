"""Registro de datos cinemáticos de las articulaciones (posición, velocidad y aceleración)."""

import threading
from dataclasses import dataclass
from typing import Dict, List, Optional

from rclpy.node import Node
from sensor_msgs.msg import JointState

# Topic donde el robot publica el estado de sus articulaciones.
JOINT_STATES_TOPIC = "/joint_states"
# Número de mensajes que ROS 2 guarda en cola si el callback va más lento que la publicación.
QUEUE_SIZE = 10
# El stamp de ROS 2 separa segundos y nanosegundos; este factor convierte los nanosegundos a segundos.
NANOSECONDS_TO_SECONDS = 1e-9
# Velocidad (rad/s) por debajo de la cual se considera que el robot está parado.
MOVEMENT_VELOCITY_THRESHOLD = 1e-3


@dataclass
class JointSample:
    """Estado cinemático de todas las articulaciones en un instante."""

    timestamp: float
    positions: Dict[str, float]
    velocities: Dict[str, float]
    accelerations: Dict[str, float]


class TrajectoryRecorder(Node):
    """Se suscribe a /joint_states y guarda las muestras por separado para cada trayectoria."""

    def __init__(self, record_only_when_moving: bool = False) -> None:
        """Crea el nodo y su suscripción.

        Args:
            record_only_when_moving: si es True, se ignoran las muestras tomadas
                mientras el robot está parado (reto opcional de "ingesta inteligente").
        """
        super().__init__("trajectory_recorder")
        self._record_only_when_moving = record_only_when_moving
        # El callback de ROS y el programa principal corren en hilos distintos,
        # así que los datos compartidos se protegen con un lock.
        self._lock = threading.Lock()
        # Muestras guardadas: nombre de trayectoria -> lista de muestras.
        self._trajectories: Dict[str, List[JointSample]] = {}
        # Trayectoria que se está grabando (None si no se graba ninguna).
        self._active_trajectory: Optional[str] = None
        # Velocidades y tiempo de la muestra anterior: hacen falta para derivar
        # la velocidad y obtener la aceleración.
        self._previous_velocities: Optional[Dict[str, float]] = None
        self._previous_timestamp: Optional[float] = None

        self.create_subscription(
            JointState, JOINT_STATES_TOPIC, self._joint_state_callback, QUEUE_SIZE)

    def start_trajectory(self, name: str) -> None:
        """Empieza a grabar una trayectoria nueva, descartando datos previos con ese nombre."""
        with self._lock:
            self._trajectories[name] = []
            self._active_trajectory = name
            # Al inicio de una trayectoria no existe velocidad anterior.
            self._previous_velocities = None
            self._previous_timestamp = None

    def stop_trajectory(self) -> None:
        """Deja de grabar la trayectoria activa."""
        with self._lock:
            self._active_trajectory = None

    def get_samples(self, name: str) -> List[JointSample]:
        """Devuelve una copia de las muestras grabadas para una trayectoria."""
        with self._lock:
            # Se devuelve una copia para que el hilo principal pueda recorrerla
            # sin que el callback la modifique a la vez.
            return list(self._trajectories.get(name, []))

    def get_trajectory_names(self) -> List[str]:
        """Devuelve los nombres de todas las trayectorias grabadas."""
        with self._lock:
            return list(self._trajectories.keys())

    def _get_timestamp(self, msg: JointState) -> float:
        """Devuelve el tiempo del mensaje en segundos.

        Si el stamp viene vacío, usa el reloj del nodo (que respeta el tiempo
        de simulación si use_sim_time está activo).
        """
        stamp = msg.header.stamp
        if stamp.sec == 0 and stamp.nanosec == 0:
            stamp = self.get_clock().now().to_msg()
        return stamp.sec + stamp.nanosec * NANOSECONDS_TO_SECONDS

    def _is_moving(self, velocities: Dict[str, float]) -> bool:
        """Devuelve True si alguna articulación supera la velocidad umbral."""
        return any(abs(v) > MOVEMENT_VELOCITY_THRESHOLD for v in velocities.values())

    def _joint_state_callback(self, msg: JointState) -> None:
        """Procesa un mensaje JointState y guarda una muestra si hay una trayectoria activa."""
        # Sin velocidades (o con tamaño inconsistente) no se puede calcular nada útil.
        if not msg.velocity or len(msg.velocity) != len(msg.name):
            return

        timestamp = self._get_timestamp(msg)
        # Se asocia cada valor a su articulación por nombre y no por índice,
        # porque el orden de las articulaciones en el mensaje no está garantizado.
        positions = dict(zip(msg.name, msg.position))
        velocities = dict(zip(msg.name, msg.velocity))

        with self._lock:
            if self._active_trajectory is None:
                return

            previous_velocities = self._previous_velocities
            previous_timestamp = self._previous_timestamp
            # El estado anterior se actualiza siempre, aunque la muestra se
            # descarte después, para no distorsionar las primeras aceleraciones.
            self._previous_velocities = velocities
            self._previous_timestamp = timestamp

            # La primera muestra de una trayectoria no tiene velocidad anterior,
            # así que no se puede calcular su aceleración: se descarta.
            if previous_velocities is None or previous_timestamp is None:
                return

            delta_time = timestamp - previous_timestamp
            # Timestamp repetido o que retrocede (ocurre en simulación): se evita
            # dividir por cero o generar aceleraciones absurdas.
            if delta_time <= 0.0:
                return

            # Ingesta inteligente: si el robot está parado, no se guarda nada.
            if self._record_only_when_moving and not self._is_moving(velocities):
                return

            # Aceleración = variación de velocidad / variación de tiempo (derivada numérica).
            accelerations = {
                joint: (velocities[joint] - previous_velocities[joint]) / delta_time
                for joint in velocities
                if joint in previous_velocities
            }
            self._trajectories[self._active_trajectory].append(
                JointSample(timestamp, positions, velocities, accelerations))