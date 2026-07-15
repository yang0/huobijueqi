from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def run(cmd: list[str]) -> str:
    result = subprocess.run(
        cmd,
        check=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    return result.stdout


def resolve_episode_dir(value: str) -> Path:
    path = Path(value)
    if not path.is_absolute():
        path = ROOT / path
    return path.resolve()


def load_config(episode_dir: Path) -> dict:
    config_path = episode_dir / "episode.config.json"
    if not config_path.exists():
        raise FileNotFoundError(f"Missing config: {config_path}")
    return json.loads(config_path.read_text(encoding="utf-8"))


def path_from_config(episode_dir: Path, config: dict, key: str) -> Path:
    return (episode_dir / config["paths"][key]).resolve()


def ffprobe_duration(path: Path) -> float:
    out = run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=nw=1:nk=1",
            str(path),
        ]
    )
    return float(out.strip())


def probe_image(path: Path) -> tuple[int, int]:
    out = run(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=width,height",
            "-of",
            "csv=s=x:p=0",
            str(path),
        ]
    )
    width, height = out.strip().split("x")
    return int(width), int(height)


def prompt_time_to_seconds(value: str) -> float:
    parts = value.strip().split(":")
    if len(parts) == 2:
        minutes, seconds = parts
        return int(minutes) * 60 + float(seconds)
    if len(parts) == 3:
        hours, minutes, seconds = parts
        return int(hours) * 3600 + int(minutes) * 60 + float(seconds)
    return float(value)


def srt_time_to_seconds(value: str) -> float:
    hours, minutes, rest = value.split(":")
    seconds, millis = rest.split(",")
    return int(hours) * 3600 + int(minutes) * 60 + int(seconds) + int(millis) / 1000


def seconds_to_display_time(seconds: float) -> str:
    millis_total = int(round(seconds * 1000))
    minutes, rem = divmod(millis_total, 60_000)
    secs, millis = divmod(rem, 1000)
    return f"{minutes:02d}:{secs:02d}.{millis:03d}"


def read_srt_cues(path: Path) -> list[dict]:
    text = path.read_text(encoding="utf-8-sig")
    blocks = re.split(r"\n\s*\n", text.strip())
    cues: list[dict] = []
    for block in blocks:
        lines = [line.strip() for line in block.splitlines() if line.strip()]
        if len(lines) < 3:
            continue
        match = re.match(
            r"(\d\d:\d\d:\d\d,\d\d\d)\s*-->\s*(\d\d:\d\d:\d\d,\d\d\d)",
            lines[1],
        )
        if not match:
            continue
        cues.append(
            {
                "start_seconds": round(srt_time_to_seconds(match.group(1)), 3),
                "end_seconds": round(srt_time_to_seconds(match.group(2)), 3),
                "text": " ".join(lines[2:]),
            }
        )
    return cues


def parse_timeline_rows(path: Path) -> list[dict]:
    text = path.read_text(encoding="utf-8")
    rows: list[dict] = []
    for line in text.splitlines():
        match = re.match(
            r"^\|\s*(\d{1,3})\s*\|\s*([0-9:.]+)\s*-\s*([0-9:.]+)\s*\|",
            line,
        )
        if not match:
            continue
        rows.append(
            {
                "index": int(match.group(1)),
                "image_name": f"{int(match.group(1)):03d}.png",
                "start_seconds": round(prompt_time_to_seconds(match.group(2)), 3),
                "end_seconds": round(prompt_time_to_seconds(match.group(3)), 3),
                "timing_source": str(path),
            }
        )
    return rows


def write_timeline(output_path: Path, rows: list[dict]) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")


def markdown_escape_table_cell(value: str) -> str:
    return value.replace("|", "\\|").replace("\n", "<br>")


def subtitle_text_for_window(cues: list[dict], start: float, end: float) -> str:
    texts = []
    for cue in cues:
        cue_start = float(cue["start_seconds"])
        cue_end = float(cue["end_seconds"])
        if cue_start < end and cue_end > start:
            texts.append(str(cue["text"]))
    return " / ".join(texts)


