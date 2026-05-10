"""
J.A.R.V.I.S ULTIMATE — Plugin Manager
Auto-discovers and registers action modules from the actions/ directory.
"""

from __future__ import annotations

import importlib
import importlib.util
import sys
import threading
from pathlib import Path
from typing import Any, Callable, Optional


class PluginInfo:
    """Metadata about a loaded plugin."""

    def __init__(self, name: str, module_path: Path, tool_name: str = "",
                 description: str = "", handler: Optional[Callable] = None):
        self.name = name
        self.module_path = module_path
        self.tool_name = tool_name
        self.description = description
        self.handler = handler
        self.loaded = False
        self.error: Optional[str] = None

    def __repr__(self):
        status = "✅" if self.loaded else "❌"
        return f"{status} {self.name} → {self.tool_name}"


class PluginManager:
    """
    Discovers, loads, and manages action plugins.
    Plugins are Python modules in the actions/ directory with a standard interface.
    """

    def __init__(self, actions_dir: Path):
        self._actions_dir = actions_dir
        self._plugins: dict[str, PluginInfo] = {}
        self._lock = threading.Lock()

    def discover(self) -> list[PluginInfo]:
        """Scan the actions directory for plugin modules."""
        plugins = []
        if not self._actions_dir.is_dir():
            print(f"[Plugin] ⚠️ Actions directory not found: {self._actions_dir}")
            return plugins

        for py_file in sorted(self._actions_dir.glob("*.py")):
            if py_file.name.startswith("_"):
                continue

            plugin_name = py_file.stem
            info = PluginInfo(
                name=plugin_name,
                module_path=py_file,
            )
            plugins.append(info)

        print(f"[Plugin] 🔍 Discovered {len(plugins)} potential plugins")
        return plugins

    def load_plugin(self, info: PluginInfo) -> bool:
        """Load a single plugin module."""
        with self._lock:
            try:
                module_name = f"actions.{info.name}"
                if module_name in sys.modules:
                    module = sys.modules[module_name]
                else:
                    spec = importlib.util.spec_from_file_location(module_name, info.module_path)
                    if spec is None or spec.loader is None:
                        info.error = "Could not create module spec"
                        return False
                    module = importlib.util.module_from_spec(spec)
                    sys.modules[module_name] = module
                    spec.loader.exec_module(module)

                # Look for the handler function
                # Convention: handler function has same name as file (e.g., open_app.py -> open_app())
                # Or look for TOOL_NAME constant
                tool_name = getattr(module, "TOOL_NAME", info.name)
                handler = getattr(module, tool_name, None)
                if handler is None:
                    # Try alternate naming patterns
                    for candidate in [info.name, "handler", "execute", "run"]:
                        handler = getattr(module, candidate, None)
                        if handler is not None:
                            break

                if handler is None:
                    info.error = f"No handler function found (tried: {info.name}, handler, execute, run)"
                    return False

                info.tool_name = tool_name
                info.handler = handler
                info.description = getattr(module, "__doc__", "") or ""
                info.loaded = True

                self._plugins[info.name] = info
                print(f"[Plugin] ✅ Loaded: {info.name} → {tool_name}")
                return True

            except Exception as e:
                info.error = str(e)
                info.loaded = False
                print(f"[Plugin] ❌ Failed to load {info.name}: {e}")
                return False

    def load_all(self) -> dict[str, PluginInfo]:
        """Discover and load all plugins."""
        plugins = self.discover()
        for info in plugins:
            self.load_plugin(info)
        return self._plugins

    def get_plugin(self, name: str) -> Optional[PluginInfo]:
        """Get a loaded plugin by name."""
        return self._plugins.get(name)

    def get_handler(self, tool_name: str) -> Optional[Callable]:
        """Get the handler function for a tool name."""
        for info in self._plugins.values():
            if info.loaded and info.tool_name == tool_name:
                return info.handler
        return None

    def get_all_handlers(self) -> dict[str, Callable]:
        """Get all loaded handlers as {tool_name: handler}."""
        return {
            info.tool_name: info.handler
            for info in self._plugins.values()
            if info.loaded and info.handler
        }

    def reload_plugin(self, name: str) -> bool:
        """Hot-reload a single plugin."""
        info = self._plugins.get(name)
        if info is None:
            # Try to discover it
            py_file = self._actions_dir / f"{name}.py"
            if not py_file.exists():
                return False
            info = PluginInfo(name=name, module_path=py_file)

        # Remove from cache
        module_name = f"actions.{name}"
        sys.modules.pop(module_name, None)

        info.loaded = False
        info.error = None
        return self.load_plugin(info)

    def list_plugins(self) -> list[dict]:
        """List all plugins with their status."""
        return [
            {
                "name": info.name,
                "tool": info.tool_name,
                "loaded": info.loaded,
                "error": info.error,
                "path": str(info.module_path),
            }
            for info in self._plugins.values()
        ]
