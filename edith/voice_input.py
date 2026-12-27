"""Local Whisper transcription for audio recorded by DOT in the browser."""

from __future__ import annotations

import threading


_model = None
_model_lock = threading.Lock()


def _ensure_pyav_19_compatibility() -> None:
    """Bridge faster-whisper 1.2.1's removed PyAV option on PyAV 19+."""
    try:
        import av
    except ImportError:
        return

    try:
        major_version = int(av.__version__.split(".", 1)[0])
    except (AttributeError, ValueError):
        return
    if major_version < 19:
        return

    original_open = av.open
    if getattr(original_open, "_edith_pyav19_compatible", False):
        return

    def compatible_open(*args, **kwargs):
        kwargs.pop("metadata_errors", None)
        return original_open(*args, **kwargs)

    compatible_open._edith_pyav19_compatible = True
    av.open = compatible_open


def transcribe_file(path: str) -> str:
    """Transcribe a temporary MediaRecorder file on this computer."""
    global _model
    _ensure_pyav_19_compatibility()
    try:
        from faster_whisper import WhisperModel
    except ImportError as error:
        raise RuntimeError(
            "Voice transcription needs the faster-whisper package used by Edith."
        ) from error

    if _model is None:
        with _model_lock:
            if _model is None:
                _model = WhisperModel("tiny", device="cpu", compute_type="int8")

    segments, _ = _model.transcribe(
        path,
        language="en",
        beam_size=1,
        vad_filter=True,
    )
    return " ".join(segment.text.strip() for segment in segments).strip()
