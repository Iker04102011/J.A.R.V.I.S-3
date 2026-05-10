"""
J.A.R.V.I.S ULTIMATE — Text-to-Speech Engine
Modular TTS with Piper as primary backend and espeak fallback.
FIXES: Better error handling, espeak fallback always available.
"""

from __future__ import annotations

import io
import shutil
import subprocess
import threading
import wave
from abc import ABC, abstractmethod
from typing import Optional

from utils.logger import get_logger

log = get_logger()


class TTSEngine(ABC):
    """Abstract base for TTS engines."""

    @abstractmethod
    def synthesize(self, text: str) -> bytes:
        """Convert text to raw PCM audio bytes (16-bit, mono)."""
        ...

    @abstractmethod
    def is_loaded(self) -> bool:
        ...

    @abstractmethod
    def load(self) -> bool:
        ...


class PiperTTS(TTSEngine):
    """
    Piper TTS engine — high quality local TTS.
    Requires: pip install piper-tts and a downloaded .onnx voice model.
    """

    def __init__(self, model_path: str = "en_US-amy-medium.onnx"):
        self._model_path = model_path
        self._voice = None
        self._lock = threading.Lock()

    def is_loaded(self) -> bool:
        return self._voice is not None

    def load(self) -> bool:
        """Load the Piper voice model."""
        if self._voice is not None:
            return True

        with self._lock:
            if self._voice is not None:
                return True

            try:
                # Check if model file exists first
                from pathlib import Path
                model_file = Path(self._model_path)
                if not model_file.exists():
                    # Try common locations
                    common_paths = [
                        Path.home() / ".local" / "share" / "piper" / self._model_path,
                        Path.home() / "piper" / self._model_path,
                        Path("models") / self._model_path,
                    ]
                    found = False
                    for p in common_paths:
                        if p.exists():
                            self._model_path = str(p)
                            found = True
                            break
                    if not found:
                        log.warn("TTS", f"Piper model not found: {self._model_path}")
                        return False

                from piper.voice import PiperVoice
                self._voice = PiperVoice.load(self._model_path)
                log.system(f"✅ Piper TTS loaded: {self._model_path}")
                return True
            except Exception as e:
                log.err("TTS", f"Piper load failed: {e}")
                self._voice = None
                return False

    def synthesize(self, text: str) -> bytes:
        """Convert text to raw PCM via Piper."""
        if not self.is_loaded():
            if not self.load():
                return b""

        try:
            buf = io.BytesIO()
            with wave.open(buf, "wb") as wav_file:
                self._voice.synthesize(text, wav_file)
            buf.seek(0)
            # Skip WAV header (44 bytes) to get raw PCM
            header = buf.read(44)
            if len(header) < 44:
                log.warn("TTS", "WAV header too short — possible corruption")
                return buf.getvalue()
            return buf.read()
        except Exception as e:
            log.err("TTS", f"Piper synthesis failed: {e}")
            return b""


