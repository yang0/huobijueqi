from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Normalize audio files in place with ffmpeg loudnorm."
    )
    parser.add_argument(
        "root",
        nargs="?",
        default="episodes",
        help="Root directory to scan. Defaults to episodes.",
    )
    parser.add_argument(
        "--pattern",
        default="*.mp3",
        help="Filename pattern to match. Defaults to *.mp3.",
    )
    parser.add_argument(
        "--target-i",
        type=float,
        default=-16.0,
        help="Target integrated loudness in LUFS.",
    )
    parser.add_argument(
        "--target-tp",
        type=float,
        default=-1.5,
        help="Target true peak in dBTP.",
    )
    parser.add_argument(
        "--target-lra",
        type=float,
        default=11.0,
        help="Target loudness range.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="List matched files without modifying anything.",
    )
    return parser


def find_loudnorm_json(text: str) -> dict[str, object]:
    start = text.rfind("{")
    end = text.rfind("}")
    if start == -1 or end == -1 or end <= start:
        raise ValueError("loudnorm JSON block not found")
    return json.loads(text[start : end + 1])


def run_ffmpeg(cmd: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )


def normalize_file(path: Path, target_i: float, target_tp: float, target_lra: float) -> None:
    probe_cmd = [
        "ffmpeg",
        "-hide_banner",
        "-nostdin",
        "-i",
        str(path),
        "-af",
        (
            "loudnorm="
            f"I={target_i}:TP={target_tp}:LRA={target_lra}:print_format=json"
        ),
        "-f",
        "null",
        "-",
    ]
    probe = run_ffmpeg(probe_cmd)
    if probe.returncode != 0:
        raise RuntimeError(probe.stderr.strip() or "ffmpeg loudnorm probe failed")

    data = find_loudnorm_json(probe.stderr)
    measured_i = data["input_i"]
    measured_tp = data["input_tp"]
    measured_lra = data["input_lra"]
    measured_thresh = data["input_thresh"]
    offset = data["target_offset"]

    second_pass_filter = (
        "loudnorm="
        f"I={target_i}:TP={target_tp}:LRA={target_lra}:"
        f"measured_I={measured_i}:measured_TP={measured_tp}:"
        f"measured_LRA={measured_lra}:measured_thresh={measured_thresh}:"
        f"offset={offset}:linear=true:print_format=summary"
    )

    with tempfile.NamedTemporaryFile(
        dir=str(path.parent),
        suffix=path.suffix,
        delete=False,
    ) as tmp:
        temp_path = Path(tmp.name)

    try:
        codec_args = ["-c:a", "libmp3lame", "-q:a", "2"]
        second_pass_cmd = [
            "ffmpeg",
            "-hide_banner",
            "-nostdin",
            "-y",
            "-i",
            str(path),
            "-af",
            second_pass_filter,
            *codec_args,
            str(temp_path),
        ]
        second_pass = run_ffmpeg(second_pass_cmd)
        if second_pass.returncode != 0:
            raise RuntimeError(second_pass.stderr.strip() or "ffmpeg loudnorm pass failed")

        temp_path.replace(path)
    finally:
        if temp_path.exists():
            temp_path.unlink()


def main() -> int:
    args = build_parser().parse_args()
    root = Path(args.root)
    if not root.exists():
        print(f"root not found: {root}", file=sys.stderr)
        return 1

    files = sorted(root.rglob(args.pattern))
    files = [path for path in files if path.is_file()]

    if args.dry_run:
        for path in files:
            print(path)
        print(f"Matched {len(files)} files.")
        return 0

    if shutil.which("ffmpeg") is None:
        print("ffmpeg not found on PATH", file=sys.stderr)
        return 1

    ok = 0
    failed = 0
    for index, path in enumerate(files, start=1):
        try:
            print(f"[{index}/{len(files)}] normalizing {path}")
            normalize_file(path, args.target_i, args.target_tp, args.target_lra)
            ok += 1
        except Exception as exc:  # noqa: BLE001
            failed += 1
            print(f"[{index}/{len(files)}] failed {path}: {exc}", file=sys.stderr)

    print(f"Done. success={ok} failed={failed}")
    return 0 if failed == 0 else 2


if __name__ == "__main__":
    raise SystemExit(main())
