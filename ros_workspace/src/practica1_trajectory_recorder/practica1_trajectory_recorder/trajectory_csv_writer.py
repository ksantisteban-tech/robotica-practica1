"""Escritura en CSV de las muestras cinemáticas de una trayectoria."""

import csv
from datetime import datetime
from pathlib import Path
from typing import List, Sequence

from practica1_trajectory_recorder.joint_sample import JointSample

# Fecha y hora que se añade al nombre del fichero para no sobrescribir ejecuciones anteriores.
FILE_TIMESTAMP_FORMAT = '%Y%m%d_%H%M%S'
CSV_EXTENSION = '.csv'


class TrajectoryCsvWriter:
    """
    Guarda las muestras de cada trayectoria en un fichero CSV propio.

    Cada fila es un instante: tiempo absoluto, tiempo desde el inicio de la
    trayectoria y posición, velocidad y aceleración de cada articulación.
    """

    def __init__(self, output_directory: Path, joint_names: Sequence[str]) -> None:
        """
        Configura el escritor.

        Parameters
        ----------
        output_directory : Path
            Carpeta donde se crean los ficheros (se crea si no existe).
        joint_names : Sequence[str]
            Articulaciones a guardar; fija el orden de las columnas.

        """
        self._output_directory = output_directory
        self._joint_names = tuple(joint_names)

    def write(self, trajectory_name: str, samples: List[JointSample]) -> Path:
        """
        Escribe las muestras en '<carpeta>/<trayectoria>_<fecha>.csv'.

        Parameters
        ----------
        trajectory_name : str
            Nombre de la trayectoria, usado como prefijo del fichero.
        samples : List[JointSample]
            Muestras en orden temporal; no puede estar vacía.

        Returns
        -------
        Path
            Ruta del fichero creado.

        """
        self._output_directory.mkdir(parents=True, exist_ok=True)
        creation_time = datetime.now().strftime(FILE_TIMESTAMP_FORMAT)
        file_name = f'{trajectory_name}_{creation_time}{CSV_EXTENSION}'
        file_path = self._output_directory / file_name

        # El tiempo relativo al inicio facilita comparar y graficar trayectorias
        # entre sí, ya que el timestamp absoluto es un número muy grande.
        start_time = samples[0].timestamp
        # newline='' evita que el módulo csv escriba líneas en blanco extra
        # (lo exige su documentación).
        with file_path.open('w', newline='') as csv_file:
            csv_writer = csv.writer(csv_file)
            csv_writer.writerow(self._build_header())
            for sample in samples:
                csv_writer.writerow(self._build_row(sample, start_time))
        return file_path

    def _build_header(self) -> List[str]:
        """Devuelve los nombres de columna, en el mismo orden que _build_row."""
        header = ['timestamp', 'time_from_start']
        for joint in self._joint_names:
            header.extend([f'{joint}_position', f'{joint}_velocity', f'{joint}_acceleration'])
        return header

    def _build_row(self, sample: JointSample, start_time: float) -> List[float]:
        """Convierte una muestra en una fila del CSV."""
        row = [sample.timestamp, sample.timestamp - start_time]
        for joint in self._joint_names:
            row.extend([
                sample.positions[joint],
                sample.velocities[joint],
                sample.accelerations[joint],
            ])
        return row
