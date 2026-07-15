from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

from validate_episode import ffprobe_duration, load_config, path_from_config, resolve_episode_dir, validate_episode


ROOT = Path(__file__).resolve().parents[1]


SUBTITLE_PRESETS = {
    "xhs-yellow-black-outline": {
        "font": "Microsoft YaHei",
        "font_size": 31,
        "bold": True,
        "primary_color": "&H0000E5FF",
        "outline_color": "&H00000000",
        "outline_width": 2.4,
        "shadow": 0,
        "margin_v": 54,
        "alignment": 2,
        "border_style": 1,
    }
}


def run(cmd: list[str], cwd: Path | None = None) -> str:
    result = subprocess.run(
        cmd,
        cwd=str(cwd) if cwd else None,
        check=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    return result.stdout


def srt_time_to_seconds(value: str) -> float:
    hours, minutes, rest = value.split(":")
    seconds, millis = rest.split(",")
    return int(hours) * 3600 + int(minutes) * 60 + int(seconds) + int(millis) / 1000


def seconds_to_srt_time(seconds: float) -> str:
    millis_total = int(round(seconds * 1000))
    hours, rem = divmod(millis_total, 3600_000)
    minutes, rem = divmod(rem, 60_000)
    secs, millis = divmod(rem, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"


def read_srt_cues(path: Path) -> list[dict[str, object]]:
    text = path.read_text(encoding="utf-8-sig")
    blocks = re.split(r"\n\s*\n", text.strip())
    cues: list[dict[str, object]] = []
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
                "start": srt_time_to_seconds(match.group(1)),
                "end": srt_time_to_seconds(match.group(2)),
                "text": " ".join(lines[2:]),
            }
        )
    return cues


def wrap_caption_text(text: str, max_chars: int = 15) -> str:
    compact = re.sub(r"\s+", " ", text.strip())
    if len(compact) <= max_chars:
        return compact

    breakpoints = [idx + 1 for idx, char in enumerate(compact) if char in "，。？！：；、 "]
    midpoint = len(compact) / 2
    split_at = min(breakpoints, key=lambda pos: abs(pos - midpoint)) if breakpoints else int(midpoint)

    first = compact[:split_at].strip()
    second = compact[split_at:].strip()
    if len(first) <= max_chars and len(second) <= max_chars:
        if second in "，。？！：；、":
            return compact
        return f"{first}\n{second}"

    lines: list[str] = []
    remaining = compact
    while remaining:
        if len(remaining) <= max_chars:
            lines.append(remaining.strip())
            break
        split_at = max_chars
        natural = [bp for bp in breakpoints if 0 < bp <= max_chars]
        if natural:
            split_at = natural[-1]
        lines.append(remaining[:split_at].strip())
        remaining = remaining[split_at:].strip()
        breakpoints = [bp - split_at for bp in breakpoints if bp > split_at]
    if len(lines) >= 2 and lines[1] in "，。？！：；、":
        lines[0] = f"{lines[0]}{lines[1]}"
        lines = lines[:1]
    return "\n".join(lines[:2])


def write_wrapped_srt(source: Path, output: Path) -> None:
    cues = read_srt_cues(source)
    blocks = []
    for idx, cue in enumerate(cues, start=1):
        start = seconds_to_srt_time(float(cue["start"]))
        end = seconds_to_srt_time(float(cue["end"]))
        wrapped = wrap_caption_text(str(cue["text"]))
        blocks.append(f"{idx}\n{start} --> {end}\n{wrapped}")
    output.write_text("\n\n".join(blocks) + "\n", encoding="utf-8")


def resolve_openmontage_dir(episode_dir: Path, config: dict) -> Path:
    configured = Path(config["openmontage"]["tool_dir"])
    if configured.is_absolute():
        return configured
    candidates = [
        (episode_dir / configured).resolve(),
        (ROOT / configured).resolve(),
        ROOT / ".tools" / "OpenMontage",
    ]
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return candidates[0]


