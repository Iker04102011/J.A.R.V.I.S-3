"""
╔══════════════════════════════════════════════════════════════════╗
║              J.A.R.V.I.S ULTIMATE — Main Entry Point            ║
║              Massively improved MARK XXXIX                       ║
╚══════════════════════════════════════════════════════════════════╝

FIXES from original:
- wave import at module level
- JSON syntax in tool definitions
- Duplicate key in computer_control
- Graceful shutdown
- _active_count management
- Conversation history trimming
- Config reads model from settings
- Ollama reconnection + model validation
"""

from __future__ import annotations

import asyncio
import json
import os
import queue
import sys
import threading
import time
import traceback
import wave
from datetime import datetime
from pathlib import Path
from typing import Optional

import numpy as np
import requests
import sounddevice as sd

from core.config import get_config, JarvisConfig, BASE_DIR
from core.event_bus import EventBus, Event, EventType, get_event_bus
from core.service_registry import ServiceRegistry, Services, get_registry
from core.plugin_manager import PluginManager
from actions.registry import ToolRegistry, get_tool_registry
from memory.memory_manager import load_memory, update_memory, format_memory_for_prompt
from voice.stt import STTManager
from voice.tts import TTSManager
from voice.vad import VoiceActivityDetector, VADConfig
from utils.logger import JarvisLogger, get_logger
from ui import JarvisUI


# ═══════════════════════════════════════════════════════════════════════════
# OLLAMA CLIENT — With proper model validation and error handling
# ═══════════════════════════════════════════════════════════════════════════

class OllamaClient:
    """
    Thin wrapper around Ollama's OpenAI-compatible chat endpoint.
    FIXED: Model validation, better error messages, reconnection logic.
    """

    def __init__(self, base_url: str, model: str):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self._session = requests.Session()
        self._last_healthy = 0.0
        self._available_models: list[str] = []

    def chat(self, messages: list, tools: list | None = None) -> dict:
        """Send chat request to Ollama with retry logic."""
        payload = {
            "model": self.model,
            "messages": messages,
            "stream": False,
        }
        if tools:
            payload["tools"] = tools

        for attempt in range(3):
            try:
                resp = self._session.post(
                    f"{self.base_url}/api/chat",
                    json=payload,
                    timeout=120,
                )

                if resp.status_code == 404:
                    # Model not found - give helpful error
                    available = self._get_available_models()
                    raise requests.exceptions.RequestException(
                        f"Model '{self.model}' not found. "
                        f"Available models: {', '.join(available) if available else 'none'}. "
                        f"Run 'ollama pull {self.model}' to download it."
                    )

                resp.raise_for_status()
                self._last_healthy = time.time()
                return resp.json()

            except requests.exceptions.ConnectionError:
                if attempt < 2:
                    log.warn("LLM", f"Ollama connection failed, retrying ({attempt+1}/3)...")
                    time.sleep(2)
                else:
                    raise
            except requests.exceptions.Timeout:
                if attempt < 2:
                    log.warn("LLM", f"Ollama timeout, retrying ({attempt+1}/3)...")
                    time.sleep(1)
                else:
                    raise

    def _get_available_models(self) -> list[str]:
        """Get list of available models from Ollama."""
        try:
            resp = self._session.get(f"{self.base_url}/api/tags", timeout=5)
            if resp.status_code == 200:
                data = resp.json()
                self._available_models = [m["name"] for m in data.get("models", [])]
                return self._available_models
        except Exception:
            pass
        return []

    def is_available(self) -> bool:
        """Check if Ollama is reachable."""
        try:
            resp = self._session.get(f"{self.base_url}/api/tags", timeout=5)
            available = resp.status_code == 200
            if available:
                self._last_healthy = time.time()
                # Cache available models
                data = resp.json()
                self._available_models = [m["name"] for m in data.get("models", [])]
            return available
        except Exception:
            return False

    def validate_model(self) -> tuple[bool, str]:
        """Check if the configured model is available."""
        available = self._get_available_models()

        if not available:
            return False, "No models found in Ollama. Run 'ollama pull qwen2.5:14b' to download a model."

        # Check exact match
        if self.model in available:
            return True, f"Model '{self.model}' is available."

        # Check with :latest suffix
        if f"{self.model}:latest" in available:
            self.model = f"{self.model}:latest"
            return True, f"Model found as '{self.model}'."

        # Check without :latest suffix
        model_base = self.model.split(":")[0]
        for m in available:
            if m.startswith(model_base):
                return True, f"Similar model found: '{m}'. Using '{self.model}'."

        return False, (
            f"Model '{self.model}' not found. "
            f"Available: {', '.join(available[:5])}. "
            f"Run 'ollama pull {self.model}' to download it."
        )

    def wait_for_connection(self, timeout: float = 30) -> bool:
        """Wait for Ollama to become available."""
        start = time.time()
        while time.time() - start < timeout:
            if self.is_available():
                return True
            time.sleep(2)
        return False


