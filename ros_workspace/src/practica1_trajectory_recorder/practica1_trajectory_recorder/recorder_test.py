
"""Prueba manual del TrajectoryRecorder."""

import threading
import time

import rclpy
from rclpy.executors import SingleThreadedExecutor

from practica1_trajectory_recorder.trajectory_recorder import (
    TrajectoryRecorder,
)

# Duración de la grabación de prueba.
RECORDING_SECONDS = 10.0


def main() -> None:
    """Graba el movimiento y muestra un resumen de los datos obtenidos."""
    rclpy.init()

    recorder = TrajectoryRecorder()
    executor = SingleThreadedExecutor()
    executor.add_node(recorder)

    spin_thread = threading.Thread(
        target=executor.spin,
        daemon=True,
    )

    try:
        spin_thread.start()

        recorder.start_trajectory("test")
        print(
            f"Grabando {RECORDING_SECONDS} s: "
            "mueve el robot desde RViz..."
        )

        time.sleep(RECORDING_SECONDS)
        recorder.stop_trajectory()

        samples = recorder.get_samples("test")
        print(f"Muestras guardadas: {len(samples)}")

        
        if len(samples) >= 2:
            # Buscar la muestra con mayor velocidad absoluta.
            velocity_peak = max(
                (
                    (abs(value), sample.timestamp, joint, value, index)
                    for index, sample in enumerate(samples)
                    for joint, value in sample.velocities.items()
                ),
                key=lambda item: item[0],
            )

            print("\nPico de velocidad:")
            print(f"Articulación: {velocity_peak[2]}")
            print(f"Valor: {velocity_peak[3]:.4f} rad/s")
            print(f"Tiempo: {velocity_peak[1]:.6f} s")

            # Buscar la muestra con mayor aceleración absoluta.
            acceleration_peak = max(
                (
                    (abs(value), sample.timestamp, joint, value, index)
                    for index, sample in enumerate(samples)
                    for joint, value in sample.accelerations.items()
                ),
                key=lambda item: item[0],
            )

            print("\nPico de aceleración:")
            print(f"Articulación: {acceleration_peak[2]}")
            print(f"Valor: {acceleration_peak[3]:.4f} rad/s²")
            print(f"Tiempo: {acceleration_peak[1]:.6f} s")

            # Comprobar los intervalos entre marcas de tiempo.
            intervals = [
                samples[i].timestamp - samples[i - 1].timestamp
                for i in range(1, len(samples))
            ]

            print(f"\nIntervalo mínimo: {min(intervals):.8f} s")
            print(f"Intervalo máximo: {max(intervals):.8f} s")


        if samples:
            print(f"Primera muestra: {samples[0]}")
            print(f"Última muestra:  {samples[-1]}")

            max_velocity = max(
                (
                    abs(value)
                    for sample in samples
                    for value in sample.velocities.values()
                ),
                default=0.0,
            )

            max_acceleration = max(
                (
                    abs(value)
                    for sample in samples
                    for value in sample.accelerations.values()
                ),
                default=0.0,
            )

            print(f"Velocidad máxima: {max_velocity:.4f} rad/s")
            print(
                f"Aceleración máxima: {max_acceleration:.4f} rad/s²"
            )
        else:
            print("No se han registrado muestras.")

    finally:
        # Detener el ejecutor antes de destruir el nodo.
        executor.shutdown()
        if spin_thread.is_alive():
            spin_thread.join()

        recorder.destroy_node()

        if rclpy.ok():
            rclpy.try_shutdown()


if __name__ == "__main__":
    main()
