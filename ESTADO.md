# Estado de la Práctica 1 (UR3e · ROS 2 Jazzy)

Última actualización: 5/11/2026 · Plan original: <https://claude.ai/artifact/7TkGper7kgNUyFphY9Z1ov>

> Este fichero es para ir siguiendo el trabajo entre las dos. Cuando acabes algo, marca la casilla y haz commit del cambio junto con tu código.

## Resumen

- Todas las tareas de mínimos y opcionales (T1–T8) están hechas y unidas en `main`.
- Probado de principio a fin en la simulación del 203: el ejecutor mueve el robot, el grabador recibe `/current_trajectory`, guarda un CSV por trayectoria y publica `/joint_kinematics`.
- **Falta T9**: launch file, README, limpieza y conseguir que `colcon test` pase.

## Tareas

| Tarea | Quién | Estado |
|---|---|---|
| T0 Contrato de topics y comprobar `/joint_states` | las dos | ✅ |
| T1 Ejecutor + trayectoria Joint | Ane | ✅ |
| T2 Trayectoria Lineal | Ane | ✅ |
| T3 Trayectoria Circular | Ane | ✅ |
| T4 Grabador escucha `/current_trajectory` y filtra el brazo | Keltse | ✅ |
| T5 Un CSV por trayectoria | Keltse | ✅ |
| T6 Ingesta inteligente (umbral justificado) | Keltse | ✅ |
| T7 Paquete `practica1_interfaces` con `JointKinematics.msg` | Ane | ✅ |
| T8 Publicar `/joint_kinematics` desde el grabador | Keltse | ✅ |
| T9 Launch, README, limpieza, `colcon test` | las dos | ⏳ |

## Pendiente (T9)

### Keltse
- [x] Launch file `practica1.launch.py` (en el paquete del grabador): arranca el grabador y ejecuta las trayectorias en orden, una tras otra; al acabar la última se cierra todo. Argumentos: `trajectories` (por defecto `joint,lineal,circular`), `record_only_when_moving`, `output_directory`.
- [x] Grabador: cierra limpio con Ctrl+C y, si se para a mitad de una trayectoria, guarda en CSV lo grabado hasta ese momento.
- [x] `practica1_trajectory_recorder` pasa `colcon test`.
- [x] `package.xml` y `setup.py` del grabador completos (y quitadas dependencias que no usaba).

> **Ane:** para que el launch funcione he tocado tu `main()` en `trajectory_executor.py`. `ros2 launch` añade `--ros-args ...` a la línea de comandos y `argparse` fallaba con `unrecognized arguments`. Ahora se quitan con `rclpy.utilities.remove_ros_args` antes de leer la trayectoria. `ros2 run ... trajectory_executor circular` sigue funcionando igual.

### Ane
- [ ] `practica1_trajectory_executor` pasa `colcon test` (ver errores abajo).
- [ ] Completar `package.xml` y `setup.py` del ejecutor (`TODO` en descripción, maintainer, licencia).
- [ ] Revisar picos de velocidad: en la circular se midieron ~6.7 rad/s en `shoulder_pan_joint` y `wrist_3_joint`, por encima de los límites del UR3e (~3.14 rad/s base, ~6.28 rad/s muñecas). Puede ser cosa de la simulación, pero conviene mirarlo (¿bajar el factor de velocidad en MoveIt?).

### Las dos
- [ ] README: cómo compilar y ejecutar, arquitectura, formato del CSV y del mensaje, justificación del umbral.
- [ ] Prueba final de las tres trayectorias con el launch, con la ingesta activada y desactivada.
- [ ] Revisar que todos los commits salen con nuestro usuario de GitHub.
- [ ] **Nada de commits después de la fecha límite.**

## Errores de `colcon test` (5/11)

Se puede ver el detalle de cada paquete con `ament_flake8 .` y `ament_pep257 .` dentro de su carpeta.

| Código | Qué significa | Cómo se arregla |
|---|---|---|
| Q000 | Comillas dobles | El estilo de ROS 2 usa comillas simples: `'texto'` |
| E501 | Línea de más de 99 caracteres | Partir la línea |
| I100 / I201 | Orden de los imports | Primero la librería estándar, luego terceros (`rclpy`, mensajes), luego el propio paquete, en orden alfabético y con una línea en blanco entre grupos |
| E302 | Faltan 2 líneas en blanco antes de una clase | Añadirlas |
| W292 | Falta salto de línea al final del fichero | Añadirlo |
| E265 | Comentario de bloque sin espacio tras `#` | `# texto` |
| D213 | El resumen del docstring debe ir en la segunda línea | Abrir con `"""` y escribir el resumen en la línea siguiente |
| D406 / D407 / D413 | Secciones del docstring en formato Google (`Args:`) | ROS 2 espera formato NumPy (ver ejemplo) |

