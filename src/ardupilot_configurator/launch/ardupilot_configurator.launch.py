import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, OpaqueFunction
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def launch_setup(context, *args, **kwargs):
    node_config = LaunchConfiguration('node_config').perform(context)
    ardupilot_config = LaunchConfiguration('ardupilot_config').perform(context)

    parameters = [node_config]
    if ardupilot_config:
        parameters.append({'ardupilot_config': ardupilot_config})

    return [
        Node(
            package='ardupilot_configurator',
            executable='ardupilot_configurator',
            name='ardupilot_configurator',
            output='screen',
            emulate_tty=True,
            parameters=parameters
        )
    ]


def generate_launch_description():
    default_node_config = os.path.join(
        get_package_share_directory('ardupilot_configurator'),
        'config',
        'params.yaml'
    )

    return LaunchDescription([
        DeclareLaunchArgument(
            'node_config',
            default_value=default_node_config,
            description='Path to the ROS 2 parameters YAML for this node (ardupilot_config, ignore_params, auto_apply_configuration)'
        ),
        DeclareLaunchArgument(
            'ardupilot_config',
            default_value='',
            description='Path to the ArduPilot parameters YAML. Overrides ardupilot_config from node_config when set.'
        ),
        OpaqueFunction(function=launch_setup)
    ])