# ═══════════════════════════════════════════════════════════════════════════
# TOOL DECLARATIONS — FIXED JSON
# ═══════════════════════════════════════════════════════════════════════════

def _build_tool_declarations() -> list[dict]:
    """Build tool declarations for Ollama/LLM. All JSON syntax fixed."""
    return [
        {
            "type": "function",
            "function": {
                "name": "open_app",
                "description": "Opens any application on the computer. Use for: open, launch, start any app or program.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "app_name": {"type": "string", "description": "Name of the application (e.g. 'Chrome', 'Spotify')"}
                    },
                    "required": ["app_name"]
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "web_search",
                "description": "Searches the web for any information.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "query": {"type": "string", "description": "Search query"},
                        "mode": {"type": "string", "description": "search or compare"},
                        "items": {"type": "array", "items": {"type": "string"}, "description": "Items to compare"},
                        "aspect": {"type": "string", "description": "price, specs, reviews"}
                    },
                    "required": ["query"]
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "weather_report",
                "description": "Gives the weather report to user",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "city": {"type": "string", "description": "City name"}
                    },
                    "required": ["city"]
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "send_message",
                "description": "Sends a text message via WhatsApp, Telegram, or other messaging platform.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "receiver": {"type": "string", "description": "Recipient contact name"},
                        "message_text": {"type": "string", "description": "The message to send"},
                        "platform": {"type": "string", "description": "Platform: WhatsApp, Telegram, etc."}
                    },
                    "required": ["receiver", "message_text", "platform"]
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "reminder",
                "description": "Sets a timed reminder.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "date": {"type": "string", "description": "Date in YYYY-MM-DD format"},
                        "time": {"type": "string", "description": "Time in HH:MM format (24h)"},
                        "message": {"type": "string", "description": "Reminder message text"}
                    },
                    "required": ["date", "time", "message"]
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "youtube_video",
                "description": "Controls YouTube: play videos, summarize content, get info, show trending.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "action": {"type": "string", "description": "play, summarize, get_info, trending"},
                        "query": {"type": "string", "description": "Search query for play action"},
                        "save": {"type": "boolean", "description": "Save summary to file"},
                        "region": {"type": "string", "description": "Country code for trending"},
                        "url": {"type": "string", "description": "Video URL for get_info"}
                    },
                    "required": []
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "screen_process",
                "description": "Captures and analyzes the screen or webcam. MUST be called for visual tasks.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "angle": {"type": "string", "description": "screen or camera"},
                        "text": {"type": "string", "description": "Question about the image"}
                    },
                    "required": ["text"]
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "computer_settings",
                "description": "Controls computer: volume, brightness, wifi, close apps, power, etc.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "action": {"type": "string", "description": "The action to perform"},
                        "description": {"type": "string", "description": "Natural language description"},
                        "value": {"type": "string", "description": "Optional value"}
                    },
                    "required": []
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "browser_control",
                "description": "Controls web browser: open websites, click elements, fill forms, scroll.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "action": {"type": "string"},
                        "url": {"type": "string"},
                        "query": {"type": "string"},
                        "text": {"type": "string"},
                        "selector": {"type": "string"},
                        "direction": {"type": "string"},
                        "amount": {"type": "integer"}
                    },
                    "required": ["action"]
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "file_controller",
                "description": "Manages files and folders: list, create, delete, move, copy, read, write, find.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "action": {"type": "string"},
                        "path": {"type": "string"},
                        "destination": {"type": "string"},
                        "new_name": {"type": "string"},
                        "content": {"type": "string"},
                        "name": {"type": "string"},
                        "count": {"type": "integer"}
                    },
                    "required": ["action"]
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "desktop_control",
                "description": "Controls the desktop: wallpaper, organize, clean, list.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "action": {"type": "string"},
                        "path": {"type": "string"},
                        "task": {"type": "string"}
                    },
                    "required": ["action"]
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "code_helper",
                "description": "Writes, edits, explains, runs code files.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "action": {"type": "string"},
                        "description": {"type": "string"},
                        "language": {"type": "string"},
                        "file_path": {"type": "string"},
                        "code": {"type": "string"}
                    },
                    "required": ["action"]
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "dev_agent",
                "description": "Builds complete multi-file projects from scratch.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "description": {"type": "string"},
                        "language": {"type": "string"},
                        "project_name": {"type": "string"}
                    },
                    "required": ["description"]
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "agent_task",
                "description": "Executes complex multi-step tasks requiring multiple tools. DO NOT use for single commands.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "goal": {"type": "string"},
                        "priority": {"type": "string"}
                    },
                    "required": ["goal"]
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "computer_control",
                "description": "Direct computer control: type, click, hotkeys, scroll, mouse.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "action": {"type": "string"},
                        "text": {"type": "string"},
                        "x": {"type": "integer"},
                        "y": {"type": "integer"},
                        "keys": {"type": "string"},
                        "key": {"type": "string"},
                        "direction": {"type": "string"},
                        "amount": {"type": "integer"},
                        "description": {"type": "string"}
                    },
                    "required": ["action"]
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "game_updater",
                "description": "Steam/Epic Games management: install, update, list games.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "action": {"type": "string"},
                        "platform": {"type": "string"},
                        "game_name": {"type": "string"}
                    },
                    "required": []
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "flight_finder",
                "description": "Searches for flights.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "origin": {"type": "string"},
                        "destination": {"type": "string"},
                        "date": {"type": "string"},
                        "return_date": {"type": "string"}
                    },
                    "required": ["origin", "destination", "date"]
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "file_processor",
                "description": "Processes uploaded files: images, PDFs, documents, code, audio, video.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "file_path": {"type": "string"},
                        "action": {"type": "string"},
                        "instruction": {"type": "string"}
                    },
                    "required": []
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "shutdown_jarvis",
                "description": "Shuts down the assistant. Call when user says goodbye, quit, close.",
                "parameters": {
                    "type": "object",
                    "properties": {},
                    "required": []
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "save_memory",
                "description": "Save an important personal fact about the user to long-term memory.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "category": {"type": "string"},
                        "key": {"type": "string"},
                        "value": {"type": "string"}
                    },
                    "required": ["category", "key", "value"]
                }
            }
        },
    ]


