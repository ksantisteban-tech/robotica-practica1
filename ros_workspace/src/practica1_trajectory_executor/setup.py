from setuptools import find_packages, setup

package_name = 'practica1_trajectory_executor'

setup(
    name=package_name,
    version='0.0.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='Ane Aizpuru',
    maintainer_email='ane.aizpuru@opendeusto.es',
    description='Ejecuta con MoveIt 2 las trayectorias Joint, Lineal y Circular del UR3e '
                'y anuncia la trayectoria activa en /current_trajectory',
    license='Apache-2.0',
    extras_require={
        'test': [
            'pytest',
        ],
    },
    entry_points={
        'console_scripts': [
            'trajectory_executor = practica1_trajectory_executor.trajectory_executor:main',
        ],
    },
)
