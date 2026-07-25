# 🤖 ArduPilot Configurator

A ROS 2 workspace for keeping an ArduPilot flight controller's parameters in
sync with a YAML file, using MAVROS as the bridge.

-   ROS 2 (ament_python)
-   colcon build system
-   MAVROS (`/mavros/param/*` services, `/mavros/state` and `/parameter_events` topics)


# 📦 Packages

## `ardupilot_configurator`

Node that connects to MAVROS' parameter services to read the flight
controller's parameters, compares them against a desired configuration in a
YAML file, and logs any differences. It can apply differing parameters back
to the flight controller — either automatically at startup or on demand via
a service — logs every parameter MAVROS reports as changed in real time, and
exposes a service to snapshot the flight controller's current parameters
into a YAML file.

**Node:** `ardupilot_configurator`

**Source layout:**

| File                     | Responsibility                                                                 |
|--------------------------|----------------------------------------------------------------------------------|
| `ardupilot_configurator.py` | The node itself: startup flow, comparison, services, callbacks                |
| `mavros_param_client.py`   | Blocking helper for calling `/mavros/param/*` services from a node callback   |
| `param_value_codec.py`     | Conversion between `rcl_interfaces/msg/ParameterValue` and plain Python values |

**Parameters:**

| Name                       | Default                   | Description                                                    |
|----------------------------|----------------------------|-----------------------------------------------------------------|
| `ardupilot_config`     | `~/ardupilot_params.yaml` | Path to the desired-configuration YAML, read at startup for comparison and overwritten by `~/save_params` |
| `ignore_params`            | `['']`                    | Parameter names to skip during comparison and change logging    |
| `auto_apply_configuration` | `false`                   | If `true`, differences found at startup are written to the flight controller via `/mavros/param/set_parameters`. If `false` (default), differences are only logged. |
| `startup_fetch_timeout` | `60.0`                   | Seconds to keep retrying the initial parameter fetch if MAVROS reports zero parameters (e.g. because it hasn't connected to the FCU yet). `0` retries forever. |
| `startup_fetch_retry_interval` | `2.0`              | Seconds to wait between retries while waiting for MAVROS to report parameters. |

These are normally set via
[`config/params.yaml`](src/ardupilot_configurator/config/params.yaml) and
loaded through the launch file (see **Run** below). Running the node
directly with `ros2 run` uses the defaults above instead.

**Behavior on startup:**
1. Fetches all current parameters from the flight controller via
   `/mavros/param/list_parameters` and `/mavros/param/get_parameters`. If
   MAVROS reports zero parameters — e.g. it has started but not yet
   connected to and synced with the FCU, which is common right after boot
   when started via systemd — the fetch is retried every
   `startup_fetch_retry_interval` seconds for up to `startup_fetch_timeout`
   seconds rather than proceeding with an empty configuration.
2. Loads the desired configuration from `ardupilot_config`, if it exists.
3. Logs every parameter (not listed in `ignore_params`) whose current value
   differs from the desired value.
4. If `auto_apply_configuration` is `true`, writes all differing parameters
   to the flight controller via `/mavros/param/set_parameters` and logs the
   result per parameter. If `false` (default), only a summary warning is
   logged and nothing is written to the flight controller.

**Live change logging:**

Subscribes to `/parameter_events` and logs any parameter reported by the
`/mavros/param` node as changed (e.g. after calibration or a manual change
via GCS), skipping names listed in `ignore_params`.

**Services:**

| Name             | Type                   | Description                                                                                            |
|------------------|------------------------|------------------------------------------------------------------------------------------------------------|
| `~/save_params`  | `std_srvs/srv/Trigger` | Fetches all parameters via `/mavros/param/list_parameters` and `/mavros/param/get_parameters`, writes them alphabetically sorted to `ardupilot_config`. |
| `~/apply_config` | `std_srvs/srv/Trigger` | Re-fetches current and desired parameters, then writes any differences to the flight controller — regardless of `auto_apply_configuration`. Refuses (`success: false`) while the vehicle is armed, or if no `/mavros/state` has been received yet. |

Note: `save_params` overwrites `ardupilot_config` with the flight controller's
*current* values, replacing whatever desired configuration was there before.

**Run:**
```bash
ros2 run ardupilot_configurator ardupilot_configurator
```
or, to load `config/params.yaml` (recommended):
```bash
ros2 launch ardupilot_configurator ardupilot_configurator.launch.py
```

**Launch arguments:**

| Name                     | Default                                             | Description                                                                 |
|--------------------------|------------------------------------------------------|-------------------------------------------------------------------------------|
| `node_config`            | `config/params.yaml` (installed package share dir)  | Path to the ROS 2 parameters YAML for this node (see **Parameters** above)     |
| `ardupilot_config`  | *(empty)*                                            | Path to the ArduPilot parameters YAML. When set, overrides the `ardupilot_config` value loaded from `node_config`. |

Useful for pointing at config files outside the package share directory —
e.g. a separately mounted, independently updatable config partition:
```bash
ros2 launch ardupilot_configurator ardupilot_configurator.launch.py \
  node_config:=/mnt/config/params.yaml \
  ardupilot_config:=/mnt/config/ardupilot_params.yaml
```

**Trigger a snapshot:**
```bash
ros2 service call /ardupilot_configurator/save_params std_srvs/srv/Trigger
```

**Manually apply the desired configuration (vehicle must be disarmed):**
```bash
ros2 service call /ardupilot_configurator/apply_config std_srvs/srv/Trigger
```

Both can also be called from Foxglove's "Call Service" panel: select the
service, leave the request body as `{}` (the `Trigger` service has no
request fields) and click Call.


# 📁 Workspace Structure

```bash
ws/
├── src/                          # All ROS 2 packages go here
│   └── ardupilot_configurator/
│       ├── ardupilot_configurator/   # Node source (see Source layout above)
│       ├── config/                   # params.yaml (ardupilot_config, ignore_params, auto_apply_configuration)
│       └── launch/                   # ardupilot_configurator.launch.py
├── build/                        # Generated (DO NOT EDIT)
├── install/                      # Generated (DO NOT EDIT)
├── log/                          # Build logs
├── docker/                       # Docker setup (optional)
└── README.md
```
