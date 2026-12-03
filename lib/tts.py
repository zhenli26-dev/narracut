# -*- coding: utf-8 -*-
"""Narration synthesis via edge-tts (optional).

No API key is required, but it needs network access to Microsoft's service.
If edge-tts is not installed the pipeline falls back to user-supplied WAVs.
"""
import asyncio
from pathlib import Path


def available() -> bool:
    try:
        import edge_tts  # noqa: F401
        return True
    except Exception:
        return False


def synth(text: str, out_path: str, voice: str = "en-US-ChristopherNeural") -> bool:
    """Render one line to an audio file. Returns False if the backend is absent."""
    if not available():
        return False

    import edge_tts

    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)

    async def _go():
        com = edge_tts.Communicate(text, voice)
        with open(out, "wb") as f:
            async for chunk in com.stream():
                if chunk["type"] == "audio":
                    f.write(chunk["data"])

    asyncio.run(_go())
    return out.exists() and out.stat().st_size > 1000
