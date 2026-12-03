#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""NarraCut - narrated short-form documentary pipeline.

Commands:
  narracut caps                       show what this machine can do
  narracut survey <folder>            index a folder of clips -> cand.json
  narracut sheet  <project>           contact sheet of all candidates
  narracut probe  <project> <key> [n] n frames across one clip
  narracut build  <project>           spec.json -> plan/ + subs.json
  narracut render <project> [opts]    render landscape and/or vertical
  narracut qc     <project> [video]   one frame per shot, for visual review
  narracut verify <video>             structural checks on a rendered file
  narracut demo   [dir]               build a synthetic smoke-test project
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib import align, build, media, qc, render, tts  # noqa: E402
from lib.config import (capabilities, ensure_project, ffmpeg, print_capabilities)  # noqa: E402


def cmd_caps(args):
    print_capabilities()


def cmd_survey(args):
    cand = media.survey(args.folder, args.out, args.min_seconds)
    print("indexed %d clips -> %s" % (len(cand), args.out or Path(args.folder) / "cand.json"))


def cmd_sheet(args):
    print(media.sheet(args.project, args.out, args.cols))


def cmd_probe(args):
    print(media.probe_frames(args.project, args.key, args.n))


def cmd_build(args):
    build.build(args.project)


def cmd_render(args):
    outs = []
    if args.orientation in ("landscape", "both"):
        outs.append(render.render(
            args.project, width=args.width or 1920, landscape=True, crf=args.crf,
            out=args.out, sub_pos=args.sub_pos, keep_segments=args.keep_segments,
            fade_in=args.fade_in))
    if args.orientation in ("vertical", "both"):
        outs.append(render.render(
            args.project, width=args.width or 1080, landscape=False, crf=args.crf,
            out=None if args.orientation == "both" else args.out,
            sub_pos=args.sub_pos, keep_segments=args.keep_segments,
            fade_in=args.fade_in))
    for o in outs:
        v = render.verify(o)
        print("verify %s: %s" % (o, v))


def cmd_qc(args):
    print(qc.shot_sheet(args.project, args.video, args.out))


def cmd_verify(args):
    print(json.dumps(render.verify(args.video), indent=2))


def cmd_demo(args):
    root = Path(args.dir).expanduser().resolve()
    root.mkdir(parents=True, exist_ok=True)
    clips = root / "clips"
    clips.mkdir(exist_ok=True)
    proj = root / "project"
    paths = ensure_project(str(proj))

    # Moving sources only: static bars compress to a few KB and look like
    # black frames in a contact sheet. Filters keep the four clips distinct.
    patterns = [
        ("clip_a", "testsrc2=size=1280x720:rate=25:duration=8", None),
        ("clip_b", "testsrc2=size=1280x720:rate=25:duration=8", "hflip"),
        ("clip_c", "testsrc2=size=1280x720:rate=25:duration=8", "negate"),
        ("clip_d", "testsrc=size=1280x720:rate=25:duration=8", None),
    ]
    for name, src, vf in patterns:
        dst = clips / (name + ".mp4")
        if not dst.exists():
            cmd = [ffmpeg(), "-y", "-v", "error", "-f", "lavfi", "-i", src]
            if vf:
                cmd += ["-vf", vf]
            cmd += ["-c:v", "libx264", "-preset", "fast", "-pix_fmt", "yuv420p", str(dst)]
            subprocess.run(cmd, check=True)
            print("  made", dst.name)

    # A quiet synthetic bed so the audio path is exercised. Written inside the
    # demo workdir, never into the installed package (which may be read-only).
    bgm = root / "demo_tone.wav"
    if not bgm.exists():
        subprocess.run([ffmpeg(), "-y", "-v", "error", "-f", "lavfi",
                        "-i", "sine=frequency=220:sample_rate=44100:duration=120",
                        "-af", "volume=0.12", str(bgm)], check=True)

    # Narration stand-ins: silent tracks with real durations, so the pipeline
    # can be smoke-tested without edge-tts installed. Subtitle timing falls
    # back to proportional because there is nothing to transcribe.
    lines = [
        "This is a synthetic clip, generated locally.",
        "No footage is downloaded or bundled.",
        "The pipeline cuts, mixes and burns captions.",
        "Replace these clips with your own material.",
    ]
    vo_files = {}
    for i, _ in enumerate(lines, 1):
        wav = paths["plan"] / ("p%02d.wav" % i)
        if not wav.exists():
            subprocess.run([ffmpeg(), "-y", "-v", "error", "-f", "lavfi",
                            "-i", "anullsrc=r=44100:cl=mono", "-t", "4.5", str(wav)],
                           check=True)
        vo_files[str(i)] = str(wav)

    # cand.json must live next to spec.json (the project), not next to the clips.
    media.survey(str(clips), out=str(proj / "cand.json"))
    cand = media.load_candidates(str(proj))
    keys = list(cand)

    spec = {
        "title": "Synthetic demo",
        "bgm": str(bgm) if bgm.exists() else None,
        "tail": 1.5,
        "shots": [{"key": keys[i % len(keys)], "vo": i + 1} for i in range(len(lines))],
        "vo": {str(i + 1): t for i, t in enumerate(lines)},
        "vo_files": vo_files,
    }
    (proj / "spec.json").write_text(json.dumps(spec, ensure_ascii=False, indent=1),
                                    encoding="utf-8")

    print("\ndemo project: %s" % proj)
    print("next:")
    print("  python narracut.py build  \"%s\"" % proj)
    print("  python narracut.py render \"%s\" --orientation both" % proj)
    print("  python narracut.py qc     \"%s\"" % proj)


def main():
    ap = argparse.ArgumentParser(prog="narracut", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("caps"); p.set_defaults(fn=cmd_caps)

    p = sub.add_parser("survey")
    p.add_argument("folder")
    p.add_argument("--out")
    p.add_argument("--min-seconds", type=float, default=3.0)
    p.set_defaults(fn=cmd_survey)

    p = sub.add_parser("sheet")
    p.add_argument("project")
    p.add_argument("--out", default="review/sheet.jpg")
    p.add_argument("--cols", type=int, default=4)
    p.set_defaults(fn=cmd_sheet)

    p = sub.add_parser("probe")
    p.add_argument("project")
    p.add_argument("key")
    p.add_argument("n", nargs="?", type=int, default=8)
    p.set_defaults(fn=cmd_probe)

    p = sub.add_parser("build")
    p.add_argument("project")
    p.set_defaults(fn=cmd_build)

    p = sub.add_parser("render")
    p.add_argument("project")
    p.add_argument("--orientation", choices=["landscape", "vertical", "both"], default="landscape")
    p.add_argument("--width", type=int, default=None)
    p.add_argument("--crf", type=int, default=18)
    p.add_argument("--out")
    p.add_argument("--sub-pos", type=float, default=None)
    p.add_argument("--keep-segments", action="store_true")
    p.add_argument("--fade-in", action="store_true")
    p.set_defaults(fn=cmd_render)

    p = sub.add_parser("qc")
    p.add_argument("project")
    p.add_argument("video", nargs="?")
    p.add_argument("--out")
    p.set_defaults(fn=cmd_qc)

    p = sub.add_parser("verify")
    p.add_argument("video")
    p.set_defaults(fn=cmd_verify)

    p = sub.add_parser("demo")
    # Default outside the package: demo output is hundreds of MB of video and
    # must never end up inside the skill folder (it would be zipped/committed).
    p.add_argument("dir", nargs="?", default=str(Path.home() / "narracut-demo"))
    p.set_defaults(fn=cmd_demo)

    args = ap.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()
