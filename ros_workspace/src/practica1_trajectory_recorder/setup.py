from glob import glob
import os

from setuptools import find_packages, setup

package_name = 'practica1_trajectory_recorder'

setup(
    name=package_name,
    version='0.0.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        # Instala los launch files para que 'ros2 launch' los encuentre.
        (os.path.join('share', package_name, 'launch'), glob('launch/*.launch.py')),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='Keltse Santisteban',
    maintainer_email='k.santisteban@opendeusto.es',
    description='Graba posición, velocidad y aceleración de las articulaciones del UR3e '
                'por trayectoria, y launch de la práctica 1',
    license='Apache-2.0',
    extras_require={
        'test': [
            'pytest',
        ],
    },
    entry_points={
        'console_scripts': [
            'trajectory_recorder = practica1_trajectory_recorder.trajectory_recorder:main',
        ],
    },
)
