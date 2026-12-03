# -*- coding: utf-8 -*-
"""Material indexing and visual inspection helpers.

survey()  -> cand.json   (what is in this folder)
sheet()   -> contact sheet of every candidate, for human selection
probe()   -> n frames spread across one clip, to pick an in-point
"""
import json
import os
import subprocess
from pathlib import Path

from .config import ffmpeg, ffprobe

VIDEO_EXT = (".mp4", ".mov", ".mkv", ".avi", ".m4v")


def probe_meta(path: str) -> dict:
    """Duration and pixel size via ffprobe. Returns zeros on failure."""
    r = subprocess.run(
        [ffprobe(), "-v", "error", "-select_streams", "v:0",
         "-show_entries", "stream=width,height:format=duration",
         "-of", "json", path],
        capture_output=True, text=True, encoding="utf-8", errors="replace")
    dur, w, h = 0.0, 0, 0
    try:
        data = json.loads(r.stdout or "{}")
        dur = float(data.get("format", {}).get("duration", 0) or 0)
        st = (data.get("streams") or [{}])[0]
        w, h = int(st.get("width", 0) or 0), int(st.get("height", 0) or 0)
    except Exception:
        pass
    return {"duration": round(dur, 2), "w": w, "h": h}


def survey(root: str, out: str | None = None, min_seconds: float = 3.0,
           min_bytes: int = 64 * 1024) -> dict:
    """Walk a folder and write cand.json: {stem: {path, duration, w, h, rel}}.

    Same basename in .mov and .mp4 is treated as one clip (mp4 preferred).
    """
    root_p = Path(root).expanduser().resolve()
    if not root_p.is_dir():
        raise SystemExit("Not a folder: %s" % root_p)

    picked: dict[str, Path] = {}
    for dirpath, _, files in os.walk(root_p):
        for f in files:
            if not f.lower().endswith(VIDEO_EXT):
                continue
            full = Path(dirpath) / f
            stem = Path(f).stem
            prev = picked.get(stem)
            if prev is None or (f.lower().endswith(".mp4") and prev.suffix.lower() == ".mov"):
                picked[stem] = full

    result = {}
    for stem, full in sorted(picked.items()):
        try:
            if full.stat().st_size < min_bytes:
                continue
        except OSError:
            continue
        meta = probe_meta(str(full))
        if meta["duration"] < min_seconds:
            continue
        result[stem] = {
            "path": str(full),
            "duration": meta["duration"],
            "w": meta["w"],
            "h": meta["h"],
            "rel": os.path.relpath(str(full.parent), str(root_p)),
        }

    out_path = Path(out) if out else root_p / "cand.json"
    out_path.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    return result


def load_candidates(project: str) -> dict:
    p = Path(project) / "cand.json"
    if not p.exists():
        raise SystemExit("No cand.json in %s - run `narracut survey` first." % project)
    return json.loads(p.read_text(encoding="utf-8"))


def _grab(src: str, t: float, dst: Path, width: int = 360, height: int = 202) -> bool:
    """Extract one frame, letterboxed to a fixed canvas so tiles always align."""
    vf = ("scale=%d:%d:force_original_aspect_ratio=decrease,"
          "pad=%d:%d:(ow-iw)/2:(oh-ih)/2:color=black" % (width, height, width, height))
    r = subprocess.run([ffmpeg(), "-y", "-loglevel", "error", "-ss", "%.3f" % t,
                        "-i", src, "-frames:v", "1", "-vf", vf, "-q:v", "5", str(dst)],
                       capture_output=True)
    return r.returncode == 0 and dst.exists()


def sheet(project: str, out: str = "review/sheet.jpg", per_row: int = 4) -> str:
    """One frame per candidate, tiled into a single contact sheet.

    Frames are sampled at 35% of each clip by default (a compromise that
    avoids title cards and end black). Returns the sheet path.
    """
    from PIL import Image

    cand = load_candidates(project)
    if not cand:
        raise SystemExit("cand.json is empty.")
    proj = Path(project)
    tmp = proj / "_frames"
    tmp.mkdir(parents=True, exist_ok=True)

    tiles = []
    for i, (stem, meta) in enumerate(cand.items()):
        t = max(0.5, meta["duration"] * 0.35)
        jpg = tmp / ("f%04d.jpg" % i)
        if not jpg.exists() and not _grab(meta["path"], t, jpg):
            continue
        tiles.append(Image.open(jpg))

    if not tiles:
        raise SystemExit("Could not extract any frame.")

    cols = per_row
    rows = (len(tiles) + cols - 1) // cols
    w, h = tiles[0].size
    canvas = Image.new("RGB", (cols * w, rows * h), "black")
    for idx, im in enumerate(tiles):
        canvas.paste(im, ((idx % cols) * w, (idx // cols) * h))

    out_path = proj / out
    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path, quality=85)

    index = "\n".join("%4d  %s" % (i, s) for i, s in enumerate(cand))
    (out_path.parent / "index.txt").write_text(index, encoding="utf-8")
    return str(out_path)


def probe_frames(project: str, key: str, n: int = 8,
                 out: str = "review/probe.jpg") -> str:
    """n frames spread evenly across one clip -> one strip image.

    Use this before choosing an `in` point: filenames lie, frames don't.
    """
    from PIL import Image

    cand = load_candidates(project)
    if key.isdigit():
        key = list(cand)[int(key)]
    if key not in cand:
        raise SystemExit("Unknown key: %s" % key)

    meta = cand[key]
    proj = Path(project)
    tmp = proj / "_probe"
    tmp.mkdir(parents=True, exist_ok=True)

    ims = []
    for i in range(n):
        t = meta["duration"] * (i + 0.5) / n
        jpg = tmp / ("p%03d.jpg" % i)
        if _grab(meta["path"], t, jpg):
            ims.append(Image.open(jpg))
    if not ims:
        raise SystemExit("Could not extract frames from %s" % key)

    w, h = ims[0].size
    canvas = Image.new("RGB", (w * len(ims), h), "black")
    for i, im in enumerate(ims):
        canvas.paste(im, (i * w, 0))

    out_path = proj / out
    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path, quality=85)
    times = ", ".join("%.0f" % (meta["duration"] * (i + 0.5) / n) for i in range(n))
    return "%s\n%s  %.1fs  sample times: %s" % (out_path, key, meta["duration"], times)
