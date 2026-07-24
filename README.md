# 🤖 mavros-configurator

A ROS 2 workspace for reading ArduPilot flight controller parameters through
MAVROS and dumping them to a single YAML file that can later be used as the
source of truth for parameter syncing.

-   ROS 2 (ament_python)
-   colcon build system
-   MAVROS (`/mavros/param/*` services)


# 📦 Packages

## `ardupilot_configurator`

Node that connects to MAVROS' parameter services, compares the flight
controller's current parameters against a desired YAML configuration, logs
any differences, and exposes a service to snapshot all ArduPilot parameters
into a YAML file. It also logs every parameter MAVROS reports as changed on
the flight controller in real time.

**Node:** `ardupilot_configurator`

**Parameters:**

| Name            | Default                    | Description                                                        |
|-----------------|-----------------------------|---------------------------------------------------------------------|
| `yaml_path`     | `~/ardupilot_params.yaml`  | Path to the desired-configuration YAML, also used as the snapshot output path |
| `ignore_params` | `['']`                     | Parameter names to skip during comparison and change logging       |

Both are normally set via [`config/params.yaml`](src/ardupilot_configurator/config/params.yaml)
and loaded through the launch file (see below).

**Behavior on startup:**
1. Fetches all current parameters from the flight controller via
   `/mavros/param/list_parameters` and `/mavros/param/get_parameters`.
2. Loads the desired configuration from `yaml_path`, if it exists.
3. Logs any parameter (not in `ignore_params`) whose current value differs
   from the desired value.

**Live change logging:**

Subscribes to `/parameter_events` and logs any parameter reported by the
`/mavros/param` node as changed (e.g. after calibration or a manual change
via GCS), skipping names listed in `ignore_params`.

**Services:**

| Name          | Type                  | Description                                                              |
|---------------|-----------------------|---------------------------------------------------------------------------|
| `~/save_params` | `std_srvs/srv/Trigger` | Fetches all parameters via `/mavros/param/list_parameters` and `/mavros/param/get_parameters`, writes them alphabetically sorted to `yaml_path`. |

**Run:**
```bash
ros2 run ardupilot_configurator ardupilot_configurator
```
or, to load `config/params.yaml` (recommended):
```bash
ros2 launch ardupilot_configurator ardupilot_configurator.launch.py
```

**Trigger a snapshot:**
```bash
ros2 service call /ardupilot_configurator/save_params std_srvs/srv/Trigger
```

Can also be called from Foxglove's "Call Service" panel: select
`/ardupilot_configurator/save_params`, leave the request body as `{}` (the
`Trigger` service has no request fields) and click Call.


# 📁 Workspace Structure

```bash
ws/
├── src/ # All ROS 2 packages go here
│ └── ardupilot_configurator/
│   ├── ardupilot_configurator/ # Node source
│   ├── config/ # params.yaml (yaml_path, ignore_params)
│   └── launch/ # ardupilot_configurator.launch.py
├── build/ # Generated (DO NOT EDIT)
├── install/ # Generated (DO NOT EDIT)
├── log/ # Build logs
├── docker/ # Docker setup (optional)
└── README.md
```