def copy_public_assets(public_dir: Path, image_dir: Path, images: list[Path], audio_path: Path, svg_assets_dir: Path | None = None) -> None:
    public_dir.mkdir(parents=True, exist_ok=True)
    for stale_image in public_dir.glob("*.png"):
        stale_image.unlink()
    for stale_svg in public_dir.glob("*.svg"):
        stale_svg.unlink()
    for image_path in images:
        shutil.copy2(image_path, public_dir / image_path.name)
    shutil.copy2(audio_path, public_dir / "narration.mp3")
    if svg_assets_dir and svg_assets_dir.exists():
        for svg_path in svg_assets_dir.rglob("*.svg"):
            rel = svg_path.relative_to(svg_assets_dir)
            target = public_dir / "svg_assets" / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(svg_path, target)


def build_props(config: dict, timeline: list[dict], public_subdir: str) -> dict:
    expected_count = int(config["expected_image_count"])
    motions = config["scene_motion"]["animations"]
    particles = config["scene_motion"]["particles"]
    if len(motions) != expected_count or len(particles) != expected_count:
        raise ValueError("scene_motion arrays must match expected_image_count")

    # Use custom cuts/overlays from config if present; otherwise generate from timeline.
    if "cuts" in config and config["cuts"]:
        cuts = config["cuts"]
    else:
        cuts = []
        for idx, row in enumerate(timeline, start=1):
            cuts.append(
                {
                    "id": f"image-{idx:02d}",
                    "source": "",
                    "in_seconds": float(row["start_seconds"]),
                    "out_seconds": float(row["end_seconds"]),
                    "type": "anime_scene",
                    "images": [f"{public_subdir}/{row['image_name']}"],
                    "animation": motions[idx - 1],
                    "particles": particles[idx - 1],
                    "particleColor": "#FFE28A",
                    "particleCount": 14,
                    "particleIntensity": 0.22,
                    "backgroundColor": "#FFF4EA",
                    "vignette": False,
                    "lightingFrom": "rgba(255, 229, 188, 0.20)",
                    "lightingTo": "rgba(255, 183, 197, 0.08)",
                }
            )

    overlays = config.get("overlays", [])
    captions = config.get("captions", [])

    theme = config["style"]["theme"]
    return {
        "playbook": config["openmontage"]["playbook"],
        "themeConfig": {
            **theme,
            "headingFont": "Noto Sans SC",
            "bodyFont": "Noto Sans SC",
            "monoFont": "JetBrains Mono",
            "chartColors": ["#F6B95E", "#FF7FA3", "#80C6B5", "#A88AE8", "#FFE28A"],
            "springConfig": {"damping": 18, "stiffness": 80, "mass": 1},
            "transitionDuration": 0.35,
            "captionHighlightColor": "#FFE45C",
            "captionBackgroundColor": "rgba(0,0,0,0)",
        },
        "cuts": cuts,
        "overlays": overlays,
        "captions": captions,
        "audio": {"narration": {"src": f"{public_subdir}/narration.mp3", "volume": 1}},
    }


def extract_review_frames(final_output: Path, review_dir: Path) -> None:
    review_dir.mkdir(parents=True, exist_ok=True)
    for old_frame in review_dir.glob("*.png"):
        old_frame.unlink()
    run(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(final_output),
            "-vf",
            "select='eq(n,30)+eq(n,120)+eq(n,210)+eq(n,900)+eq(n,1500)+eq(n,2200)'",
            "-vsync",
            "vfr",
            str(review_dir / "frame_%02d.png"),
        ]
    )


