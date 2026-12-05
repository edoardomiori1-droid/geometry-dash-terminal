#!/usr/bin/env python3
"""Geometry Dash Terminal Edition — CLI entry point."""

from __future__ import annotations

import argparse
import sys

from game import GeometryDashGame


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="geometry-dash",
        description="Geometry Dash in your terminal (60 FPS TrueColor ANSI).",
    )
    parser.add_argument(
        "-l",
        "--level",
        type=str,
        default=None,
        help="Jump straight into a level by number (1-4) or name (e.g. stereo, neon, polargeist, cataclysmic).",
    )
    parser.add_argument(
        "-e",
        "--endless",
        action="store_true",
        help="Start directly in Endless Dash procedural mode.",
    )
    parser.add_argument(
        "-p",
        "--practice",
        action="store_true",
        help="Start in Practice Mode (Z to place checkpoint, X to undo).",
    )
    parser.add_argument(
        "-a",
        "--autoplay",
        action="store_true",
        help="Watch the built-in AI autopilot clear the level.",
    )
    parser.add_argument(
        "--fps",
        type=int,
        default=60,
        help="Target frames per second (default: 60).",
    )
    parser.add_argument(
        "--ascii",
        action="store_true",
        help="Use pure ASCII characters instead of Unicode block graphics.",
    )
    parser.add_argument(
        "--no-bg",
        action="store_true",
        help="Use terminal default background color (fixes Android Force Dark Mode white screens).",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    game = GeometryDashGame(
        fps=args.fps,
        ascii_only=args.ascii,
        no_bg=args.no_bg,
        start_level=args.level,
        start_endless=args.endless,
        start_practice=args.practice,
        start_autoplay=args.autoplay,
    )
    try:
        game.run()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
