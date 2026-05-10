"""
J.A.R.V.I.S ULTIMATE — Event Bus
Centralized pub/sub system for decoupled module communication.
"""

from __future__ import annotations

import threading
import time
from collections import defaultdict
from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Any, Callable, Optional


class EventType(Enum):
    """All system events."""
    # Audio events
    SPEECH_DETECTED = auto()
    SPEECH_ENDED = auto()
    TRANSCRIPTION_COMPLETE = auto()
    TTS_STARTED = auto()
    TTS_FINISHED = auto()

    # State events
    STATE_CHANGED = auto()  # LISTENING, THINKING, SPEAKING, etc.
    MUTE_TOGGLED = auto()

    # Command events
    TEXT_COMMAND_RECEIVED = auto()
    TOOL_CALL_STARTED = auto()
    TOOL_CALL_COMPLETED = auto()
    TOOL_CALL_FAILED = auto()

    # Agent events
    TASK_SUBMITTED = auto()
    TASK_COMPLETED = auto()
    TASK_FAILED = auto()
    TASK_CANCELLED = auto()

    # System events
    CONFIG_CHANGED = auto()
    SHUTDOWN_REQUESTED = auto()
    ERROR_OCCURRED = auto()
    LOG_ENTRY = auto()

    # Memory events
    MEMORY_SAVED = auto()
    MEMORY_LOADED = auto()

    # UI events
    FILE_UPLOADED = auto()
    FILE_PROCESSED = auto()

    # Proactive events
    NOTIFICATION_DETECTED = auto()
    IDLE_DETECTED = auto()
    APPLICATION_FOCUSED = auto()


@dataclass
class Event:
    """An event with metadata."""
    type: EventType
    data: dict = field(default_factory=dict)
    source: str = ""
    timestamp: float = field(default_factory=time.time)

    def get(self, key: str, default: Any = None) -> Any:
        return self.data.get(key, default)


# Callback type: Callable[[Event], None]
EventCallback = Callable[[Event], None]


class EventBus:
    """
    Thread-safe publish/subscribe event bus.

    Usage:
        bus = EventBus()
        bus.subscribe(EventType.STATE_CHANGED, my_handler)
        bus.publish(Event(EventType.STATE_CHANGED, {"state": "THINKING"}))
    """

    def __init__(self):
        self._subscribers: dict[EventType, list[tuple[str, EventCallback]]] = defaultdict(list)
        self._lock = threading.RLock()
        self._event_log: list[Event] = []
        self._max_log = 1000
        self._async_handlers: dict[EventType, list[tuple[str, EventCallback]]] = defaultdict(list)

    def subscribe(self, event_type: EventType, callback: EventCallback, name: str = ""):
        """Subscribe to an event type."""
        with self._lock:
            subscriber_name = name or callback.__name__ or "anonymous"
            self._subscribers[event_type].append((subscriber_name, callback))

    def unsubscribe(self, event_type: EventType, callback: EventCallback):
        """Remove a subscription."""
        with self._lock:
            self._subscribers[event_type] = [
                (name, cb) for name, cb in self._subscribers[event_type]
                if cb != callback
            ]

    def subscribe_async(self, event_type: EventType, callback: EventCallback, name: str = ""):
        """Subscribe but handler runs in a background thread."""
        with self._lock:
            subscriber_name = name or callback.__name__ or "async_anonymous"
            self._async_handlers[event_type].append((subscriber_name, callback))

    def publish(self, event: Event):
        """Publish an event to all subscribers (synchronous)."""
        with self._lock:
            # Log event
            self._event_log.append(event)
            if len(self._event_log) > self._max_log:
                self._event_log = self._event_log[-self._max_log:]

            handlers = list(self._subscribers.get(event.type, []))
            async_handlers = list(self._async_handlers.get(event.type, []))

        # Call sync handlers
        for name, callback in handlers:
            try:
                callback(event)
            except Exception as e:
                print(f"[EventBus] ⚠️ Handler '{name}' failed for {event.type.name}: {e}")

        # Call async handlers in background threads
        for name, callback in async_handlers:
            threading.Thread(
                target=self._safe_call,
                args=(callback, event, name),
                daemon=True,
                name=f"EventBus-{name}-{event.type.name}"
            ).start()

    def _safe_call(self, callback: EventCallback, event: Event, name: str):
        """Safely execute a callback."""
        try:
            callback(event)
        except Exception as e:
            print(f"[EventBus] ⚠️ Async handler '{name}' failed for {event.type.name}: {e}")

    def get_recent_events(self, event_type: Optional[EventType] = None, count: int = 10) -> list[Event]:
        """Get recent events, optionally filtered by type."""
        with self._lock:
            if event_type:
                filtered = [e for e in self._event_log if e.type == event_type]
            else:
                filtered = list(self._event_log)
            return filtered[-count:]

    def clear_log(self):
        """Clear the event log."""
        with self._lock:
            self._event_log.clear()


# Global singleton
_bus: Optional[EventBus] = None
_bus_lock = threading.Lock()


def get_event_bus() -> EventBus:
    """Get the global event bus singleton."""
    global _bus
    if _bus is None:
        with _bus_lock:
            if _bus is None:
                _bus = EventBus()
    return _bus
