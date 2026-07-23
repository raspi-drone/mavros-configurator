# 🤖 mavros-configurator

A ROS 2 workspace for reading ArduPilot flight controller parameters through
MAVROS and dumping them to a single YAML file that can later be used as the
source of truth for parameter syncing.

-   ROS 2 (ament_python)
-   colcon build system
-   MAVROS (`/mavros/param/*` services)


# 📦 Packages

## `ardupilot_configurator`

Node that connects to MAVROS' parameter services and exposes a service to
snapshot all ArduPilot parameters into a YAML file.

**Node:** `ardupilot_configurator`

**Parameters:**

| Name        | Default                    | Description                          |
|-------------|-----------------------------|---------------------------------------|
| `yaml_path` | `~/ardupilot_params.yaml`  | Output path for the parameter dump    |

**Services:**

| Name          | Type                  | Description                                                              |
|---------------|-----------------------|---------------------------------------------------------------------------|
| `~/save_params` | `std_srvs/srv/Trigger` | Fetches all parameters via `/mavros/param/list_parameters` and `/mavros/param/get_parameters`, writes them alphabetically sorted to `yaml_path`. |

**Run:**
```bash
ros2 run ardupilot_configurator ardupilot_configurator
```
or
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
├── build/ # Generated (DO NOT EDIT)
├── install/ # Generated (DO NOT EDIT)
├── log/ # Build logs
├── docker/ # Docker setup (optional)
└── README.md
```

# 📦 ROS 2 Package Structure

Each Python ROS 2 package follows this layout:

```bash
my_package/
├── my_package/ # Python module (nodes live here)
│ ├── **init**.py
│ └── my_node.py
├── launch/ 
│ └── my_node.launch.py #Launch files
├── resource/ 
│ └── my_package
├── test/ # Lint and tests
├── package.xml
├── setup.py
└── setup.cfg
```

# 🚀 Build & Run

## Build workspace
```bash
colcon build --symlink-install
```
## Source environment
```bash
source install/setup.bash
```
## Run a node directly
```bash
ros2 run my_package my_node
```
## Run via launch file (recommended)
```bash
ros2 launch my_package my_node.launch.py
```


# 🧠 How to create a new package

## 1. Create package
```bash
cd src ros2 pkg create my_new_package --build-type ament_python
```


## 2. Rename package references

package.xml: `<name>`{=html}my_new_package`</name>`{=html}

setup.py: ```package_name = 'my_new_package'```

```python
entry_points = { 'console_scripts':
                 [ 'my_node = my_new_package.my_node:main', ],
               }
```


## 3. Folder rename
```bash
mv src/my_package src/my_new_package mv src/my_new_package/my_package
src/my_new_package/my_new_package
```


## 4. resource rename
```bash
mv resource/my_package resource/my_new_package
```

# 🤖 How to add a new node

Create: ```my_new_package/my_new_package/another_node.py```

Add to setup.py: ```'another_node = my_new_package.another_node:main'```

Rebuild: ```colcon build --symlink-install source install/setup.bash```

Run: ```ros2 run my_new_package another_node```



# ⚠️ Important ROS 2 Rules

Always source: ```source install/setup.bash```

Rebuild after changes: ```colcon build --symlink-install```

Launch files must be installed via setup.py: ```(os.path.join('share',
package_name, 'launch'), glob('launch/\*.py'))```



# 🧱 Design Philosophy

-   scalable multi-package systems
-   Docker-friendly robotics projects
-   clean ROS / logic separation
-   launch-driven execution
