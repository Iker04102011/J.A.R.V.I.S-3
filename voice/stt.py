"""
J.A.R.V.I.S ULTIMATE — Speech-to-Text Engine
Modular STT with Whisper as primary backend and extensible interface.
"""

from __future__ import annotations

import threading
from abc import ABC, abstractmethod
from typing import Optional

import numpy as np

from utils.logger import get_logger

log = get_logger()


class STTEngine(ABC):
    """Abstract base for STT engines."""

    @abstractmethod
    def transcribe(self, audio: np.ndarray, language: Optional[str] = None) -> str:
        """Transcribe audio array to text."""
        ...

    @abstractmethod
    def is_loaded(self) -> bool:
        ...

    @abstractmethod
    def load(self) -> bool:
        ...


class WhisperSTT(STTEngine):
    """
    Faster-Whisper based STT engine.
    Supports auto-language detection and VAD filtering.
    """

    def __init__(self, model_size: str = "base", device: str = "cpu", compute_type: str = "int8"):
        self._model_size = model_size
        self._device = device
        self._compute_type = compute_type
        self._model = None
        self._lock = threading.Lock()

    def is_loaded(self) -> bool:
        return self._model is not None

    def load(self) -> bool:
        """Load the Whisper model."""
        if self._model is not None:
            return True

        with self._lock:
            if self._model is not None:
                return True

            try:
                log.system(f"Loading Whisper ({self._model_size}) — first run may download 1-2 min…")
                from faster_whisper import WhisperModel
                self._model = WhisperModel(
                    self._model_size,
                    device=self._device,
                    compute_type=self._compute_type,
                )
                log.system("✅ Whisper loaded OK")
                return True

            except Exception as e:
                log.err("STT", f"Whisper load failed: {e}")
                self._model = None
                return False

    def transcribe(self, audio: np.ndarray, language: Optional[str] = None) -> str:
        """Transcribe audio float32 array to text."""
        if audio.size == 0:
            return ""

        if not self.is_loaded():
            if not self.load():
                log.err("STT", "Whisper not loaded — voice input unavailable")
                return ""

        try:
            segments, info = self._model.transcribe(
                audio,
                beam_size=5,
                language=language,  # None = auto-detect
                vad_filter=True,
                vad_parameters=dict(
                    min_silence_duration_ms=300,
                    speech_pad_ms=200,
                ),
            )
            text = " ".join(s.text.strip() for s in segments).strip()

            if text and language is None:
                detected_lang = info.language
                if detected_lang != "en":
                    log.debug("STT", f"Detected language: {detected_lang} (confidence: {info.language_probability:.2f})")

            return text

        except Exception as e:
            log.err("STT", f"Transcription failed: {e}")
            return ""


class STTManager:
    """
    Manages STT engine lifecycle.
    Provides a unified interface regardless of backend.
    """

    def __init__(self):
        self._engine: Optional[STTEngine] = None
        self._lock = threading.Lock()

    def initialize(self, engine_type: str = "whisper", **kwargs) -> bool:
        """Initialize the STT engine."""
        with self._lock:
            if engine_type == "whisper":
                self._engine = WhisperSTT(
                    model_size=kwargs.get("model_size", "base"),
                    device=kwargs.get("device", "cpu"),
                    compute_type=kwargs.get("compute_type", "int8"),
                )
            else:
                log.err("STT", f"Unknown engine type: {engine_type}")
                return False

            return self._engine.load()

    def transcribe(self, audio: np.ndarray, language: Optional[str] = None) -> str:
        """Transcribe audio to text."""
        if self._engine is None:
            log.err("STT", "No engine initialized")
            return ""
        return self._engine.transcribe(audio, language)

    @property
    def is_ready(self) -> bool:
        return self._engine is not None and self._engine.is_loaded()
