"""
J.A.R.V.I.S ULTIMATE — Voice Activity Detection
Enhanced VAD with configurable thresholds and proper lifecycle management.
Fixes the original's missing timeout and lifecycle bugs.
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass
from typing import Optional, Callable

import numpy as np
import sounddevice as sd

from utils.logger import get_logger

log = get_logger()


@dataclass
class VADConfig:
    """Voice Activity Detection configuration."""
    sample_rate: int = 16000
    channels: int = 1
    chunk_size: int = 1024
    silence_threshold: float = 0.015    # RMS threshold for silence
    silence_duration: float = 1.2       # Seconds of silence before stopping
    max_record_seconds: int = 30        # Safety cap
    min_record_seconds: float = 0.3     # Minimum recording to consider valid
    pre_speech_buffer: float = 0.5      # Seconds of audio to keep before speech detected


class VoiceActivityDetector:
    """
    Records audio from the microphone until silence is detected.
    Thread-safe, cancellable, and respects mute/speaking states.
    """

    def __init__(self, config: Optional[VADConfig] = None):
        self._config = config or VADConfig()
        self._is_speaking = False
        self._is_muted = False
        self._speaking_lock = threading.Lock()
        self._cancel_event = threading.Event()

    def set_speaking(self, value: bool):
        """Tell VAD that JARVIS is currently speaking (pause recording)."""
        with self._speaking_lock:
            self._is_speaking = value

    def set_muted(self, value: bool):
        """Mute/unmute the microphone."""
        self._is_muted = value

    def cancel(self):
        """Cancel any in-progress recording."""
        self._cancel_event.set()

    def record_until_silence(self) -> np.ndarray:
        """
        Block until the user speaks and then falls silent.
        Returns PCM float32 audio array.

        Fixes from original:
        - Proper timeout on absolute recording length
        - Cancellation support
        - Mute/speaking state respected correctly
        - Pre-speech buffer to capture onset
        """
        self._cancel_event.clear()
        frames: list[np.ndarray] = []
        pre_buffer: list[np.ndarray] = []  # Rolling buffer before speech
        silent_since: Optional[float] = None
        recording = False
        started_at: Optional[float] = None
        cfg = self._config
        max_pre_buffer_frames = int(cfg.pre_speech_buffer * cfg.sample_rate / cfg.chunk_size)

        def callback(indata, frame_count, time_info, status):
            nonlocal silent_since, recording, started_at

            # Check if we should be recording
            with self._speaking_lock:
                if self._is_speaking or self._is_muted:
                    return

            if self._cancel_event.is_set():
                return

            rms = float(np.sqrt(np.mean(indata ** 2)))

            if rms > cfg.silence_threshold:
                if not recording:
                    recording = True
                    started_at = time.time()
                    # Include pre-buffer (audio before speech was detected)
                    frames.extend(pre_buffer)
                    pre_buffer.clear()
                silent_since = None
                frames.append(indata.copy())
            elif recording:
                frames.append(indata.copy())
                if silent_since is None:
                    silent_since = time.time()
            else:
                # Not yet recording — maintain pre-buffer
                pre_buffer.append(indata.copy())
                if len(pre_buffer) > max_pre_buffer_frames:
                    pre_buffer.pop(0)

        try:
            with sd.InputStream(
                samplerate=cfg.sample_rate,
                channels=cfg.channels,
                dtype="float32",
                blocksize=cfg.chunk_size,
                callback=callback,
            ):
                while not self._cancel_event.is_set():
                    sd.sleep(100)

                    # Check if we've been silent long enough to stop
                    if recording and silent_since is not None:
                        elapsed = time.time() - silent_since
                        if elapsed >= cfg.silence_duration:
                            break

                    # Check absolute timeout
                    if recording and started_at is not None:
                        if time.time() - started_at > cfg.max_record_seconds:
                            log.warn("VAD", f"Max recording time ({cfg.max_record_seconds}s) reached")
                            break

                    # Check mute/speaking (in case state changed during recording)
                    with self._speaking_lock:
                        if self._is_speaking and recording:
                            break  # JARVIS started talking, stop recording

        except Exception as e:
            log.err("VAD", f"Recording error: {e}")
            return np.array([], dtype=np.float32)

        if not frames:
            return np.array([], dtype=np.float32)

        audio = np.concatenate(frames, axis=0).flatten()

        # Validate minimum length
        if len(audio) < cfg.min_record_seconds * cfg.sample_rate:
            return np.array([], dtype=np.float32)

        return audio

    @property
    def is_recording_active(self) -> bool:
        """Check if recording is currently happening."""
        return not self._cancel_event.is_set()
