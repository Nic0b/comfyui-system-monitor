"""ComfyUI System Monitor - Display system stats in the top bar."""

import os
import sys

sys.path.append(os.path.dirname(__file__))
import system_monitor_server  # noqa: F401, E402

NODE_CLASS_MAPPINGS = {}
WEB_DIRECTORY = "web"

__all__ = ["NODE_CLASS_MAPPINGS", "WEB_DIRECTORY"]
