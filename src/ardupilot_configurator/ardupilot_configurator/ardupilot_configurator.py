import os
import time

import rclpy
import yaml
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rcl_interfaces.msg import Parameter, ParameterEvent
from mavros_msgs.msg import State
from std_srvs.srv import Trigger

from .mavros_param_client import MavrosParamClient
from .param_value_codec import extract_value, make_parameter_value

MAVROS_PARAM_NODE = '/mavros/param'


class ArdupilotConfigurator(Node):
    def __init__(self):
        super().__init__('ardupilot_configurator')

        self.declare_parameter('ardupilot_config', os.path.expanduser('~/ardupilot_params.yaml'))
        self.declare_parameter('ignore_params', [''])
        self.declare_parameter('auto_apply_configuration', False)
        self.declare_parameter('startup_fetch_timeout', 60.0)
        self.declare_parameter('startup_fetch_retry_interval', 2.0)

        self.mavros_param_client = MavrosParamClient(self)

        self.save_params_srv = self.create_service(
            Trigger,
            '~/save_params',
            self.save_params_callback
        )

        self.apply_config_srv = self.create_service(
            Trigger,
            '~/apply_config',
            self.apply_config_callback
        )

        self.param_event_sub = self.create_subscription(
            ParameterEvent,
            '/parameter_events',
            self.on_mavros_parameter_event,
            10
        )

        # Assume armed until a real state is received, so apply_config fails safe.
        self.armed = True
        self.state_received = False
        self.state_sub = self.create_subscription(
            State,
            '/mavros/state',
            self.on_mavros_state,
            10
        )

        self.ignore_params = self.get_parameter('ignore_params').get_parameter_value().string_array_value
        self.ardupilot_config = os.path.expanduser(self.get_parameter('ardupilot_config').get_parameter_value().string_value)
        self.auto_apply_configuration = self.get_parameter('auto_apply_configuration').get_parameter_value().bool_value
        self.startup_fetch_timeout = self.get_parameter('startup_fetch_timeout').get_parameter_value().double_value
        self.startup_fetch_retry_interval = self.get_parameter('startup_fetch_retry_interval').get_parameter_value().double_value

        self.current_configuration = {}
        self.desired_configuration = {}

        self.load_current_configuration_until_ready()
        self.load_desired_configuration()

        self.check_and_apply_configuration()

    def on_mavros_state(self, state):
        self.armed = state.armed
        self.state_received = True

    def on_mavros_parameter_event(self, event):
        if event.node != MAVROS_PARAM_NODE:
            return

        for param in event.changed_parameters:
            if param.name in self.ignore_params:
                continue
            self.get_logger().info(
                f"MAVROS parameter '{param.name}' set to {extract_value(param.value)}"
            )

    def load_current_configuration_until_ready(self):
        """Retries load_current_configuration until MAVROS reports the same
        number of parameters on two consecutive fetches. Right after boot,
        MAVROS' services may already be up while the node itself is still
        connecting to the FCU and pulling its parameters, so a fetch count
        that is still changing means the pull isn't finished yet.
        startup_fetch_timeout <= 0 retries forever."""
        deadline = None if self.startup_fetch_timeout <= 0.0 else time.monotonic() + self.startup_fetch_timeout
        attempt = 0
        previous_count = None

        while True:
            attempt += 1
            self.load_current_configuration()
            count = len(self.current_configuration)

            if count and count == previous_count:
                return
            previous_count = count

            if deadline is not None and time.monotonic() >= deadline:
                self.get_logger().error(
                    f'Timed out after {self.startup_fetch_timeout}s waiting for a stable parameter count from '
                    f'MAVROS ({attempt} attempt(s)); continuing with {count} parameter(s)'
                )
                return

            self.get_logger().info(
                f'Parameter count from MAVROS not yet stable ({count} parameters, attempt {attempt}), '
                f'retrying in {self.startup_fetch_retry_interval}s...'
            )
            time.sleep(self.startup_fetch_retry_interval)

    def load_current_configuration(self):
        result = self.mavros_param_client.fetch_all_parameters()
        if result is None:
            return

        self.current_configuration = result
        self.get_logger().info(f'Loaded {len(self.current_configuration)} parameters from Flight Controller')

    def load_desired_configuration(self):
        if not os.path.exists(self.ardupilot_config):
            self.get_logger().warn(f'YAML file {self.ardupilot_config} does not exist')
            return

        with open(self.ardupilot_config, 'r') as f:
            self.desired_configuration = yaml.safe_load(f) or {}
            self.get_logger().info(f'Loaded {len(self.desired_configuration)} parameters from {self.ardupilot_config.split("/")[-1]}')

    def compute_parameter_diffs(self):
        if not self.desired_configuration:
            self.get_logger().warn('No desired configuration loaded')
            return []

        parameters_to_set = []

        for param_name, desired_value in self.desired_configuration.items():
            if param_name in self.ignore_params:
                continue
            current_value = self.current_configuration.get(param_name)
            if current_value != desired_value:
                self.get_logger().info(f"Parameter '{param_name}' differs: current={current_value}, desired={desired_value}")
                parameters_to_set.append(Parameter(name=param_name, value=make_parameter_value(desired_value)))

        if not parameters_to_set:
            self.get_logger().info('All parameters match the desired configuration')

        return parameters_to_set

    def check_and_apply_configuration(self):
        parameters_to_set = self.compute_parameter_diffs()
        if not parameters_to_set:
            return

        if not self.auto_apply_configuration:
            self.get_logger().warn(
                f'{len(parameters_to_set)} parameter(s) differ but auto_apply_configuration is false, not applying'
            )
            return

        self.apply_parameters(parameters_to_set)

    def apply_config_callback(self, request, response):
        if not self.state_received:
            response.success = False
            response.message = 'Refusing to apply configuration: /mavros/state not received yet'
            self.get_logger().warn(response.message)
            return response

        if self.armed:
            response.success = False
            response.message = 'Refusing to apply configuration while vehicle is armed'
            self.get_logger().warn(response.message)
            return response

        self.load_current_configuration()
        self.load_desired_configuration()

        parameters_to_set = self.compute_parameter_diffs()
        if not parameters_to_set:
            response.success = True
            response.message = 'All parameters already match the desired configuration'
            return response

        self.apply_parameters(parameters_to_set)

        response.success = True
        response.message = f'Applied {len(parameters_to_set)} parameter(s) from {os.path.basename(self.ardupilot_config)}'
        self.get_logger().info(response.message)
        return response

    def apply_parameters(self, parameters):
        results = self.mavros_param_client.set_parameters(parameters)
        if results is None:
            return

        for parameter, result in zip(parameters, results):
            if result.successful:
                self.get_logger().info(f"Parameter '{parameter.name}' set to {extract_value(parameter.value)}")
            else:
                self.get_logger().error(f"Failed to set parameter '{parameter.name}': {result.reason}")

    def save_params_callback(self, request, response):
        with open(self.ardupilot_config, 'w') as f:
            yaml.safe_dump(self.current_configuration, f, sort_keys=True, default_flow_style=False, allow_unicode=True)

        response.success = True
        response.message = f'Saved {len(self.current_configuration)} parameters to {self.ardupilot_config}'
        self.get_logger().info(response.message)
        return response


def main(args=None):
    rclpy.init(args=args)

    node = None
    try:
        node = ArdupilotConfigurator()
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        if node is not None:
            node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()
