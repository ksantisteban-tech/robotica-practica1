"""
Lanza el grabador y ejecuta las trayectorias pedidas una detrás de otra.

Uso (con la simulación ya lanzada):
    ros2 launch practica1_trajectory_recorder practica1.launch.py
    ros2 launch practica1_trajectory_recorder practica1.launch.py \
        trajectories:=circular record_only_when_moving:=true
"""

from typing import List

from launch import LaunchContext, LaunchDescription
from launch.action import Action
from launch.actions import DeclareLaunchArgument, EmitEvent, OpaqueFunction
from launch.actions import RegisterEventHandler
from launch.event_handlers import OnProcessExit
from launch.events import Shutdown
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node

RECORDER_PACKAGE = 'practica1_trajectory_recorder'
EXECUTOR_PACKAGE = 'practica1_trajectory_executor'
# Trayectorias que entiende el ejecutor (deben coincidir con su argparse).
VALID_TRAJECTORIES = ('joint', 'lineal', 'circular')
# Argumento con la lista de trayectorias a ejecutar, separadas por comas y en orden.
TRAJECTORIES_ARGUMENT = 'trajectories'
TRAJECTORY_SEPARATOR = ','
RECORD_ONLY_WHEN_MOVING_ARGUMENT = 'record_only_when_moving'
OUTPUT_DIRECTORY_ARGUMENT = 'output_directory'
# Vacío significa "usar la carpeta por defecto del grabador", así no se
# duplica esa ruta aquí.
USE_RECORDER_DEFAULT = ''


def _parse_trajectories(value: str) -> List[str]:
    """
    Convierte 'joint,lineal' en ['joint', 'lineal'] y valida cada nombre.

    Se valida aquí para fallar antes de mover el robot, en lugar de que
    el ejecutor falle a mitad de la secuencia.
    """
    names = [name.strip() for name in value.split(TRAJECTORY_SEPARATOR) if name.strip()]
    if not names:
        raise RuntimeError(f"'{TRAJECTORIES_ARGUMENT}' no puede estar vacío")
    invalid = [name for name in names if name not in VALID_TRAJECTORIES]
    if invalid:
        raise RuntimeError(
            f'Trayectorias no válidas: {invalid}. Opciones: {list(VALID_TRAJECTORIES)}')
    return names


def _create_nodes(context: LaunchContext) -> List[Action]:
    """
    Crea el grabador y un ejecutor por trayectoria, encadenados en orden.

    El ejecutor hace una sola trayectoria y termina, así que cada ejecutor
    arranca cuando acaba el anterior. Al acabar el último se apaga todo el
    launch, lo que también cierra el grabador (que guarda lo que tenga activo).
    """
    trajectories = _parse_trajectories(
        LaunchConfiguration(TRAJECTORIES_ARGUMENT).perform(context))

    recorder_parameters = {
        RECORD_ONLY_WHEN_MOVING_ARGUMENT: LaunchConfiguration(RECORD_ONLY_WHEN_MOVING_ARGUMENT),
    }
    output_directory = LaunchConfiguration(OUTPUT_DIRECTORY_ARGUMENT).perform(context)
    if output_directory != USE_RECORDER_DEFAULT:
        recorder_parameters[OUTPUT_DIRECTORY_ARGUMENT] = output_directory

    recorder = Node(
        package=RECORDER_PACKAGE,
        executable='trajectory_recorder',
        parameters=[recorder_parameters],
        output='screen',
    )
    executors = [
        Node(
            package=EXECUTOR_PACKAGE,
            executable='trajectory_executor',
            arguments=[trajectory],
            output='screen',
        )
        for trajectory in trajectories
    ]

    actions: List[Action] = [recorder, executors[0]]
    for previous, following in zip(executors, executors[1:]):
        actions.append(RegisterEventHandler(
            OnProcessExit(target_action=previous, on_exit=[following])))
    actions.append(RegisterEventHandler(OnProcessExit(
        target_action=executors[-1],
        on_exit=[EmitEvent(event=Shutdown(reason='Trayectorias terminadas'))],
    )))
    return actions


def generate_launch_description() -> LaunchDescription:
    """Declara los argumentos del launch y delega la creación de nodos."""
    return LaunchDescription([
        DeclareLaunchArgument(
            TRAJECTORIES_ARGUMENT,
            default_value=TRAJECTORY_SEPARATOR.join(VALID_TRAJECTORIES),
            description='Trayectorias a ejecutar en orden, separadas por comas',
        ),
        DeclareLaunchArgument(
            RECORD_ONLY_WHEN_MOVING_ARGUMENT,
            default_value='false',
            description='Ingesta inteligente: no guardar muestras con el robot parado',
        ),
        DeclareLaunchArgument(
            OUTPUT_DIRECTORY_ARGUMENT,
            default_value=USE_RECORDER_DEFAULT,
            description='Carpeta de los CSV (vacío: la del grabador por defecto)',
        ),
        OpaqueFunction(function=_create_nodes),
    ])
