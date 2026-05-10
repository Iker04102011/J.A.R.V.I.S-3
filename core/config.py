"""
J.A.R.V.I.S ULTIMATE — Configuration Manager
Robust config with validation, hot-reload, and environment variable support.
"""

from __future__ import annotations

import json
import os
import sys
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional


def get_base_dir() -> Path:
    """Resolve base directory for both frozen and source installations."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).resolve().parent.parent


BASE_DIR = get_base_dir()
CONFIG_DIR = BASE_DIR / "config"
API_FILE = CONFIG_DIR / "api_keys.json"
PROMPT_PATH = BASE_DIR / "core" / "prompt.txt"

# ── Singleton config instance ──────────────────────────────────────────────

_config_lock = threading.RLock()
_config_instance: Optional["JarvisConfig"] = None


def get_config() -> "JarvisConfig":
    """Get the global config singleton."""
    global _config_instance
    if _config_instance is None:
        with _config_lock:
            if _config_instance is None:
                _config_instance = JarvisConfig()
    return _config_instance


def reload_config() -> "JarvisConfig":
    """Force reload configuration from disk."""
    global _config_instance
    with _config_lock:
        _config_instance = JarvisConfig()
    return _config_instance


@dataclass
class JarvisConfig:
    """
    Centralized configuration with validation and defaults.
    Reads from config/api_keys.json with environment variable overrides.
    Environment variables take precedence: JARVIS_<SECTION>_<KEY>
    """

    # ── LLM Backend ────────────────────────────────────────────────────────
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "qwen2.5:14b"
    gemini_api_key: str = ""

    # ── Audio ──────────────────────────────────────────────────────────────
    channels: int = 1
    sample_rate: int = 16000
    chunk_size: int = 1024
    silence_threshold: float = 0.015
    silence_duration: float = 1.2
    max_record_seconds: int = 30

    # ── Whisper STT ────────────────────────────────────────────────────────
    whisper_model_size: str = "base"
    whisper_device: str = "cpu"
    whisper_compute_type: str = "int8"

    # ── Piper TTS ──────────────────────────────────────────────────────────
    piper_model: str = "en_US-amy-medium.onnx"
    tts_fallback: str = "espeak"  # "espeak" | "edge-tts"

    # ── System ─────────────────────────────────────────────────────────────
    os_system: str = ""  # Auto-detected
    max_concurrent_tasks: int = 1
    max_history_messages: int = 50
    history_trim_target: int = 30

    # ── Memory ─────────────────────────────────────────────────────────────
    memory_max_chars: int = 6000
    memory_entry_max_length: int = 500

    # ── Vision ─────────────────────────────────────────────────────────────
    vision_model: str = "models/gemini-2.5-flash-native-audio-preview-12-2025"
    vision_enabled: bool = False  # Only enabled when Gemini key exists
    image_max_width: int = 640
    image_max_height: int = 360
    jpeg_quality: int = 60

    # ── Agent ──────────────────────────────────────────────────────────────
    agent_max_replan_attempts: int = 3
    agent_step_timeout: int = 120
    agent_max_steps: int = 8

    # ── UI ─────────────────────────────────────────────────────────────────
    ui_default_width: int = 980
    ui_default_height: int = 700
    ui_min_width: int = 820
    ui_min_height: int = 580

    # ── Proactive features ─────────────────────────────────────────────────
    daily_briefing_enabled: bool = False
    daily_briefing_time: str = "08:00"
    notification_monitor: bool = False

    def __post_init__(self):
        """Load config from disk and apply environment overrides."""
        self._load_from_disk()
        self._apply_env_overrides()
        self._auto_detect_os()
        self._validate()
        self._last_modified = time.time()

    def _load_from_disk(self):
        """Load configuration from api_keys.json."""
        if not API_FILE.exists():
            return
        try:
            data = json.loads(API_FILE.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                return

            # Map JSON keys to config fields
            field_mapping = {
                "ollama_model": "ollama_model",
                "ollama_base_url": "ollama_base_url",
                "gemini_api_key": "gemini_api_key",
                "os_system": "os_system",
                "whisper_model_size": "whisper_model_size",
                "whisper_device": "whisper_device",
                "piper_model": "piper_model",
                "vision_model": "vision_model",
                "daily_briefing_enabled": "daily_briefing_enabled",
                "daily_briefing_time": "daily_briefing_time",
            }
            for json_key, attr_name in field_mapping.items():
                if json_key in data:
                    value = data[json_key]
                    current = getattr(self, attr_name)
                    # Type coerce
                    if isinstance(current, bool):
                        value = bool(value)
                    elif isinstance(current, int) and not isinstance(value, bool):
                        try:
                            value = int(value)
                        except (ValueError, TypeError):
                            pass
                    elif isinstance(current, float):
                        try:
                            value = float(value)
                        except (ValueError, TypeError):
                            pass
                    setattr(self, attr_name, value)

            # Auto-enable vision if Gemini key is present
            if data.get("gemini_api_key"):
                self.vision_enabled = True

        except Exception as e:
            print(f"[Config] ⚠️ Load error: {e}")

    def _apply_env_overrides(self):
        """Environment variables override file config. Format: JARVIS_<KEY>"""
        env_map = {
            "JARVIS_OLLAMA_URL": "ollama_base_url",
            "JARVIS_OLLAMA_MODEL": "ollama_model",
            "JARVIS_GEMINI_KEY": "gemini_api_key",
            "JARVIS_WHISPER_SIZE": "whisper_model_size",
            "JARVIS_WHISPER_DEVICE": "whisper_device",
            "JARVIS_PIPER_MODEL": "piper_model",
            "JARVIS_OS": "os_system",
            "PIPER_MODEL": "piper_model",  # Legacy compat
        }
        for env_var, attr_name in env_map.items():
            value = os.environ.get(env_var)
            if value:
                setattr(self, attr_name, value)

    def _auto_detect_os(self):
        """Auto-detect OS if not configured."""
        if not self.os_system:
            system = platform.system()
            self.os_system = {"Windows": "windows", "Darwin": "mac", "Linux": "linux"}.get(system, "linux")

    def _validate(self):
        """Validate critical configuration values."""
        # Clamp numeric values
        self.silence_threshold = max(0.001, min(0.1, self.silence_threshold))
        self.silence_duration = max(0.3, min(5.0, self.silence_duration))
        self.max_record_seconds = max(5, min(120, self.max_record_seconds))
        self.max_history_messages = max(10, min(200, self.max_history_messages))
        self.memory_max_chars = max(1000, min(50000, self.memory_max_chars))

        # Validate whisper model size
        valid_whisper = {"tiny", "base", "small", "medium", "large-v3"}
        if self.whisper_model_size not in valid_whisper:
            print(f"[Config] ⚠️ Invalid whisper size '{self.whisper_model_size}', using 'base'")
            self.whisper_model_size = "base"

        # Validate whisper device
        if self.whisper_device not in ("cpu", "cuda", "auto"):
            self.whisper_device = "cpu"

    def save(self):
        """Persist current config to disk."""
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        data = {
            "ollama_base_url": self.ollama_base_url,
            "ollama_model": self.ollama_model,
            "gemini_api_key": self.gemini_api_key,
            "os_system": self.os_system,
            "whisper_model_size": self.whisper_model_size,
            "whisper_device": self.whisper_device,
            "piper_model": self.piper_model,
            "vision_model": self.vision_model,
            "daily_briefing_enabled": self.daily_briefing_enabled,
            "daily_briefing_time": self.daily_briefing_time,
        }
        with _config_lock:
            API_FILE.write_text(
                json.dumps(data, indent=2, ensure_ascii=False),
                encoding="utf-8",
            )
            self._last_modified = time.time()
        print("[Config] 💾 Saved to disk")

    def update(self, key: str, value: Any):
        """Update a single config value and persist."""
        if hasattr(self, key):
            setattr(self, key, value)
            self.save()
        else:
            print(f"[Config] ⚠️ Unknown config key: {key}")

    def load_system_prompt(self) -> str:
        """Load the system prompt from file."""
        try:
            return PROMPT_PATH.read_text(encoding="utf-8")
        except Exception:
            return (
                "You are JARVIS, an advanced AI assistant. "
                "Be concise, direct, and always use the provided tools to complete tasks. "
                "Never simulate or guess results — always call the appropriate tool."
            )

    @property
    def is_ollama_configured(self) -> bool:
        """Check if Ollama is likely configured."""
        return bool(self.ollama_model)

    @property
    def is_gemini_configured(self) -> bool:
        """Check if Gemini API key is available."""
        return bool(self.gemini_api_key and len(self.gemini_api_key) > 10)

    @property
    def is_vision_available(self) -> bool:
        """Check if vision capabilities are available."""
        return self.vision_enabled and self.is_gemini_configured


# Need platform import for _auto_detect_os
import platform
