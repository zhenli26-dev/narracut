# -*- coding: utf-8 -*-
"""Word-level timestamps via faster-whisper (optional).

edge-tts only reports sentence boundaries. Caption paging needs word-level
timing, so we transcribe our own narration and read the timings back.
The model (~1.5 GB for medium) is downloaded on first use - that is why this
is opt-in, not a hard dependency.

If unavailable, build() falls back to proportional timing, which still works
but drifts on long or unevenly-paced lines.
"""
import os
from pathlib import Path

_MODEL = None
DEFAULT_MODEL = os.environ.get("NARRACUT_WHISPER_MODEL", "medium")


def available() -> bool:
    try:
        import faster_whisper  # noqa: F401
        return True
    except Exception:
        return False


def _model():
    global _MODEL
    if _MODEL is None:
        from faster_whisper import WhisperModel
        cache = os.environ.get("NARRACUT_MODEL_DIR")
        _MODEL = WhisperModel(DEFAULT_MODEL, device="cpu", compute_type="int8",
                              download_root=cache)
    return _MODEL


def words_of(path: str):
    """[{"w": str, "s": float, "e": float}, ...] or None if ASR is unavailable."""
    if not available():
        return None
    if not Path(path).exists():
        return None

    segments, _ = _model().transcribe(str(path), word_timestamps=True,
                                      beam_size=1, vad_filter=False)
    out = []
    for seg in segments:
        for w in (seg.words or []):
            token = (w.word or "").strip()
            if token:
                out.append({"w": token, "s": float(w.start), "e": float(w.end)})
    return out
