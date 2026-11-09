# Práctica 1: datos cinemáticos del UR3e con ROS 2

Extracción de la posición, velocidad y aceleración de las articulaciones del robot UR3e (simulado) mientras ejecuta tres trayectorias: **Joint**, **Lineal** y **Circular**. Los datos se guardan en un CSV por trayectoria y se publican en tiempo real con un mensaje ROS 2 propio.

Robótica y Automatización Inteligente · MUCSI · Universidad de Deusto · ROS 2 Jazzy

> Las instrucciones del entorno Docker del profesor (instalación, `lab.bat`/`lab.sh`, simulación) están en [README_ENTORNO.md](README_ENTORNO.md).

## Qué cubre

| Requisito del enunciado | Dónde se resuelve |
|---|---|
| Suscriptor al estado de las articulaciones | `TrajectoryRecorder` se suscribe a `/joint_states` |
| 3 trayectorias Joint, Lineal y Circular | `TrajectoryExecutor`: `execute_joint`, `execute_linear`, `execute_circular` |
| Posición, velocidad y aceleración con marca de tiempo, separadas por trayectoria | Un CSV por trayectoria en `ros_workspace/trajectory_data/` |
| *Opcional:* mensaje `.msg` propio | `practica1_interfaces/msg/JointKinematics.msg`, publicado en `/joint_kinematics` |
| *Opcional:* ingesta inteligente | Parámetro `record_only_when_moving`: descarta las muestras con el robot parado |
| Calidad de código | POO, docstrings, type hints, constantes con nombre; `colcon test` (flake8 y pep257) |

## Paquetes

| Paquete | Tipo | Contenido |
|---|---|---|
| [`practica1_trajectory_executor`](ros_workspace/src/practica1_trajectory_executor) | ament_python | Nodo que mueve el robot con MoveIt y anuncia qué trayectoria ejecuta |
| [`practica1_trajectory_recorder`](ros_workspace/src/practica1_trajectory_recorder) | ament_python | Nodo que graba los datos, escribe los CSV y publica `/joint_kinematics`. Incluye el launch de la práctica |
| [`practica1_interfaces`](ros_workspace/src/practica1_interfaces) | ament_cmake | Mensaje `JointKinematics` (los `.msg` solo se pueden generar desde un paquete CMake) |

## Arquitectura

El ejecutor y el grabador se comunican exclusivamente mediante topics. El ejecutor utiliza las acciones y servicios de MoveIt 2 para planificar y ejecutar los movimientos, mientras que el grabador recibe los estados articulares y los almacena de forma independiente.

```
 Simulación UR3e + MoveIt ──── /joint_states ─────────────▶ trajectory_recorder ── /joint_kinematics ──▶
            ▲                                                   ▲          │
            │ MoveIt (planificación y ejecución)                │          └──▶ CSV por trayectoria
   trajectory_executor ──────── /current_trajectory ────────────┘
```

| Topic | Tipo | Publica | Contenido |
|---|---|---|---|
| `/joint_states` | `sensor_msgs/JointState` | simulación | posición y velocidad de cada articulación |
| `/current_trajectory` | `std_msgs/String` | ejecutor | `joint`, `lineal` o `circular` al empezar; `""` al terminar |
| `/joint_kinematics` | `practica1_interfaces/JointKinematics` | grabador | una muestra completa por mensaje |

Con `rqt_graph` se ve exactamente este esquema.

### Ejecutor de trayectorias

Antes de cada trayectoria el robot va a una posición inicial común; ese movimiento **no** se graba, porque se anuncia la trayectoria justo después de llegar.

- **Joint:** movimiento en espacio articular entre dos configuraciones (`mover_articulaciones`).
- **Lineal:** recta cartesiana de 15 cm en X con `compute_cartesian_path`.
- **Circular:** circunferencia de 6 cm de radio en el plano XY, aproximada con 36 waypoints calculados con seno y coseno y manteniendo la orientación del efector.

### Grabador

Por cada mensaje de `/joint_states` con una trayectoria activa:

1. Se quedan solo las 6 articulaciones del brazo, emparejadas **por nombre** (el orden en el mensaje no está garantizado y también aparece la pinza).
2. La **aceleración** se calcula derivando numéricamente la velocidad entre dos mensajes consecutivos: `a = (v₂ − v₁) / (t₂ − t₁)`. La primera muestra de cada trayectoria se descarta porque no tiene velocidad anterior, y también las de timestamp repetido (evita dividir por cero).
3. La **marca de tiempo** es la del propio mensaje (`header.stamp`); si viniera vacía se usa el reloj del nodo, que respeta `use_sim_time`.
4. La muestra se guarda en memoria y se publica en `/joint_kinematics`. Al recibir `""` se escribe el CSV de esa trayectoria. Si se cierra el nodo a mitad de una trayectoria, se guarda lo grabado hasta ese momento.

**QoS de `/current_trajectory`:** publicador y suscriptor usan `RELIABLE` + `TRANSIENT_LOCAL`, así el grabador recibe el último aviso aunque arranque después que el ejecutor. Tienen que coincidir: si uno pide `TRANSIENT_LOCAL` y el otro ofrece `VOLATILE`, ROS 2 no los conecta.

### Ingesta inteligente

Con `record_only_when_moving:=true` solo se guardan las muestras en las que alguna articulación supera `MOVEMENT_VELOCITY_THRESHOLD = 1e-4` rad/s.

