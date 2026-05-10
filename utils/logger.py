"""
J.A.R.V.I.S ULTIMATE — Structured Logger
Provides consistent, filterable logging across all modules.
"""

from __future__ import annotations

import logging
import sys
import threading
import time
from enum import Enum
from typing import Optional


class LogLevel(Enum):
    DEBUG = "DEBUG"
    INFO = "INFO"
    WARN = "WARN"
    ERROR = "ERROR"
    FATAL = "FATAL"


class JarvisLogger:
    """
    Structured logger with context tags and output routing.
    Routes logs to: console, UI callback, and optionally file.
    """

    def __init__(self, name: str = "JARVIS"):
        self._name = name
        self._ui_callback = None
        self._lock = threading.Lock()
        self._log_file = None

        # Module tags for filtering
        self._tags = {
            "SYS": "#ffcc00",    # System
            "AI": "#00d4ff",     # AI/LLM
            "STT": "#88aaff",    # Speech-to-Text
            "TTS": "#ff88aa",    # Text-to-Speech
            "VIS": "#00ff88",    # Vision
            "AGT": "#ff6b00",    # Agent
            "MEM": "#cc44ff",    # Memory
            "ACT": "#44ffcc",    # Actions
            "ERR": "#ff3355",    # Errors
            "USR": "#d8f8ff",    # User input
        }

    def set_ui_callback(self, callback):
        """Set callback for sending logs to the UI."""
        self._ui_callback = callback

    def set_log_file(self, path: str):
        """Enable file logging."""
        try:
            self._log_file = open(path, "a", encoding="utf-8")
        except Exception as e:
            print(f"[Logger] ⚠️ Could not open log file: {e}")

    def _log(self, level: LogLevel, tag: str, message: str):
        """Internal log method."""
        timestamp = time.strftime("%H:%M:%S")
        formatted = f"[{timestamp}] [{level.value}] [{tag}] {message}"

        with self._lock:
            # Console output
            print(formatted)

            # UI callback
            if self._ui_callback:
                try:
                    ui_tag = tag.lower()
                    ui_text = f"{tag}: {message}"
                    self._ui_callback(ui_text)
                except Exception:
                    pass

            # File output
            if self._log_file:
                try:
                    full_timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
                    self._log_file.write(f"[{full_timestamp}] {formatted}\n")
                    self._log_file.flush()
                except Exception:
                    pass

    def debug(self, tag: str, message: str):
        self._log(LogLevel.DEBUG, tag, message)

    def info(self, tag: str, message: str):
        self._log(LogLevel.INFO, tag, message)

    def warn(self, tag: str, message: str):
        self._log(LogLevel.WARN, tag, message)

    def error(self, tag: str, message: str):
        self._log(LogLevel.ERROR, tag, message)

    def fatal(self, tag: str, message: str):
        self._log(LogLevel.FATAL, tag, message)

    # ── Convenience methods ──────────────────────────────────────────────

    def system(self, message: str):
        self.info("SYS", message)

    def ai(self, message: str):
        self.info("AI", message)

    def user(self, message: str):
        self.info("USR", message)

    def tool(self, tool_name: str, message: str):
        self.info("ACT", f"[{tool_name}] {message}")

    def memory(self, message: str):
        self.info("MEM", message)

    def agent(self, message: str):
        self.info("AGT", message)

    def err(self, module: str, message: str):
        self.error("ERR", f"[{module}] {message}")

    def jarvis(self, message: str):
        """Log what JARVIS says."""
        self.info("AI", f"JARVIS: {message}")


# Global singleton
_logger: Optional[JarvisLogger] = None
_logger_lock = threading.Lock()


def get_logger() -> JarvisLogger:
    """Get the global logger."""
    global _logger
    if _logger is None:
        with _logger_lock:
            if _logger is None:
                _logger = JarvisLogger()
    return _logger
