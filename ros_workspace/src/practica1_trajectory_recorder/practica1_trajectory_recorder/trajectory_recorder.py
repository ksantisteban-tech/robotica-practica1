"""Registro de datos cinemáticos de las articulaciones (posición, velocidad y aceleración)."""

from pathlib import Path
from typing import Dict, List, Optional

from builtin_interfaces.msg import Time

from practica1_interfaces.msg import JointKinematics

from practica1_trajectory_recorder.joint_sample import JointSample
from practica1_trajectory_recorder.trajectory_csv_writer import (
    TrajectoryCsvWriter,
)

import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy
from rclpy.signals import SignalHandlerOptions

from sensor_msgs.msg import JointState

from std_msgs.msg import String

# Topic donde el robot publica el estado de sus articulaciones.
JOINT_STATES_TOPIC = '/joint_states'
# Topic donde el nodo ejecutor anuncia qué trayectoria está ejecutando.
CURRENT_TRAJECTORY_TOPIC = '/current_trajectory'
# Topic donde el grabador publica cada muestra guardada con el mensaje propio JointKinematics.
JOINT_KINEMATICS_TOPIC = '/joint_kinematics'
# Valor que publica el ejecutor en CURRENT_TRAJECTORY_TOPIC cuando termina una trayectoria.
NO_TRAJECTORY = ''
# Número de mensajes que ROS 2 guarda en cola si el callback va más lento que la publicación.
QUEUE_SIZE = 10
# Con TRANSIENT_LOCAL el último mensaje publicado se entrega también a quien se
# suscriba después, así no se pierde el aviso de inicio si el grabador arranca tarde.
# Debe coincidir con la QoS del publicador del ejecutor o no se comunicarán.
CURRENT_TRAJECTORY_QOS = QoSProfile(
    depth=1,
    reliability=ReliabilityPolicy.RELIABLE,
    durability=DurabilityPolicy.TRANSIENT_LOCAL,
)
# Articulaciones del brazo UR3e. /joint_states puede incluir otras (la pinza),
# que no forman parte del análisis.
ARM_JOINT_NAMES = (
    'shoulder_pan_joint',
    'shoulder_lift_joint',
    'elbow_joint',
    'wrist_1_joint',
    'wrist_2_joint',
    'wrist_3_joint',
)
# El stamp de ROS 2 separa segundos y nanosegundos; este factor convierte
# los nanosegundos a segundos.
NANOSECONDS_TO_SECONDS = 1e-9
# Velocidad (rad/s) por debajo de la cual se considera que el robot está parado.
# Medido en la simulación del UR3e: parado, todas las velocidades son exactamente
# 0.0 (sin ruido); en movimiento, la menor velocidad no nula fue 1.01e-3 rad/s.
# 1e-4 queda un orden de magnitud por debajo de ese mínimo para no perder el
# principio ni el final de los movimientos, y sigue descartando cualquier
# residuo numérico con el robot quieto.
MOVEMENT_VELOCITY_THRESHOLD = 1e-4
# Parámetro ROS con la carpeta donde se guardan los CSV, y su valor por defecto.
# Por defecto se usa una carpeta del workspace porque está compartida con el host.
OUTPUT_DIRECTORY_PARAMETER = 'output_directory'
DEFAULT_OUTPUT_DIRECTORY = str(Path.home() / 'ros_workspace' / 'trajectory_data')
# Parámetro ROS que activa la "ingesta inteligente": si es True, no se guardan
# las muestras en las que el robot está parado.
RECORD_ONLY_WHEN_MOVING_PARAMETER = 'record_only_when_moving'
DEFAULT_RECORD_ONLY_WHEN_MOVING = False