Ejemplo de docstring que pasa pep257:

```python
def write(self, name: str, samples: list) -> Path:
    """
    Guarda las muestras de una trayectoria en un CSV.

    Parameters
    ----------
    name : str
        Nombre de la trayectoria.

    Returns
    -------
    Path
        Ruta del fichero creado.

    """
```

Recuento por fichero:

| Paquete | Fichero | Errores |
|---|---|---|
| recorder (Keltse) | todos | ✅ ya pasa |
| executor (Ane) | `trajectory_executor.py` | 41 Q000, 3 I100, 2 I201, 2 E501, 1 E302, 1 W292, docstrings (D213, D406, D407, D413) |
| executor (Ane) | `control_robot.py` | 24 Q000, 2 I100, 1 E501, 1 E265 |

## Cómo está montado

```
Simulación + MoveIt ──/joint_states──────────────▶ trajectory_recorder ──/joint_kinematics──▶
        ▲                                               ▲         │
        │ acciones MoveIt                               │         └──▶ CSV por trayectoria
trajectory_executor ──/current_trajectory──────────────┘
```

| Topic | Tipo | Publica | Contenido |
|---|---|---|---|
| `/joint_states` | `sensor_msgs/JointState` | simulación | posición y velocidad de cada articulación |
| `/current_trajectory` | `std_msgs/String` | ejecutor | `joint`, `lineal`, `circular`, o `""` al terminar |
| `/joint_kinematics` | `practica1_interfaces/JointKinematics` | grabador | stamp, trayectoria, nombres, posiciones, velocidades, aceleraciones |

**Importante: QoS de `/current_trajectory`.** El publicador (ejecutor) y el suscriptor (grabador) usan los dos `RELIABLE` + `TRANSIENT_LOCAL` con profundidad 1. Si uno de los dos cambia, ROS 2 no los conecta y el grabador no graba nada (sale un aviso de `incompatible QoS ... DURABILITY`). `TRANSIENT_LOCAL` hace que el grabador reciba el último aviso aunque arranque después del ejecutor.

**Umbral de la ingesta inteligente** (`MOVEMENT_VELOCITY_THRESHOLD = 1e-4` rad/s). Medido en la simulación: con el robot parado todas las velocidades son exactamente 0.0; en movimiento la menor velocidad no nula fue 1.01e-3 rad/s. 1e-4 queda un orden de magnitud por debajo, así no se pierden el arranque ni la frenada. En la Joint, sin ingesta se guardaron 62 filas con el robot parado al final; con ingesta, 0. En el robot real habrá ruido de encoders y probablemente haga falta un umbral mayor.

## Cómo probarlo

```bash
# Windows
lab.bat iniciar
lab.bat sim 203

# dentro del contenedor (lab.bat terminal)
cd ~/ros_workspace
colcon build --symlink-install
source install/setup.bash

# Opción A, todo de una vez con el launch (las tres trayectorias seguidas):
ros2 launch practica1_trajectory_recorder practica1.launch.py record_only_when_moving:=true
# solo algunas:  ... trajectories:=lineal,circular

# Opción B, nodo a nodo:
# terminal 1: grabador (ingesta inteligente opcional)
ros2 run practica1_trajectory_recorder trajectory_recorder --ros-args -p record_only_when_moving:=true
# terminal 2: ver el mensaje propio
ros2 topic echo /joint_kinematics
# terminal 3: ejecutar una trayectoria (joint | lineal | circular)
ros2 run practica1_trajectory_executor trajectory_executor circular
```

Los CSV se guardan en `ros_workspace/trajectory_data/` (visible también desde Windows).

## Avisos

- **Ejecutar `lab.bat` desde la carpeta correcta del repositorio.** Si el contenedor se arrancó desde otra carpeta, dentro aparece un `ros_workspace` vacío. Se comprueba con `docker inspect ros2_mucsi_26_27-main-desktop-1 --format "{{range .Mounts}}{{.Source}}{{end}}"`.
- **Al parar nodos, comprobar que no quedan procesos vivos** (`ps aux | grep trajectory`). Si queda un grabador antiguo, se duplican los mensajes en `/joint_kinematics`.
- **Hacer `git pull` en `main` antes de crear una rama nueva.** `trajectory_executor.py` se tocó para el cambio de QoS (commit `988af29`).
