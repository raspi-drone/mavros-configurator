import os

import rclpy
import yaml
from rclpy.executors import ExternalShutdownException, SingleThreadedExecutor
from rclpy.node import Node
from rcl_interfaces.srv import ListParameters, GetParameters
from std_srvs.srv import Trigger


class ArdupilotConfigurator(Node):
    def __init__(self):
        super().__init__('ardupilot_configurator')

        self.declare_parameter('yaml_path', os.path.expanduser('~/ardupilot_params.yaml'))

        self.save_params_srv = self.create_service(
            Trigger,
            '~/save_params',
            self.save_params_callback
        )

        self.get_logger().info(
            f"Ready. Call with: ros2 service call {self.get_name()}/save_params std_srvs/srv/Trigger"
        )

    @staticmethod
    def _extract_value(value):
        if value.type == 1:  # BOOL
            return value.bool_value
        elif value.type == 2:  # INTEGER
            return value.integer_value
        elif value.type == 3:  # DOUBLE
            return value.double_value
        elif value.type == 4:  # STRING
            return value.string_value
        elif value.type == 9:  # ARRAY
            return list(value.string_array_value) if value.string_array_value else list(value.integer_array_value)
        else:
            return None

    def save_params_callback(self, request, response):
        # Dedicated node + executor to make blocking service calls from within this
        # service callback without blocking the node's main executor.
        fetch_node = rclpy.create_node('ardupilot_configurator_param_fetch', context=self.context)
        executor = SingleThreadedExecutor(context=self.context)
        executor.add_node(fetch_node)

        try:
            list_client = fetch_node.create_client(ListParameters, '/mavros/param/list_parameters')
            get_client = fetch_node.create_client(GetParameters, '/mavros/param/get_parameters')

            if not list_client.wait_for_service(timeout_sec=5.0):
                response.success = False
                response.message = 'MAVROS service /mavros/param/list_parameters not available'
                return response

            list_future = list_client.call_async(ListParameters.Request())
            executor.spin_until_future_complete(list_future)
            param_names = list_future.result().result.names

            if not param_names:
                response.success = False
                response.message = 'No parameters found'
                return response

            get_request = GetParameters.Request()
            get_request.names = param_names

            get_future = get_client.call_async(get_request)
            executor.spin_until_future_complete(get_future)
            get_result = get_future.result()

            params = {
                name: self._extract_value(value)
                for name, value in zip(param_names, get_result.values)
            }

            yaml_path = self.get_parameter('yaml_path').get_parameter_value().string_value

            with open(yaml_path, 'w') as f:
                yaml.safe_dump(params, f, sort_keys=True, default_flow_style=False, allow_unicode=True)

            response.success = True
            response.message = f'Saved {len(params)} parameters to {yaml_path}'
            self.get_logger().info(response.message)
            return response
        finally:
            executor.remove_node(fetch_node)
            fetch_node.destroy_node()


def main(args=None):
    rclpy.init(args=args)

    try:
        node = ArdupilotConfigurator()
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.destroy_node()


if __name__ == '__main__':
    main()