class TrajectoryRecorder(Node):
    """Graba los estados articulares por separado para cada trayectoria del ejecutor."""

    def __init__(self) -> None:
        """Crea el nodo, lee sus parámetros y crea las suscripciones."""
        super().__init__('trajectory_recorder')
        # Reto opcional de "ingesta inteligente": ignorar las muestras con el robot parado.
        self._record_only_when_moving = self.declare_parameter(
            RECORD_ONLY_WHEN_MOVING_PARAMETER, DEFAULT_RECORD_ONLY_WHEN_MOVING).value
        if self._record_only_when_moving:
            self.get_logger().info(
                'Ingesta inteligente activada: se ignoran las muestras con el robot parado')
        # Muestras guardadas: nombre de trayectoria -> lista de muestras.
        self._trajectories: Dict[str, List[JointSample]] = {}
        # Trayectoria que se está grabando (None si no se graba ninguna).
        self._active_trajectory: Optional[str] = None
        # Velocidades y tiempo de la muestra anterior: hacen falta para derivar
        # la velocidad y obtener la aceleración.
        self._previous_velocities: Optional[Dict[str, float]] = None
        self._previous_timestamp: Optional[float] = None

        output_directory = self.declare_parameter(
            OUTPUT_DIRECTORY_PARAMETER, DEFAULT_OUTPUT_DIRECTORY).value
        self._csv_writer = TrajectoryCsvWriter(Path(output_directory), ARM_JOINT_NAMES)

        self.create_subscription(
            JointState, JOINT_STATES_TOPIC, self._joint_state_callback, QUEUE_SIZE)
        self.create_subscription(
            String, CURRENT_TRAJECTORY_TOPIC, self._current_trajectory_callback,
            CURRENT_TRAJECTORY_QOS)
        self._kinematics_publisher = self.create_publisher(
            JointKinematics, JOINT_KINEMATICS_TOPIC, QUEUE_SIZE)

    def save_active_trajectory(self) -> None:
        """
        Guarda la trayectoria que se esté grabando, si hay alguna.

        Pensado para llamarse al cerrar el nodo: si se para a mitad de una
        trayectoria, se conserva en el CSV lo grabado hasta ese momento.
        """
        self._stop_trajectory()

    def _start_trajectory(self, name: str) -> None:
        """Empieza a grabar una trayectoria nueva, descartando datos previos con ese nombre."""
        self._trajectories[name] = []
        self._active_trajectory = name
        # Al inicio de una trayectoria no existe velocidad anterior.
        self._previous_velocities = None
        self._previous_timestamp = None
        self.get_logger().info(f"Grabando trayectoria '{name}'")

    def _stop_trajectory(self) -> None:
        """Deja de grabar la trayectoria activa y guarda sus muestras en un CSV."""
        if self._active_trajectory is None:
            return
        name = self._active_trajectory
        self._active_trajectory = None

        samples = self._trajectories[name]
        if not samples:
            self.get_logger().warning(f"Trayectoria '{name}' sin muestras: no se guarda CSV")
            return
        file_path = self._csv_writer.write(name, samples)
        self.get_logger().info(
            f"Trayectoria '{name}' terminada: {len(samples)} muestras guardadas en {file_path}")

    def _current_trajectory_callback(self, msg: String) -> None:
        """Inicia o detiene la grabación según la trayectoria anunciada por el ejecutor."""
        if msg.data == NO_TRAJECTORY:
            self._stop_trajectory()
        else:
            self._start_trajectory(msg.data)

    def _get_stamp(self, msg: JointState) -> Time:
        """
        Devuelve la marca de tiempo del mensaje.

        Si el stamp viene vacío, usa el reloj del nodo (que respeta el tiempo
        de simulación si use_sim_time está activo).
        """
        stamp = msg.header.stamp
        if stamp.sec == 0 and stamp.nanosec == 0:
            stamp = self.get_clock().now().to_msg()
        return stamp

    @staticmethod
    def _stamp_to_seconds(stamp: Time) -> float:
        """Convierte una marca de tiempo de ROS 2 a segundos en coma flotante."""
        return stamp.sec + stamp.nanosec * NANOSECONDS_TO_SECONDS

    def _publish_kinematics(
            self, trajectory_name: str, stamp: Time, sample: JointSample) -> None:
        """
        Publica una muestra guardada como mensaje JointKinematics.

        Se publica el stamp original (y no el float de la muestra) para no
        perder precisión al reconvertir los segundos a sec/nanosec.
        """
        msg = JointKinematics()
        msg.stamp = stamp
        msg.trajectory_name = trajectory_name
        msg.joint_names = list(ARM_JOINT_NAMES)
        # Los tres arrays siguen el orden de joint_names: el receptor empareja
        # cada valor con su articulación por índice.
        msg.positions = [sample.positions[joint] for joint in ARM_JOINT_NAMES]
        msg.velocities = [sample.velocities[joint] for joint in ARM_JOINT_NAMES]
        msg.accelerations = [sample.accelerations[joint] for joint in ARM_JOINT_NAMES]
        self._kinematics_publisher.publish(msg)

    def _is_moving(self, velocities: Dict[str, float]) -> bool:
        """Devuelve True si alguna articulación supera la velocidad umbral."""
        return any(abs(v) > MOVEMENT_VELOCITY_THRESHOLD for v in velocities.values())

    def _joint_state_callback(self, msg: JointState) -> None:
        """Procesa un mensaje JointState y guarda una muestra si hay una trayectoria activa."""
        if self._active_trajectory is None:
            return
        # Sin velocidades (o con tamaño inconsistente) no se puede calcular nada útil.
        if not msg.velocity or len(msg.velocity) != len(msg.name):
            return

        # Se asocia cada valor a su articulación por nombre y no por índice,
        # porque el orden de las articulaciones en el mensaje no está garantizado.
        all_positions = dict(zip(msg.name, msg.position))
        all_velocities = dict(zip(msg.name, msg.velocity))
        # Algunos mensajes de /joint_states pueden traer solo otras articulaciones
        # (por ejemplo la pinza); si falta alguna del brazo, el mensaje no sirve.
        if not all(joint in all_velocities for joint in ARM_JOINT_NAMES):
            return
        positions = {joint: all_positions[joint] for joint in ARM_JOINT_NAMES}
        velocities = {joint: all_velocities[joint] for joint in ARM_JOINT_NAMES}
        stamp = self._get_stamp(msg)
        timestamp = self._stamp_to_seconds(stamp)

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
            for joint in ARM_JOINT_NAMES
        }
        sample = JointSample(timestamp, positions, velocities, accelerations)
        self._trajectories[self._active_trajectory].append(sample)
        self._publish_kinematics(self._active_trajectory, stamp, sample)


def main() -> None:
    """Arranca el nodo grabador y lo mantiene escuchando hasta pulsar Ctrl+C."""
    # Sin el manejador de señales de rclpy, Ctrl+C solo lanza KeyboardInterrupt y
    # el contexto de ROS sigue activo hasta try_shutdown(). Así el aviso de
    # guardado del finally también llega a /rosout en lugar de dar un error.
    rclpy.init(signal_handler_options=SignalHandlerOptions.NO)
    recorder = TrajectoryRecorder()
    try:
        rclpy.spin(recorder)
    except (KeyboardInterrupt, ExternalShutdownException):
        # Ctrl+C, o el apagado que envía ros2 launch al terminar, es la forma
        # normal de parar el nodo: no es un error.
        pass
    finally:
        recorder.save_active_trajectory()
        recorder.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
