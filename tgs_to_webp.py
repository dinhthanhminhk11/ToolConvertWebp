#!/usr/bin/env python3
"""Convert Telegram .tgs (Lottie) stickers to animated WebP.

Examples
--------
- Batch folder:  .venv/bin/python tgs_to_webp.py folder_tgs
- Custom out:    .venv/bin/python tgs_to_webp.py folder_tgs --out stickers_webp_tgs
- Single file:   .venv/bin/python tgs_to_webp.py folder_tgs/0.tgs
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import tempfile
from pathlib import Path


# Make sure Cairo (Homebrew) is discoverable before importing lottie renderers.
os.environ.setdefault("DYLD_FALLBACK_LIBRARY_PATH", "/opt/homebrew/lib")
os.environ.setdefault("PATH", f"/opt/homebrew/bin:{os.environ.get('PATH', '')}")

from lottie.parsers.tgs import parse_tgs
from lottie.exporters.cairo import PngRenderer


def ensure_tools() -> None:
    if not shutil.which("img2webp"):
        raise SystemExit("Missing required binary: img2webp (comes with libwebp).")


def collect_sources(path: Path) -> list[Path]:
    if path.is_dir():
        return sorted(p for p in path.glob("*.tgs") if p.is_file())
    if path.is_file() and path.suffix.lower() == ".tgs":
        return [path]
    raise SystemExit("Provide a .tgs file or a directory containing .tgs files.")


def render_frames(anim, tmp_dir: Path, skip_frames: int) -> list[Path]:
    start = int(anim.in_point)
    end = int(anim.out_point)
    frames: list[Path] = []
    with PngRenderer(anim, dpi=96) as renderer:
        for idx, frame_no in enumerate(range(start, end + 1, skip_frames), start=1):
            frame_path = tmp_dir / f"frame_{idx:04d}.png"
            with frame_path.open("wb") as f:
                renderer.serialize(frame_no, f)
            frames.append(frame_path)
    if not frames:
        raise SystemExit("No frames rendered; check the input TGS file.")
    return frames


def build_img2webp_cmd(frames: list[Path], dst: Path, fps: float, quality: int,
                       method: int, lossless: bool, skip_frames: int) -> list[str]:
    delay_ms = max(1, round(1000 / fps * skip_frames))
    cmd: list[str] = [
        "img2webp", "-loop", "0",
        "-q", str(quality),
        "-m", str(method),
        "-d", str(delay_ms),
    ]
    if lossless:
        cmd.append("-lossless")
    cmd += [str(f) for f in frames]
    cmd += ["-o", str(dst)]
    return cmd


def convert_one(src: Path, dst: Path, quality: int, method: int, lossless: bool, skip_frames: int) -> None:
    anim = parse_tgs(str(src))
    with tempfile.TemporaryDirectory() as tmp:
        frames = render_frames(anim, Path(tmp), skip_frames)
        cmd = build_img2webp_cmd(frames, dst, anim.frame_rate, quality, method, lossless, skip_frames)
        subprocess.run(cmd, check=True)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path, help=".tgs file or directory of .tgs files")
    parser.add_argument("--out", type=Path, default=None,
                        help="Output folder (defaults alongside input)")
    parser.add_argument("--quality", type=int, default=80, help="WebP quality 0-100")
    parser.add_argument("--method", type=int, default=4, choices=range(0, 7), metavar="[0-6]",
                        help="img2webp compression effort (0 fastest, 6 best)")
    parser.add_argument("--lossless", action="store_true", help="Encode lossless WebP")
    parser.add_argument("--skip", type=int, default=1, help="Render every Nth frame (>=1)")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.skip < 1:
        raise SystemExit("--skip must be >= 1")
    ensure_tools()

    sources = collect_sources(args.path)
    out_dir = args.out if args.out else (args.path if args.path.is_dir() else args.path.parent)
    out_dir.mkdir(parents=True, exist_ok=True)

    for src in sources:
        dst = out_dir / (src.stem + ".webp")
        convert_one(src, dst, args.quality, args.method, args.lossless, args.skip)
        print(f"Converted {src} -> {dst}")


if __name__ == "__main__":
    main()