def write_subtitle_map(output_path: Path, rows: list[dict], cues: list[dict], image_dir: Path, episode_title: str) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    image_dir_relative = image_dir.relative_to(output_path.parent)
    lines = [
        f"# {episode_title} 图片-字幕校对表",
        "",
        "这个文件用于前期校对图片和字幕的对应关系，不参与渲染。",
        "",
        "| 图号 | 图片 | 时间段 | 对应字幕 |",
        "|---:|---|---|---|",
    ]
    for row in rows:
        start = float(row["start_seconds"])
        end = float(row["end_seconds"])
        image_name = str(row["image_name"])
        image_link = f"{image_dir_relative.as_posix()}/{image_name}"
        subtitle_text = subtitle_text_for_window(cues, start, end)
        time_range = f"{seconds_to_display_time(start)}-{seconds_to_display_time(end)}"
        lines.append(
            "| "
            f"{int(row['index']):02d} | "
            f"![{image_name}]({image_link})<br>`{image_name}` | "
            f"`{time_range}` | "
            f"{markdown_escape_table_cell(subtitle_text)} |"
        )

    lines.extend(["", "## 逐张校对", ""])
    for row in rows:
        start = float(row["start_seconds"])
        end = float(row["end_seconds"])
        image_name = str(row["image_name"])
        image_link = f"{image_dir_relative.as_posix()}/{image_name}"
        subtitle_text = subtitle_text_for_window(cues, start, end)
        lines.extend(
            [
                f"### {int(row['index']):02d}｜{image_name}｜{seconds_to_display_time(start)}-{seconds_to_display_time(end)}",
                "",
                f"![{image_name}]({image_link})",
                "",
                f"对应字幕：{subtitle_text}",
                "",
            ]
        )

    output_path.write_text("\n".join(lines), encoding="utf-8")


def validate_episode(episode_dir: Path) -> dict:
    config = load_config(episode_dir)
    expected_count = int(config.get("expected_image_count", 0))
    audio_path = path_from_config(episode_dir, config, "audio")
    subtitle_path = path_from_config(episode_dir, config, "subtitle")
    prompts_path = path_from_config(episode_dir, config, "image_prompts")
    image_dir = path_from_config(episode_dir, config, "image_dir")
    timeline_path = path_from_config(episode_dir, config, "timeline")
    subtitle_map_path = path_from_config(episode_dir, config, "subtitle_map")

    issues: list[str] = []
    for label, path in [
        ("audio", audio_path),
        ("subtitle", subtitle_path),
        ("image_prompts", prompts_path),
        ("image_dir", image_dir),
    ]:
        if not path.exists():
            issues.append(f"Missing {label}: {path}")

    if issues:
        return {"ok": False, "issues": issues}

    audio_duration = ffprobe_duration(audio_path)
    rows = parse_timeline_rows(prompts_path)
    if len(rows) != expected_count:
        issues.append(f"Expected {expected_count} timeline rows, found {len(rows)} in {prompts_path}")

    images = sorted(image_dir.glob("*.png"), key=lambda item: item.name)
    expected_names = [f"{idx:03d}.png" for idx in range(1, expected_count + 1)]
    found_names = [item.name for item in images]
    if found_names != expected_names:
        issues.append(f"Image sequence mismatch. Expected {expected_names}, found {found_names}")

    for idx, row in enumerate(rows):
        if row["index"] != idx + 1:
            issues.append(f"Timeline index mismatch at row {idx + 1}: {row['index']}")
        if row["end_seconds"] <= row["start_seconds"]:
            issues.append(f"Invalid time range for image {row['image_name']}")
        if idx > 0 and abs(row["start_seconds"] - rows[idx - 1]["end_seconds"]) > 0.02:
            issues.append(f"Timing gap/overlap before image {row['image_name']}")

    if rows and rows[-1]["end_seconds"] - audio_duration > 0.08:
        issues.append(
            f"Last image ends after audio: image={rows[-1]['end_seconds']:.3f}s audio={audio_duration:.3f}s"
        )

    dimensions = []
    for image_path in images:
        width, height = probe_image(image_path)
        dimensions.append({"image": image_path.name, "width": width, "height": height})
        if abs(width / height - 16 / 9) > 0.01:
            issues.append(f"Image is not 16:9: {image_path} ({width}x{height})")

    if not issues:
        write_timeline(timeline_path, rows)
        write_subtitle_map(
            subtitle_map_path,
            rows,
            read_srt_cues(subtitle_path),
            image_dir,
            str(config.get("title", config.get("episode_id", "episode"))),
        )

    return {
        "ok": not issues,
        "episode_dir": str(episode_dir),
        "audio_duration": round(audio_duration, 3),
        "timeline_path": str(timeline_path),
        "subtitle_map_path": str(subtitle_map_path),
        "image_count": len(images),
        "dimensions": dimensions,
        "issues": issues,
    }


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python tools/validate_episode.py <episode-dir>")
    report = validate_episode(resolve_episode_dir(sys.argv[1]))
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if not report["ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
