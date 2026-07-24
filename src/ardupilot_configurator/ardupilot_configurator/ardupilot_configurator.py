import os

import rclpy
import yaml
from rclpy.executors import ExternalShutdownException, SingleThreadedExecutor
from rclpy.node import Node
from rcl_interfaces.msg import ParameterEvent
from rcl_interfaces.srv import ListParameters, GetParameters
from std_srvs.srv import Trigger

MAVROS_PARAM_NODE = '/mavros/param'


class ArdupilotConfigurator(Node):
    def __init__(self):
        super().__init__('ardupilot_configurator')

        self.declare_parameter('yaml_path', os.path.expanduser('~/ardupilot_params.yaml'))
        self.declare_parameter('ignore_params', [''])

        self.save_params_srv = self.create_service(
            Trigger,
            '~/save_params',
            self.save_params_callback
        )

        self.param_event_sub = self.create_subscription(
            ParameterEvent,
            '/parameter_events',
            self.on_mavros_parameter_event,
            10
        )

        self.ignore_params = self.get_parameter('ignore_params').get_parameter_value().string_array_value
        self.yaml_path = os.path.expanduser(self.get_parameter('yaml_path').get_parameter_value().string_value)

        self.current_configuration = {}
        self.desired_configuration = {}
        
        self.load_current_configuration()
        self.load_desired_configuration()
        
        self.check_and_apply_configuration()

        # for param_name, param_value in self.current_configuration.items():
        #     self.get_logger().info(f"Parameter '{param_name}': {param_value}")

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

    def on_mavros_parameter_event(self, event):
        if event.node != MAVROS_PARAM_NODE:
            return

        for param in event.changed_parameters:
            if param.name in self.ignore_params:
                continue
            self.get_logger().info(
                f"MAVROS parameter '{param.name}' set to {self._extract_value(param.value)}"
            )

    def load_current_configuration(self):
        # Dedicated node + executor to make blocking service calls from within this
        # service callback without blocking the node's main executor.
        fetch_node = rclpy.create_node('ardupilot_configurator_param_fetch', context=self.context)
        executor = SingleThreadedExecutor(context=self.context)
        executor.add_node(fetch_node)

        try:
            list_client = fetch_node.create_client(ListParameters, '/mavros/param/list_parameters')
            get_client = fetch_node.create_client(GetParameters, '/mavros/param/get_parameters')

            if not list_client.wait_for_service(timeout_sec=5.0):
                self.get_logger().error('MAVROS service /mavros/param/list_parameters not available')
                return

            list_future = list_client.call_async(ListParameters.Request())
            executor.spin_until_future_complete(list_future)
            param_names = list_future.result().result.names

            if not param_names:
                self.get_logger().warn('No parameters found')
                return

            get_request = GetParameters.Request()
            get_request.names = param_names

            get_future = get_client.call_async(get_request)
            executor.spin_until_future_complete(get_future)
            get_result = get_future.result()

            self.current_configuration = {
                name: self._extract_value(value)
                for name, value in zip(param_names, get_result.values)
            }
            self.get_logger().info(f'Loaded {len(self.current_configuration)} parameters from Flight Controller')
        except Exception as e:
            self.get_logger().error(f'Error while fetching parameters: {e}')
        finally:
            executor.remove_node(fetch_node)
            fetch_node.destroy_node()

    def load_desired_configuration(self):
        
        if not os.path.exists(self.yaml_path):
            self.get_logger().warn(f'YAML file {self.yaml_path} does not exist')
            return

        with open(self.yaml_path, 'r') as f:
            self.desired_configuration = yaml.safe_load(f) or {}
            self.get_logger().info(f'Loaded {len(self.desired_configuration)} parameters from {self.yaml_path.split("/")[-1]}')

    def check_and_apply_configuration(self):
        if not self.desired_configuration:
            self.get_logger().warn('No desired configuration loaded')
            return
        
        has_differences = False

        for param_name, desired_value in self.desired_configuration.items():
            if param_name in self.ignore_params:
                continue
            current_value = self.current_configuration.get(param_name)
            if current_value != desired_value:
                self.get_logger().info(f"Parameter '{param_name}' differs: current={current_value}, desired={desired_value}")
                has_differences = True
        
        if not has_differences:
            self.get_logger().info('All parameters match the desired configuration')

    def save_params_callback(self, request, response):
        with open(self.yaml_path, 'w') as f:
            yaml.safe_dump(self.current_configuration, f, sort_keys=True, default_flow_style=False, allow_unicode=True)

        response.success = True
        response.message = f'Saved {len(self.current_configuration)} parameters to {yaml_path}'
        self.get_logger().info(response.message)
        return response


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
