#!/usr/bin/env python3
"""Convert WebM files into animated WebP using ffmpeg + img2webp.

Examples:
  python3 main.py stickers_webm/sticker.webm
  python3 main.py stickers_webm --fps 15 --width 512 --quality 60
"""
from __future__ import annotations
import argparse
import shutil
import subprocess
import tempfile
from pathlib import Path


def ensure_tools() -> None:
    """Exit early if required binaries are missing."""
    missing = [tool for tool in ("ffmpeg", "img2webp") if not shutil.which(tool)]
    if missing:
        raise SystemExit(f"Missing required tools: {', '.join(missing)}")


def ffmpeg_frames_cmd(src: Path, frame_pattern: Path, fps: int | None, width: int | None) -> list[str]:
    filters: list[str] = []
    if fps:
        filters.append(f"fps={fps}")
    if width:
        # -2 keeps aspect ratio while rounding height to even numbers (needed by encoders).
        filters.append(f"scale={width}:-2:flags=lanczos")

    cmd = ["ffmpeg", "-y", "-i", str(src)]
    if filters:
        cmd += ["-vf", ",".join(filters)]
    cmd += ["-an", str(frame_pattern)]
    return cmd


def img2webp_cmd(frames: list[Path], dst: Path, fps: int | None, quality: int,
                 lossless: bool, method: int) -> list[str]:
    if not frames:
        raise SystemExit("No frames were extracted; cannot build WebP.")

    delay_ms = max(1, round(1000 / fps)) if fps else 67  # fallback ~15 fps
    cmd: list[str] = [
        "img2webp",
        "-loop", "0",          # infinite loop
        "-q", str(quality),
        "-m", str(method),
        "-d", str(delay_ms),
    ]
    if lossless:
        cmd.append("-lossless")

    cmd += [str(f) for f in frames]
    cmd += ["-o", str(dst)]
    return cmd


def convert_one(src: Path, out_dir: Path, fps: int | None, width: int | None,
                quality: int, lossless: bool, method: int) -> Path:
    dst = out_dir / (src.stem + ".webp")

    with tempfile.TemporaryDirectory() as tmp:
        frame_pattern = Path(tmp) / "frame_%04d.png"

        # Step 1: explode WebM into PNG frames (with scaling/fps trimming if requested).
        subprocess.run(ffmpeg_frames_cmd(src, frame_pattern, fps, width), check=True)

        frames = sorted(Path(tmp).glob("frame_*.png"))

        # Step 2: stitch frames into animated WebP.
        subprocess.run(img2webp_cmd(frames, dst, fps, quality, lossless, method), check=True)

    return dst


def collect_sources(path: Path) -> list[Path]:
    if path.is_dir():
        return sorted(p for p in path.glob("*.webm") if p.is_file())
    if path.is_file() and path.suffix.lower() == ".webm":
        return [path]
    raise SystemExit("Provide a .webm file or a directory containing .webm files.")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path, help="WebM file or directory of WebM files")
    parser.add_argument("--out", type=Path, default=None,
                        help="Output folder (defaults to alongside input)")
    parser.add_argument("--fps", type=int, default=15, help="Target frames per second")
    parser.add_argument("--width", type=int, default=512,
                        help="Resize width; keeps aspect ratio. Use 0 to keep original size.")
    parser.add_argument("--quality", type=int, default=60,
                        help="0-100; lower is smaller, higher is better quality")
    parser.add_argument("--lossless", action="store_true", help="Encode in lossless mode")
    parser.add_argument("--method", type=int, default=4, choices=range(0, 7),
                        metavar="[0-6]", help="img2webp compression method (0 fastest, 6 best)")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    ensure_tools()

    width = None if args.width == 0 else args.width
    sources = collect_sources(args.path)

    out_dir = args.out if args.out else (args.path if args.path.is_dir() else args.path.parent)
    out_dir.mkdir(parents=True, exist_ok=True)

    for src in sources:
        dst = convert_one(src, out_dir, args.fps, width, args.quality, args.lossless, args.method)
        print(f"Converted {src} -> {dst}")


if __name__ == "__main__":
    main()
