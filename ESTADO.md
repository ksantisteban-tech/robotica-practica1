# Estado de la Práctica 1 (UR3e · ROS 2 Jazzy)

Última actualización: 9/11/2026 · Plan original: <https://claude.ai/artifact/7TkGper7kgNUyFphY9Z1ov>

> Este fichero es para ir siguiendo el trabajo en pareja. Cuando acabes algo, marca la casilla y haz commit del cambio junto con tu código.

## Resumen

- Todas las tareas de mínimos y opcionales (T1–T8) están hechas y unidas en `main`.
- Prueba final completa el 8/11 sobre `main` (commit `17a4043`), en la simulación del 203 (detalle abajo).
- Los dos paquetes pasan `colcon test`.
- `package.xml` y `setup.py` de los dos paquetes están completos.
- **Queda** confirmar la fecha límite y no hacer commits después.

## Prueba final (8/11)

| Comprobación | Resultado |
|---|---|
| `colcon build` (5 paquetes) | ✅ |
| Launch con las 3 trayectorias, sin ingesta inteligente | ✅ Joint y Circular a la primera. La Lineal se abortó una vez porque la simulación se congeló 5,6 s (ver README, «Limitaciones conocidas»); al repetirla funcionó |
| Launch con ingesta inteligente | ✅ 0 muestras con el robot parado (sin ella: 66 en la Joint, 54 en la Lineal y 153 en la Circular) |
| `ros2 topic echo /joint_kinematics` | ✅ mensaje completo |
| `rqt_graph` | ✅ coincide con el esquema del README (para ver `/current_trajectory` sin el ejecutor vivo, desmarcar *Hide: Dead sinks*) |
| Ctrl+C a mitad de una trayectoria | ✅ guarda lo grabado hasta ese momento, sin trazas ni avisos |
| `colcon test` en los dos paquetes | ✅ |

## Tareas

| Tarea | Quién | Estado |
|---|---|---|
| T0 Contrato de topics y comprobar `/joint_states` | conjunta | ✅ |
| T1 Ejecutor + trayectoria Joint | Ane | ✅ |
| T2 Trayectoria Lineal | Ane | ✅ |
| T3 Trayectoria Circular | Ane | ✅ |
| T4 Grabador escucha `/current_trajectory` y filtra el brazo | Keltse | ✅ |
| T5 Un CSV por trayectoria | Keltse | ✅ |
| T6 Ingesta inteligente (umbral justificado) | Keltse | ✅ |
| T7 Paquete `practica1_interfaces` con `JointKinematics.msg` | Ane | ✅ |
| T8 Publicar `/joint_kinematics` desde el grabador | Keltse | ✅ |
| T9 Launch, README, limpieza, `colcon test` | conjunta | ✅ |

## Pendiente (T9)

### Keltse
- [x] Launch file `practica1.launch.py` (en el paquete del grabador): arranca el grabador y ejecuta las trayectorias en orden, una tras otra; al acabar la última se cierra todo. Argumentos: `trajectories` (por defecto `joint,lineal,circular`), `record_only_when_moving`, `output_directory`.
- [x] Grabador: cierra limpio con Ctrl+C y, si se para a mitad de una trayectoria, guarda en CSV lo grabado hasta ese momento.
- [x] `practica1_trajectory_recorder` pasa `colcon test`.
- [x] `package.xml` y `setup.py` del grabador completos (y quitadas dependencias que no usaba).
- [x] Grabador: quitado el aviso `Failed to publish log message to rosout` al pulsar Ctrl+C. `rclpy.init` se llama sin su manejador de señales, así que el contexto de ROS sigue activo mientras se guarda la trayectoria.

> **Ane:** para que el launch funcione he tocado tu `main()` en `trajectory_executor.py`. `ros2 launch` añade `--ros-args ...` a la línea de comandos y `argparse` fallaba con `unrecognized arguments`. Ahora se quitan con `rclpy.utilities.remove_ros_args` antes de leer la trayectoria. `ros2 run ... trajectory_executor circular` sigue funcionando igual.

### Ane
- [x] `practica1_trajectory_executor` pasa `colcon test`. Después de tu commit del 8/11 quedaban 17 errores de docstrings y de una línea larga. Los arregló Keltse (solo docstrings en formato NumPy, sin tocar la lógica).
- [x] Completar `package.xml` y `setup.py` del ejecutor (descripción y maintainer; lo hizo Keltse).
- [x] Revisar picos de velocidad. Con los CSV del 8/11 son cosa de la simulación: en la Joint la mediana del codo es 0,31 rad/s, pero hay 34 muestras sueltas de 1985 por encima de 3,14 rad/s (máximo 11,4 rad/s). En el máximo, la posición salta 0,009 rad en 0,7 ms y las muestras de alrededor están a menos de 0,4 rad/s. Está en «Limitaciones conocidas» del README; no se cambia `FACTOR_ESCALA`.
- [ ] Opcional, sin resolver: al cerrarse, el ejecutor a veces escribe `The following exception was never retrieved: cannot use Destroyable because destruction was requested` (2 de 6 ejecuciones el 9/11). El proceso termina bien. Se probó a esperar al hilo del executor con `join()` antes de `destroy_node()` y siguió saliendo (1 de 6), así que se descartó ese cambio.

### Conjunto
- [x] README: cómo compilar y ejecutar, arquitectura, formato del CSV y del mensaje, justificación del umbral y limitaciones.
- [x] Prueba final de las tres trayectorias con el launch, con la ingesta activada y desactivada (8/11).
- [x] Revisar que todos los commits salen con nuestro usuario de GitHub. A 9/11 solo hay dos autores (`k.santisteban@opendeusto.es` y `aizpuru.ane@gmail.com`) y ningún `Co-Authored-By`.
- [ ] **Nada de commits después de la fecha límite.**

## Errores de `colcon test` (5/11, ya corregidos)

> A 9/11 los dos paquetes pasan. Esta sección se queda como referencia de estilo para la Práctica 2.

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
| recorder (Keltse) | todos | ✅ pasa |
| executor (Ane) | `trajectory_executor.py` | 5/11: 41 Q000, 3 I100, 2 I201, 2 E501, 1 E302, 1 W292, docstrings (D213, D406, D407, D413) · ✅ pasa desde el 9/11 |
| executor (Ane) | `control_robot.py` | 5/11: 24 Q000, 2 I100, 1 E501, 1 E265 · ✅ pasa desde el 9/11 |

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