def render_episode(episode_dir: Path, no_subtitle: bool = False) -> dict:
    validation = validate_episode(episode_dir)
    if not validation["ok"]:
        raise RuntimeError(json.dumps(validation, ensure_ascii=False, indent=2))

    config = load_config(episode_dir)
    episode_id = config["episode_id"]
    audio_path = path_from_config(episode_dir, config, "audio")
    subtitle_path = path_from_config(episode_dir, config, "subtitle")
    image_dir = path_from_config(episode_dir, config, "image_dir")
    timeline_path = path_from_config(episode_dir, config, "timeline")
    subtitle_map_path = path_from_config(episode_dir, config, "subtitle_map")
    render_dir = path_from_config(episode_dir, config, "render_dir")
    render_dir.mkdir(parents=True, exist_ok=True)

    openmontage_dir = resolve_openmontage_dir(episode_dir, config)
    remotion_public = openmontage_dir / "remotion-composer" / "public"
    public_subdir = config["openmontage"]["public_subdir"]
    public_dir = remotion_public / public_subdir

    audio_duration = ffprobe_duration(audio_path)
    timeline = json.loads(timeline_path.read_text(encoding="utf-8"))
    images = [image_dir / row["image_name"] for row in timeline]
    svg_assets_dir = episode_dir / "visuals" / "mg_assets" / "icons" / "iconfont-svg"
    copy_public_assets(public_dir, image_dir, images, audio_path, svg_assets_dir)

    props = build_props(config, timeline, public_subdir)
    props_path = render_dir / f"{episode_id}-props.json"
    props_path.write_text(json.dumps(props, ensure_ascii=False, indent=2), encoding="utf-8")

    wrapped_subtitle_path = render_dir / f"{episode_id}-wrapped.srt"
    write_wrapped_srt(subtitle_path, wrapped_subtitle_path)

    base_output = render_dir / f"{episode_id}-base.mp4"
    subtitled_output = render_dir / f"{episode_id}-subtitled.mp4"
    final_output = render_dir / f"{episode_id}-final.mp4"
    for path in [base_output, subtitled_output, final_output]:
        if path.exists():
            path.unlink()

    sys.path.insert(0, str(openmontage_dir))
    from tools.video.video_compose import VideoCompose

    renderer = VideoCompose()
    render_result = renderer.execute(
        {
            "operation": "remotion_render",
            "composition_data": props,
            "output_path": str(base_output),
            "profile": config["openmontage"]["profile"],
            "remotion_timeout_ms": int(config["openmontage"]["timeout_ms"]),
            "crf": int(config["openmontage"]["crf"]),
        }
    )
    if not render_result.success:
        raise RuntimeError(render_result.error)

    if no_subtitle:
        # 不烧字幕，直接用 base 视频
        trim_input = str(base_output)
    else:
        subtitle_preset = config["style"]["subtitle_preset"]
        subtitle_result = renderer.execute(
            {
                "operation": "burn_subtitles",
                "input_path": str(base_output),
                "subtitle_path": str(wrapped_subtitle_path),
                "output_path": str(subtitled_output),
                "codec": "libx264",
                "crf": int(config["openmontage"]["crf"]),
                "subtitle_style": SUBTITLE_PRESETS[subtitle_preset],
            }
        )
        if not subtitle_result.success:
            raise RuntimeError(subtitle_result.error)
        trim_input = str(subtitled_output)

    run(
        [
            "ffmpeg",
            "-y",
            "-i",
            trim_input,
            "-t",
            f"{audio_duration:.3f}",
            "-c:v",
            "libx264",
            "-crf",
            str(config["openmontage"]["crf"]),
            "-preset",
            "medium",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            str(final_output),
        ]
    )

    probe = run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration:stream=codec_type,width,height",
            "-of",
            "json",
            str(final_output),
        ]
    )
    probe_path = render_dir / f"{episode_id}-ffprobe.json"
    probe_path.write_text(probe, encoding="utf-8")

    review_dir = render_dir / "review-frames"
    extract_review_frames(final_output, review_dir)

    report_path = render_dir / "render-report.md"
    report_path.write_text(
        "\n".join(
            [
                f"# {config['title']} 渲染报告",
                "",
                f"- episode_id: `{episode_id}`",
                f"- final: `{final_output}`",
                f"- audio: `{audio_path}`",
                f"- subtitle: `{subtitle_path}`",
                f"- timeline: `{timeline_path}`",
                f"- subtitle_map: `{subtitle_map_path}`",
                f"- image_dir: `{image_dir}`",
                f"- audio_duration: `{audio_duration:.3f}s`",
                f"- review_frames: `{review_dir}`",
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    return {
        "ok": True,
        "final_output": str(final_output),
        "props_path": str(props_path),
        "timeline_path": str(timeline_path),
        "ffprobe_path": str(probe_path),
        "review_dir": str(review_dir),
        "report_path": str(report_path),
    }


def main() -> None:
    import argparse
    parser = argparse.ArgumentParser(description="Render episode video")
    parser.add_argument("episode_dir", help="Episode directory path")
    parser.add_argument("--no-subtitle", action="store_true", help="Skip burning subtitles into video")
    args = parser.parse_args()
    result = render_episode(resolve_episode_dir(args.episode_dir), no_subtitle=args.no_subtitle)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
