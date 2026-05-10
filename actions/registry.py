"""
J.A.R.V.I.S ULTIMATE — Tool Registry
Centralized registry for all tools with auto-discovery and dynamic loading.
Replaces the monolithic if/elif chain in the original main.py.
"""

from __future__ import annotations

import importlib
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Optional

from utils.logger import get_logger

log = get_logger()


@dataclass
class ToolDef:
    """Definition of a registered tool."""
    name: str
    handler: Callable
    description: str = ""
    parameters_schema: dict = field(default_factory=dict)
    module_name: str = ""
    requires_api: bool = False
    api_name: str = ""


class ToolRegistry:
    """
    Central registry for all JARVIS tools.
    Replaces the massive if/elif chain with a clean lookup table.
    Supports dynamic registration and hot-reloading.
    """

    def __init__(self):
        self._tools: dict[str, ToolDef] = {}
        self._lock = threading.RLock()
        self._initialized = False

    def register(self, name: str, handler: Callable, description: str = "",
                 parameters_schema: dict = None, **kwargs):
        """Register a tool."""
        with self._lock:
            self._tools[name] = ToolDef(
                name=name,
                handler=handler,
                description=description,
                parameters_schema=parameters_schema or {},
                **kwargs,
            )
            log.debug("Registry", f"Registered tool: {name}")

    def unregister(self, name: str):
        """Remove a tool."""
        with self._lock:
            self._tools.pop(name, None)

    def execute(self, name: str, args: dict, **kwargs) -> str:
        """
        Execute a tool by name.
        Returns the tool's result as a string, or an error message.
        """
        with self._lock:
            tool = self._tools.get(name)

        if tool is None:
            return f"Unknown tool: {name}"

        try:
            log.tool(name, f"Executing with args: {str(args)[:100]}")
            result = tool.handler(parameters=args, **kwargs)
            result_str = str(result) if result else "Done."
            log.tool(name, f"Result: {result_str[:80]}")
            return result_str

        except Exception as e:
            log.err(name, f"Failed: {e}")
            return f"Tool '{name}' failed: {e}"

    def has(self, name: str) -> bool:
        """Check if a tool is registered."""
        return name in self._tools

    def get_tool(self, name: str) -> Optional[ToolDef]:
        """Get tool definition by name."""
        return self._tools.get(name)

    def list_tools(self) -> list[str]:
        """List all registered tool names."""
        return list(self._tools.keys())

    def get_tool_descriptions(self) -> dict[str, str]:
        """Get {name: description} for all tools."""
        return {name: tool.description for name, tool in self._tools.items()}

    def auto_discover_actions(self, actions_dir: Path):
        """
        Auto-discover and register tools from the actions directory.
        Convention: Each .py file exports a function matching the filename.
        """
        if not actions_dir.is_dir():
            log.warn("Registry", f"Actions dir not found: {actions_dir}")
            return

        discovered = 0
        for py_file in sorted(actions_dir.glob("*.py")):
            if py_file.name.startswith("_"):
                continue

            module_name = f"actions.{py_file.stem}"
            tool_name = py_file.stem

            # Skip if already registered
            if tool_name in self._tools:
                continue

            try:
                # Import the module
                if module_name not in __import__('sys').modules:
                    spec = importlib.util.spec_from_file_location(module_name, py_file)
                    if spec and spec.loader:
                        module = importlib.util.module_from_spec(spec)
                        __import__('sys').modules[module_name] = module
                        spec.loader.exec_module(module)
                    else:
                        continue
                else:
                    module = __import__('sys').modules[module_name]

                # Find the handler function
                handler = getattr(module, tool_name, None)
                if handler is None:
                    # Try alternative naming
                    for candidate in ["handler", "execute", "run"]:
                        handler = getattr(module, candidate, None)
                        if handler is not None:
                            break

                if handler and callable(handler):
                    description = getattr(module, "TOOL_DESCRIPTION", "") or (module.__doc__ or "").strip()[:200]
                    self.register(
                        name=tool_name,
                        handler=handler,
                        description=description,
                        module_name=module_name,
                    )
                    discovered += 1

            except Exception as e:
                log.warn("Registry", f"Could not load {py_file.name}: {e}")

        log.system(f"Auto-discovered {discovered} tools from actions/")
        self._initialized = True


# Global singleton
_registry: Optional[ToolRegistry] = None
_registry_lock = threading.Lock()


def get_tool_registry() -> ToolRegistry:
    """Get the global tool registry."""
    global _registry
    if _registry is None:
        with _registry_lock:
            if _registry is None:
                _registry = ToolRegistry()
    return _registry
