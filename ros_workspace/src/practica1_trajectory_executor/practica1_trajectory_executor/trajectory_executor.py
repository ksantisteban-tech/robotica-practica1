"""Nodo ROS 2 encargado de ejecutar trayectorias del robot UR3e."""

from math import pi

import rclpy
from std_msgs.msg import String

from practica1_trajectory_executor.control_robot import ControlRobot


TRAJECTORY_TOPIC = "/current_trajectory"
PUBLISHER_QUEUE_SIZE = 10

JOINT_START = [
    0.0,        # shoulder_pan_joint
    -pi / 2,    # shoulder_lift_joint
    0.0,        # elbow_joint
    -pi / 2,    # wrist_1_joint
    0.0,        # wrist_2_joint
    0.0,        # wrist_3_joint
]
JOINT_END = [
    0.0,
    -pi / 2,
    -pi / 2,
    -pi / 2,
    pi / 2,
    0.0,
]


class TrajectoryExecutor(ControlRobot):
    """Ejecuta trayectorias y comunica cuál se encuentra activa."""

    def __init__(self) -> None:
        """Inicializa el control del robot y el publicador de trayectorias."""
        super().__init__()

        self.trajectory_publisher = self.create_publisher(
            String,
            TRAJECTORY_TOPIC,
            PUBLISHER_QUEUE_SIZE,
        )

    def _publish_trajectory(self, trajectory_name: str) -> None:
        """Publica el identificador de la trayectoria activa.

        Args:
            trajectory_name: Nombre de la trayectoria o cadena vacía cuando no existe ninguna trayectoria activa.
        """
        message = String()
        message.data = trajectory_name

        self.trajectory_publisher.publish(message)

        self.get_logger().info(
            f"Estado de trayectoria publicado: '{trajectory_name}'"
        )

    def execute_joint(self) -> bool:
        """Ejecuta una trayectoria articular entre dos configuraciones conocidas.

        Returns:
            True si el movimiento se completa correctamente.
            False si MoveIt informa de un fallo.
        """
        self.get_logger().info("Situando el robot en la posición inicial")

        # Posicionamiento previo (no forma parte de la trayectoria registrada)
        if not self.mover_articulaciones(JOINT_START, wait=True):
            self.get_logger().error(
                "No se ha podido alcanzar la configuración inicial"
            )
            return False

        self.get_logger().info("Iniciando trayectoria Joint")
        self._publish_trajectory("joint")

        try:
            success = self.mover_articulaciones(JOINT_END, wait=True)

            if success:
                self.get_logger().info(
                    "Trayectoria Joint completada correctamente"
                )
            else:
                self.get_logger().error(
                    "No se ha podido completar la trayectoria Joint"
                )

            return success

        finally:
            # Comunicar el fin de la trayectoria (incluso si ocurre un error)
            self._publish_trajectory("")

    def shutdown(self) -> None:
        """Detiene el ejecutor ROS 2 y libera los recursos del nodo."""
        self.ejecutor.shutdown()
        self.destroy_node()


def main(args: list[str] | None = None) -> None:
    """Inicializa ROS 2, ejecuta la trayectoria y cierra el nodo."""
    rclpy.init(args=args)

    executor: TrajectoryExecutor | None = None

    try:
        executor = TrajectoryExecutor()
        executor.execute_joint()

    finally:
        if executor is not None:
            executor.shutdown()

        rclpy.try_shutdown()


if __name__ == "__main__":
    main()