El umbral se eligió midiendo la simulación:

| Situación | Resultado |
|---|---|
| Robot parado (10 s, 4834 mensajes) | todas las velocidades son exactamente 0.0 |
| En movimiento (trayectoria circular) | la menor velocidad no nula fue 1.01e-3 rad/s |

`1e-4` queda un orden de magnitud por debajo del mínimo en movimiento, para no perder el arranque ni la frenada, y descarta cualquier residuo con el robot quieto. En la trayectoria Joint, sin el filtro se guardaron 62 muestras con el robot parado (al final, entre que se detiene y llega el aviso de fin); con el filtro, ninguna. En el robot real habría ruido de encoders y probablemente haría falta un umbral mayor.

## Cómo ejecutarlo

```bash
# 1. Entorno y simulación (Windows: lab.bat; Linux/macOS: ./lab.sh)
lab.bat iniciar
lab.bat sim 203

# 2. Dentro del contenedor (lab.bat terminal)
cd ~/ros_workspace
colcon build --symlink-install
source install/setup.bash

# 3a. Todo de una vez: grabador + las tres trayectorias seguidas
ros2 launch practica1_trajectory_recorder practica1.launch.py

# Con ingesta inteligente, solo algunas trayectorias o en otra carpeta
ros2 launch practica1_trajectory_recorder practica1.launch.py \
    record_only_when_moving:=true trajectories:=lineal,circular output_directory:=/tmp/datos
```

Argumentos del launch:

| Argumento | Por defecto | Descripción |
|---|---|---|
| `trajectories` | `joint,lineal,circular` | Trayectorias a ejecutar, en orden |
| `record_only_when_moving` | `false` | Ingesta inteligente |
| `output_directory` | `~/ros_workspace/trajectory_data` | Carpeta de los CSV |

El launch ejecuta las trayectorias una detrás de otra y se cierra solo al terminar la última.

También se pueden lanzar los nodos por separado:

```bash
ros2 run practica1_trajectory_recorder trajectory_recorder --ros-args -p record_only_when_moving:=true
ros2 run practica1_trajectory_executor trajectory_executor circular      # joint | lineal | circular
ros2 topic echo /joint_kinematics
```

Para ejecutar los nodos por separado, utiliza terminales diferentes dentro del contenedor: una para el grabador, otra para el ejecutor y, opcionalmente, una tercera para consultar /joint_kinematics.

## Datos generados

Un fichero por trayectoria y ejecución: `<trayectoria>_<AAAAMMDD_HHMMSS>.csv` (la fecha evita sobrescribir ejecuciones anteriores). Cada fila es un instante:

| Columna | Unidad |
|---|---|
| `timestamp` | s (marca de tiempo del mensaje) |
| `time_from_start` | s desde la primera muestra de la trayectoria |
| `<articulación>_position` | rad |
| `<articulación>_velocity` | rad/s |
| `<articulación>_acceleration` | rad/s² |

para `shoulder_pan_joint`, `shoulder_lift_joint`, `elbow_joint`, `wrist_1_joint`, `wrist_2_joint` y `wrist_3_joint`.

Mensaje `JointKinematics`:

```
builtin_interfaces/Time stamp
string trajectory_name
string[] joint_names
float64[] positions        # rad, en el orden de joint_names
float64[] velocities       # rad/s
float64[] accelerations    # rad/s²
```

## Calidad de código

```bash
colcon test --packages-select practica1_trajectory_recorder practica1_trajectory_executor
colcon test-result --verbose
```

## Limitaciones conocidas

- La aceleración es una derivada numérica de la velocidad, así que amplifica el ruido: es útil para ver la forma del perfil, no como medida precisa.
- La ingesta inteligente decide muestra a muestra; con el robot real convendría añadir histéresis para que el ruido no corte la grabación a trozos.
- La simulación publica de vez en cuando muestras sueltas con velocidades irreales. En la Joint del 8/11, la velocidad del codo tiene una mediana de 0,31 rad/s (la media real, posición recorrida entre tiempo, es 0,28 rad/s), pero 34 de 1985 muestras pasan de 3,14 rad/s, con un máximo de 11,4 rad/s. En ese máximo, la muestra anterior marca 0,02 rad/s y la siguiente 0,12 rad/s, y la posición salta 0,009 rad en 0,7 ms. Son saltos de la simulación, no movimientos reales del robot, y como la aceleración se deriva de la velocidad, también producen picos de aceleración. Se guardan tal cual, sin filtrar.
- La simulación depende de la CPU del equipo. En una prueba del 8/11, la simulación dejó de publicar `/joint_states` durante 5,6 s en mitad de la Lineal; el controlador detectó que el codo se había quedado 0,206 rad por detrás (tolerancia: 0,2 rad) y abortó la trayectoria. Al repetirla funcionó. Si una trayectoria falla así, basta con relanzarla (`trajectories:=lineal`) con el equipo menos cargado.
- El número de muestras de un CSV depende de la frecuencia a la que la simulación publica `/joint_states` (entre unas 360 y 450 por segundo en nuestras pruebas, según la carga). Para comparar ejecuciones, hay que fijarse en la duración y en las muestras con el robot parado, no en el total.

## Autoría

Keltse Santisteban y Ane Aizpuru. El reparto del trabajo se ve en el historial de commits; el seguimiento de tareas está en [ESTADO.md](ESTADO.md).
