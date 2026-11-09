"""Nodo ROS 2 encargado de ejecutar trayectorias del robot UR3e."""

import argparse
import copy
from math import cos, pi, sin
import sys

from practica1_trajectory_executor.control_robot import ControlRobot

import rclpy
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy
from rclpy.utilities import remove_ros_args

from std_msgs.msg import String


TRAJECTORY_TOPIC = '/current_trajectory'
# Debe coincidir con la QoS del suscriptor del grabador: si el grabador pide
# TRANSIENT_LOCAL y aquí se publica VOLATILE, ROS 2 no los conecta.
# Con TRANSIENT_LOCAL el último aviso se entrega también a un grabador que
# arranque después de publicarlo.
TRAJECTORY_QOS = QoSProfile(
    depth=1,
    reliability=ReliabilityPolicy.RELIABLE,
    durability=DurabilityPolicy.TRANSIENT_LOCAL,
)

# Posición inicial común
START_POSITION = [
    0.0,
    -pi / 2,
    -pi / 2,
    -pi / 2,
    pi / 2,
    0.0,
]

# Trayectoria joint
JOINT_END = [
    0.0,        # shoulder_pan_joint
    -pi / 2,    # shoulder_lift_joint
    0.0,        # elbow_joint
    -pi / 2,    # wrist_1_joint
    0.0,        # wrist_2_joint
    0.0,        # wrist_3_joint
]

# Trayectoria lineal
LINEAR_DISTANCE = 0.15  # Desplazamiento en metros

# Trayectoria circular
CIRCULAR_RADIUS = 0.06
CIRCULAR_NUM_POINTS = 36


