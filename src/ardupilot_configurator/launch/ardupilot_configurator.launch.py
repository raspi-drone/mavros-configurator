from launch import LaunchDescription
from launch_ros.actions import Node


def generate_launch_description():
    return LaunchDescription([
        Node(
            package='ardupilot_configurator',
            executable='ardupilot_configurator',
            name='ardupilot_configurator',
            output='screen',
            emulate_tty=True
        )
    ])