class EspeakTTS(TTSEngine):
    """
    Fallback TTS using espeak-ng (no Python deps needed).
    Lower quality but always available on most systems.
    """

    def __init__(self, voice: str = "en", speed: int = 160):
        self._voice = voice
        self._speed = speed
        self._available = None
        self._binary_path = None

    def is_loaded(self) -> bool:
        return self._available is True

    def load(self) -> bool:
        """Check if espeak-ng is available."""
        # Try multiple binary names
        for binary in ["espeak-ng", "espeak", "sapi"]:
            path = shutil.which(binary)
            if path:
                self._binary_path = path
                self._available = True
                log.system(f"✅ TTS fallback available: {binary} at {path}")
                return True

        # On Windows, try using SAPI (Speech API) via PowerShell
        if shutil.which("powershell"):
            self._binary_path = "powershell"
            self._available = True
            log.system("✅ TTS fallback available: Windows SAPI via PowerShell")
            return True

        self._available = False
        log.warn("TTS", "No TTS engine found. Install espeak-ng or piper-tts")
        return False

    def synthesize(self, text: str) -> bytes:
        """Convert text to raw PCM via espeak-ng or Windows SAPI."""
        if not self._binary_path:
            return b""

        try:
            # Windows SAPI fallback
            if self._binary_path == "powershell":
                return self._sapi_speak(text)

            # espeak-ng / espeak
            proc = subprocess.run(
                [self._binary_path, "-v", self._voice, "-s", str(self._speed), "--stdout", text],
                capture_output=True, timeout=30,
            )
            raw = proc.stdout
            # espeak outputs WAV; skip 44-byte header
            return raw[44:] if len(raw) > 44 else raw
        except FileNotFoundError:
            log.err("TTS", "espeak-ng not found")
            return b""
        except subprocess.TimeoutExpired:
            log.err("TTS", "espeak-ng timed out")
            return b""
        except Exception as e:
            log.err("TTS", f"TTS error: {e}")
            return b""

    def _sapi_speak(self, text: str) -> bytes:
        """Use Windows Speech API via PowerShell."""
        try:
            # Create a temp WAV file using SAPI
            import tempfile
            import os
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
                tmp_path = f.name

            ps_script = (
                f'Add-Type -AssemblyName System.Speech; '
                f'$synth = New-Object System.Speech.Synthesis.SpeechSynthesizer; '
                f'$synth.SetOutputToWaveFile("{tmp_path}"); '
                f'$synth.Speak("{text.replace(chr(34), chr(39))}"); '
                f'$synth.SetOutputToNull()'
            )
            subprocess.run(
                ["powershell", "-Command", ps_script],
                capture_output=True, timeout=30,
            )

            if os.path.exists(tmp_path):
                with open(tmp_path, "rb") as f:
                    wav_data = f.read()
                os.unlink(tmp_path)
                # Skip WAV header
                return wav_data[44:] if len(wav_data) > 44 else wav_data
        except Exception as e:
            log.err("TTS", f"SAPI error: {e}")
        return b""


class TTSManager:
    """
    Manages TTS engine lifecycle with automatic fallback.
    Tries Piper first, falls back to espeak/SAPI.
    """

    def __init__(self):
        self._engines: list[TTSEngine] = []
        self._active_engine: Optional[TTSEngine] = None
        self._lock = threading.Lock()

    def initialize(self, piper_model: str = "en_US-amy-medium.onnx",
                   prefer_espeak: bool = False) -> bool:
        """Initialize TTS with fallback chain."""
        with self._lock:
            piper = PiperTTS(piper_model)
            espeak = EspeakTTS()

            if prefer_espeak:
                self._engines = [espeak, piper]
            else:
                self._engines = [piper, espeak]

            # Try each engine in order
            for engine in self._engines:
                try:
                    if engine.load():
                        self._active_engine = engine
                        log.system(f"✅ TTS active: {engine.__class__.__name__}")
                        return True
                except Exception as e:
                    log.warn("TTS", f"Failed to load {engine.__class__.__name__}: {e}")

            log.err("TTS", "No TTS engine available — voice output disabled")
            return False

    def speak(self, text: str) -> bytes:
        """Convert text to PCM audio bytes using the active engine."""
        if not text:
            return b""

        if self._active_engine is None:
            log.err("TTS", "No engine initialized")
            return b""

        pcm = self._active_engine.synthesize(text)

        # If active engine failed, try fallback
        if not pcm and len(self._engines) > 1:
            for engine in self._engines:
                if engine is not self._active_engine:
                    try:
                        pcm = engine.synthesize(text)
                        if pcm:
                            log.warn("TTS", f"Fallback to {engine.__class__.__name__}")
                            break
                    except Exception:
                        pass

        return pcm

    def switch_engine(self, engine_class: type) -> bool:
        """Switch to a different TTS engine."""
        for engine in self._engines:
            if isinstance(engine, engine_class):
                if engine.is_loaded() or engine.load():
                    self._active_engine = engine
                    log.system(f"Switched TTS to {engine_class.__name__}")
                    return True
        return False

    @property
    def is_ready(self) -> bool:
        return self._active_engine is not None

    @property
    def active_engine_name(self) -> str:
        if self._active_engine:
            return self._active_engine.__class__.__name__
        return "None"
