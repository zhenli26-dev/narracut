# -*- coding: utf-8 -*-
"""Runtime configuration and capability detection.

Nothing here assumes a particular machine. Every path is either
supplied by the user, relative to the project, or discovered at runtime.
"""
import os
import shutil
import sys
from pathlib import Path

PKG_ROOT = Path(__file__).resolve().parent.parent
ASSETS = PKG_ROOT / "assets"

# ---------------------------------------------------------------- ffmpeg

_COMMON_FFMPEG = [
    "/opt/homebrew/bin",              # macOS arm64
    "/usr/local/bin",                 # macOS intel / linux
    "/usr/bin",
    r"C:\ffmpeg\bin",
    r"C:\Program Files\ffmpeg\bin",
]


def _find_tool(name: str) -> str | None:
    """Locate ffmpeg/ffprobe: env override -> PATH -> common install dirs."""
    env_key = "NARRACUT_" + name.upper()
    if os.environ.get(env_key):
        p = Path(os.environ[env_key])
        if p.is_file():
            return str(p)
    found = shutil.which(name)
    if found:
        return found
    exe = name + (".exe" if os.name == "nt" else "")
    for d in _COMMON_FFMPEG:
        p = Path(d) / exe
        if p.is_file():
            return str(p)
    return None


class MissingDependency(RuntimeError):
    pass


def ffmpeg() -> str:
    p = _find_tool("ffmpeg")
    if not p:
        raise MissingDependency(
            "ffmpeg not found.\n"
            "  macOS:  brew install ffmpeg\n"
            "  Ubuntu: sudo apt install ffmpeg\n"
            "  Windows: winget install ffmpeg\n"
            "Or set NARRACUT_FFMPEG=/path/to/ffmpeg"
        )
    return p


def ffprobe() -> str:
    p = _find_tool("ffprobe")
    if not p:
        raise MissingDependency(
            "ffprobe not found (it ships with ffmpeg). "
            "Install ffmpeg, or set NARRACUT_FFPROBE=/path/to/ffprobe"
        )
    return p


# ---------------------------------------------------------------- optional capabilities

def have(module: str) -> bool:
    try:
        __import__(module)
        return True
    except Exception:
        return False


def capabilities() -> dict:
    """What this machine can currently do. Used to choose graceful fallbacks."""
    return {
        "ffmpeg": _find_tool("ffmpeg") is not None,
        "ffprobe": _find_tool("ffprobe") is not None,
        "tts": have("edge_tts"),          # narration synthesis
        "asr": have("faster_whisper"),    # word-level timing
        "scenes": have("scenedetect"),    # automatic shot detection
        "pillow": have("PIL"),            # subtitle layout
        "llm": bool(os.environ.get("OPENAI_API_KEY")),
    }


CAP_LABELS = {
    "tts": "edge-tts (narration synthesis)   pip install edge-tts",
    "asr": "faster-whisper (word timing)     pip install faster-whisper",
    "scenes": "PySceneDetect (shot detection) pip install scenedetect",
    "llm": "OPENAI_API_KEY (copywriting / tagging)",
}


def print_capabilities(stream=sys.stdout) -> None:
    caps = capabilities()
    print("Capabilities:", file=stream)
    for k in ("ffmpeg", "ffprobe", "pillow", "tts", "asr", "scenes", "llm"):
        ok = caps[k]
        note = "" if ok else "  <- optional: " + CAP_LABELS.get(k, k)
        print("  [%s] %-8s%s" % ("x" if ok else " ", k, note), file=stream)


# ---------------------------------------------------------------- project layout

def project_paths(project: str) -> dict:
    """Standard layout inside a project directory."""
    p = Path(project).expanduser().resolve()
    return {
        "root": p,
        "plan": p / "plan",
        "work": p / "work",
        "output": p / "output",
        "fonts": p / "work" / "fonts",
    }


def ensure_project(project: str) -> dict:
    paths = project_paths(project)
    for k in ("plan", "work", "output", "fonts"):
        paths[k].mkdir(parents=True, exist_ok=True)
    return paths


def ensure_font(paths: dict) -> Path:
    """Copy the bundled font into <project>/work/fonts so drawtext can use a
    relative path. Relative paths avoid the drive-letter colon parsing bug
    seen in some Windows ffmpeg builds."""
    dst = paths["fonts"] / "Asap-Bold.ttf"
    if not dst.exists():
        src = ASSETS / "fonts" / "Asap-Bold.ttf"
        if src.exists():
            shutil.copy2(src, dst)
    return dst
