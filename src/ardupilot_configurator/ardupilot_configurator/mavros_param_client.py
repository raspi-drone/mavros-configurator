import rclpy
from rclpy.executors import SingleThreadedExecutor
from rcl_interfaces.srv import GetParameters, ListParameters, SetParameters

from .param_value_codec import extract_value


class MavrosParamClient:
    """Blocking helper for calling MAVROS' /mavros/param/* services from within
    a node's own callback, without blocking that node's executor. Each call
    spins up a dedicated node + single-threaded executor for the duration of
    the request."""

    def __init__(self, node):
        self._context = node.context
        self._logger = node.get_logger()

    def fetch_all_parameters(self):
        """Returns a dict of all FCU parameters, or None on failure."""
        return self._call(
            'ardupilot_configurator_param_fetch',
            'Error while fetching parameters',
            self._fetch_all,
        )

    def set_parameters(self, parameters):
        """Sets the given rcl_interfaces/Parameter list on the FCU. Returns
        the list of SetParametersResult, or None on failure."""
        return self._call(
            'ardupilot_configurator_param_set',
            'Error while applying parameters',
            lambda fetch_node, executor: self._set(fetch_node, executor, parameters),
        )

    def _call(self, node_name, error_message, func):
        # use_global_arguments=False: otherwise this node would inherit the
        # main node's `-r __node:=...` remap (if any) and end up sharing its
        # name, causing a "Publisher already registered" rosout warning.
        fetch_node = rclpy.create_node(node_name, context=self._context, use_global_arguments=False)
        executor = SingleThreadedExecutor(context=self._context)
        executor.add_node(fetch_node)

        try:
            return func(fetch_node, executor)
        except Exception as e:
            self._logger.error(f'{error_message}: {e}')
            return None
        finally:
            executor.remove_node(fetch_node)
            fetch_node.destroy_node()

    def _fetch_all(self, fetch_node, executor):
        list_client = fetch_node.create_client(ListParameters, '/mavros/param/list_parameters')
        get_client = fetch_node.create_client(GetParameters, '/mavros/param/get_parameters')

        if not list_client.wait_for_service(timeout_sec=5.0):
            self._logger.error('MAVROS service /mavros/param/list_parameters not available')
            return None

        list_future = list_client.call_async(ListParameters.Request())
        executor.spin_until_future_complete(list_future)
        param_names = list_future.result().result.names

        if not param_names:
            self._logger.warn('No parameters found')
            return None

        get_request = GetParameters.Request()
        get_request.names = param_names

        get_future = get_client.call_async(get_request)
        executor.spin_until_future_complete(get_future)
        get_result = get_future.result()

        return {
            name: extract_value(value)
            for name, value in zip(param_names, get_result.values)
        }

    def _set(self, fetch_node, executor, parameters):
        set_client = fetch_node.create_client(SetParameters, '/mavros/param/set_parameters')

        if not set_client.wait_for_service(timeout_sec=5.0):
            self._logger.error('MAVROS service /mavros/param/set_parameters not available')
            return None

        request = SetParameters.Request()
        request.parameters = parameters

        future = set_client.call_async(request)
        executor.spin_until_future_complete(future)
        return future.result().results