# ═══════════════════════════════════════════════════════════════════════════
# MAIN ASSISTANT CLASS
# ═══════════════════════════════════════════════════════════════════════════

log = get_logger()


class JarvisLive:
    """The main J.A.R.V.I.S assistant controller."""

    def __init__(self, ui: JarvisUI):
        self.ui = ui
        self._running = True
        self._ready = False
        self._config = get_config()

        # Set up logging
        log.set_ui_callback(ui.write_log)

        # Event bus
        self._event_bus = get_event_bus()

        # Audio queue for TTS playback
        self._audio_queue: queue.Queue = queue.Queue(maxsize=50)

        # Conversation history
        self._history: list[dict] = []
        self._history_lock = threading.Lock()

        # Voice pipeline
        self._stt = STTManager()
        self._tts = TTSManager()
        self._vad = VoiceActivityDetector(VADConfig(
            sample_rate=self._config.sample_rate,
            channels=self._config.channels,
            chunk_size=self._config.chunk_size,
            silence_threshold=self._config.silence_threshold,
            silence_duration=self._config.silence_duration,
            max_record_seconds=self._config.max_record_seconds,
        ))

        # LLM Client
        self._ollama = OllamaClient(
            base_url=self._config.ollama_base_url,
            model=self._config.ollama_model,
        )

        # Tool declarations
        self._tools = _build_tool_declarations()

        # Tool registry
        self._tool_registry = get_tool_registry()
        self._register_tool_handlers()

        # Set up UI callback
        self.ui.on_text_command = self._on_text_command

        # Register event handlers
        self._event_bus.subscribe(EventType.SHUTDOWN_REQUESTED, self._handle_shutdown)

    def _register_tool_handlers(self):
        """Register all tool handlers in the registry."""
        from actions.open_app import open_app
        from actions.weather_report import weather_action
        from actions.browser_control import browser_control
        from actions.file_controller import file_controller
        from actions.send_message import send_message
        from actions.reminder import reminder
        from actions.youtube_video import youtube_video
        from actions.screen_processor import screen_process
        from actions.computer_settings import computer_settings
        from actions.desktop import desktop_control
        from actions.code_helper import code_helper
        from actions.dev_agent import dev_agent
        from actions.web_search import web_search as web_search_action
        from actions.computer_control import computer_control
        from actions.game_updater import game_updater
        from actions.flight_finder import flight_finder
        from actions.file_processor import file_processor

        registry = self._tool_registry
        registry.register("open_app", lambda parameters, **kw: open_app(parameters=parameters, response=None, player=self.ui))
        registry.register("weather_report", lambda parameters, **kw: weather_action(parameters=parameters, player=self.ui))
        registry.register("browser_control", lambda parameters, **kw: browser_control(parameters=parameters, player=self.ui))
        registry.register("file_controller", lambda parameters, **kw: file_controller(parameters=parameters, player=self.ui))
        registry.register("send_message", lambda parameters, **kw: send_message(parameters=parameters, response=None, player=self.ui, session_memory=None))
        registry.register("reminder", lambda parameters, **kw: reminder(parameters=parameters, response=None, player=self.ui))
        registry.register("youtube_video", lambda parameters, **kw: youtube_video(parameters=parameters, response=None, player=self.ui))
        registry.register("computer_settings", lambda parameters, **kw: computer_settings(parameters=parameters, response=None, player=self.ui))
        registry.register("desktop_control", lambda parameters, **kw: desktop_control(parameters=parameters, player=self.ui))
        registry.register("code_helper", lambda parameters, **kw: code_helper(parameters=parameters, player=self.ui, speak=self.speak))
        registry.register("dev_agent", lambda parameters, **kw: dev_agent(parameters=parameters, player=self.ui, speak=self.speak))
        registry.register("web_search", lambda parameters, **kw: web_search_action(parameters=parameters, player=self.ui))
        registry.register("computer_control", lambda parameters, **kw: computer_control(parameters=parameters, player=self.ui))
        registry.register("game_updater", lambda parameters, **kw: game_updater(parameters=parameters, player=self.ui, speak=self.speak))
        registry.register("flight_finder", lambda parameters, **kw: flight_finder(parameters=parameters, player=self.ui))

        def _file_processor_wrapper(parameters, **kw):
            if not parameters.get("file_path") and self.ui.current_file:
                parameters["file_path"] = self.ui.current_file
            return file_processor(parameters=parameters, player=self.ui, speak=self.speak)
        registry.register("file_processor", _file_processor_wrapper)

        def _screen_process_wrapper(parameters, **kw):
            threading.Thread(
                target=screen_process,
                kwargs={"parameters": parameters, "response": None, "player": self.ui, "session_memory": None},
                daemon=True,
            ).start()
            return "Vision module activated."
        registry.register("screen_process", _screen_process_wrapper)

        log.system(f"Registered {len(registry.list_tools())} tool handlers")

    def _build_system_prompt(self) -> str:
        """Build system prompt with memory context and time."""
        memory = load_memory()
        mem_str = format_memory_for_prompt(memory)
        now = datetime.now()
        time_str = now.strftime("%A, %B %d, %Y — %I:%M %p")
        time_ctx = f"[CURRENT DATE & TIME]\nRight now it is: {time_str}\nUse this to calculate exact times for reminders.\n\n"
        parts = [time_ctx]
        if mem_str:
            parts.append(mem_str)
        parts.append(self._config.load_system_prompt())
        return "\n".join(parts)

    def speak(self, text: str):
        """Convert text to speech and enqueue for playback."""
        if not text:
            return
        log.jarvis(text)
        pcm = self._tts.speak(text)
        if pcm:
            try:
                self._audio_queue.put_nowait(pcm)
            except queue.Full:
                log.warn("TTS", "Audio queue full — dropping speech")

    def speak_error(self, tool_name: str, error):
        """Speak an error message."""
        short = str(error)[:120]
        log.err(tool_name, short)
        self.speak(f"Sir, {tool_name} encountered an error. {short}")

    def _on_text_command(self, text: str):
        """Handle text input from UI keyboard."""
        if not self._ready:
            self.ui.write_log("SYS: Still loading models, please wait…")
            return
        threading.Thread(target=self._process_turn, args=(text,), daemon=True, name="TextCommand").start()

    def _play_audio_thread(self):
        """Audio playback thread with proper lifecycle."""
        stream = None
        try:
            stream = sd.RawOutputStream(
                samplerate=self._config.sample_rate,
                channels=self._config.channels,
                dtype="int16",
                blocksize=self._config.chunk_size,
            )
            stream.start()
            while self._running:
                try:
                    pcm = self._audio_queue.get(timeout=0.2)
                except queue.Empty:
                    continue
                self._vad.set_speaking(True)
                self.ui.set_state("SPEAKING")
                try:
                    chunk_bytes = self._config.chunk_size * 2
                    for i in range(0, len(pcm), chunk_bytes):
                        if not self._running:
                            break
                        stream.write(pcm[i:i + chunk_bytes])
                except Exception as e:
                    log.err("TTS", f"Playback error: {e}")
                if self._audio_queue.empty():
                    self._vad.set_speaking(False)
                    if not self.ui.muted:
                        self.ui.set_state("LISTENING")
        except Exception as e:
            log.err("TTS", f"Audio thread error: {e}")
        finally:
            if stream:
                try:
                    stream.stop()
                    stream.close()
                except Exception:
                    pass

    def _execute_tool(self, name: str, args: dict) -> str:
        """Execute a tool using the registry."""
        log.tool(name, f"{args}")
        self.ui.set_state("THINKING")

        if name == "save_memory":
            category = args.get("category", "notes")
            key = args.get("key", "")
            value = args.get("value", "")
            if key and value:
                update_memory({category: {key: {"value": value}}})
                log.memory(f"💾 {category}/{key} = {value}")
            return "ok"

        if name == "shutdown_jarvis":
            return self._handle_shutdown_request()

        if name == "agent_task":
            return self._handle_agent_task(args)

        return self._tool_registry.execute(name, args)

    def _handle_shutdown_request(self) -> str:
        """Graceful shutdown."""
        self.ui.write_log("SYS: Shutdown requested.")
        self.speak("Goodbye, sir.")
        def _graceful_shutdown():
            time.sleep(2.0)
            self._running = False
            time.sleep(0.5)
            from PyQt6.QtWidgets import QApplication
            app = QApplication.instance()
            if app:
                app.quit()
        threading.Thread(target=_graceful_shutdown, daemon=True, name="Shutdown").start()
        return "Shutting down."

    def _handle_agent_task(self, args: dict) -> str:
        """Handle complex multi-step tasks."""
        try:
            from agent.task_queue import get_queue, TaskPriority
            priority_map = {"low": TaskPriority.LOW, "normal": TaskPriority.NORMAL, "high": TaskPriority.HIGH}
            priority = priority_map.get(args.get("priority", "normal").lower(), TaskPriority.NORMAL)
            task_id = get_queue().submit(goal=args.get("goal", ""), priority=priority, speak=self.speak)
            return f"Task started (ID: {task_id})."
        except Exception as e:
            log.err("Agent", f"Task submission failed: {e}")
            return f"Could not start task: {e}"

    def _process_turn(self, user_text: str):
        """Send user_text to Ollama, execute any tool calls, speak reply."""
        log.user(f"You: {user_text}")
        self.ui.set_state("THINKING")

        system_msg = {"role": "system", "content": self._build_system_prompt()}
        with self._history_lock:
            self._history.append({"role": "user", "content": user_text})
            self._trim_history()
            messages = [system_msg] + list(self._history)

        max_tool_rounds = 10
        tool_round = 0

        while tool_round < max_tool_rounds:
            tool_round += 1
            try:
                response = self._ollama.chat(messages=messages, tools=self._tools)
            except requests.exceptions.ConnectionError:
                log.warn("LLM", "Ollama disconnected — attempting reconnection...")
                self.speak("I've lost connection to my brain, sir. Reconnecting...")
                if self._ollama.wait_for_connection(timeout=15):
                    log.system("Ollama reconnected")
                    self.speak("Connection restored.")
                    continue
                else:
                    self.speak("I cannot reconnect to Ollama. Please check if it's running.")
                    with self._history_lock:
                        if self._history and self._history[-1].get("role") == "user":
                            self._history.pop()
                    return
            except Exception as e:
                self.speak_error("Ollama", e)
                with self._history_lock:
                    if self._history and self._history[-1].get("role") == "user":
                        self._history.pop()
                return

            msg = response.get("message", {})
            tool_calls = msg.get("tool_calls", [])

            if not tool_calls:
                reply = msg.get("content", "").strip()
                with self._history_lock:
                    self._history.append({"role": "assistant", "content": reply})
                if reply:
                    self.speak(reply)
                break

            messages.append({"role": "assistant", "content": None, "tool_calls": tool_calls})
            for tc in tool_calls:
                fn = tc.get("function", {})
                name = fn.get("name", "")
                args = fn.get("arguments", {})
                if isinstance(args, str):
                    try:
                        args = json.loads(args)
                    except Exception:
                        args = {}
                tool_result = self._execute_tool(name, args)
                messages.append({"role": "tool", "content": str(tool_result)})

        if not self.ui.muted:
            self.ui.set_state("LISTENING")

    def _trim_history(self):
        """Trim conversation history to prevent unbounded growth."""
        max_msgs = self._config.max_history_messages
        trim_target = self._config.history_trim_target
        if len(self._history) <= max_msgs:
            return
        self._history = self._history[len(self._history) - trim_target:]
        log.system(f"History trimmed to {len(self._history)} messages")

    def _handle_shutdown(self, event: Event):
        self._running = False

    async def run(self):
        """Main async loop: record → transcribe → process → repeat."""
        # Validate model
        log.system(f"Validating Ollama model: {self._config.ollama_model}")
        model_ok, model_msg = self._ollama.validate_model()
        if not model_ok:
            log.err("LLM", model_msg)
            self.ui.write_log(f"ERR: {model_msg}")
            # Still try to continue - user might fix it
        else:
            log.system(model_msg)

        self.ui.write_log(f"SYS: JARVIS online — model: {self._config.ollama_model}")
        self.ui.set_state("LISTENING")
        self._ready = True

        # Start audio playback thread
        threading.Thread(target=self._play_audio_thread, daemon=True, name="AudioPlayback").start()

        log.system("🎤 Listening…")
        loop = asyncio.get_event_loop()

        while self._running:
            try:
                audio = await loop.run_in_executor(None, self._vad.record_until_silence)
            except Exception as e:
                log.err("VAD", f"Recording error: {e}")
                continue

            if audio.size == 0:
                continue

            self.ui.set_state("THINKING")
            try:
                text = await loop.run_in_executor(None, self._stt.transcribe, audio)
            except Exception as e:
                log.err("STT", f"Transcription error: {e}")
                self.ui.set_state("LISTENING")
                continue

            text = text.strip()
            if not text:
                self.ui.set_state("LISTENING")
                continue

            try:
                await loop.run_in_executor(None, self._process_turn, text)
            except Exception as e:
                log.err("Main", f"Turn processing error: {e}")
                self.ui.set_state("LISTENING")

    def initialize(self) -> bool:
        """Initialize all subsystems."""
        log.system("Initializing subsystems...")

        # Load STT
        self.ui.write_log(f"SYS: Loading Whisper ({self._config.whisper_model_size})...")
        if not self._stt.initialize(
            engine_type="whisper",
            model_size=self._config.whisper_model_size,
            device=self._config.whisper_device,
            compute_type=self._config.whisper_compute_type,
        ):
            self.ui.write_log("ERR: Whisper load failed — voice input unavailable")

        # Load TTS
        self.ui.write_log("SYS: Loading TTS engine...")
        if not self._tts.initialize(piper_model=self._config.piper_model):
            self.ui.write_log("ERR: TTS load failed — voice output unavailable")

        # Check Ollama
        self.ui.write_log(f"SYS: Connecting to Ollama ({self._config.ollama_model})...")
        if self._ollama.is_available():
            log.system(f"Ollama ready — {self._config.ollama_model}")
            # Validate model
            model_ok, model_msg = self._ollama.validate_model()
            if model_ok:
                log.system(model_msg)
            else:
                log.warn("LLM", model_msg)
                self.ui.write_log(f"WARN: {model_msg}")
        else:
            log.system("Ollama not reachable — will attempt reconnection")

        self._ready = True
        self.ui.write_log("SYS: JARVIS online — ready.")
        log.system("✅ Initialization complete")
        return True


# ═══════════════════════════════════════════════════════════════════════════
# ENTRY POINT
# ═══════════════════════════════════════════════════════════════════════════

def main():
    """Application entry point."""
    ui = JarvisUI("face.png")

    def runner():
        ui.wait_for_api_key()
        jarvis = JarvisLive(ui)
        jarvis.initialize()
        try:
            asyncio.run(jarvis.run())
        except KeyboardInterrupt:
            print("\n🔴 Shutting down…")
        except Exception as e:
            log.err("Main", f"Fatal error: {e}")
            traceback.print_exc()

    threading.Thread(target=runner, daemon=True, name="JarvisMain").start()
    try:
        ui.root.mainloop()
    except KeyboardInterrupt:
        print("\n🔴 Interrupted.")


if __name__ == "__main__":
    main()