class TrajectoryExecutor(ControlRobot):
    """Ejecuta trayectorias y comunica cuál se encuentra activa."""

    def __init__(self) -> None:
        """Inicializa el control del robot y el publicador de trayectorias."""
        super().__init__()

        self.trajectory_publisher = self.create_publisher(
            String,
            TRAJECTORY_TOPIC,
            TRAJECTORY_QOS,
        )

    def _publish_trajectory(self, trajectory_name: str) -> None:
        """
        Publica el identificador de la trayectoria activa.

        Parameters
        ----------
        trajectory_name : str
            Nombre de la trayectoria o cadena vacía cuando no existe
            ninguna trayectoria activa.

        """
        message = String()
        message.data = trajectory_name

        self.trajectory_publisher.publish(message)

        self.get_logger().info(
            f"Estado de trayectoria publicado: '{trajectory_name}'"
        )

    def execute_joint(self) -> bool:
        """
        Ejecuta una trayectoria articular.

        El movimiento se realiza entre dos configuraciones conocidas.

        Returns
        -------
        bool
            True si el movimiento se completa correctamente, False si
            MoveIt informa de un fallo.

        """
        self.get_logger().info('Situando el robot en la posición inicial')

        # Posicionamiento previo (no forma parte de la trayectoria registrada)
        if not self.mover_articulaciones(START_POSITION, wait=True):
            self.get_logger().error(
                'No se ha podido alcanzar la configuración inicial'
            )
            return False

        self.get_logger().info('Iniciando trayectoria Joint')
        self._publish_trajectory('joint')

        try:
            success = self.mover_articulaciones(JOINT_END, wait=True)

            if success:
                self.get_logger().info(
                    'Trayectoria Joint completada correctamente'
                )
            else:
                self.get_logger().error(
                    'No se ha podido completar la trayectoria Joint'
                )

            return success

        finally:
            # Comunicar el fin de la trayectoria (incluso si ocurre un error)
            self._publish_trajectory('')

    def execute_linear(self) -> bool:
        """
        Ejecuta una trayectoria cartesiana lineal en el eje X.

        Returns
        -------
        bool
            True si la trayectoria se completa correctamente, False si
            MoveIt informa de un fallo.

        """
        self.get_logger().info('Situando el robot en la posición inicial')

        # Situar el robot en una configuración conocida antes de registrar.
        if not self.mover_articulaciones(START_POSITION, wait=True):
            self.get_logger().error(
                'No se ha podido alcanzar la configuración inicial'
            )
            return False

        # Obtener la pose inicial y calcular el destino cartesiano.
        # pose_final = self.pose_actual()
        # pose_final.position.x += LINEAR_DISTANCE

        pose_inicial = self.pose_actual()

        self.get_logger().info(
            f'Pose inicial: '
            f'x={pose_inicial.position.x:.4f}, '
            f'y={pose_inicial.position.y:.4f}, '
            f'z={pose_inicial.position.z:.4f}'
        )

        self.get_logger().info(
            f'Articulaciones actuales: {self.articulaciones_actuales()}'
        )

        pose_final = self.pose_actual()
        pose_final.position.x += LINEAR_DISTANCE

        self.get_logger().info(
            f'Pose final: '
            f'x={pose_final.position.x:.4f}, '
            f'y={pose_final.position.y:.4f}, '
            f'z={pose_final.position.z:.4f}'
        )

        self.get_logger().info('Iniciando trayectoria Lineal')
        self._publish_trajectory('lineal')

        try:
            success = self.mover_trayectoria([pose_final], wait=True)

            if success:
                self.get_logger().info(
                    'Trayectoria Lineal completada correctamente'
                )
            else:
                self.get_logger().error(
                    'No se ha podido completar la trayectoria Lineal'
                )

            return success

        finally:
            # Indicar que ya no hay ninguna trayectoria activa.
            self._publish_trajectory('')

    def execute_circular(self) -> bool:
        """
        Ejecuta una trayectoria cartesiana circular en el plano XY.

        La trayectoria comienza y termina en la misma posición,
        manteniendo constante la orientación del efector.

        Returns
        -------
        bool
            True si la trayectoria se completa correctamente, False si
            MoveIt informa de un fallo.

        """
        self.get_logger().info('Situando el robot en la posición inicial')

        # Posicionamiento previo (no forma parte de la trayectoria registrada).
        if not self.mover_articulaciones(START_POSITION, wait=True):
            self.get_logger().error(
                'No se ha podido alcanzar la configuración inicial'
            )
            return False

        pose_inicial = self.pose_actual()

        # Centro de la circunferencia, desplazado en X respecto al inicio.
        centro_x = pose_inicial.position.x - CIRCULAR_RADIUS
        centro_y = pose_inicial.position.y

        poses = []

        for i in range(1, CIRCULAR_NUM_POINTS + 1):
            theta = 2 * pi * i / CIRCULAR_NUM_POINTS

            # Crear una pose independiente para no llamar a pose_actual()
            # en cada iteración
            pose = copy.deepcopy(pose_inicial)
            pose.position.x = centro_x + CIRCULAR_RADIUS * cos(theta)
            pose.position.y = centro_y + CIRCULAR_RADIUS * sin(theta)
            pose.position.z = pose_inicial.position.z
            pose.orientation = pose_inicial.orientation

            poses.append(pose)

        self.get_logger().info('Iniciando trayectoria Circular')
        self._publish_trajectory('circular')

        try:
            success = self.mover_trayectoria(poses, wait=True)

            if success:
                self.get_logger().info(
                    'Trayectoria Circular completada correctamente'
                )
            else:
                self.get_logger().error(
                    'No se ha podido completar la trayectoria Circular'
                )

            return success

        finally:
            self._publish_trajectory('')

    def shutdown(self) -> None:
        """Detiene el ejecutor ROS 2 y libera los recursos del nodo."""
        self.ejecutor.shutdown()
        self.destroy_node()


def main(args: list[str] | None = None) -> None:
    """Inicializa ROS 2 y ejecuta la trayectoria seleccionada."""
    parser = argparse.ArgumentParser(
        description='Ejecutor de trayectorias del robot UR3e'
    )
    parser.add_argument(
        'trajectory',
        choices=['joint', 'lineal', 'circular'],
        help='Tipo de trayectoria que se desea ejecutar',
    )

    # ros2 launch añade argumentos propios de ROS (--ros-args ...) que argparse
    # no conoce: se quitan antes de leer los nuestros. argv[0] es el programa.
    argv = remove_ros_args(sys.argv if args is None else args)
    parsed_args = parser.parse_args(argv[1:])

    rclpy.init(args=args)
    executor: TrajectoryExecutor | None = None

    try:
        executor = TrajectoryExecutor()

        if parsed_args.trajectory == 'joint':
            executor.execute_joint()
        elif parsed_args.trajectory == 'lineal':
            executor.execute_linear()
        elif parsed_args.trajectory == 'circular':
            executor.execute_circular()

    finally:
        if executor is not None:
            executor.shutdown()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
