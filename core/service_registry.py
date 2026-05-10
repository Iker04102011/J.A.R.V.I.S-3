"""
J.A.R.V.I.S ULTIMATE — Service Registry
Service Locator pattern for dependency injection.
Allows swapping implementations without touching consumers.
"""

from __future__ import annotations

import threading
from typing import Any, Optional, Type, TypeVar, Protocol

T = TypeVar("T")


class ServiceRegistry:
    """
    Central registry for all services.
    Allows registering, resolving, and swapping service implementations.
    """

    def __init__(self):
        self._services: dict[str, Any] = {}
        self._factories: dict[str, callable] = {}
        self._lock = threading.RLock()

    def register(self, name: str, instance: Any):
        """Register a service instance."""
        with self._lock:
            self._services[name] = instance
            print(f"[Registry] ✅ Registered: {name}")

    def register_factory(self, name: str, factory: callable):
        """Register a lazy factory. Instance created on first resolve."""
        with self._lock:
            self._factories[name] = factory

    def resolve(self, name: str, default: Any = None) -> Any:
        """Resolve a service by name."""
        with self._lock:
            # Check existing instance
            if name in self._services:
                return self._services[name]

            # Try factory
            if name in self._factories:
                instance = self._factories[name]()
                self._services[name] = instance
                return instance

            if default is not None:
                return default

            raise KeyError(f"Service '{name}' not registered")

    def has(self, name: str) -> bool:
        """Check if a service is available."""
        with self._lock:
            return name in self._services or name in self._factories

    def swap(self, name: str, instance: Any):
        """Hot-swap a service implementation."""
        with self._lock:
            old = self._services.get(name)
            self._services[name] = instance
            print(f"[Registry] 🔄 Swapped: {name}")

    def remove(self, name: str):
        """Remove a service."""
        with self._lock:
            self._services.pop(name, None)
            self._factories.pop(name, None)

    def list_services(self) -> list[str]:
        """List all registered service names."""
        with self._lock:
            return list(set(list(self._services.keys()) + list(self._factories.keys())))


# ── Service name constants ──────────────────────────────────────────────

class Services:
    """Well-known service names."""
    LLM_CLIENT = "llm_client"         # OllamaClient or compatible
    STT_ENGINE = "stt_engine"          # Speech-to-text
    TTS_ENGINE = "tts_engine"          # Text-to-speech
    VISION = "vision"                  # Screen/camera processor
    EVENT_BUS = "event_bus"            # Event bus
    CONFIG = "config"                  # Config manager
    MEMORY = "memory"                  # Memory manager
    TASK_QUEUE = "task_queue"          # Agent task queue
    TOOL_REGISTRY = "tool_registry"    # Tool/action registry


# Global singleton
_registry: Optional[ServiceRegistry] = None
_registry_lock = threading.Lock()


def get_registry() -> ServiceRegistry:
    """Get the global service registry."""
    global _registry
    if _registry is None:
        with _registry_lock:
            if _registry is None:
                _registry = ServiceRegistry()
    return _registry
