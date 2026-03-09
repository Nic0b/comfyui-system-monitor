# ComfyUI System Monitor

A custom node that displays real-time system stats in the ComfyUI top bar.

## Features

- **CPU** : load % and temperature
- **RAM** : used / total
- **GPU** : utilization %, temperature, VRAM used / total
- **VRAM temperature** : via [gddr6](https://github.com/olealgoritme/gddr6_temps) (for cards where nvidia-smi doesn't expose memory junction temp)
- **Power draw** and **fan speed**

Values are color-coded: 🟢 green (normal) → 🟡 yellow (moderate) → 🔴 red (high).

Stats refresh every 2 seconds.

## Installation

Clone or symlink this repo into your ComfyUI `custom_nodes/` directory:

```bash
cd /path/to/ComfyUI/custom_nodes
git clone https://github.com/Nic0b/comfyui-system-monitor.git
```

### Requirements

- `psutil` (usually already installed with ComfyUI)
- `nvidia-smi` (comes with NVIDIA drivers)
- `lm-sensors` (optional, for CPU temperature)

### VRAM temperature (optional)

For GDDR6 memory junction temperature on consumer NVIDIA cards (RTX 3090, etc.), install [gddr6_temps](https://github.com/olealgoritme/gddr6_temps) and allow passwordless sudo:

```bash
sudo bash -c 'echo "YOUR_USER ALL=(ALL) NOPASSWD: /tmp/gddr6/build/bin/gddr6" > /etc/sudoers.d/gddr6 && chmod 440 /etc/sudoers.d/gddr6'
```

Without this, VRAM temperature will simply show "—".

## License

MIT
